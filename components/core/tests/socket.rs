use neinos_core::{call, serve, Registry, MAX_FRAME};
use serde::Deserialize;
use serde_json::{json, Value};
use std::fs;
use std::os::unix::fs::{symlink, MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::UnixStream;
use tokio::task::JoinHandle;
use tokio::time::{sleep, timeout};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct EchoParams {
    text: String,
}

struct Runtime {
    _directory: tempfile::TempDir,
    socket: PathBuf,
}

impl Runtime {
    fn new() -> Self {
        let directory = tempfile::tempdir().unwrap();
        fs::set_permissions(directory.path(), fs::Permissions::from_mode(0o700)).unwrap();
        let socket = directory.path().join("neinos/core.sock");
        Self {
            _directory: directory,
            socket,
        }
    }

    async fn start(&self, registry: Registry) -> JoinHandle<std::io::Result<()>> {
        let server = tokio::spawn(serve(self.socket.clone(), registry));
        timeout(Duration::from_secs(2), async {
            loop {
                assert!(!server.is_finished());
                if call(&self.socket, "system.ping", json!({})).await.is_ok() {
                    break;
                }
                sleep(Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap();
        server
    }
}

async fn raw_request(path: &Path, request: &[u8]) -> Vec<u8> {
    let mut stream = UnixStream::connect(path).await.unwrap();
    // An oversized frame can cause the daemon to close before all bytes arrive.
    let _ = stream.write_all(request).await;
    let _ = stream.shutdown().await;
    let mut output = Vec::new();
    let result = timeout(Duration::from_secs(2), stream.read_to_end(&mut output))
        .await
        .unwrap();
    if let Err(error) = result {
        assert_eq!(error.kind(), std::io::ErrorKind::ConnectionReset);
    }
    output
}

#[tokio::test]
async fn typed_registry_restricts_schema_and_advertises_live_methods() {
    let runtime = Runtime::new();
    let mut registry = Registry::new();
    registry
        .register::<EchoParams, _, _>("example.echo", |args| async move {
            Ok(json!({"text":args.text}))
        })
        .unwrap();
    assert!(registry
        .register::<EchoParams, _, _>("system.ping", |args| async move {
            Ok(json!({"text":args.text}))
        })
        .is_err());
    let server = runtime.start(registry).await;

    let response = call(&runtime.socket, "capability.list", json!({}))
        .await
        .unwrap();
    assert_eq!(
        response["result"]["methods"],
        json!(["capability.list", "example.echo", "system.ping"])
    );
    let response = call(&runtime.socket, "example.echo", json!({"text":"žluťoučký"}))
        .await
        .unwrap();
    assert_eq!(response["result"]["text"], "žluťoučký");

    for args in [
        json!({"text":"x","approved":true}),
        json!({"text":42}),
        json!({}),
        json!([{"text":"x"}]),
    ] {
        let response = call(&runtime.socket, "example.echo", args).await.unwrap();
        assert_eq!(response["error"]["code"], "invalid_params");
    }
    let unavailable = call(&runtime.socket, "workflow.submit", json!({}))
        .await
        .unwrap();
    assert_eq!(unavailable["error"]["code"], "method_unavailable");
    server.abort();
}

#[tokio::test]
async fn unix_endpoint_rejects_bad_frames_and_versions() {
    let runtime = Runtime::new();
    let server = runtime.start(Registry::new()).await;
    let bad_frames = [
        b"malformed\n".as_slice(),
        b"{\"v\":1,\"id\":\"x\",\"method\":\"system.ping\",\"params\":{}}",
        b"{\"v\":1,\"id\":\"x\",\"method\":\"system.ping\",\"params\":{},\"approved\":true}\n",
        b"\xff\n",
    ];
    for frame in bad_frames {
        assert!(raw_request(&runtime.socket, frame).await.is_empty());
    }
    let mut oversized = vec![b' '; MAX_FRAME];
    oversized.push(b'\n');
    assert!(raw_request(&runtime.socket, &oversized).await.is_empty());
    let mut exact_limit = br#"{"v":1,"id":"x","method":"system.ping","params":{}}"#.to_vec();
    exact_limit.resize(MAX_FRAME - 1, b' ');
    exact_limit.push(b'\n');
    let output = raw_request(&runtime.socket, &exact_limit).await;
    let response: Value = serde_json::from_slice(&output).unwrap();
    assert_eq!(response["result"]["status"], "ok");
    let output = raw_request(
        &runtime.socket,
        b"{\"v\":2,\"id\":\"x\",\"method\":\"system.ping\",\"params\":{}}\n",
    )
    .await;
    let response: Value = serde_json::from_slice(&output).unwrap();
    assert_eq!(response["id"], "x");
    assert_eq!(response["error"]["code"], "unsupported_version");
    server.abort();
}

#[tokio::test]
async fn socket_is_private_and_daemon_can_restart() {
    let runtime = Runtime::new();
    let server = runtime.start(Registry::new()).await;
    assert_eq!(fs::metadata(&runtime.socket).unwrap().mode() & 0o777, 0o600);
    assert_eq!(
        fs::metadata(runtime.socket.parent().unwrap())
            .unwrap()
            .mode()
            & 0o777,
        0o700
    );
    assert!(serve(runtime.socket.clone(), Registry::new())
        .await
        .is_err());
    server.abort();
    assert!(server.await.unwrap_err().is_cancelled());
    let restarted = runtime.start(Registry::new()).await;
    restarted.abort();
}

#[tokio::test]
async fn bind_refuses_symlink_and_leaves_existing_file_intact() {
    let runtime = Runtime::new();
    let directory = runtime.socket.parent().unwrap();
    symlink(runtime._directory.path(), directory).unwrap();
    assert_eq!(
        serve(runtime.socket.clone(), Registry::new())
            .await
            .unwrap_err()
            .kind(),
        std::io::ErrorKind::PermissionDenied
    );
    fs::remove_file(directory).unwrap();
    fs::create_dir(directory).unwrap();
    fs::set_permissions(directory, fs::Permissions::from_mode(0o700)).unwrap();
    fs::write(&runtime.socket, b"preserve me").unwrap();
    assert_eq!(
        serve(runtime.socket.clone(), Registry::new())
            .await
            .unwrap_err()
            .kind(),
        std::io::ErrorKind::AddrInUse
    );
    assert_eq!(fs::read(&runtime.socket).unwrap(), b"preserve me");
}

#[tokio::test]
async fn oversized_reply_preserves_request_id_and_returns_structured_error() {
    let runtime = Runtime::new();
    let mut registry = Registry::new();
    registry
        .register::<EchoParams, _, _>("example.expand", |args| async move {
            Ok(json!({"text":args.text.repeat(MAX_FRAME)}))
        })
        .unwrap();
    let server = runtime.start(registry).await;
    let response = call(&runtime.socket, "example.expand", json!({"text":"x"}))
        .await
        .unwrap();
    assert_eq!(response["id"], "neinosctl");
    assert_eq!(response["error"]["code"], "response_too_large");
    server.abort();
}
