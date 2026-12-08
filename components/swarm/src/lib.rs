//! Persistent execution of validated, read-only neinOS workflows.

pub mod document;

use std::{
    fs::{File, OpenOptions},
    future::Future,
    os::unix::fs::{MetadataExt, OpenOptionsExt},
    path::Path,
    sync::{Arc, Mutex, MutexGuard},
    time::Instant,
};

use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tokio::{runtime::Handle, sync::Notify, task::JoinHandle};

const MAX_CONCURRENCY: usize = 8;
const MAX_PENDING: u32 = 128;
const MAX_STEPS: usize = 16;
const MAX_QUERY_BYTES: usize = 512;
const MAX_RESULT_BYTES: usize = 2048;

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("workflow needs between one and sixteen valid read-only steps")]
    InvalidWorkflow,
    #[error("workflow queue is full")]
    QueueFull,
    #[error("task does not exist")]
    NotFound,
    #[error("scheduler concurrency must be between one and eight")]
    InvalidConcurrency,
    #[error("scheduler requires an active Tokio runtime")]
    NoRuntime,
    #[error("scheduler database must be a private regular file")]
    InsecureStorage,
    #[error("scheduler database is locked by another instance")]
    StorageLocked,
    #[error("scheduler database mutex is poisoned")]
    StoragePoisoned,
    #[error("scheduler database I/O failed")]
    Io(#[from] std::io::Error),
    #[error("scheduler database operation failed")]
    Database(#[from] rusqlite::Error),
    #[error("stored workflow data is invalid")]
    Encoding(#[from] serde_json::Error),
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(tag = "method", content = "params", deny_unknown_fields)]
pub enum Step {
    #[serde(rename = "system.ping")]
    Ping(EmptyParams),
    #[serde(rename = "memory.search")]
    Search(SearchParams),
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct EmptyParams {}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SearchParams {
    pub query: String,
    pub limit: u32,
}

impl Step {
    pub fn method(&self) -> &'static str {
        match self {
            Self::Ping(_) => "system.ping",
            Self::Search(_) => "memory.search",
        }
    }

    pub fn params(&self) -> Value {
        match self {
            Self::Ping(_) => serde_json::json!({}),
            Self::Search(search) => serde_json::json!(search),
        }
    }

    fn validate(&self) -> bool {
        match self {
            Self::Ping(_) => true,
            Self::Search(search) => {
                !search.query.trim().is_empty()
                    && search.query.len() <= MAX_QUERY_BYTES
                    && !search.query.contains('\0')
                    && (1..=20).contains(&search.limit)
            }
        }
    }
}

fn validate(steps: &[Step]) -> Result<(), Error> {
    if steps.is_empty() || steps.len() > MAX_STEPS || !steps.iter().all(Step::validate) {
        return Err(Error::InvalidWorkflow);
    }
    Ok(())
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct Task {
    pub id: u64,
    pub state: State,
    pub logs: Vec<LogEntry>,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum State {
    Queued,
    Running,
    Cancelling,
    Cancelled,
    Succeeded,
    Failed,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct LogEntry {
    /// One-based workflow position, or zero for a task-level event.
    pub step: usize,
    pub outcome: Outcome,
    pub elapsed_ms: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub result: Option<Value>,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Outcome {
    Succeeded,
    ResultOmitted,
    Failed,
    InvalidWorkflow,
    Interrupted,
}

struct Store {
    connection: Mutex<Connection>,
    wake: Notify,
    // Keep the exclusive advisory lock until the last worker drops the store.
    _lock: File,
}

impl Store {
    fn connection(&self) -> Result<MutexGuard<'_, Connection>, Error> {
        self.connection.lock().map_err(|_| Error::StoragePoisoned)
    }

    fn claim(&self) -> Result<Option<(u64, String)>, Error> {
        let connection = self.connection()?;
        let job = connection
            .query_row(
                "SELECT id, steps FROM tasks WHERE state = 'queued' ORDER BY id LIMIT 1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()?;
        if let Some((id, _)) = job {
            connection.execute("UPDATE tasks SET state = 'running' WHERE id = ?1", [id])?;
        }
        Ok(job)
    }

    fn running(&self, id: u64) -> Result<bool, Error> {
        Ok(self.connection()?.query_row(
            "SELECT state = 'running' FROM tasks WHERE id = ?1",
            [id],
            |row| row.get(0),
        )?)
    }

    fn log(&self, id: u64, entry: LogEntry) -> Result<(), Error> {
        self.connection()?.execute(
            "INSERT INTO logs(task_id, entry) VALUES (?1, ?2)",
            params![id, serde_json::to_string(&entry)?],
        )?;
        Ok(())
    }

    fn finish(&self, id: u64, success: bool) -> Result<(), Error> {
        self.connection()?.execute(
            "UPDATE tasks SET state = CASE WHEN state = 'cancelling' THEN 'cancelled' ELSE ?2 END WHERE id = ?1",
            params![id, if success { "succeeded" } else { "failed" }],
        )?;
        Ok(())
    }
}

pub struct Scheduler {
    store: Arc<Store>,
    workers: Vec<JoinHandle<()>>,
}

impl Scheduler {
    /// Open a private database and start workers. The dispatcher must authorize
    /// each step against current policy before executing it.
    pub fn open<D, Fut>(
        path: impl AsRef<Path>,
        concurrency: usize,
        dispatch: D,
    ) -> Result<Self, Error>
    where
        D: Fn(Step) -> Fut + Send + Sync + 'static,
        Fut: Future<Output = Result<Value, String>> + Send + 'static,
    {
        if !(1..=MAX_CONCURRENCY).contains(&concurrency) {
            return Err(Error::InvalidConcurrency);
        }
        let runtime = Handle::try_current().map_err(|_| Error::NoRuntime)?;
        let path = path.as_ref();
        let lock = OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(path)?;
        let metadata = lock.metadata()?;
        if !metadata.is_file() || metadata.mode() & 0o077 != 0 || metadata.nlink() != 1 {
            return Err(Error::InsecureStorage);
        }
        lock.try_lock().map_err(|error| match error {
            std::fs::TryLockError::WouldBlock => Error::StorageLocked,
            std::fs::TryLockError::Error(error) => Error::Io(error),
        })?;

        let mut connection = Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        connection.execute_batch(
            "PRAGMA foreign_keys = ON;
             CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                steps TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('queued', 'running', 'cancelling', 'cancelled', 'succeeded', 'failed'))
             );
             CREATE INDEX IF NOT EXISTS task_state ON tasks(state, id);
             CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY,
                task_id INTEGER NOT NULL REFERENCES tasks(id),
                entry TEXT NOT NULL
             );
             CREATE INDEX IF NOT EXISTS logs_task ON logs(task_id, id);",
        )?;
        let recovery = connection.transaction()?;
        recovery.execute(
            "INSERT INTO logs(task_id, entry) SELECT id, ?1 FROM tasks WHERE state IN ('running', 'cancelling')",
            [serde_json::to_string(&LogEntry {
                step: 0,
                outcome: Outcome::Interrupted,
                elapsed_ms: 0,
                result: None,
            })?],
        )?;
        recovery.execute(
            "UPDATE tasks SET state = CASE WHEN state = 'cancelling' THEN 'cancelled' ELSE 'failed' END
             WHERE state IN ('running', 'cancelling')",
            [],
        )?;
        recovery.commit()?;

        let store = Arc::new(Store {
            connection: Mutex::new(connection),
            wake: Notify::new(),
            _lock: lock,
        });
        let dispatch = Arc::new(dispatch);
        let workers = (0..concurrency)
            .map(|_| {
                let store = Arc::clone(&store);
                let dispatch = Arc::clone(&dispatch);
                runtime.spawn(async move {
                    if let Err(error) = worker(&store, &*dispatch).await {
                        eprintln!("neinos-swarm worker stopped: {error}");
                    }
                })
            })
            .collect();
        Ok(Self { store, workers })
    }

    pub fn submit(&self, steps: Vec<Step>) -> Result<u64, Error> {
        validate(&steps)?;
        let encoded = serde_json::to_string(&steps)?;
        let connection = self.store.connection()?;
        let pending: u32 = connection.query_row(
            "SELECT COUNT(*) FROM tasks WHERE state IN ('queued', 'running', 'cancelling')",
            [],
            |row| row.get(0),
        )?;
        if pending >= MAX_PENDING {
            return Err(Error::QueueFull);
        }
        connection.execute(
            "INSERT INTO tasks(steps, state) VALUES (?1, 'queued')",
            [encoded],
        )?;
        let id = connection.last_insert_rowid() as u64;
        drop(connection);
        self.store.wake.notify_one();
        Ok(id)
    }

    pub fn status(&self, id: u64) -> Result<Task, Error> {
        let connection = self.store.connection()?;
        load_task(&connection, id)
    }

    /// Queued tasks stop immediately. A running dispatcher can finish its
    /// read-only call before cancellation settles. No later steps execute.
    pub fn cancel(&self, id: u64) -> Result<Task, Error> {
        let connection = self.store.connection()?;
        connection.execute(
            "UPDATE tasks SET state = CASE WHEN state = 'queued' THEN 'cancelled' ELSE 'cancelling' END
             WHERE id = ?1 AND state IN ('queued', 'running')",
            [database_id(id)?],
        )?;
        load_task(&connection, id)
    }

    /// Submit the same validated steps under a new ID and current policy.
    pub fn replay(&self, id: u64) -> Result<u64, Error> {
        let encoded: String = self
            .store
            .connection()?
            .query_row(
                "SELECT steps FROM tasks WHERE id = ?1",
                [database_id(id)?],
                |row| row.get(0),
            )
            .optional()?
            .ok_or(Error::NotFound)?;
        self.submit(serde_json::from_str(&encoded)?)
    }
}

impl Drop for Scheduler {
    fn drop(&mut self) {
        for worker in &self.workers {
            worker.abort();
        }
    }
}

fn database_id(id: u64) -> Result<i64, Error> {
    i64::try_from(id).map_err(|_| Error::NotFound)
}

fn load_task(connection: &Connection, id: u64) -> Result<Task, Error> {
    let database_id = database_id(id)?;
    let state: String = connection
        .query_row(
            "SELECT state FROM tasks WHERE id = ?1",
            [database_id],
            |row| row.get(0),
        )
        .optional()?
        .ok_or(Error::NotFound)?;
    let state = serde_json::from_value(Value::String(state))?;
    let mut statement =
        connection.prepare("SELECT entry FROM logs WHERE task_id = ?1 ORDER BY id")?;
    let logs = statement
        .query_map([database_id], |row| row.get::<_, String>(0))?
        .map(|entry| Ok(serde_json::from_str(&entry?)?))
        .collect::<Result<Vec<_>, Error>>()?;
    Ok(Task { id, state, logs })
}

async fn worker<D, Fut>(store: &Store, dispatch: &D) -> Result<(), Error>
where
    D: Fn(Step) -> Fut,
    Fut: Future<Output = Result<Value, String>>,
{
    loop {
        let job = {
            // Register before checking SQLite so submissions cannot lose a wakeup.
            let wake = store.wake.notified();
            tokio::pin!(wake);
            wake.as_mut().enable();
            let job = store.claim()?;
            if job.is_none() {
                wake.await;
            }
            job
        };
        if let Some((id, encoded)) = job {
            // A burst can coalesce notifications before workers register.
            store.wake.notify_one();
            execute(store, dispatch, id, &encoded).await?;
        }
    }
}

async fn execute<D, Fut>(store: &Store, dispatch: &D, id: u64, encoded: &str) -> Result<(), Error>
where
    D: Fn(Step) -> Fut,
    Fut: Future<Output = Result<Value, String>>,
{
    let steps = serde_json::from_str::<Vec<Step>>(encoded);
    let Ok(steps) = steps else {
        return invalid_workflow(store, id);
    };
    if validate(&steps).is_err() {
        return invalid_workflow(store, id);
    }

    for (index, step) in steps.into_iter().enumerate() {
        if !store.running(id)? {
            return store.finish(id, false);
        }
        let started = Instant::now();
        let (outcome, result) = match dispatch(step).await {
            Ok(value) if serde_json::to_vec(&value)?.len() <= MAX_RESULT_BYTES => {
                (Outcome::Succeeded, Some(value))
            }
            Ok(_) => (Outcome::ResultOmitted, None),
            Err(_) => (Outcome::Failed, None),
        };
        store.log(
            id,
            LogEntry {
                step: index + 1,
                outcome,
                elapsed_ms: started.elapsed().as_millis() as u64,
                result,
            },
        )?;
        if outcome == Outcome::Failed {
            return store.finish(id, false);
        }
    }
    store.finish(id, true)
}

fn invalid_workflow(store: &Store, id: u64) -> Result<(), Error> {
    store.log(
        id,
        LogEntry {
            step: 0,
            outcome: Outcome::InvalidWorkflow,
            elapsed_ms: 0,
            result: None,
        },
    )?;
    store.finish(id, false)
}
