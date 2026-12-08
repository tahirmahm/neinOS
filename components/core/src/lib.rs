//! Version 1 of the neinOS local RPC endpoint.

mod discovery;
mod events;

pub use discovery::CapabilityDescriptor;
pub use events::{Event, EventLog, EventOutcome, EventPage};

use discovery::{builtin_descriptor, is_audited, DescribeParams, BUILT_INS};
use events::EventQuery;

use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::env;
use std::fs::{self, DirBuilder, File, OpenOptions};
use std::future::Future;
use std::io;
use std::os::fd::AsRawFd;
use std::os::unix::fs::{DirBuilderExt, FileTypeExt, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::sync::Arc;
use std::time::Duration;
use tokio::io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader};
use tokio::net::{UnixListener, UnixStream};
use tokio::sync::Semaphore;
use tokio::time::timeout;

pub const MAX_FRAME: usize = 64 * 1024;
const MAX_CONNECTIONS: usize = 32;
const IO_TIMEOUT: Duration = Duration::from_secs(5);
const REQUEST_TIMEOUT: Duration = Duration::from_secs(60);

#[derive(Debug, Serialize)]
pub struct RpcError {
    pub code: &'static str,
    pub message: String,
}

impl RpcError {
    pub fn new(code: &'static str, message: impl Into<String>) -> Self {
        Self {
            code,
            message: message.into(),
        }
    }

    fn unknown_method() -> Self {
        Self::new("method_unavailable", "This method is unavailable")
    }
}

type HandlerFuture = Pin<Box<dyn Future<Output = Result<Value, RpcError>> + Send>>;
type Handler = Arc<dyn Fn(Value) -> HandlerFuture + Send + Sync>;

/// Maps exact method names to typed adapters. Subsystem handlers authorize
/// their own operations using policy owned by the daemon.
#[derive(Clone)]
pub struct Registry {
    handlers: BTreeMap<String, Registered>,
    aliases: BTreeMap<String, String>,
    events: EventLog,
}

#[derive(Clone)]
struct Registered {
    handler: Handler,
    descriptor: Option<Arc<CapabilityDescriptor>>,
}

struct DispatchAudit<'a> {
    events: &'a EventLog,
    method: &'a str,
    outcome: EventOutcome,
}

