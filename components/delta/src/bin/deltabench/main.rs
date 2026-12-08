mod fixture;
#[cfg(feature = "local-model")]
mod local;

use std::fs;
use std::os::unix::fs::DirBuilderExt;
use std::path::{Path, PathBuf};
use std::time::Instant;

use fixture::{intent, open_project, populate, EffectHook, Fixture};
use neinos_delta::*;
use serde::Serialize;

const INTENT_ID: &str = "supplier-report";

#[derive(Serialize)]
struct Comparison {
    case: &'static str,
    equivalent: bool,
    expected_content_verified: bool,
    output_sha256: String,
    full_elapsed_us: u128,
    selective_elapsed_us: u128,
    full: RunReport,
    selective: RunReport,
}

#[derive(Serialize)]
struct NegativeCase {
    case: &'static str,
    verdict: &'static str,
}

#[derive(Serialize)]
struct Benchmark {
    workload: &'static str,
    reasoner_identity: Option<String>,
    comparisons: Vec<Comparison>,
    negative_cases: Vec<NegativeCase>,
    artifacts: Vec<Receipt>,
    process_peak_rss_kib: Option<u64>,
}

struct Runs {
    full: Store,
    selective: Store,
    comparisons: Vec<Comparison>,
}

impl Runs {
    fn new(root: &Path, intent: &Intent) -> Result<Self, Error> {
        let mut full = Store::open(root.join("full.sqlite"))?;
        let mut selective = Store::open(root.join("selective.sqlite"))?;
        full.save_intent(intent)?;
        selective.save_intent(intent)?;
        Ok(Self {
            full,
            selective,
            comparisons: Vec::new(),
        })
    }

    fn measure(
        &mut self,
        label: &'static str,
        fixture: &mut Fixture,
        reasoner: &mut impl Reasoner,
        expected: (&str, &str, i64, &str),
    ) -> Result<(), Error> {
        let ((selective, selective_elapsed_us), (full, full_elapsed_us)) =
            if self.comparisons.len().is_multiple_of(2) {
                let selective = timed(&mut self.selective, fixture, reasoner, Mode::Selective)?;
                let full = timed(&mut self.full, fixture, reasoner, Mode::Full)?;
                (selective, full)
            } else {
                let full = timed(&mut self.full, fixture, reasoner, Mode::Full)?;
                let selective = timed(&mut self.selective, fixture, reasoner, Mode::Selective)?;
                (selective, full)
            };

        let selective_report = self.selective.preview(
            &self
                .selective
                .prepare(INTENT_ID, "report", "comparison.txt")?,
            fixture,
        )?;
        let full_report = self.full.preview(
            &self.full.prepare(INTENT_ID, "report", "comparison.txt")?,
            fixture,
        )?;
        if selective_report != full_report {
            eprintln!("{label}: full and selective reports differ");
            return Err(Error::Verification(label.to_owned()));
        }
        let fields: Vec<_> = selective_report.split("\n--\n").collect();
        let cities = if full.metrics.model_calls > 0 {
            (expected.0.to_owned(), expected.1.to_owned())
        } else {
            (
                format!("Supplier A is located in {}.", expected.0),
                format!("Supplier B is located in {}.", expected.1),
            )
        };
        let membership = if expected.3.is_empty() {
            "costs\nsupplier-a\nsupplier-b"
        } else {
            "costs\noptional-note\nsupplier-a\nsupplier-b"
        };
        if fields
            != [
                &cities.0,
                &cities.1,
                &expected.2.to_string(),
                expected.3,
                membership,
            ]
        {
            eprintln!("{label}: expected cities, total or membership missing from fixture report");
            return Err(Error::Verification(label.to_owned()));
        }

        self.comparisons.push(Comparison {
            case: label,
            equivalent: true,
            expected_content_verified: true,
            output_sha256: sha256(full_report.as_bytes()),
            full_elapsed_us,
            selective_elapsed_us,
            full,
            selective,
        });
        Ok(())
    }
}

