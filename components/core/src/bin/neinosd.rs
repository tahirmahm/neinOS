use neinos_core::{serve, socket_path, Registry};

#[tokio::main]
async fn main() -> std::io::Result<()> {
    serve(socket_path()?, Registry::new()).await
}
