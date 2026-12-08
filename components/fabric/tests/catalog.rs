use neinos_fabric::{Catalog, Error, Manifest, Operation, Output, State, MAX_MANIFEST_BYTES};
use serde_json::{json, Value};
use std::fs;
use std::os::unix::fs::{symlink, PermissionsExt};

const EXAMPLE: &[u8] = include_bytes!("../examples/normalize-whitespace.json");
const ID: &str = "org.neinos.normalize-whitespace";

fn manifest() -> Manifest {
    Manifest::from_json(EXAMPLE).unwrap()
}

#[test]
fn installation_activation_and_revocation_survive_restart() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("catalog.db");
    let mut catalog = Catalog::open(&path).unwrap();
    assert!(catalog.list().unwrap().is_empty());
    assert_eq!(catalog.install(manifest()).unwrap().state, State::Inactive);
    assert!(matches!(
        catalog.install(manifest()),
        Err(Error::AlreadyInstalled)
    ));
    assert!(matches!(catalog.invoke(ID, "input"), Err(Error::Inactive)));
    assert_eq!(catalog.activate(ID).unwrap().state, State::Active);
    let output = catalog
        .invoke(ID, "\tPříliš  žluťoučký\n kůň")
        .unwrap()
        .output;
    assert_eq!(
        output,
        Output::Text {
            text: "Příliš žluťoučký kůň".to_owned()
        }
    );
    drop(catalog);

    let mut catalog = Catalog::open(&path).unwrap();
    assert_eq!(catalog.inspect(ID).unwrap().state, State::Active);
    assert_eq!(catalog.suspend(ID).unwrap().state, State::Inactive);
    assert!(matches!(catalog.invoke(ID, "input"), Err(Error::Inactive)));
    assert_eq!(catalog.activate(ID).unwrap().state, State::Active);
    let mut second_client = Catalog::open(&path).unwrap();
    assert_eq!(second_client.untrust(ID).unwrap().state, State::Revoked);
    assert!(matches!(catalog.invoke(ID, "input"), Err(Error::Revoked)));
    drop(catalog);

    let mut catalog = Catalog::open(&path).unwrap();
    assert_eq!(catalog.inspect(ID).unwrap().state, State::Revoked);
    assert!(matches!(catalog.activate(ID), Err(Error::Revoked)));
    assert!(matches!(catalog.suspend(ID), Err(Error::Revoked)));
    let mut update = manifest();
    update.version = "1.1.0".to_owned();
    assert!(matches!(catalog.update(update), Err(Error::Revoked)));
    catalog.remove(ID).unwrap();
    assert!(matches!(catalog.inspect(ID), Err(Error::NotInstalled)));
    assert_eq!(catalog.install(manifest()).unwrap().state, State::Inactive);
}

#[test]
fn updates_require_version_and_publisher_then_reset_activation() {
    let dir = tempfile::tempdir().unwrap();
    let mut catalog = Catalog::open(dir.path().join("catalog.db")).unwrap();
    catalog.install(manifest()).unwrap();
    catalog.activate(ID).unwrap();
    assert!(matches!(
        catalog.update(manifest()),
        Err(Error::InvalidUpdate)
    ));
    let mut update = manifest();
    update.version = "1.0.1".to_owned();
    update.publisher = "Somebody else".to_owned();
    assert!(matches!(
        catalog.update(update.clone()),
        Err(Error::InvalidUpdate)
    ));
    update.publisher = manifest().publisher;
    update.operation = Operation::WordCount;
    assert_eq!(catalog.update(update).unwrap().state, State::Inactive);
    assert!(matches!(catalog.invoke(ID, "test"), Err(Error::Inactive)));
    catalog.activate(ID).unwrap();
    let result = catalog.invoke(ID, "ä b\nc").unwrap();
    assert_eq!(result.version, "1.0.1");
    assert_eq!(
        result.output,
        Output::Statistics {
            words: 3,
            lines: 2,
            bytes: 6
        }
    );
}