fn timed(
    store: &mut Store,
    fixture: &mut Fixture,
    reasoner: &mut impl Reasoner,
    mode: Mode,
) -> Result<(RunReport, u128), Error> {
    let start = Instant::now();
    let report = store.repair(INTENT_ID, fixture, reasoner, mode)?;
    Ok((report, start.elapsed().as_micros()))
}

fn current_case() -> (&'static str, &'static str, i64, &'static str) {
    ("Lisbon", "Vienna", 18, "")
}

fn recovery_checks(
    store: &mut Store,
    fixture: &mut Fixture,
    reasoner: &mut impl Reasoner,
) -> Result<Vec<NegativeCase>, Error> {
    let mut verified = Vec::new();
    let generation = store.inspect(INTENT_ID)?.previous_runs[0].generation;

    fixture.stale = true;
    if !matches!(
        store.repair(INTENT_ID, fixture, reasoner, Mode::Selective),
        Err(Error::Unavailable(_))
    ) {
        return Err(Error::Verification(
            "stale observation rejection".to_owned(),
        ));
    }
    fixture.stale = false;
    verified.push(NegativeCase {
        case: "expired_source",
        verdict: "repair rejected",
    });

    fixture.set("costs", "200")?;
    if !matches!(
        store.repair(INTENT_ID, fixture, reasoner, Mode::Selective),
        Err(Error::Verification(_))
    ) {
        return Err(Error::Verification("failed predicate rejection".to_owned()));
    }
    if store.inspect(INTENT_ID)?.previous_runs[0].generation != generation {
        return Err(Error::Verification(
            "failed run corrupted prior snapshot".to_owned(),
        ));
    }
    fixture.set("costs", "2 6 10")?;
    verified.push(NegativeCase {
        case: "failed_predicate",
        verdict: "last successful generation unchanged",
    });

    fixture.change_after_first_read = true;
    if !matches!(
        store.repair(INTENT_ID, fixture, reasoner, Mode::Selective),
        Err(Error::SourceChanged(_))
    ) {
        return Err(Error::Verification(
            "mid-computation edit rejection".to_owned(),
        ));
    }
    fixture.set("costs", "2 6 10")?;
    verified.push(NegativeCase {
        case: "edit_during_repair",
        verdict: "stale snapshot discarded",
    });

    store.repair(INTENT_ID, fixture, reasoner, Mode::Selective)?;
    let revoked = store.prepare(INTENT_ID, "report", "denied.txt")?;
    fixture.denied = true;
    let decision = store.commit(&revoked, fixture);
    fixture.denied = false;
    if !matches!(decision, Err(Error::Denied(_))) || fixture.root.join("denied.txt").exists() {
        return Err(Error::Verification("revocation rejection".to_owned()));
    }
    fixture.epoch += 1;
    if !matches!(store.commit(&revoked, fixture), Err(Error::EpochChanged)) {
        return Err(Error::Verification("epoch-bound approvals".to_owned()));
    }
    verified.push(NegativeCase {
        case: "stale_permission",
        verdict: "revoked and old-epoch drafts blocked",
    });

    store.repair(INTENT_ID, fixture, reasoner, Mode::Selective)?;
    let existing = fixture.root.join("human.txt");
    fs::write(&existing, "human-authored notes\n")?;
    let draft = store.prepare(INTENT_ID, "report", "human.txt")?;
    if !matches!(store.commit(&draft, fixture), Err(Error::Conflict))
        || fs::read_to_string(&existing)? != "human-authored notes\n"
    {
        return Err(Error::Verification(
            "human-authored file was not preserved".to_owned(),
        ));
    }
    verified.push(NegativeCase {
        case: "existing_human_output",
        verdict: "conflict, human bytes unchanged",
    });

    let stale = store.prepare(INTENT_ID, "report", "edited.txt")?;
    fixture.effect_hook = EffectHook::ConcurrentSourceEdit;
    if store.commit(&stale, fixture).is_ok() || fixture.root.join("edited.txt").exists() {
        return Err(Error::Verification(
            "source edited at broker boundary".to_owned(),
        ));
    }
    fixture.set("supplier-a", "Supplier A is located in Lisbon.")?;
    verified.push(NegativeCase {
        case: "edit_at_broker",
        verdict: "fresh-source check blocked publication",
    });

    store.repair(INTENT_ID, fixture, reasoner, Mode::Selective)?;
    fixture.effect_hook = EffectHook::ConcurrentRevocation;
    let revoked = store.prepare(INTENT_ID, "report", "revoked-at-broker.txt")?;
    if store.commit(&revoked, fixture).is_ok()
        || fixture.root.join("revoked-at-broker.txt").exists()
    {
        return Err(Error::Verification(
            "permission changed at broker boundary".to_owned(),
        ));
    }
    verified.push(NegativeCase {
        case: "revocation_at_broker",
        verdict: "fresh-epoch check blocked publication",
    });

    store.repair(INTENT_ID, fixture, reasoner, Mode::Selective)?;
    let uncertain = store.prepare(INTENT_ID, "report", "uncertain.txt")?;
    fixture.effect_hook = EffectHook::UncertainAfterPublish;
    if !matches!(store.commit(&uncertain, fixture), Err(Error::Uncertain))
        || !fixture.root.join("uncertain.txt").exists()
        || !matches!(store.commit(&uncertain, fixture), Err(Error::Conflict))
    {
        return Err(Error::Verification(
            "uncertain outcome was not retained".to_owned(),
        ));
    }
    verified.push(NegativeCase {
        case: "uncertain_broker_receipt",
        verdict: "journal quarantined destination; no retry",
    });
    Ok(verified)
}

