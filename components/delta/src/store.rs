use std::collections::{BTreeMap, BTreeSet};
use std::fs::OpenOptions;
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::Path;
use std::time::{Duration, Instant};

use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde::{Deserialize, Serialize};

use crate::graph::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    Active,
    Paused,
    Revoked,
}

impl Status {
    fn check(self) -> Result<(), Error> {
        match self {
            Self::Active => Ok(()),
            Self::Paused => Err(Error::Paused),
            Self::Revoked => Err(Error::Revoked),
        }
    }

    fn from_database(value: i64) -> Result<Self, Error> {
        match value {
            0 => Ok(Self::Active),
            1 => Ok(Self::Paused),
            2 => Ok(Self::Revoked),
            _ => Err(Error::Invalid("invalid stored status")),
        }
    }

    fn to_database(self) -> i64 {
        match self {
            Self::Active => 0,
            Self::Paused => 1,
            Self::Revoked => 2,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Mode {
    Selective,
    Full,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Reason {
    Reused,
    NoPreviousResult,
    FullRecomputation,
    IntentChanged,
    PermissionChanged,
    ToolVersionChanged,
    ObservationChanged,
    ModelVersionChanged,
    DependencyChanged,
    InvalidStoredResult,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct Trace {
    pub node: String,
    pub reason: Reason,
    pub model_called: bool,
    pub output_digest: String,
}

#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize, Deserialize)]
pub struct Metrics {
    pub model_calls: u32,
    pub model_input_bytes: usize,
    pub model_output_bytes: usize,
    pub model_input_tokens: Option<u64>,
    pub model_output_tokens: Option<u64>,
    pub observation_calls: usize,
    pub observed_bytes: usize,
    pub deterministic_evaluations: usize,
    pub reused_nodes: usize,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct RunReport {
    pub mode: Mode,
    pub revision: u64,
    pub generation: u64,
    pub permission_epoch: u64,
    #[serde(default)]
    pub started_ms: u64,
    pub elapsed_ms: u64,
    #[serde(default)]
    pub observed_at_ms: BTreeMap<String, u64>,
    pub observations: BTreeMap<String, ObservationStamp>,
    pub trace: Vec<Trace>,
    pub metrics: Metrics,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct IntentView {
    pub intent: Intent,
    pub revision: u64,
    pub status: Status,
    pub previous_runs: Vec<RunReport>,
    pub effects: Vec<EffectRecord>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct EffectRecord {
    pub destination: String,
    pub content_sha256: String,
    pub generation: u64,
    pub status: String,
}

/// A draft is a server-side approval binding. The trusted client must approve this
/// exact destination and content digest; model or untrusted IPC input cannot mint approval.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Draft {
    intent_id: String,
    node: String,
    scope: String,
    destination: String,
    revision: u64,
    generation: u64,
    permission_epoch: u64,
    tool_version: String,
    content_sha256: String,
    content_bytes: usize,
}

impl Draft {
    pub fn destination(&self) -> &str {
        &self.destination
    }

    pub fn content_sha256(&self) -> &str {
        &self.content_sha256
    }

    pub fn content_bytes(&self) -> usize {
        self.content_bytes
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct Receipt {
    pub destination: String,
    pub content_sha256: String,
    pub generation: u64,
}

#[derive(Serialize, Deserialize)]
struct Validity {
    revision: u64,
    permission_epoch: u64,
    tool_version: String,
    observation: Option<ObservationStamp>,
    model_identity: Option<String>,
    dependencies: Vec<(String, String, String)>,
}

impl Validity {
    fn reason(&self, old: &Self) -> Reason {
        if self.revision != old.revision {
            Reason::IntentChanged
        } else if self.permission_epoch != old.permission_epoch {
            Reason::PermissionChanged
        } else if self.tool_version != old.tool_version {
            Reason::ToolVersionChanged
        } else if self.observation != old.observation {
            Reason::ObservationChanged
        } else if self.model_identity != old.model_identity {
            Reason::ModelVersionChanged
        } else if self.dependencies != old.dependencies {
            Reason::DependencyChanged
        } else {
            Reason::Reused
        }
    }
}

#[derive(Serialize, Deserialize)]
struct Entry {
    validity: Validity,
    validity_digest: String,
    value: String,
    output_digest: String,
}

#[derive(Serialize, Deserialize)]
struct Snapshot {
    revision: u64,
    generation: u64,
    epoch: u64,
    tool_version: String,
    observations: BTreeMap<String, ObservationStamp>,
    entries: BTreeMap<String, Entry>,
}

struct Saved {
    intent: Intent,
    revision: u64,
    status: Status,
    generation: u64,
    snapshot: Option<Snapshot>,
}

struct ReadSources {
    observed: BTreeMap<String, Observation>,
    stamps: BTreeMap<String, ObservationStamp>,
}

pub struct Store {
    database: Connection,
}

impl Store {
    /// Open a store in an existing user-owned private directory. The caller must
    /// control the directory and its parents for the lifetime of the connection.
    pub fn open(path: impl AsRef<Path>) -> Result<Self, Error> {
        let path = path.as_ref();
        check_storage_path(path)?;

        let mut database = Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        database.busy_timeout(Duration::from_secs(3))?;
        database.pragma_update(None, "foreign_keys", "ON")?;
        database.pragma_update(None, "synchronous", "FULL")?;
        let schema = database.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let version = schema.query_row("PRAGMA user_version", [], |row| row.get::<_, u32>(0))?;
        let app_id = schema.query_row("PRAGMA application_id", [], |row| row.get::<_, u32>(0))?;
        if (version, app_id) == (0, 0) {
            let objects = schema.query_row("SELECT count(*) FROM sqlite_schema", [], |row| {
                row.get::<_, u64>(0)
            })?;
            if objects != 0 {
                return Err(Error::Invalid("storage contains an unrelated database"));
            }
            schema.execute_batch(
                "CREATE TABLE IF NOT EXISTS intents(
                     id TEXT PRIMARY KEY, specification TEXT NOT NULL, revision INTEGER NOT NULL,
                     status INTEGER NOT NULL, generation INTEGER NOT NULL, snapshot TEXT
                 );
                 CREATE TABLE IF NOT EXISTS runs(
                     intent TEXT NOT NULL REFERENCES intents(id), generation INTEGER NOT NULL,
                     report TEXT NOT NULL, PRIMARY KEY(intent, generation)
                 );
                 CREATE TABLE IF NOT EXISTS effects(
                     intent TEXT NOT NULL REFERENCES intents(id), scope TEXT NOT NULL,
                     destination TEXT NOT NULL, digest TEXT NOT NULL, generation INTEGER NOT NULL,
                     status TEXT NOT NULL, PRIMARY KEY(scope, destination)
                 );
                 PRAGMA application_id = 1145392212;
                 PRAGMA user_version = 1;",
            )?;
        } else if (version, app_id) != (1, 1145392212) {
            return Err(Error::Invalid("unsupported database format"));
        }
        schema.commit()?;
        Ok(Self { database })
    }

    pub fn save_intent(&mut self, intent: &Intent) -> Result<u64, Error> {
        intent.validate()?;
        let count = self.database.execute(
            "INSERT INTO intents(id, specification, revision, status, generation)
             VALUES (?1, ?2, 1, 0, 0) ON CONFLICT(id) DO NOTHING",
            params![intent.id, serde_json::to_string(intent)?],
        )?;
        if count == 0 {
            return Err(Error::Superseded);
        }
        Ok(1)
    }

    pub fn replace_intent(
        &mut self,
        intent: &Intent,
        expected_revision: u64,
    ) -> Result<u64, Error> {
        intent.validate()?;
        let saved = load(&self.database, &intent.id)?;
        if saved.status == Status::Revoked {
            return Err(Error::Revoked);
        }
        if intent.scope != saved.intent.scope {
            return Err(Error::Invalid(
                "changing project scope requires a new intent",
            ));
        }
        let count = self.database.execute(
            "UPDATE intents SET specification=?1, revision=revision+1
             WHERE id=?2 AND revision=?3 AND status<>2",
            params![serde_json::to_string(intent)?, intent.id, expected_revision],
        )?;
        if count == 0 {
            return Err(Error::Superseded);
        }
        Ok(expected_revision + 1)
    }

    pub fn set_status(
        &mut self,
        id: &str,
        expected_revision: u64,
        status: Status,
    ) -> Result<u64, Error> {
        let saved = load(&self.database, id)?;
        if saved.status == Status::Revoked {
            return Err(Error::Revoked);
        }
        let count = self.database.execute(
            "UPDATE intents SET status=?1, revision=revision+1
             WHERE id=?2 AND revision=?3 AND status<>2",
            params![status.to_database(), id, expected_revision],
        )?;
        if count == 0 {
            return Err(Error::Superseded);
        }
        Ok(expected_revision + 1)
    }

    /// Trusted local inspection. Captured payloads are omitted.
    pub fn inspect(&self, id: &str) -> Result<IntentView, Error> {
        let saved = load(&self.database, id)?;
        let mut statement = self
            .database
            .prepare("SELECT report FROM runs WHERE intent=?1 ORDER BY generation DESC LIMIT 32")?;
        let previous_runs = statement
            .query_map([id], |row| row.get::<_, String>(0))?
            .map(|report| Ok(serde_json::from_str(&report?)?))
            .collect::<Result<Vec<_>, Error>>()?;
        let mut statement = self.database.prepare(
            "SELECT destination, digest, generation, status FROM effects WHERE intent=?1 ORDER BY rowid DESC LIMIT 128",
        )?;
        let effects = statement
            .query_map([id], |row| {
                Ok(EffectRecord {
                    destination: row.get(0)?,
                    content_sha256: row.get(1)?,
                    generation: row.get(2)?,
                    status: row.get(3)?,
                })
            })?
            .collect::<Result<Vec<_>, _>>()?;
        Ok(IntentView {
            intent: saved.intent,
            revision: saved.revision,
            status: saved.status,
            previous_runs,
            effects,
        })
    }

    pub fn repair(
        &mut self,
        id: &str,
        env: &mut impl Environment,
        reasoner: &mut impl Reasoner,
        mode: Mode,
    ) -> Result<RunReport, Error> {
        let saved = load(&self.database, id)?;
        saved.status.check()?;
        let intent = &saved.intent;
        let start = Instant::now();
        let started_ms = unix_ms();
        let deadline = start + Duration::from_millis(intent.budget.max_run_ms);
        capabilities(intent, env, false)?;
        let epoch = env.permission_epoch(&intent.scope)?;
        let version = env.evaluation_version().to_owned();
        if !valid_id(&version) {
            return Err(Error::Invalid("invalid environment version"));
        }

        let mut metrics = Metrics::default();
        let sources = read_sources(intent, env, &mut metrics)?;
        let mut entries: BTreeMap<String, Entry> = BTreeMap::new();
        let mut trace = Vec::with_capacity(intent.nodes.len());
        for node in &intent.nodes {
            check_time(deadline)?;
            let observation = match &node.operation {
                Operation::Source { name, .. } => Some(sources.stamps[name].clone()),
                _ => None,
            };
            let model_identity = match &node.operation {
                Operation::Reason { .. } if !valid_id(reasoner.identity()) => {
                    return Err(Error::Invalid("invalid model identity"));
                }
                Operation::Reason { .. } => Some(reasoner.identity().to_owned()),
                _ => None,
            };
            let dependencies = node
                .dependencies
                .iter()
                .map(|name| {
                    let dependency = &entries[name];
                    (
                        name.clone(),
                        dependency.validity_digest.clone(),
                        dependency.output_digest.clone(),
                    )
                })
                .collect();
            let validity = Validity {
                revision: saved.revision,
                permission_epoch: epoch,
                tool_version: version.clone(),
                observation,
                model_identity,
                dependencies,
            };
            let validity_digest = sha256(&serde_json::to_vec(&validity)?);
            let previous = saved
                .snapshot
                .as_ref()
                .and_then(|snapshot| snapshot.entries.get(&node.id));
            let reason = match (mode, previous) {
                (Mode::Full, _) => Reason::FullRecomputation,
                (_, None) => Reason::NoPreviousResult,
                (_, Some(entry)) if !verify_entry(entry) => Reason::InvalidStoredResult,
                (_, Some(entry)) => validity.reason(&entry.validity),
            };
            let model_called = reason != Reason::Reused && validity.model_identity.is_some();
            let value = if reason == Reason::Reused {
                metrics.reused_nodes += 1;
                previous
                    .expect("reuse requires a prior entry")
                    .value
                    .clone()
            } else {
                let inputs: Vec<_> = node
                    .dependencies
                    .iter()
                    .map(|name| entries[name].value.clone())
                    .collect();
                if let Operation::Reason {
                    template_version,
                    instruction,
                } = &node.operation
                {
                    env.authorize(&intent.scope, "model.reason")?;
                    if env.permission_epoch(&intent.scope)? != epoch {
                        return Err(Error::EpochChanged);
                    }
                    evaluate_reason(
                        intent,
                        reasoner,
                        instruction,
                        template_version,
                        &inputs,
                        deadline,
                        &mut metrics,
                    )?
                } else {
                    if !matches!(node.operation, Operation::Source { .. }) {
                        metrics.deterministic_evaluations += 1;
                    }
                    evaluate_node(node, &inputs, &sources.observed)?
                }
            };
            if value.len() > MAX_VALUE_BYTES {
                return Err(Error::Budget("node output size"));
            }
            let output_digest = sha256(value.as_bytes());
            trace.push(Trace {
                node: node.id.clone(),
                reason,
                model_called,
                output_digest: output_digest.clone(),
            });
            entries.insert(
                node.id.clone(),
                Entry {
                    validity,
                    validity_digest,
                    value,
                    output_digest,
                },
            );
        }

        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let latest = load(&transaction, id)?;
        latest.status.check()?;
        if latest.revision != saved.revision || latest.generation != saved.generation {
            return Err(Error::Superseded);
        }
        revalidate(intent, env, epoch, &version, &sources.stamps, &mut metrics)?;
        check_time(deadline)?;
        let generation = saved.generation + 1;
        let report = RunReport {
            mode,
            revision: saved.revision,
            generation,
            permission_epoch: epoch,
            started_ms,
            elapsed_ms: start.elapsed().as_millis() as u64,
            observed_at_ms: sources
                .observed
                .iter()
                .map(|(name, observation)| (name.clone(), observation.observed_ms))
                .collect(),
            observations: sources.stamps.clone(),
            trace,
            metrics,
        };
        let snapshot = Snapshot {
            revision: saved.revision,
            generation,
            epoch,
            tool_version: version,
            observations: sources.stamps,
            entries,
        };
        transaction.execute(
            "UPDATE intents SET generation=?1, snapshot=?2 WHERE id=?3",
            params![generation, serde_json::to_string(&snapshot)?, id],
        )?;
        transaction.execute(
            "INSERT INTO runs(intent,generation,report) VALUES (?1,?2,?3)",
            params![id, generation, serde_json::to_string(&report)?],
        )?;
        transaction.execute(
            "DELETE FROM runs WHERE intent=?1 AND generation<=?2",
            params![id, generation.saturating_sub(32)],
        )?;
        transaction.commit()?;
        Ok(report)
    }

    pub fn prepare(&self, id: &str, node: &str, destination: &str) -> Result<Draft, Error> {
        let saved = load(&self.database, id)?;
        Ok(make_draft(&saved, node, destination)?.0)
    }

    /// Preview uses trusted authorization and the live snapshot. Returns staged
    /// bytes without publishing them. The caller must still obtain explicit approval.
    pub fn preview(&self, draft: &Draft, env: &mut impl Environment) -> Result<String, Error> {
        let saved = load(&self.database, &draft.intent_id)?;
        let (current, entry, snapshot) = make_draft(&saved, &draft.node, &draft.destination)?;
        if &current != draft {
            return Err(Error::Superseded);
        }
        revalidate(
            &saved.intent,
            env,
            draft.permission_epoch,
            &draft.tool_version,
            &snapshot.observations,
            &mut Metrics::default(),
        )?;
        Ok(entry.value.clone())
    }

    /// Publish once using an independently authorized, create-new-only broker.
    /// The caller must have obtained approval for this exact server-owned draft.
    pub fn commit(&mut self, draft: &Draft, env: &mut impl Environment) -> Result<Receipt, Error> {
        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let saved = load(&transaction, &draft.intent_id)?;
        let (current, _, snapshot) = make_draft(&saved, &draft.node, &draft.destination)?;
        if &current != draft {
            return Err(Error::Superseded);
        }
        authorize_effect(&saved.intent, env, draft, snapshot)?;
        let count = transaction.execute(
            "INSERT INTO effects(intent,scope,destination,digest,generation,status)
             VALUES (?1,?2,?3,?4,?5,'pending') ON CONFLICT(scope,destination) DO NOTHING",
            params![
                draft.intent_id,
                draft.scope,
                draft.destination,
                draft.content_sha256,
                draft.generation
            ],
        )?;
        if count == 0 {
            return Err(Error::Conflict);
        }
        transaction.commit()?;

        // Reserve durably before the external effect. Hold the database write
        // lock while invoking the broker so intent state cannot change under it.
        // A crash rolls back this transaction, leaving pending for reconciliation.
        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let saved = load(&transaction, &draft.intent_id)?;
        let result = publish(&saved, draft, env);
        let status = match &result {
            Ok(()) => "committed",
            Err(Error::Uncertain) => "uncertain",
            Err(_) => "rejected",
        };
        transaction
            .execute(
                "UPDATE effects SET status=?1 WHERE scope=?2 AND destination=?3",
                params![status, draft.scope, draft.destination],
            )
            .map_err(|_| Error::Uncertain)?;
        transaction.commit().map_err(|_| Error::Uncertain)?;
        result?;
        Ok(Receipt {
            destination: draft.destination.clone(),
            content_sha256: draft.content_sha256.clone(),
            generation: draft.generation,
        })
    }
}

fn check_storage_path(path: &Path) -> Result<(), Error> {
    let parent = path
        .parent()
        .ok_or(Error::Invalid("storage path requires a private parent"))?;
    let metadata = std::fs::symlink_metadata(parent)?;
    // SAFETY: geteuid has no memory or process-state side effects.
    let owner = unsafe { libc::geteuid() };
    if !metadata.is_dir() || metadata.uid() != owner || metadata.mode() & 0o077 != 0 {
        return Err(Error::Invalid(
            "database parent must be user-owned and private",
        ));
    }
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.uid() != owner
        || metadata.mode() & 0o077 != 0
        || metadata.nlink() != 1
    {
        return Err(Error::Invalid("database must be a private regular file"));
    }
    Ok(())
}

fn load(database: &Connection, id: &str) -> Result<Saved, Error> {
    let (definition, revision, state, generation, snapshot) = database
        .query_row(
            "SELECT specification,revision,status,generation,snapshot FROM intents WHERE id=?1",
            [id],
            |row| {
                Ok((
                    row.get::<_, String>(0)?,
                    row.get(1)?,
                    row.get(2)?,
                    row.get(3)?,
                    row.get::<_, Option<String>>(4)?,
                ))
            },
        )
        .optional()?
        .ok_or(Error::NotFound)?;
    let intent: Intent = serde_json::from_str(&definition)?;
    intent.validate()?;
    Ok(Saved {
        intent,
        revision,
        status: Status::from_database(state)?,
        generation,
        snapshot: snapshot
            .map(|data| serde_json::from_str(&data))
            .transpose()?,
    })
}

fn read_sources(
    intent: &Intent,
    env: &mut impl Environment,
    metrics: &mut Metrics,
) -> Result<ReadSources, Error> {
    let mut stamps = BTreeMap::new();
    let mut observed = BTreeMap::new();
    let needed: BTreeSet<_> = intent
        .nodes
        .iter()
        .filter_map(|node| match &node.operation {
            Operation::Source { name, .. } => Some(name.as_str()),
            _ => None,
        })
        .collect();
    for name in needed {
        env.authorize(&intent.scope, "source.read")?;
        let observation = env.observe(&intent.scope, name)?;
        let stamp = observation.verify(name)?;
        metrics.observation_calls += 1;
        metrics.observed_bytes += observation.bytes();
        stamps.insert(name.to_owned(), stamp);
        observed.insert(name.to_owned(), observation);
    }
    Ok(ReadSources { observed, stamps })
}

fn revalidate(
    intent: &Intent,
    env: &mut impl Environment,
    epoch: u64,
    version: &str,
    expected: &BTreeMap<String, ObservationStamp>,
    metrics: &mut Metrics,
) -> Result<(), Error> {
    capabilities(intent, env, false)?;
    if env.permission_epoch(&intent.scope)? != epoch {
        return Err(Error::EpochChanged);
    }
    if env.evaluation_version() != version {
        return Err(Error::Superseded);
    }
    let actual = read_sources(intent, env, metrics)?;
    if actual.stamps.len() != expected.len() {
        return Err(Error::Superseded);
    }
    for (name, stamp) in expected {
        if actual.stamps.get(name) != Some(stamp) {
            return Err(Error::SourceChanged(name.clone()));
        }
    }
    if env.permission_epoch(&intent.scope)? != epoch {
        return Err(Error::EpochChanged);
    }
    Ok(())
}

fn verify_entry(entry: &Entry) -> bool {
    if entry.value.len() > MAX_VALUE_BYTES || sha256(entry.value.as_bytes()) != entry.output_digest
    {
        return false;
    }
    serde_json::to_vec(&entry.validity).is_ok_and(|bytes| sha256(&bytes) == entry.validity_digest)
}

fn check_time(deadline: Instant) -> Result<(), Error> {
    if Instant::now() >= deadline {
        return Err(Error::Budget("execution time"));
    }
    Ok(())
}

fn evaluate_node(
    node: &Node,
    inputs: &[String],
    sources: &BTreeMap<String, Observation>,
) -> Result<String, Error> {
    let result = match &node.operation {
        Operation::Source {
            name,
            allow_missing,
        } => match &sources[name].value {
            ObservationValue::Available { text } => text.clone(),
            ObservationValue::Missing if *allow_missing => String::new(),
            _ => return Err(Error::Unavailable(name.clone())),
        },
        Operation::Literal { text } => text.clone(),
        Operation::NormalizeWhitespace => {
            inputs[0].split_whitespace().collect::<Vec<_>>().join(" ")
        }
        Operation::SumIntegers => {
            let total = inputs
                .iter()
                .flat_map(|input| input.split_whitespace())
                .try_fold(0i64, |total, field| {
                    field
                        .parse::<i64>()
                        .ok()
                        .and_then(|value| total.checked_add(value))
                });
            total
                .ok_or_else(|| Error::Verification(node.id.clone()))?
                .to_string()
        }
        Operation::VerifyAtMost { maximum } => {
            if !inputs[0]
                .parse::<i64>()
                .is_ok_and(|value| value <= *maximum)
            {
                return Err(Error::Verification(node.id.clone()));
            }
            "verified".to_owned()
        }
        Operation::Concat { separator } => {
            let bytes = inputs.iter().map(String::len).sum::<usize>()
                + separator.len() * inputs.len().saturating_sub(1);
            if bytes > MAX_VALUE_BYTES {
                return Err(Error::Budget("concat output size"));
            }
            inputs.join(separator)
        }
        Operation::Artifact => inputs[0].clone(),
        Operation::Reason { .. } => return Err(Error::Invalid("unexpected operation dispatch")),
    };
    Ok(result)
}

fn evaluate_reason(
    intent: &Intent,
    reasoner: &mut impl Reasoner,
    instruction: &str,
    template_version: &str,
    inputs: &[String],
    deadline: Instant,
    metrics: &mut Metrics,
) -> Result<String, Error> {
    let request_bytes = serde_json::to_vec(&(
        &intent.objective,
        &intent.constraints,
        instruction,
        template_version,
        inputs,
    ))?
    .len();
    let budget = &intent.budget;
    if metrics.model_calls >= budget.max_model_calls {
        return Err(Error::Budget("model calls"));
    }
    if request_bytes + metrics.model_input_bytes > budget.max_model_input_bytes {
        return Err(Error::Budget("model input size"));
    }
    let result = reasoner.evaluate(ReasonRequest {
        objective: &intent.objective,
        constraints: &intent.constraints,
        instruction,
        template_version,
        inputs,
        max_output_bytes: budget.max_model_output_bytes - metrics.model_output_bytes,
        deadline,
    })?;
    check_time(deadline)?;
    let output_bytes = result.text.len();
    if output_bytes + metrics.model_output_bytes > budget.max_model_output_bytes {
        return Err(Error::Budget("model output size"));
    }
    if metrics.model_calls == 0 {
        metrics.model_input_tokens = result.input_tokens;
        metrics.model_output_tokens = result.output_tokens;
    } else {
        metrics.model_input_tokens = metrics
            .model_input_tokens
            .zip(result.input_tokens)
            .and_then(|(a, b)| a.checked_add(b));
        metrics.model_output_tokens = metrics
            .model_output_tokens
            .zip(result.output_tokens)
            .and_then(|(a, b)| a.checked_add(b));
    }
    metrics.model_calls += 1;
    metrics.model_input_bytes += request_bytes;
    metrics.model_output_bytes += output_bytes;
    Ok(result.text)
}

fn make_draft<'a>(
    saved: &'a Saved,
    node: &str,
    destination: &str,
) -> Result<(Draft, &'a Entry, &'a Snapshot), Error> {
    saved.status.check()?;
    if !valid_destination(destination) {
        return Err(Error::Invalid("invalid artifact destination"));
    }
    if !saved
        .intent
        .nodes
        .iter()
        .any(|entry| entry.id == node && entry.operation == Operation::Artifact)
    {
        return Err(Error::NotFound);
    }
    let snapshot = saved.snapshot.as_ref().ok_or(Error::NotFound)?;
    if snapshot.revision != saved.revision || snapshot.generation != saved.generation {
        return Err(Error::Superseded);
    }
    let entry = snapshot.entries.get(node).ok_or(Error::NotFound)?;
    if !verify_entry(entry) {
        return Err(Error::Uncertain);
    }
    Ok((
        Draft {
            intent_id: saved.intent.id.clone(),
            node: node.to_owned(),
            scope: saved.intent.scope.clone(),
            destination: destination.to_owned(),
            revision: saved.revision,
            generation: saved.generation,
            permission_epoch: snapshot.epoch,
            tool_version: snapshot.tool_version.clone(),
            content_sha256: entry.output_digest.clone(),
            content_bytes: entry.value.len(),
        },
        entry,
        snapshot,
    ))
}

fn authorize_effect(
    intent: &Intent,
    env: &mut impl Environment,
    draft: &Draft,
    snapshot: &Snapshot,
) -> Result<(), Error> {
    env.authorize(&intent.scope, ARTIFACT_CREATE)?;
    revalidate(
        intent,
        env,
        draft.permission_epoch,
        &draft.tool_version,
        &snapshot.observations,
        &mut Metrics::default(),
    )
}

fn publish(saved: &Saved, draft: &Draft, env: &mut impl Environment) -> Result<(), Error> {
    let (current, entry, snapshot) = make_draft(saved, &draft.node, &draft.destination)?;
    if &current != draft {
        return Err(Error::Superseded);
    }
    authorize_effect(&saved.intent, env, draft, snapshot)?;
    env.create_new(EffectRequest {
        scope: &draft.scope,
        destination: &draft.destination,
        content: entry.value.as_bytes(),
        digest: &draft.content_sha256,
        permission_epoch: draft.permission_epoch,
        observations: &snapshot.observations,
    })
    .map_err(|error| match error {
        EffectError::Denied => Error::Denied(ARTIFACT_CREATE.to_owned()),
        EffectError::Stale => Error::StaleEffect,
        EffectError::Conflict => Error::Conflict,
        EffectError::Uncertain => Error::Uncertain,
    })
}
