mod agent_runs;
mod api;
mod delta_runtime;
mod plugins;

use std::env;
use std::fs;
use std::io;
use std::net::SocketAddr;
use std::os::unix::fs::{DirBuilderExt, MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use neinos_core::{serve, socket_path, Registry, RpcError};
use neinos_guard::{authorize, Origin};
use neinos_hands::{launch_human, project::ProjectRoot, AppId};
use neinos_memory::{Memory, SemanticProvider};
use neinos_mind::Router;
use neinos_swarm::{Scheduler, Step};
use serde::Deserialize;
use serde_json::{json, Value};
use tokio::sync::Semaphore;

use api::describe;

type SharedMemory = Arc<Mutex<Memory>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Empty {}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Search {
    query: String,
    limit: u32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Launch {
    app: AppId,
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

fn local_user(method: &str) -> Result<(), RpcError> {
    authorize(Origin::LocalUser, method)
        .map_err(|_| RpcError::new("denied", "capability is not authorized"))
}

async fn search(memory: SharedMemory, input: Search) -> Result<Value, String> {
    tokio::task::spawn_blocking(move || {
        let mut memory = memory.lock().map_err(|_| "memory lock failed".to_owned())?;
        memory
            .refresh_if_dirty()
            .map_err(|error| error.to_string())?;
        let hits = memory
            .search(&input.query, input.limit as usize)
            .map_err(|error| error.to_string())?;
        Ok(json!({ "hits": hits }))
    })
    .await
    .map_err(|_| "memory worker failed".to_owned())?
}

fn search_properties() -> Value {
    json!({"query":{"type":"string","maxLength":512},"limit":{"type":"integer","minimum":1,"maximum":100}})
}

fn memory_error() -> RpcError {
    RpcError::new("search_failed", "index unavailable")
}

fn semantic_configuration() -> Option<(SocketAddr, String)> {
    let address = env::var("NEINOS_EMBED_ADDRESS")
        .ok()?
        .parse::<SocketAddr>()
        .ok()?;
    let model = env::var("NEINOS_EMBED_MODEL").ok()?;
    (address.ip().is_loopback() && address.port() != 0 && !model.trim().is_empty())
        .then_some((address, model))
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let data = private_data_dir()?;
    let roots: Vec<PathBuf> = env::var_os("NEINOS_INDEX_ROOTS")
        .filter(|value| !value.is_empty())
        .map(|value| env::split_paths(&value).collect())
        .unwrap_or_default();
    let database = data.join("memory.db");
    let memory = Arc::new(Mutex::new(
        tokio::task::spawn_blocking(move || Memory::open(database, &roots)).await??,
    ));
    let router = Arc::new(Router::from_env().unwrap_or_else(|_| {
        eprintln!("Inference disabled due to invalid service configuration");
        Router::default()
    }));
    let mut registry = Registry::new();
    if let Err(error) = plugins::register(&mut registry, &data) {
        eprintln!("plugin catalog unavailable: {error}");
    }
    if let Some(root) = env::var_os("NEINOS_PROJECT_ROOT").filter(|value| !value.is_empty()) {
        let root = PathBuf::from(root);
        match ProjectRoot::open(&root).map(Arc::new) {
            Ok(project) => {
                match agent_runs::AgentService::open(
                    &data,
                    Arc::clone(&project),
                    Arc::clone(&router),
                    registry.events(),
                ) {
                    Ok(service) => agent_runs::register(&mut registry, service)?,
                    Err(_) => eprintln!("agent runtime is unavailable"),
                }
                if let Err(error) = delta_runtime::register(
                    &mut registry,
                    &data,
                    &root,
                    project,
                    Arc::clone(&router),
                ) {
                    eprintln!("intent store is unavailable: {error}");
                }
            }
            Err(_) => {
                eprintln!("project execution unavailable; configure a private project directory")
            }
        }
    }

    let search_memory = Arc::clone(&memory);
    registry.register_described::<Search, _, _>(
        describe(
            "memory.search",
            search_properties(),
            &["query", "limit"],
            json!({"hits":{"type":"array"}}),
            &["index.scope"],
        ),
        move |input| {
            let memory = Arc::clone(&search_memory);
            async move {
                local_user("memory.search")?;
                search(memory, input)
                    .await
                    .map_err(|_| RpcError::new("search_failed", "search failed"))
            }
        },
    )?;
    let refresh_memory = Arc::clone(&memory);
    registry.register_described::<Empty, _, _>(
        describe(
            "memory.refresh",
            json!({}),
            &[],
            json!({"index":{"type":"object"}}),
            &["index.scope"],
        ),
        move |_| {
            let memory = Arc::clone(&refresh_memory);
            async move {
                local_user("memory.refresh")?;
                tokio::task::spawn_blocking(move || {
                    let mut memory = memory.lock().map_err(|_| memory_error())?;
                    let index = memory.refresh().map_err(|_| memory_error())?;
                    Ok(json!({"index":index,"watch_healthy":memory.watch_healthy()}))
                })
                .await
                .map_err(|_| memory_error())?
            }
        },
    )?;
    if let Some((address, model)) = semantic_configuration() {
        let semantic_memory = Arc::clone(&memory);
        let permits = Arc::new(Semaphore::new(1));
        registry.register_described::<Search, _, _>(
            describe(
                "memory.semantic",
                search_properties(),
                &["query", "limit"],
                json!({"hits":{"type":"array"}}),
                &["index.scope", "local.embeddings"],
            ),
            move |input| {
                let memory = Arc::clone(&semantic_memory);
                let permits = Arc::clone(&permits);
                let model = model.clone();
                async move {
                    local_user("memory.semantic")?;
                    let permit = permits
                        .try_acquire_owned()
                        .map_err(|_| RpcError::new("busy", "semantic search is already running"))?;
                    tokio::task::spawn_blocking(move || {
                        let _permit = permit;
                        let provider = SemanticProvider::new(address, &model).map_err(|_| {
                            RpcError::new(
                                "embedding_unavailable",
                                "local embedding provider unavailable",
                            )
                        })?;
                        let mut memory = memory.lock().map_err(|_| memory_error())?;
                        memory.refresh_if_dirty().map_err(|_| memory_error())?;
                        let hits = memory
                            .semantic_search(&provider, &input.query, input.limit as usize)
                            .map_err(|_| {
                                RpcError::new(
                                    "embedding_unavailable",
                                    "semantic search could not run",
                                )
                            })?;
                        Ok(json!({"hits":hits}))
                    })
                    .await
                    .map_err(|_| memory_error())?
                }
            },
        )?;
    }
    let deterministic = registry.clone();
    let scheduler = Arc::new(Scheduler::open(data.join("tasks.db"), 2, move |step| {
        let dispatcher = deterministic.clone();
        async move {
            let method = step.method();
            authorize(Origin::Workflow, method)
                .map_err(|_| "workflow step is not authorized".to_owned())?;
            let result = dispatcher
                .dispatch(method, step.params())
                .await
                .map_err(|_| "workflow step rejected".to_owned())?;
            if method == "memory.search" {
                let hits = result["hits"].as_array().map_or(0, Vec::len);
                return Ok(json!({ "hit_count": hits }));
            }
            Ok(result)
        }
    })?);
    registry.register::<Ask, _, _>("inference.ask", move |input| {
        let router = Arc::clone(&router);
        async move {
            local_user("inference.ask")?;
            let text = router
                .ask(&input.prompt)
                .await
                .map_err(|_| RpcError::new("inference_unavailable", "inference request failed"))?;
            Ok(json!({ "text": text }))
        }
    })?;

    registry.register_described::<Launch, _, _>(
        describe(
            "app.launch",
            json!({"app":{"enum":["files","terminal","editor","browser"]}}),
            &["app"],
            json!({"app":{"type":"string"},"status":{"const":"started"}}),
            &["desktop.human_launch"],
        ),
        move |input| async move {
            local_user("app.launch")?;
            tokio::task::spawn_blocking(move || launch_human(input.app))
                .await
                .map_err(|_| RpcError::new("launch_failed", "launcher worker failed"))?
                .map_err(|_| RpcError::new("launch_failed", "application could not be started"))?;
            Ok(json!({ "app": input.app, "status": "started" }))
        },
    )?;
    registry.register_alias("apps.launch", "app.launch")?;
    let submitter = Arc::clone(&scheduler);
    registry.register::<Submit, _, _>("workflow.submit", move |input| {
        let scheduler = Arc::clone(&submitter);
        async move {
            local_user("workflow.submit")?;
            let id = scheduler
                .submit(input.steps)
                .map_err(|_| RpcError::new("workflow_rejected", "workflow could not be queued"))?;
            Ok(json!({ "id": id }))
        }
    })?;
    let replayer = Arc::clone(&scheduler);
    registry.register::<TaskId, _, _>("workflow.replay", move |input| {
        let scheduler = Arc::clone(&replayer);
        async move {
            local_user("workflow.replay")?;
            let id = scheduler.replay(input.id).map_err(|_| {
                RpcError::new("workflow_rejected", "workflow could not be replayed")
            })?;
            Ok(json!({ "id": id }))
        }
    })?;
    let reader = Arc::clone(&scheduler);
    registry.register::<TaskId, _, _>("workflow.status", move |input| {
        let scheduler = Arc::clone(&reader);
        async move {
            local_user("workflow.status")?;
            let task = scheduler
                .status(input.id)
                .map_err(|_| RpcError::new("task_unavailable", "task status unavailable"))?;
            Ok(json!(task))
        }
    })?;
    registry.register::<TaskId, _, _>("workflow.cancel", move |input| {
        let scheduler = Arc::clone(&scheduler);
        async move {
            local_user("workflow.cancel")?;
            let task = scheduler
                .cancel(input.id)
                .map_err(|_| RpcError::new("task_unavailable", "task could not be cancelled"))?;
            Ok(json!(task))
        }
    })?;

    serve(socket_path()?, registry).await?;
    Ok(())
}