fn run(
    root: &Path,
    workload_uses_model: bool,
    reasoner: &mut impl Reasoner,
) -> Result<Benchmark, Error> {
    let mut fixture = open_project(root)?;
    populate(&fixture, "Prague", "Vienna", "2 5 7")?;
    let mut specification = intent(workload_uses_model);
    let mut runs = Runs::new(root, &specification)?;
    runs.measure(
        "initial_report",
        &mut fixture,
        reasoner,
        ("Prague", "Vienna", 14, ""),
    )?;

    fixture.set("supplier-a", "Supplier A is located in Lisbon.")?;
    runs.measure(
        "one_document_edit",
        &mut fixture,
        reasoner,
        ("Lisbon", "Vienna", 14, ""),
    )?;
    let selective = &runs
        .comparisons
        .last()
        .expect("recorded comparison")
        .selective;
    if !selective
        .trace
        .iter()
        .any(|node| node.node == "analysis-b" && node.reason == Reason::Reused)
        || !selective
            .trace
            .iter()
            .any(|node| node.node == "analysis-a" && node.reason == Reason::DependencyChanged)
    {
        return Err(Error::Verification("document dependency repair".to_owned()));
    }

    fixture.set("costs", "2 6 10")?;
    runs.measure("dataset_update", &mut fixture, reasoner, current_case())?;
    fixture.set("optional-note", "Additional source arrived.")?;
    runs.measure(
        "source_added",
        &mut fixture,
        reasoner,
        ("Lisbon", "Vienna", 18, "Additional source arrived."),
    )?;
    fixture.remove("optional-note")?;
    runs.measure("source_removed", &mut fixture, reasoner, current_case())?;

    specification
        .constraints
        .push("Keep reports concise.".to_owned());
    runs.selective.replace_intent(&specification, 1)?;
    runs.full.replace_intent(&specification, 1)?;
    runs.measure("constraint_update", &mut fixture, reasoner, current_case())?;

    fixture.epoch += 1;
    runs.measure(
        "permission_epoch_update",
        &mut fixture,
        reasoner,
        current_case(),
    )?;
    let negative_cases = recovery_checks(&mut runs.selective, &mut fixture, reasoner)?;

    let reports = [
        ("report", "report.txt"),
        ("verified-total", "cost-total.txt"),
    ];
    let mut artifacts = Vec::new();
    for (node, filename) in reports {
        let draft = runs.selective.prepare(INTENT_ID, node, filename)?;
        let approved_content = runs.selective.preview(&draft, &mut fixture)?;
        let receipt = runs.selective.commit(&draft, &mut fixture)?;
        if approved_content.as_bytes() != fs::read(fixture.root.join(filename))?
            || receipt.content_sha256 != sha256(approved_content.as_bytes())
        {
            return Err(Error::Verification(
                "artifact bytes did not match approval".to_owned(),
            ));
        }
        artifacts.push(receipt);
    }

    drop(runs.selective);
    let reloaded = Store::open(root.join("selective.sqlite"))?.inspect(INTENT_ID)?;
    if reloaded
        .effects
        .iter()
        .filter(|effect| effect.status == "committed")
        .count()
        != artifacts.len()
    {
        return Err(Error::Verification(
            "committed effects missing after restart".to_owned(),
        ));
    }
    let peak = fs::read_to_string("/proc/self/status")
        .ok()
        .and_then(|status| {
            status
                .lines()
                .find(|line| line.starts_with("VmHWM:"))?
                .split_whitespace()
                .nth(1)?
                .parse()
                .ok()
        });
    Ok(Benchmark {
        workload: if workload_uses_model {
            "local_model"
        } else {
            "deterministic"
        },
        reasoner_identity: workload_uses_model.then(|| reasoner.identity().to_owned()),
        comparisons: runs.comparisons,
        negative_cases,
        artifacts,
        process_peak_rss_kib: peak,
    })
}

