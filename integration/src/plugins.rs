use std::path::Path;
use std::sync::{Arc, Mutex};

use neinos_core::{Registry, RpcError};
use neinos_fabric::{Catalog, Manifest};
use neinos_guard::{authorize, Origin};
use serde::Deserialize;
use serde_json::{json, Value};

use crate::api::describe;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Empty {}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PluginId {
    id: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Install {
    manifest: Manifest,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Invoke {
    id: String,
    text: String,
}

type SharedCatalog = Arc<Mutex<Catalog>>;

async fn access(
    catalog: SharedCatalog,
    method: &'static str,
    operation: impl FnOnce(&mut Catalog) -> Result<Value, neinos_fabric::Error> + Send + 'static,
) -> Result<Value, RpcError> {
    authorize(Origin::LocalUser, method)
        .map_err(|_| RpcError::new("denied", "plugin action not authorized"))?;
    tokio::task::spawn_blocking(move || {
        let mut catalog = catalog
            .lock()
            .map_err(|_| RpcError::new("plugin_unavailable", "plugin catalog unavailable"))?;
        operation(&mut catalog).map_err(|error| RpcError::new(error.code(), error.to_string()))
    })
    .await
    .map_err(|_| RpcError::new("plugin_unavailable", "plugin worker unavailable"))?
}

pub fn register(registry: &mut Registry, data: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let store = Arc::new(Mutex::new(Catalog::open(data.join("plugins.db"))?));
    let installed = Arc::clone(&store);
    registry.register_described::<Install, _, _>(
        describe(
            "plugins.install",
            json!({"manifest":{"type":"object"}}),
            &["manifest"],
            json!({"id":{"type":"string"},"state":{"const":"inactive"}}),
            &["plugins.manage"],
        ),
        move |request| {
            access(Arc::clone(&installed), "plugins.install", move |catalog| {
                Ok(json!(catalog.install(request.manifest)?))
            })
        },
    )?;
    let updated = Arc::clone(&store);
    registry.register_described::<Install, _, _>(
        describe(
            "plugins.update",
            json!({"manifest":{"type":"object"}}),
            &["manifest"],
            json!({"id":{"type":"string"},"version":{"type":"string"}}),
            &["plugins.manage"],
        ),
        move |request| {
            access(Arc::clone(&updated), "plugins.update", move |catalog| {
                Ok(json!(catalog.update(request.manifest)?))
            })
        },
    )?;
    let listed = Arc::clone(&store);
    registry.register_described::<Empty, _, _>(
        describe(
            "plugins.list",
            json!({}),
            &[],
            json!({"plugins":{"type":"array"}}),
            &[],
        ),
        move |_| {
            access(Arc::clone(&listed), "plugins.list", |catalog| {
                Ok(json!({"plugins":catalog.list()?}))
            })
        },
    )?;
    let invoked = Arc::clone(&store);
    registry.register_described::<Invoke, _, _>(
        describe(
            "plugins.invoke",
            json!({"id":{"type":"string"},"text":{"type":"string","maxLength":8192}}),
            &["id", "text"],
            json!({"id":{"type":"string"},"output":{"type":"object"}}),
            &["caller_text"],
        ),
        move |request| {
            access(Arc::clone(&invoked), "plugins.invoke", move |catalog| {
                Ok(json!(catalog.invoke(&request.id, &request.text)?))
            })
        },
    )?;
    for method in [
        "plugins.activate",
        "plugins.suspend",
        "plugins.revoke",
        "plugins.remove",
    ] {
        let catalog = Arc::clone(&store);
        registry.register_described::<PluginId, _, _>(
            describe(
                method,
                json!({"id":{"type":"string"}}),
                &["id"],
                json!({"id":{"type":"string"},"state":{"type":"string"}}),
                &["plugins.manage"],
            ),
            move |request| {
                access(Arc::clone(&catalog), method, move |catalog| {
                    Ok(match method {
                        "plugins.activate" => json!(catalog.activate(&request.id)?),
                        "plugins.suspend" => json!(catalog.suspend(&request.id)?),
                        "plugins.revoke" => json!(catalog.untrust(&request.id)?),
                        _ => {
                            catalog.remove(&request.id)?;
                            json!({"id":request.id,"state":"removed"})
                        }
                    })
                })
            },
        )?;
    }
    Ok(())
}