impl Drop for DispatchAudit<'_> {
    fn drop(&mut self) {
        self.events.record(self.method, Some(self.outcome));
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct EmptyParams {}

impl Default for Registry {
    fn default() -> Self {
        Self::new()
    }
}

impl Registry {
    pub fn new() -> Self {
        Self {
            handlers: BTreeMap::new(),
            aliases: BTreeMap::new(),
            events: EventLog::default(),
        }
    }

    /// Legacy registration preserves dispatch but supplies no schema metadata.
    /// Use `#[serde(deny_unknown_fields)]` on each parameter type.
    pub fn register<P, H, F>(&mut self, method: &str, handler: H) -> Result<(), &'static str>
    where
        P: DeserializeOwned,
        H: Fn(P) -> F + Send + Sync + 'static,
        F: Future<Output = Result<Value, RpcError>> + Send + 'static,
    {
        self.insert(method, None, handler)
    }

    /// Register a typed handler and its canonical discoverable descriptor.
    pub fn register_described<P, H, F>(
        &mut self,
        descriptor: CapabilityDescriptor,
        handler: H,
    ) -> Result<(), &'static str>
    where
        P: DeserializeOwned,
        H: Fn(P) -> F + Send + Sync + 'static,
        F: Future<Output = Result<Value, RpcError>> + Send + 'static,
    {
        descriptor.validate()?;
        let method = descriptor.id.clone();
        self.insert(&method, Some(descriptor), handler)
    }

    fn insert<P, H, F>(
        &mut self,
        method: &str,
        descriptor: Option<CapabilityDescriptor>,
        handler: H,
    ) -> Result<(), &'static str>
    where
        P: DeserializeOwned,
        H: Fn(P) -> F + Send + Sync + 'static,
        F: Future<Output = Result<Value, RpcError>> + Send + 'static,
    {
        self.check_unused(method)?;
        self.handlers.insert(
            method.to_owned(),
            Registered {
                handler: Arc::new(move |params| match serde_json::from_value::<P>(params) {
                    Ok(params) => Box::pin(handler(params)),
                    Err(_) => Box::pin(async { Err(invalid_params()) }),
                }),
                descriptor: descriptor.map(Arc::new),
            },
        );
        Ok(())
    }

    fn check_unused(&self, method: &str) -> Result<(), &'static str> {
        if !valid_method(method) {
            return Err("invalid method name");
        }
        if BUILT_INS.contains(&method)
            || self.handlers.contains_key(method)
            || self.aliases.contains_key(method)
        {
            return Err("method is already registered");
        }
        Ok(())
    }

    /// An alias has the canonical method's implementation and permissions.
    pub fn register_alias(&mut self, alias: &str, canonical: &str) -> Result<(), &'static str> {
        self.check_unused(alias)?;
        if !BUILT_INS.contains(&canonical) && !self.handlers.contains_key(canonical) {
            return Err("alias target is not a canonical registered method");
        }
        self.aliases.insert(alias.to_owned(), canonical.to_owned());
        Ok(())
    }

    /// Obtain the shared event log for trusted in-process event producers.
    pub fn events(&self) -> EventLog {
        self.events.clone()
    }

    fn canonical<'a>(&'a self, method: &'a str) -> &'a str {
        self.aliases.get(method).map_or(method, String::as_str)
    }

    fn methods(&self) -> Vec<&str> {
        let mut methods = BUILT_INS.to_vec();
        methods.extend(self.handlers.keys().map(String::as_str));
        methods.extend(self.aliases.keys().map(String::as_str));
        methods.sort_unstable();
        methods
    }

    fn describe(&self, method: &str) -> Result<Value, RpcError> {
        if !valid_method(method) {
            return Err(invalid_params());
        }
        let method = self.canonical(method);
        let mut description = if let Some(registered) = self.handlers.get(method) {
            let descriptor = registered.descriptor.as_deref().ok_or_else(|| {
                RpcError::new("schema_unavailable", "This registered method has no schema")
            })?;
            json!(descriptor)
        } else {
            json!(builtin_descriptor(method).ok_or_else(RpcError::unknown_method)?)
        };
        let aliases: Vec<&str> = self
            .aliases
            .iter()
            .filter_map(|(alias, canonical)| (canonical == method).then_some(alias.as_str()))
            .collect();
        description["aliases"] = json!(aliases);
        description["audit"] = json!(if is_audited(method) {
            "dispatch_metadata"
        } else {
            "none"
        });
        Ok(description)
    }

    /// Dispatch a validated capability request. The handler is responsible
    /// for checking permissions on every dispatch, including workflow replay.
    pub async fn dispatch(&self, method: &str, params: Value) -> Result<Value, RpcError> {
        if !params.is_object() {
            return Err(invalid_params());
        }
        let method = self.canonical(method);
        let handler = self.handlers.get(method);
        if handler.is_none() && !BUILT_INS.contains(&method) {
            return Err(RpcError::unknown_method());
        }
        let mut audit = is_audited(method).then(|| DispatchAudit {
            events: &self.events,
            method,
            outcome: EventOutcome::Interrupted,
        });
        let result = if let Some(registered) = handler {
            (registered.handler)(params).await
        } else {
            self.dispatch_builtin(method, params).await
        };
        if let Some(audit) = &mut audit {
            audit.outcome = if result.is_ok() {
                EventOutcome::Succeeded
            } else {
                EventOutcome::Rejected
            };
        }
        result
    }

    async fn dispatch_builtin(&self, method: &str, params: Value) -> Result<Value, RpcError> {
        match method {
            "system.ping" | "capability.list" | "system.health" => {
                serde_json::from_value::<EmptyParams>(params).map_err(|_| invalid_params())?;
                match method {
                    "system.ping" => Ok(json!({"status": "ok"})),
                    "capability.list" => Ok(json!({"methods": self.methods()})),
                    _ => {
                        let (recorded, retained) = self.events.counts();
                        Ok(json!({
                            "status": "ok",
                            "protocol_version": 1,
                            "capabilities": BUILT_INS.len() + self.handlers.len(),
                            "events_recorded": recorded,
                            "events_retained": retained,
                        }))
                    }
                }
            }
            "capability.describe" => {
                let args: DescribeParams =
                    serde_json::from_value(params).map_err(|_| invalid_params())?;
                self.describe(&args.method)
            }
            "events.query" => {
                let args: EventQuery =
                    serde_json::from_value(params).map_err(|_| invalid_params())?;
                let page = self
                    .events
                    .query(args.after, args.limit, args.wait_ms)
                    .await?;
                Ok(json!(page))
            }
            _ => Err(RpcError::unknown_method()),
        }
    }
}

