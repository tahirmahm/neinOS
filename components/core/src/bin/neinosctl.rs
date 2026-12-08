use neinos_core::{call, socket_path};
use serde_json::{json, Value};
use std::error::Error;
use std::process::ExitCode;

#[tokio::main]
async fn main() -> ExitCode {
    match run().await {
        Ok(code) => code,
        Err(error) => {
            eprintln!("neinosctl: {error}");
            ExitCode::FAILURE
        }
    }
}

async fn run() -> Result<ExitCode, Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let method = args.next().ok_or("usage: neinosctl METHOD [JSON_OBJECT]")?;
    let params = args
        .next()
        .map(|arg| serde_json::from_str::<Value>(&arg))
        .transpose()?
        .unwrap_or_else(|| json!({}));
    if args.next().is_some() || !params.is_object() {
        return Err("usage: neinosctl METHOD [JSON_OBJECT]".into());
    }
    let response = call(&socket_path()?, &method, params).await?;
    println!("{}", response);
    if response.get("error").is_some() {
        Ok(ExitCode::from(2))
    } else {
        Ok(ExitCode::SUCCESS)
    }
}