fn usage() -> Error {
    Error::Invalid("usage: deltabench [--workdir NEW_DIRECTORY] [--local-model MODEL --model-version SHA256 [--loopback-port PORT]], or deltabench --inspect DB INTENT")
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if let [option, database, id] = args.as_slice()
        && option == "--inspect"
    {
        if !Path::new(database).is_file() {
            return Err(Error::NotFound.into());
        }
        let view = Store::open(database)?.inspect(id)?;
        println!("{}", serde_json::to_string_pretty(&view)?);
        return Ok(());
    }

    let mut path = None;
    let mut model = None;
    let mut version = None;
    let mut port = None;
    let (switches, remainder) = args.as_chunks::<2>();
    if !remainder.is_empty() {
        return Err(usage().into());
    }
    for option in switches {
        match option[0].as_str() {
            "--workdir" if path.is_none() => path = Some(PathBuf::from(&option[1])),
            "--local-model" if model.is_none() => model = Some(option[1].clone()),
            "--model-version" if version.is_none() => version = Some(option[1].clone()),
            "--loopback-port" if port.is_none() => port = Some(option[1].parse::<u16>()?),
            _ => return Err(usage().into()),
        }
    }

    let temporary = if let Some(path) = &path {
        fs::DirBuilder::new().mode(0o700).create(path)?;
        None
    } else {
        Some(tempfile::tempdir()?)
    };
    let root = path
        .as_deref()
        .or_else(|| temporary.as_ref().map(|directory| directory.path()))
        .expect("one path was initialized");
    let result = match (model, version, port) {
        (None, None, None) => run(root, false, &mut NoReasoner)?,
        #[cfg(feature = "local-model")]
        (Some(model), Some(version), port) => run(
            root,
            true,
            &mut local::LocalModel::new(model, version, port.unwrap_or(11434))?,
        )?,
        #[cfg(not(feature = "local-model"))]
        (Some(_), Some(_), _) => {
            return Err(Error::Invalid("rebuild with --features local-model").into())
        }
        _ => return Err(usage().into()),
    };
    println!("{}", serde_json::to_string_pretty(&result)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn deterministic_cases_and_real_effects() {
        let directory = tempfile::tempdir().unwrap();
        let data = run(directory.path(), false, &mut NoReasoner).unwrap();
        assert_eq!(data.comparisons.len(), 7);
        assert!(data.comparisons.iter().all(|case| case.equivalent));
        assert!(data.comparisons[2].selective.metrics.reused_nodes > 0);
        assert!(data
            .comparisons
            .iter()
            .all(|case| case.full.metrics.model_calls == 0));
        assert_eq!(data.negative_cases.len(), 8);
        assert_eq!(data.artifacts.len(), 2);
    }

    #[test]
    fn reopen_pause_edit_and_revoke() {
        let directory = tempfile::tempdir().unwrap();
        let mut fixture = open_project(directory.path()).unwrap();
        populate(&fixture, "Oslo", "Vienna", "1 5").unwrap();
        let path = directory.path().join("runtime.sqlite");
        let mut store = Store::open(&path).unwrap();
        let specification = intent(false);
        store.save_intent(&specification).unwrap();
        store
            .repair(INTENT_ID, &mut fixture, &mut NoReasoner, Mode::Selective)
            .unwrap();
        let draft = store.prepare(INTENT_ID, "report", "approved.txt").unwrap();
        let revision = store.set_status(INTENT_ID, 1, Status::Paused).unwrap();
        drop(store);
        let mut store = Store::open(&path).unwrap();
        assert!(matches!(
            store.commit(&draft, &mut fixture),
            Err(Error::Paused)
        ));
        assert!(matches!(
            store.replace_intent(&specification, 1),
            Err(Error::Superseded)
        ));
        let revision = store
            .set_status(INTENT_ID, revision, Status::Active)
            .unwrap();
        assert!(matches!(
            store.commit(&draft, &mut fixture),
            Err(Error::Superseded)
        ));
        let revision = store
            .set_status(INTENT_ID, revision, Status::Revoked)
            .unwrap();
        assert!(matches!(
            store.set_status(INTENT_ID, revision, Status::Active),
            Err(Error::Revoked)
        ));
        assert_eq!(store.inspect(INTENT_ID).unwrap().previous_runs.len(), 1);
    }

    #[test]
    fn invalid_graph_and_unsafe_destination_fail_closed() {
        let directory = tempfile::tempdir().unwrap();
        let mut fixture = open_project(directory.path()).unwrap();
        populate(&fixture, "Oslo", "Vienna", "1 5").unwrap();
        let mut store = Store::open(directory.path().join("runtime.sqlite")).unwrap();
        let mut invalid = intent(false);
        invalid.nodes[0].dependencies.push("report".to_owned());
        assert!(matches!(
            store.save_intent(&invalid),
            Err(Error::Invalid(_))
        ));
        store.save_intent(&intent(false)).unwrap();
        store
            .repair(INTENT_ID, &mut fixture, &mut NoReasoner, Mode::Selective)
            .unwrap();
        assert!(matches!(
            store.prepare(INTENT_ID, "report", "../escape.txt"),
            Err(Error::Invalid(_))
        ));
        assert!(matches!(
            store.prepare(INTENT_ID, "report", "/escape.txt"),
            Err(Error::Invalid(_))
        ));
        assert!(matches!(
            store.prepare(INTENT_ID, "source-a", "source.txt"),
            Err(Error::NotFound)
        ));
    }

    #[test]
    fn concurrent_publication_is_create_only() {
        let directory = tempfile::tempdir().unwrap();
        let mut fixture = open_project(directory.path()).unwrap();
        populate(&fixture, "Oslo", "Vienna", "1 5").unwrap();
        let path = directory.path().join("runtime.sqlite");
        let mut store = Store::open(&path).unwrap();
        store.save_intent(&intent(false)).unwrap();
        store
            .repair(INTENT_ID, &mut fixture, &mut NoReasoner, Mode::Selective)
            .unwrap();
        let draft = store.prepare(INTENT_ID, "report", "same.txt").unwrap();
        let barrier = std::sync::Barrier::new(2);
        let results = std::thread::scope(|scope| {
            let publish = || {
                let mut store = Store::open(&path).unwrap();
                let mut fixture = Fixture::new(fixture.root.clone());
                barrier.wait();
                store.commit(&draft, &mut fixture)
            };
            let first = scope.spawn(publish);
            let second = scope.spawn(publish);
            [first.join().unwrap(), second.join().unwrap()]
        });
        assert_eq!(results.iter().filter(|result| result.is_ok()).count(), 1);
        assert!(results
            .iter()
            .any(|result| matches!(result, Err(Error::Conflict))));
        let report = fs::read(fixture.root.join("same.txt")).unwrap();
        assert_eq!(draft.content_sha256(), sha256(&report));
    }

    /// This test double changes a persisted revision while a repair is computing.
    struct CompetingEditor {
        database: PathBuf,
        replacement: Option<Intent>,
    }

    impl Reasoner for CompetingEditor {
        fn identity(&self) -> &str {
            "test-competitor"
        }

        fn evaluate(&mut self, request: ReasonRequest<'_>) -> Result<ReasonResult, Error> {
            if let Some(intent) = self.replacement.take() {
                Store::open(&self.database)?.replace_intent(&intent, 1)?;
            }
            Ok(ReasonResult {
                text: request.inputs[0].clone(),
                input_tokens: None,
                output_tokens: None,
            })
        }
    }

    #[test]
    fn rejects_result_from_a_superseded_intent() {
        let directory = tempfile::tempdir().unwrap();
        let mut fixture = open_project(directory.path()).unwrap();
        populate(&fixture, "Oslo", "Vienna", "1 5").unwrap();
        let path = directory.path().join("runtime.sqlite");
        let mut store = Store::open(&path).unwrap();
        let mut intent = intent(true);
        store.save_intent(&intent).unwrap();
        intent
            .constraints
            .push("Changed while reasoning".to_owned());
        let mut competing = CompetingEditor {
            database: path,
            replacement: Some(intent),
        };
        let result = store.repair(INTENT_ID, &mut fixture, &mut competing, Mode::Selective);
        assert!(matches!(result, Err(Error::Superseded)));
        let persisted = store.inspect(INTENT_ID).unwrap();
        assert_eq!(persisted.revision, 2);
        assert!(persisted.previous_runs.is_empty());
    }

    #[test]
    fn interrupted_publication_stays_pending_across_reopen() {
        let directory = tempfile::tempdir().unwrap();
        let mut fixture = open_project(directory.path()).unwrap();
        populate(&fixture, "Oslo", "Vienna", "1 5").unwrap();
        let path = directory.path().join("runtime.sqlite");
        let mut store = Store::open(&path).unwrap();
        store.save_intent(&intent(false)).unwrap();
        store
            .repair(INTENT_ID, &mut fixture, &mut NoReasoner, Mode::Selective)
            .unwrap();
        let draft = store
            .prepare(INTENT_ID, "report", "interrupted.txt")
            .unwrap();
        fixture.effect_hook = EffectHook::PanicAfterPublish;
        let interrupted = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let _ = store.commit(&draft, &mut fixture);
        }));
        assert!(interrupted.is_err());
        assert_eq!(
            draft.content_sha256(),
            sha256(&fs::read(fixture.root.join("interrupted.txt")).unwrap())
        );
        drop(store);
        let mut reopened = Store::open(&path).unwrap();
        assert_eq!(
            reopened.inspect(INTENT_ID).unwrap().effects[0].status,
            "pending"
        );
        assert!(matches!(
            reopened.commit(&draft, &mut fixture),
            Err(Error::Conflict)
        ));
    }
}
