use neinos_mind::Router;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let prompt = std::env::args()
        .nth(1)
        .ok_or("provide a prompt as the first argument")?;
    let text = Router::from_env()?.ask(&prompt).await?;
    println!("{text}");
    Ok(())
}
