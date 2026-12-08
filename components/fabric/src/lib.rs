//! Local catalog for data-only document plugins. The caller must enforce
//! authority before passing a manifest, lifecycle operation or document text.

mod manifest;

pub use manifest::{
    Budgets, Capability, Lifecycle, Manifest, Operation, Role, API_VERSION, MANIFEST_VERSION,
    MAX_MANIFEST_BYTES, MAX_TEXT_BYTES,
};

use manifest::{validate_id, version};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde::Serialize;
use std::fs::{self, OpenOptions};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::Path;
use std::time::Duration;

const MAX_PLUGINS: usize = 32;
const CATALOG_VERSION: u16 = 1;

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("invalid plugin manifest")]
    InvalidManifest,
    #[error("plugin manifest exceeds its byte limit")]
    ManifestTooLarge,
    #[error("incompatible plugin manifest or API version")]
    Incompatible,
    #[error("invalid plugin identifier")]
    InvalidId,
    #[error("plugin requests unsupported capabilities or scopes")]
    UnsupportedScope,
    #[error("plugin is already installed")]
    AlreadyInstalled,
    #[error("plugin catalog is full")]
    CatalogFull,
    #[error("plugin is not installed")]
    NotInstalled,
    #[error("plugin is inactive")]
    Inactive,
    #[error("plugin trust has been revoked")]
    Revoked,
    #[error("plugin update must increase its version and keep the publisher")]
    InvalidUpdate,
    #[error("document input exceeds its byte limit")]
    InputTooLarge,
    #[error("document output exceeds its byte limit")]
    OutputTooLarge,
    #[error("plugin catalog must be a private user-owned regular file")]
    InsecureStorage,
    #[error("unsupported plugin catalog format")]
    StorageVersion,
    #[error("cannot access plugin catalog")]
    Io(#[from] std::io::Error),
    #[error("plugin catalog database operation failed")]
    Database(#[from] rusqlite::Error),
}

impl Error {
    pub fn code(&self) -> &'static str {
        match self {
            Self::InvalidManifest => "invalid_manifest",
            Self::ManifestTooLarge => "manifest_too_large",
            Self::Incompatible => "incompatible_plugin",
            Self::InvalidId => "invalid_plugin_id",
            Self::UnsupportedScope => "unsupported_plugin_scope",
            Self::AlreadyInstalled => "plugin_already_installed",
            Self::CatalogFull => "plugin_catalog_full",
            Self::NotInstalled => "plugin_not_installed",
            Self::Inactive => "plugin_inactive",
            Self::Revoked => "plugin_revoked",
            Self::InvalidUpdate => "invalid_plugin_update",
            Self::InputTooLarge => "plugin_input_too_large",
            Self::OutputTooLarge => "plugin_output_too_large",
            Self::InsecureStorage | Self::StorageVersion | Self::Io(_) | Self::Database(_) => {
                "plugin_storage_unavailable"
            }
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum State {
    Inactive,
    Active,
    Revoked,
}

impl State {
    fn parse(value: &str) -> Result<Self, Error> {
        match value {
            "inactive" => Ok(Self::Inactive),
            "active" => Ok(Self::Active),
            "revoked" => Ok(Self::Revoked),
            _ => Err(Error::StorageVersion),
        }
    }

    fn as_str(self) -> &'static str {
        match self {
            Self::Inactive => "inactive",
            Self::Active => "active",
            Self::Revoked => "revoked",
        }
    }
}

#[derive(Debug, Serialize)]
pub struct PluginSummary {
    pub id: String,
    pub version: String,
    pub publisher: String,
    pub operation: Operation,
    pub state: State,
}

#[derive(Debug, Serialize)]
pub struct InstalledPlugin {
    pub manifest: Manifest,
    pub state: State,
}

impl InstalledPlugin {
    fn into_summary(self) -> PluginSummary {
        PluginSummary {
            id: self.manifest.id,
            version: self.manifest.version,
            publisher: self.manifest.publisher,
            operation: self.manifest.operation,
            state: self.state,
        }
    }
}

#[derive(Debug, Eq, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Output {
    Text {
        text: String,
    },
    Statistics {
        words: usize,
        lines: usize,
        bytes: usize,
    },
}

#[derive(Debug, Serialize)]
pub struct Invocation {
    pub id: String,
    pub version: String,
    pub output: Output,
}

pub struct Catalog {
    database: Connection,
}

impl Catalog {
    /// Open a catalog in a private, existing, user-owned directory.
    pub fn open(path: impl AsRef<Path>) -> Result<Self, Error> {
        let path = path.as_ref();
        let parent = path
            .parent()
            .filter(|parent| parent.is_absolute())
            .ok_or(Error::InsecureStorage)?;
        // SAFETY: geteuid has no arguments or preconditions.
        let uid = unsafe { libc::geteuid() };
        let metadata = fs::symlink_metadata(parent)?;
        if !metadata.is_dir() || metadata.uid() != uid || metadata.mode() & 0o077 != 0 {
            return Err(Error::InsecureStorage);
        }
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .mode(0o600)
            .create(true)
            .truncate(false)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(path)?;
        let metadata = file.metadata()?;
        if !metadata.is_file()
            || metadata.uid() != uid
            || metadata.mode() & 0o077 != 0
            || metadata.nlink() != 1
        {
            return Err(Error::InsecureStorage);
        }
        let mut database = Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        database.busy_timeout(Duration::from_secs(2))?;
        let transaction = database.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let schema_version: u16 =
            transaction.query_row("PRAGMA user_version", [], |row| row.get(0))?;
        match schema_version {
            0 => transaction.execute_batch(
                "CREATE TABLE plugins (
                    id TEXT PRIMARY KEY NOT NULL,
                    manifest TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('inactive', 'active', 'revoked'))
                ) WITHOUT ROWID;
                PRAGMA user_version = 1;",
            )?,
            CATALOG_VERSION => {}
            _ => return Err(Error::StorageVersion),
        }
        transaction.commit()?;
        Ok(Self { database })
    }

    pub fn install(&mut self, manifest: Manifest) -> Result<PluginSummary, Error> {
        let encoded = encode_manifest(&manifest)?;
        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        if load(&transaction, &manifest.id)?.is_some() {
            return Err(Error::AlreadyInstalled);
        }
        let installed: usize =
            transaction.query_row("SELECT count(*) FROM plugins", [], |row| row.get(0))?;
        if installed >= MAX_PLUGINS {
            return Err(Error::CatalogFull);
        }
        transaction.execute(
            "INSERT INTO plugins(id, manifest, state) VALUES (?1, ?2, 'inactive')",
            params![manifest.id, encoded],
        )?;
        transaction.commit()?;
        Ok(InstalledPlugin {
            manifest,
            state: State::Inactive,
        }
        .into_summary())
    }

    pub fn list(&self) -> Result<Vec<PluginSummary>, Error> {
        let mut statement = self
            .database
            .prepare("SELECT id, manifest, state FROM plugins ORDER BY id LIMIT ?1")?;
        let mut rows = statement.query([MAX_PLUGINS])?;
        let mut items = Vec::new();
        while let Some(row) = rows.next()? {
            let id: String = row.get(0)?;
            let manifest: String = row.get(1)?;
            let state: String = row.get(2)?;
            items.push(decode_record(&id, &manifest, &state)?.into_summary());
        }
        Ok(items)
    }

    pub fn inspect(&self, id: &str) -> Result<InstalledPlugin, Error> {
        validate_id(id)?;
        load(&self.database, id)?.ok_or(Error::NotInstalled)
    }

    pub fn activate(&mut self, id: &str) -> Result<PluginSummary, Error> {
        self.transition(id, State::Active)
    }

    pub fn suspend(&mut self, id: &str) -> Result<PluginSummary, Error> {
        self.transition(id, State::Inactive)
    }

    pub fn untrust(&mut self, id: &str) -> Result<PluginSummary, Error> {
        self.transition(id, State::Revoked)
    }

    fn transition(&mut self, id: &str, next: State) -> Result<PluginSummary, Error> {
        validate_id(id)?;
        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let mut installed = load(&transaction, id)?.ok_or(Error::NotInstalled)?;
        if installed.state == State::Revoked && next != State::Revoked {
            return Err(Error::Revoked);
        }
        transaction.execute(
            "UPDATE plugins SET state = ?2 WHERE id = ?1",
            params![id, next.as_str()],
        )?;
        transaction.commit()?;
        installed.state = next;
        Ok(installed.into_summary())
    }

    /// An installed update stays inactive until it receives explicit activation.
    pub fn update(&mut self, manifest: Manifest) -> Result<PluginSummary, Error> {
        let encoded = encode_manifest(&manifest)?;
        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let previous = load(&transaction, &manifest.id)?.ok_or(Error::NotInstalled)?;
        if previous.state == State::Revoked {
            return Err(Error::Revoked);
        }
        if version(&manifest.version)? <= version(&previous.manifest.version)?
            || manifest.publisher != previous.manifest.publisher
        {
            return Err(Error::InvalidUpdate);
        }
        transaction.execute(
            "UPDATE plugins SET manifest = ?2, state = 'inactive' WHERE id = ?1",
            params![manifest.id, encoded],
        )?;
        transaction.commit()?;
        Ok(InstalledPlugin {
            manifest,
            state: State::Inactive,
        }
        .into_summary())
    }

    pub fn remove(&mut self, id: &str) -> Result<(), Error> {
        validate_id(id)?;
        let deleted = self
            .database
            .execute("DELETE FROM plugins WHERE id = ?1", [id])?;
        if deleted == 0 {
            return Err(Error::NotInstalled);
        }
        Ok(())
    }

    /// Apply a statically compiled transform to explicit caller text. The
    /// transaction orders invocation with revocation across catalog handles.
    pub fn invoke(&mut self, id: &str, text: &str) -> Result<Invocation, Error> {
        validate_id(id)?;
        if text.len() > MAX_TEXT_BYTES {
            return Err(Error::InputTooLarge);
        }
        let transaction = self
            .database
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let installed = load(&transaction, id)?.ok_or(Error::NotInstalled)?;
        match installed.state {
            State::Inactive => return Err(Error::Inactive),
            State::Revoked => return Err(Error::Revoked),
            State::Active => {}
        }
        let manifest = installed.manifest;
        if text.len() > manifest.budgets.input_bytes {
            return Err(Error::InputTooLarge);
        }
        let output = transform(manifest.operation, text);
        let result_bytes = match &output {
            Output::Text { text } => text.len(),
            Output::Statistics { .. } => serde_json::to_vec(&output)
                .map_err(|_| Error::OutputTooLarge)?
                .len(),
        };
        if result_bytes > manifest.budgets.output_bytes {
            return Err(Error::OutputTooLarge);
        }
        transaction.commit()?;
        Ok(Invocation {
            id: manifest.id,
            version: manifest.version,
            output,
        })
    }
}

