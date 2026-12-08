use std::env;
use std::fs;
use std::io;
use std::os::unix::fs::{DirBuilderExt, MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use neinos_core::{Registry, RpcError, serve, socket_path};
use neinos_memory::Memory;
use neinos_mind::Router;
use neinos_swarm::{Scheduler, Step};
use serde::Deserialize;
use serde_json::{Value, json};

type SharedMemory = Arc<Mutex<Memory>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Search {
    query: String,
    limit: u32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Ask {
    prompt: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Submit {
    steps: Vec<Step>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct TaskId {
    id: u64,
}

fn private_data_dir() -> io::Result<PathBuf> {
    let base = env::var_os("XDG_DATA_HOME")
        .filter(|value| !value.is_empty())
        .map(PathBuf::from)
        .or_else(|| env::var_os("HOME").map(|home| Path::new(&home).join(".local/share")))
        .ok_or_else(|| io::Error::other("set XDG_DATA_HOME or HOME"))?;
    if !base.is_absolute() {
        return Err(io::Error::other("data home must be absolute"));
    }
    fs::create_dir_all(&base)?;
    let dir = base.join("neinos");
    match fs::DirBuilder::new().mode(0o700).create(&dir) {
        Ok(()) => {}
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
        Err(error) => return Err(error),
    }
    let metadata = fs::symlink_metadata(&dir)?;
    let uid = fs::metadata("/proc/self")?.uid();
    if !metadata.is_dir() || metadata.uid() != uid || metadata.permissions().mode() & 0o077 != 0 {
        return Err(io::Error::other(
            "neinos data directory must be private and user-owned",
        ));
    }
    Ok(dir)
}

async fn search(memory: SharedMemory, input: Search) -> Result<Value, String> {
    tokio::task::spawn_blocking(move || {
        let memory = memory.lock().map_err(|_| "memory lock failed".to_owned())?;
        let hits = memory
            .search(&input.query, input.limit as usize)
            .map_err(|error| error.to_string())?;
        Ok(json!({ "hits": hits }))
    })
    .await
    .map_err(|_| "memory worker failed".to_owned())?
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let data = private_data_dir()?;
    let roots: Vec<PathBuf> = env::var_os("NEINOS_INDEX_ROOTS")
        .map(|value| env::split_paths(&value).collect())
        .unwrap_or_default();
    let memory = Arc::new(Mutex::new(
        tokio::task::spawn_blocking(move || {
            let memory = Memory::open(data.join("memory.db"), &roots)?;
            memory.refresh()?;
            Ok::<_, neinos_memory::Error>(memory)
        })
        .await??,
    ));
    let router = Arc::new(Router::from_env()?);
    let mut registry = Registry::new();

    let search_memory = Arc::clone(&memory);
    registry.register::<Search, _, _>("memory.search", move |input| {
        let memory = Arc::clone(&search_memory);
        async move {
            search(memory, input)
                .await
                .map_err(|_| RpcError::new("search_failed", "search failed"))
        }
    })?;
    registry.register::<Ask, _, _>("inference.ask", move |input| {
        let router = Arc::clone(&router);
        async move {
            let text = router
                .ask(&input.prompt)
                .await
                .map_err(|_| RpcError::new("inference_unavailable", "inference request failed"))?;
            Ok(json!({ "text": text }))
        }
    })?;

    let scheduler = Arc::new(Scheduler::open(
        private_data_dir()?.join("tasks.db"),
        2,
        move |step| {
            let memory = Arc::clone(&memory);
            async move {
                match step {
                    Step::Ping(_) => Ok(json!({ "status": "ok" })),
                    Step::Search(input) => {
                        search(
                            memory,
                            Search {
                                query: input.query,
                                limit: input.limit,
                            },
                        )
                        .await
                    }
                }
            }
        },
    )?);
    let submitter = Arc::clone(&scheduler);
    registry.register::<Submit, _, _>("workflow.submit", move |input| {
        let scheduler = Arc::clone(&submitter);
        async move {
            let id = scheduler
                .submit(input.steps)
                .map_err(|_| RpcError::new("workflow_rejected", "workflow could not be queued"))?;
            Ok(json!({ "id": id }))
        }
    })?;
    let reader = Arc::clone(&scheduler);
    registry.register::<TaskId, _, _>("workflow.status", move |input| {
        let scheduler = Arc::clone(&reader);
        async move {
            let task = scheduler
                .status(input.id)
                .map_err(|_| RpcError::new("task_unavailable", "task status unavailable"))?;
            Ok(json!(task))
        }
    })?;
    registry.register::<TaskId, _, _>("workflow.cancel", move |input| {
        let scheduler = Arc::clone(&scheduler);
        async move {
            let task = scheduler
                .cancel(input.id)
                .map_err(|_| RpcError::new("task_unavailable", "task could not be cancelled"))?;
            Ok(json!(task))
        }
    })?;

    serve(socket_path()?, registry).await?;
    Ok(())
}