fn invalid_params() -> RpcError {
    RpcError::new("invalid_params", "Arguments do not match the method schema")
}

fn valid_method(method: &str) -> bool {
    method.len() <= 128
        && method.contains('.')
        && method.split('.').all(|segment| {
            segment.starts_with(|character: char| character.is_ascii_lowercase())
                && segment
                    .bytes()
                    .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_')
        })
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    v: u32,
    id: String,
    method: String,
    params: Value,
}

#[derive(Serialize)]
struct Response<'a> {
    v: u32,
    id: &'a str,
    #[serde(flatten)]
    outcome: Outcome,
}

#[derive(Serialize)]
#[serde(rename_all = "lowercase")]
enum Outcome {
    Result(Value),
    Error(RpcError),
}

impl Request {
    fn parse(frame: &[u8]) -> io::Result<Self> {
        let request: Self = serde_json::from_slice(frame)
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "invalid JSON request"))?;
        if request.id.is_empty()
            || request.id.len() > 128
            || request.id.chars().any(char::is_control)
            || !valid_method(&request.method)
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "invalid request id or method",
            ));
        }
        Ok(request)
    }
}

/// Resolves the protocol socket path without guessing a shared temporary location.
pub fn socket_path() -> io::Result<PathBuf> {
    let runtime = env::var_os("XDG_RUNTIME_DIR")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "XDG_RUNTIME_DIR must be an absolute path",
            )
        })?;
    Ok(runtime.join("neinos/core.sock"))
}

fn current_uid() -> u32 {
    // SAFETY: geteuid has no arguments or preconditions.
    unsafe { libc::geteuid() }
}

fn check_directory(path: &Path) -> io::Result<()> {
    let metadata = fs::symlink_metadata(path)?;
    if !metadata.is_dir() || metadata.uid() != current_uid() || metadata.mode() & 0o777 != 0o700 {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "runtime directory must be owned by this user with mode 0700",
        ));
    }
    Ok(())
}

async fn bind(path: &Path) -> io::Result<(UnixListener, File)> {
    let parent = path
        .parent()
        .filter(|path| path.is_absolute())
        .ok_or_else(|| {
            io::Error::new(io::ErrorKind::InvalidInput, "expected absolute socket path")
        })?;
    let runtime = parent.parent().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "expected a private runtime directory",
        )
    })?;
    check_directory(runtime)?;
    match DirBuilder::new().mode(0o700).create(parent) {
        Ok(()) => fs::set_permissions(parent, fs::Permissions::from_mode(0o700))?,
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
        Err(error) => return Err(error),
    }
    check_directory(parent)?;

    let lock = OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(parent.join("core.lock"))?;
    let lock_metadata = lock.metadata()?;
    if !lock_metadata.is_file() || lock_metadata.uid() != current_uid() {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "invalid daemon lock file",
        ));
    }
    // SAFETY: the live File is owned here and remains open while serving.
    if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
        return Err(io::Error::last_os_error());
    }

    match fs::symlink_metadata(path) {
        Ok(metadata) if metadata.file_type().is_socket() && metadata.uid() == current_uid() => {
            match timeout(IO_TIMEOUT, UnixStream::connect(path)).await? {
                Ok(_) => return Err(io::Error::new(io::ErrorKind::AddrInUse, "socket is active")),
                Err(error) if error.kind() == io::ErrorKind::ConnectionRefused => {
                    fs::remove_file(path)?;
                }
                Err(error) => return Err(error),
            }
        }
        Ok(_) => {
            return Err(io::Error::new(
                io::ErrorKind::AddrInUse,
                "socket path contains an unexpected file",
            ));
        }
        Err(error) if error.kind() == io::ErrorKind::NotFound => {}
        Err(error) => return Err(error),
    }

    let listener = UnixListener::bind(path)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o600))?;
    Ok((listener, lock))
}