#[test]
fn rejects_incompatible_ambient_and_malformed_manifests() {
    for (field, invalid, code) in [
        ("role", json!("connector"), "invalid_manifest"),
        ("operation", json!("shell"), "invalid_manifest"),
        ("lifecycle", json!("auto"), "invalid_manifest"),
        ("id", json!("../../escape.txt"), "invalid_plugin_id"),
        ("version", json!("1.00.0"), "invalid_manifest"),
        ("api_version", json!(2), "incompatible_plugin"),
        ("manifest_version", json!(2), "incompatible_plugin"),
        (
            "filesystem_scopes",
            json!(["/"]),
            "unsupported_plugin_scope",
        ),
        (
            "network_scopes",
            json!(["https://example.test"]),
            "unsupported_plugin_scope",
        ),
        ("credentials", json!(["token"]), "unsupported_plugin_scope"),
        (
            "dependencies",
            json!(["example.unbounded.plugin"]),
            "unsupported_plugin_scope",
        ),
        (
            "requested_capabilities",
            json!([]),
            "unsupported_plugin_scope",
        ),
        (
            "requested_capabilities",
            json!(["process_execute"]),
            "invalid_manifest",
        ),
        ("command", json!("ls"), "invalid_manifest"),
        (
            "budgets",
            json!({"input_bytes":8193,"output_bytes":1}),
            "invalid_manifest",
        ),
    ] {
        let mut candidate: Value = serde_json::from_slice(EXAMPLE).unwrap();
        candidate[field] = invalid;
        let error = Manifest::from_json(&serde_json::to_vec(&candidate).unwrap()).unwrap_err();
        assert_eq!(error.code(), code, "{field}");
    }
    let too_large = vec![b' '; MAX_MANIFEST_BYTES + 1];
    assert!(matches!(
        Manifest::from_json(&too_large),
        Err(Error::ManifestTooLarge)
    ));
}

#[test]
fn enforces_input_output_and_catalog_budgets() {
    let dir = tempfile::tempdir().unwrap();
    let mut catalog = Catalog::open(dir.path().join("catalog.db")).unwrap();
    let mut bounded = manifest();
    bounded.budgets.input_bytes = 4;
    bounded.budgets.output_bytes = 3;
    catalog.install(bounded).unwrap();
    catalog.activate(ID).unwrap();
    assert!(matches!(
        catalog.invoke(ID, "ááá"),
        Err(Error::InputTooLarge)
    ));
    assert!(matches!(
        catalog.invoke(ID, "abcd"),
        Err(Error::OutputTooLarge)
    ));
    assert_eq!(
        catalog.invoke(ID, "a  b").unwrap().output,
        Output::Text {
            text: "a b".to_owned()
        }
    );
    for index in 0..31 {
        let mut candidate = manifest();
        candidate.id = format!("org.neinos.plugin-{index}");
        catalog.install(candidate).unwrap();
    }
    let mut candidate = manifest();
    candidate.id = "org.neinos.extra-plugin".to_owned();
    assert!(matches!(
        catalog.install(candidate),
        Err(Error::CatalogFull)
    ));
    assert_eq!(catalog.list().unwrap().len(), 32);
}

#[test]
fn rejects_non_private_and_aliased_storage() {
    let dir = tempfile::tempdir().unwrap();
    let shared = dir.path().join("shared");
    fs::create_dir(&shared).unwrap();
    fs::set_permissions(&shared, fs::Permissions::from_mode(0o755)).unwrap();
    assert!(matches!(
        Catalog::open(shared.join("catalog")),
        Err(Error::InsecureStorage)
    ));

    let path = dir.path().join("catalog.db");
    Catalog::open(&path).unwrap();
    assert_eq!(
        fs::metadata(&path).unwrap().permissions().mode() & 0o777,
        0o600
    );
    let link = dir.path().join("symlink");
    symlink(&path, &link).unwrap();
    assert!(Catalog::open(&link).is_err());
    let alias = dir.path().join("hardlink");
    fs::hard_link(&path, &alias).unwrap();
    assert!(matches!(Catalog::open(&alias), Err(Error::InsecureStorage)));
    fs::remove_file(alias).unwrap();
    fs::set_permissions(&path, fs::Permissions::from_mode(0o644)).unwrap();
    assert!(matches!(Catalog::open(&path), Err(Error::InsecureStorage)));
}
