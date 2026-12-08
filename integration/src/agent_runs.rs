use std::collections::BTreeMap;
use std::fs::{File, OpenOptions};
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::Duration;

use neinos_core::{EventLog, Registry, RpcError};
use neinos_guard::{
    authorize, Capability, Grant, Origin, PermissionBroker, SubjectKind, WriteEffect,
};
use neinos_hands::project::{validate_text_path, ProjectError, ProjectRoot};
use neinos_mind::Router;
use neinos_swarm::document::{
    run_document_workflow_with_schema, DocumentDraft, DocumentError, DocumentTools, PlanTurn,
    RunCancellation, SourceDocument, ToolError,
};
use ring::digest::{digest, SHA256};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use serde::Deserialize;
use serde_json::{json, Value};
use tokio::sync::Semaphore;

use crate::api::describe;

const SCOPE: &str = "configured-project";
const MAX_RUNNING: usize = 2;
const MAX_ACTIVE: usize = 8;
const RETAINED_RUNS: u64 = 256;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Start {
    objective: String,
    output: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Task {
    id: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Approve {
    id: u64,
    proposal: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Empty {}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FileRequest {
    path: String,
}

struct ApprovedDraft {
    report: DocumentDraft,
    seal: [u8; 32],
}

struct ActiveRun {
    output: String,
    grant: Arc<Grant>,
    cancellation: RunCancellation,
    draft: Option<ApprovedDraft>,
}

struct State {
    database: Connection,
    active: BTreeMap<u64, ActiveRun>,
}

pub struct AgentService {
    project: Arc<ProjectRoot>,
    router: Arc<Router>,
    broker: Arc<PermissionBroker>,
    state: Mutex<State>,
    workers: Arc<Semaphore>,
    events: EventLog,
    _lock: File,
}

impl AgentService {
    pub fn open(
        data: &Path,
        project: Arc<ProjectRoot>,
        router: Arc<Router>,
        events: EventLog,
    ) -> Result<Arc<Self>, Box<dyn std::error::Error>> {
        let lock = OpenOptions::new()
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(data.join("agent-runs.lock"))?;
        if !lock.metadata()?.is_file() {
            return Err(std::io::Error::other("agent lock must be a regular file").into());
        }
        lock.try_lock()?;
        let database = Connection::open_with_flags(
            data.join("agent-runs.db"),
            OpenFlags::SQLITE_OPEN_CREATE
                | OpenFlags::SQLITE_OPEN_READ_WRITE
                | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        database.execute_batch(
            "CREATE TABLE IF NOT EXISTS agent_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                state TEXT NOT NULL,
                path TEXT NOT NULL,
                detail TEXT,
                history TEXT,
                receipt TEXT
             );
             UPDATE agent_runs
                SET state = 'interrupted'
                WHERE state IN ('running', 'awaiting_approval');
             UPDATE agent_runs SET state = 'commit_uncertain' WHERE state = 'committing';",
        )?;
        Ok(Arc::new(Self {
            project,
            router,
            broker: Arc::new(PermissionBroker::new()),
            state: Mutex::new(State {
                database,
                active: BTreeMap::new(),
            }),
            workers: Arc::new(Semaphore::new(MAX_RUNNING)),
            events,
            _lock: lock,
        }))
    }

    fn state(&self) -> Result<MutexGuard<'_, State>, RpcError> {
        self.state.lock().map_err(|_| state_error(()))
    }

    fn start(self: &Arc<Self>, input: Start) -> Result<Value, RpcError> {
        if input.objective.trim().is_empty()
            || input.objective.len() > 1024
            || input
                .objective
                .chars()
                .any(|character| character.is_control() && !matches!(character, '\n' | '\t'))
            || !report_path(&input.output)
        {
            return Err(RpcError::new(
                "invalid_params",
                "invalid objective or report path",
            ));
        }
        if !self.router.is_local() {
            return Err(RpcError::new(
                "inference_unavailable",
                "configure a local model for project document execution",
            ));
        }

        let worker = Arc::clone(&self.workers)
            .try_acquire_owned()
            .map_err(|_| RpcError::new("busy", "agent worker capacity reached"))?;
        let mut state = self.state()?;
        if state.active.len() >= MAX_ACTIVE {
            return Err(RpcError::new("busy", "agent draft capacity reached"));
        }
        let grant = Arc::new(
            self.broker
                .issue(
                    Origin::LocalUser,
                    SubjectKind::Agent,
                    SCOPE,
                    &[Capability::ReadDocument, Capability::CreateArtifact],
                )
                .map_err(|_| denied())?,
        );
        let cancellation = RunCancellation::default();
        let write = state.database.execute(
            "INSERT INTO agent_runs (state, path) VALUES ('running', ?1)",
            [&input.output],
        );
        if let Err(error) = write {
            let _ = self.broker.revoke(Origin::LocalUser, &grant);
            return Err(state_error(error));
        }
        let id = state.database.last_insert_rowid() as u64;
        state.active.insert(
            id,
            ActiveRun {
                output: input.output,
                grant: Arc::clone(&grant),
                cancellation: cancellation.clone(),
                draft: None,
            },
        );
        let _ = state.database.execute(
            "DELETE FROM agent_runs WHERE id <= ?1
                AND state NOT IN ('running', 'awaiting_approval', 'committing')",
            [id.saturating_sub(RETAINED_RUNS)],
        );
        drop(state);
        let _ = self.events.publish("agent.started");

        let service = Arc::clone(self);
        tokio::spawn(async move {
            let _worker = worker;
            let mut tools = ScopedTools {
                project: Arc::clone(&service.project),
                broker: Arc::clone(&service.broker),
                grant,
            };
            let router = Arc::clone(&service.router);
            let result = run_document_workflow_with_schema(
                &input.objective,
                &mut tools,
                move |turn: PlanTurn| {
                    let router = Arc::clone(&router);
                    async move { router.ask_local_schema(&turn.prompt, turn.schema).await }
                },
                &cancellation,
            )
            .await;
            if service.finish(id, result).is_err() {
                eprintln!("unable to record agent outcome");
            }
        });
        Ok(json!({ "id": id, "state": "running" }))
    }

    fn finish(
        &self,
        id: u64,
        result: Result<DocumentDraft, DocumentError>,
    ) -> Result<(), RpcError> {
        let mut state = self.state()?;
        let Some(mut run) = state.active.remove(&id) else {
            return Ok(());
        };
        match result {
            Ok(report) => {
                let history = json!({
                    "model_calls": report.model_calls,
                    "events": report.history,
                });
                let seal =
                    match proposal_seal(id, &run.output, &report) {
                        Ok(seal) => seal,
                        Err(error) => {
                            let _ = self.broker.revoke(Origin::LocalUser, &run.grant);
                            state.database.execute(
                            "UPDATE agent_runs SET state = 'failed', detail = ?1 WHERE id = ?2",
                            params![error.code, id],
                        ).map_err(state_error)?;
                            let _ = self.events.publish("agent.failed");
                            return Ok(());
                        }
                    };
                let saved = state.database.execute(
                    "UPDATE agent_runs SET state = 'awaiting_approval', history = ?1 WHERE id = ?2",
                    params![history.to_string(), id],
                );
                if let Err(error) = saved {
                    let _ = self.broker.revoke(Origin::LocalUser, &run.grant);
                    return Err(state_error(error));
                }
                run.draft = Some(ApprovedDraft { report, seal });
                state.active.insert(id, run);
                let _ = self.events.publish("agent.ready");
            }
            Err(error) => {
                let _ = self.broker.revoke(Origin::LocalUser, &run.grant);
                state
                    .database
                    .execute(
                        "UPDATE agent_runs SET state = 'failed', detail = ?1 WHERE id = ?2",
                        params![error.to_string(), id],
                    )
                    .map_err(state_error)?;
                let _ = self.events.publish("agent.failed");
            }
        }
        Ok(())
    }

    fn status(&self, id: u64) -> Result<Value, RpcError> {
        let state = self.state()?;
        let mut item = state
            .database
            .query_row(
                "SELECT id, state, path, detail, history, receipt FROM agent_runs WHERE id = ?1",
                [id],
                row_summary,
            )
            .optional()
            .map_err(state_error)?
            .ok_or_else(not_found)?;
        if let Some(run) = state.active.get(&id) {
            if let Some(draft) = &run.draft {
                item["draft"] = json!({
                    "path": run.output,
                    "text": draft.report.text,
                    "sources": draft.report.sources,
                    "proposal": lower_hex(&draft.seal),
                });
            }
        }
        Ok(item)
    }

    fn list(&self) -> Result<Value, RpcError> {
        let state = self.state()?;
        let mut query = state.database.prepare(
            "SELECT id, state, path, detail, NULL, NULL FROM agent_runs ORDER BY id DESC LIMIT 20",
        ).map_err(state_error)?;
        let runs = query
            .query_map([], row_summary)
            .map_err(state_error)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(state_error)?;
        Ok(json!({ "runs": runs }))
    }

    fn cancel(&self, id: u64) -> Result<Value, RpcError> {
        let mut state = self.state()?;
        let run = state.active.remove(&id).ok_or_else(not_found)?;
        run.cancellation.cancel();
        let _ = self.broker.revoke(Origin::LocalUser, &run.grant);
        state.database.execute(
            "UPDATE agent_runs SET state = 'cancelled', detail = NULL, history = NULL WHERE id = ?1",
            [id],
        ).map_err(state_error)?;
        let _ = self.events.publish("agent.cancelled");
        Ok(json!({ "id": id, "state": "cancelled" }))
    }

    fn approve(&self, input: Approve) -> Result<Value, RpcError> {
        let mut state = self.state()?;
        let run = state.active.get(&input.id).ok_or_else(not_found)?;
        let draft = run.draft.as_ref().ok_or_else(not_found)?;
        if input.proposal != lower_hex(&draft.seal) || run.cancellation.is_cancelled() {
            return Err(denied());
        }
        let effect = WriteEffect {
            scope: SCOPE,
            relative_path: &run.output,
            digest: digest(&SHA256, draft.report.text.as_bytes())
                .as_ref()
                .try_into()
                .expect("SHA-256 length"),
        };
        let approval = self
            .broker
            .approve(
                Origin::LocalUser,
                &run.grant,
                &effect,
                Duration::from_secs(30),
            )
            .map_err(|_| denied())?;
        let permit = self
            .broker
            .consume(&run.grant, &approval, &effect)
            .map_err(|_| denied())?;

        state
            .database
            .execute(
                "UPDATE agent_runs SET state = 'committing' WHERE id = ?1",
                [input.id],
            )
            .map_err(state_error)?;
        let result = self
            .project
            .create_text_checked(&run.output, &draft.report.text, || {
                for source in &draft.report.sources {
                    let current = self
                        .project
                        .read_text(&source.path)
                        .map_err(|_| ProjectError::Changed)?;
                    if current.version != source.version {
                        return Err(ProjectError::Changed);
                    }
                }
                Ok(())
            });
        drop(permit);
        self.dispose_run(&mut state, input.id);

        match result {
            Ok(receipt) => {
                let receipt = json!(receipt);
                state
                    .database
                    .execute(
                        "UPDATE agent_runs SET state = 'succeeded', receipt = ?1 WHERE id = ?2",
                        params![receipt.to_string(), input.id],
                    )
                    .map_err(|_| uncertain())?;
                let _ = self.events.publish("agent.completed");
                Ok(json!({ "id": input.id, "state": "succeeded", "receipt": receipt }))
            }
            Err(ProjectError::CommitUncertain(_)) => {
                let _ = state.database.execute(
                    "UPDATE agent_runs SET state = 'commit_uncertain' WHERE id = ?1",
                    [input.id],
                );
                Err(uncertain())
            }
            Err(error) => {
                let (code, message) = match error {
                    ProjectError::Conflict => ("destination_exists", "the output already exists"),
                    ProjectError::Changed => (
                        "source_changed",
                        "a reviewed source or destination scope changed; request a new draft",
                    ),
                    _ => (
                        "artifact_unavailable",
                        "unable to create the requested project output",
                    ),
                };
                state
                    .database
                    .execute(
                        "UPDATE agent_runs SET state = 'failed', detail = ?1 WHERE id = ?2",
                        params![code, input.id],
                    )
                    .map_err(state_error)?;
                Err(RpcError::new(code, message))
            }
        }
    }

    fn dispose_run(&self, state: &mut State, id: u64) {
        if let Some(run) = state.active.remove(&id) {
            let _ = self.broker.revoke(Origin::LocalUser, &run.grant);
        }
    }
}

struct ScopedTools {
    project: Arc<ProjectRoot>,
    broker: Arc<PermissionBroker>,
    grant: Arc<Grant>,
}

impl DocumentTools for ScopedTools {
    fn discover(&mut self) -> Result<Vec<String>, ToolError> {
        let _permit = self
            .broker
            .check(&self.grant, SCOPE, Capability::ReadDocument)
            .map_err(|_| ToolError::Denied)?;
        let mut paths = self
            .project
            .list_text()
            .map_err(|_| ToolError::Unavailable)?;
        paths.retain(|path| planner_path(path));
        paths.truncate(16);
        Ok(paths)
    }

    fn read(&mut self, path: &str) -> Result<SourceDocument, ToolError> {
        let _permit = self
            .broker
            .check(&self.grant, SCOPE, Capability::ReadDocument)
            .map_err(|_| ToolError::Denied)?;
        let file = self
            .project
            .read_text(path)
            .map_err(|_| ToolError::Unavailable)?;
        Ok(SourceDocument {
            text: file.text,
            version: file.version,
        })
    }
}

fn planner_path(path: &str) -> bool {
    path.len() <= 240 && !path.contains(['\\', ':']) && validate_text_path(path).is_ok()
}

fn report_path(path: &str) -> bool {
    planner_path(path)
        && matches!(
            Path::new(path).extension().and_then(|part| part.to_str()),
            Some("md" | "txt")
        )
}

fn lower_hex(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut result = String::with_capacity(bytes.len() * 2);
    for value in bytes {
        let _ = write!(result, "{value:02x}");
    }
    result
}

fn proposal_seal(id: u64, output: &str, report: &DocumentDraft) -> Result<[u8; 32], RpcError> {
    let sealed = serde_json::to_vec(&(id, SCOPE, output, &report.text, &report.sources))
        .map_err(state_error)?;
    if sealed.len() > 48_000 {
        return Err(RpcError::new(
            "draft_too_large",
            "draft exceeds the approval frame limit",
        ));
    }
    Ok(digest(&SHA256, &sealed)
        .as_ref()
        .try_into()
        .expect("SHA-256 length"))
}

fn row_summary(row: &rusqlite::Row<'_>) -> rusqlite::Result<Value> {
    fn recorded(raw: Option<String>) -> Value {
        raw.and_then(|text| serde_json::from_str(&text).ok())
            .unwrap_or_default()
    }

    Ok(json!({
        "id": row.get::<_, u64>(0)?,
        "state": row.get::<_, String>(1)?,
        "output": row.get::<_, String>(2)?,
        "detail": row.get::<_, Option<String>>(3)?,
        "history": recorded(row.get(4)?),
        "receipt": recorded(row.get(5)?),
    }))
}

fn not_found() -> RpcError {
    RpcError::new("task_unavailable", "agent run or draft is unavailable")
}

fn denied() -> RpcError {
    RpcError::new("denied", "operation or proposal is not authorized")
}

fn uncertain() -> RpcError {
    RpcError::new("commit_uncertain", "check the output before retrying")
}

fn state_error(_: impl std::fmt::Debug) -> RpcError {
    RpcError::new(
        "agent_state_unavailable",
        "agent state could not be updated",
    )
}

fn trusted(method: &str) -> Result<(), RpcError> {
    authorize(Origin::LocalUser, method).map_err(|_| denied())
}

fn task_properties() -> Value {
    json!({"id":{"type":"integer","minimum":1}})
}

pub fn register(registry: &mut Registry, service: Arc<AgentService>) -> Result<(), &'static str> {
    let start = Arc::clone(&service);
    registry.register_described::<Start, _, _>(describe("agents.start", json!({"objective":{"type":"string","maxLength":1024},"output":{"type":"string","maxLength":240}}), &["objective", "output"], json!({"id":{"type":"integer"},"state":{"const":"running"}}), &["project.read"]), move |input| {
        let start = Arc::clone(&start);
        async move {
            trusted("agents.start")?;
            start.start(input)
        }
    })?;
    let status = Arc::clone(&service);
    registry.register_described::<Task, _, _>(describe("agents.status", task_properties(), &["id"], json!({"id":{"type":"integer"},"state":{"type":"string"},"draft":{"type":"object"},"receipt":{"type":["null","object"]}}), &[]), move |input| {
        let status = Arc::clone(&status);
        async move {
            trusted("agents.status")?;
            status.status(input.id)
        }
    })?;
    let list = Arc::clone(&service);
    registry.register_described::<Empty, _, _>(
        describe(
            "agents.list",
            json!({}),
            &[],
            json!({"runs":{"type":"array","maxItems":20}}),
            &[],
        ),
        move |_| {
            let list = Arc::clone(&list);
            async move {
                trusted("agents.list")?;
                list.list()
            }
        },
    )?;
    for method in ["agents.cancel", "permissions.revoke"] {
        let cancel = Arc::clone(&service);
        registry.register_described::<Task, _, _>(
            describe(
                method,
                task_properties(),
                &["id"],
                json!({"id":{"type":"integer"},"state":{"const":"cancelled"}}),
                &[],
            ),
            move |input| {
                let cancel = Arc::clone(&cancel);
                async move {
                    trusted(method)?;
                    cancel.cancel(input.id)
                }
            },
        )?;
    }
    let commit = Arc::clone(&service);
    registry.register_described::<Approve, _, _>(describe("agents.approve", json!({"id":{"type":"integer","minimum":1},"proposal":{"type":"string","minLength":64,"maxLength":64}}), &["id", "proposal"], json!({"id":{"type":"integer"},"state":{"const":"succeeded"},"receipt":{"type":"object"}}), &["project.create", "proposal.approval"]), move |input| {
        let commit = Arc::clone(&commit);
        async move {
            trusted("agents.approve")?;
            tokio::task::spawn_blocking(move || commit.approve(input))
                .await
                .map_err(state_error)?
        }
    })?;
    registry.register_described::<FileRequest, _, _>(describe("files.read", json!({"path":{"type":"string","maxLength":240}}), &["path"], json!({"text":{"type":"string"},"version":{"type":"string"},"truncated":{"type":"boolean"}}), &["project.read"]), move |input| {
        let service = Arc::clone(&service);
        async move {
            trusted("files.read")?;
            tokio::task::spawn_blocking(move || {
                let snapshot = service.project.read_text(&input.path)
                    .map_err(|_| RpcError::new("source_unavailable", "scoped text could not be read"))?;
                let end = snapshot.text.floor_char_boundary(8192);
                Ok(json!({
                    "text": &snapshot.text[..end],
                    "version": snapshot.version,
                    "truncated": end < snapshot.text.len(),
                }))
            }).await.map_err(state_error)?
        }
    })?;
    Ok(())
}