/// Serves until a listener error or until the caller cancels the future.
/// A subsequent instance can recover the stale socket under the daemon lock.
pub async fn serve(path: PathBuf, registry: Registry) -> io::Result<()> {
    let (listener, _lock) = bind(&path).await?;
    let registry = Arc::new(registry);
    let capacity = Arc::new(Semaphore::new(MAX_CONNECTIONS));
    loop {
        let permit = capacity
            .clone()
            .acquire_owned()
            .await
            .expect("server capacity remains open");
        let (stream, _) = listener.accept().await?;
        if stream.peer_cred().map(|peer| peer.uid()).ok() != Some(current_uid()) {
            continue;
        }
        let registry = Arc::clone(&registry);
        tokio::spawn(async move {
            let _permit = permit;
            let _ = handle_connection(stream, &registry).await;
        });
    }
}

async fn read_frame(stream: &mut UnixStream) -> io::Result<Vec<u8>> {
    let mut buffer = BufReader::new(stream).take(MAX_FRAME as u64);
    let mut frame = Vec::new();
    buffer.read_until(b'\n', &mut frame).await?;
    if frame.last() != Some(&b'\n') {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "frame exceeds limit or lacks a newline",
        ));
    }
    Ok(frame)
}

async fn handle_connection(mut stream: UnixStream, registry: &Registry) -> io::Result<()> {
    let frame = timeout(IO_TIMEOUT, read_frame(&mut stream)).await??;
    let request = Request::parse(&frame)?;
    let outcome = if request.v != 1 {
        Outcome::Error(RpcError::new(
            "unsupported_version",
            "Only protocol version 1 is supported",
        ))
    } else {
        match timeout(
            REQUEST_TIMEOUT,
            registry.dispatch(&request.method, request.params),
        )
        .await
        {
            Ok(Ok(value)) => Outcome::Result(value),
            Ok(Err(error)) => Outcome::Error(error),
            Err(_) => Outcome::Error(RpcError::new("request_timeout", "Request timed out")),
        }
    };
    let mut response = Response {
        v: 1,
        id: &request.id,
        outcome,
    };
    let mut encoded = serde_json::to_vec(&response)?;
    if encoded.len() >= MAX_FRAME {
        response.outcome = Outcome::Error(RpcError::new(
            "response_too_large",
            "Response exceeds the frame size limit",
        ));
        encoded = serde_json::to_vec(&response)?;
    }
    encoded.push(b'\n');
    timeout(IO_TIMEOUT, stream.write_all(&encoded)).await??;
    Ok(())
}

/// Sends one version 1 request to the socket selected by the user runtime.
pub async fn call(path: &Path, method: &str, params: Value) -> io::Result<Value> {
    let mut request = serde_json::to_vec(&json!({
        "v": 1,
        "id": "neinosctl",
        "method": method,
        "params": params,
    }))?;
    if request.len() >= MAX_FRAME {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "request exceeds the frame size limit",
        ));
    }
    request.push(b'\n');

    let mut stream = timeout(IO_TIMEOUT, UnixStream::connect(path)).await??;
    if stream.peer_cred()?.uid() != current_uid() {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "socket peer belongs to a different user",
        ));
    }
    timeout(IO_TIMEOUT, stream.write_all(&request)).await??;
    let frame = timeout(REQUEST_TIMEOUT + IO_TIMEOUT, read_frame(&mut stream)).await??;
    let response: Value = serde_json::from_slice(&frame)?;
    if response["v"] != 1
        || response["id"] != "neinosctl"
        || (response.get("result").is_some() == response.get("error").is_some())
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "response does not match the request",
        ));
    }
    Ok(response)
}