fn encode_manifest(manifest: &Manifest) -> Result<String, Error> {
    manifest.validate()?;
    let encoded = serde_json::to_string(manifest).map_err(|_| Error::InvalidManifest)?;
    if encoded.len() > MAX_MANIFEST_BYTES {
        return Err(Error::ManifestTooLarge);
    }
    Ok(encoded)
}

fn load(database: &Connection, id: &str) -> Result<Option<InstalledPlugin>, Error> {
    let row: Option<(String, String)> = database
        .query_row(
            "SELECT manifest, state FROM plugins WHERE id = ?1",
            [id],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()?;
    row.map(|(manifest, state)| decode_record(id, &manifest, &state))
        .transpose()
}

fn decode_record(id: &str, manifest: &str, state: &str) -> Result<InstalledPlugin, Error> {
    let manifest = Manifest::from_json(manifest.as_bytes())?;
    if id != manifest.id {
        return Err(Error::StorageVersion);
    }
    Ok(InstalledPlugin {
        manifest,
        state: State::parse(state)?,
    })
}

fn transform(operation: Operation, text: &str) -> Output {
    match operation {
        Operation::NormalizeWhitespace => {
            let mut words = text.split_whitespace();
            let mut normalized = String::with_capacity(text.len());
            if let Some(first) = words.next() {
                normalized.push_str(first);
                for word in words {
                    normalized.push(' ');
                    normalized.push_str(word);
                }
            }
            Output::Text { text: normalized }
        }
        Operation::WordCount => Output::Statistics {
            words: text.split_whitespace().count(),
            lines: text.lines().count(),
            bytes: text.len(),
        },
    }
}
