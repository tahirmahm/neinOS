use neinos_fabric::{Catalog, Manifest, MAX_MANIFEST_BYTES, MAX_TEXT_BYTES};
use serde_json::{json, Value};
use std::io::{self, Read};
use std::process::ExitCode;

const USAGE: &str = "Usage: neinos-fabric CATALOG list
       neinos-fabric CATALOG install|update < manifest.json
       neinos-fabric CATALOG inspect|activate|suspend|untrust|remove ID
       neinos-fabric CATALOG invoke ID < document.txt";

fn main() -> ExitCode {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.as_slice() == ["--help"] {
        println!("{USAGE}");
        return ExitCode::SUCCESS;
    }
    match run(&args) {
        Ok(value) => {
            println!("{value}");
            ExitCode::SUCCESS
        }
        Err(error) => {
            if let Some(error) = error.downcast_ref::<neinos_fabric::Error>() {
                eprintln!("{}: {error}", error.code());
            } else {
                eprintln!("{error}");
            }
            ExitCode::FAILURE
        }
    }
}

fn run(args: &[String]) -> Result<Value, Box<dyn std::error::Error>> {
    let Some((path, args)) = args.split_first() else {
        return Err(USAGE.into());
    };
    let mut catalog = Catalog::open(path)?;
    match args {
        [verb] if verb == "list" => Ok(json!({"plugins": catalog.list()?})),
        [verb] if matches!(verb.as_str(), "install" | "update") => {
            let bytes = read_stdin(MAX_MANIFEST_BYTES)?;
            let manifest = Manifest::from_json(&bytes)?;
            let plugin = if verb == "install" {
                catalog.install(manifest)?
            } else {
                catalog.update(manifest)?
            };
            Ok(json!(plugin))
        }
        [verb, id] => match verb.as_str() {
            "inspect" => Ok(json!(catalog.inspect(id)?)),
            "activate" => Ok(json!(catalog.activate(id)?)),
            "suspend" => Ok(json!(catalog.suspend(id)?)),
            "untrust" => Ok(json!(catalog.untrust(id)?)),
            "remove" => {
                catalog.remove(id)?;
                Ok(json!({"removed": true}))
            }
            "invoke" => {
                let bytes = read_stdin(MAX_TEXT_BYTES)?;
                if bytes.len() > MAX_TEXT_BYTES {
                    return Err(neinos_fabric::Error::InputTooLarge.into());
                }
                let text = std::str::from_utf8(&bytes)?;
                Ok(json!(catalog.invoke(id, text)?))
            }
            _ => Err(USAGE.into()),
        },
        _ => Err(USAGE.into()),
    }
}

fn read_stdin(limit: usize) -> io::Result<Vec<u8>> {
    let mut data = Vec::new();
    io::stdin()
        .lock()
        .take((limit + 1) as u64)
        .read_to_end(&mut data)?;
    Ok(data)
}
