use crate::Error;
use serde::{Deserialize, Serialize};

pub const API_VERSION: u16 = 1;
pub const MANIFEST_VERSION: u16 = 1;
pub const MAX_TEXT_BYTES: usize = 8192;
pub const MAX_MANIFEST_BYTES: usize = 4096;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub manifest_version: u16,
    pub api_version: u16,
    pub id: String,
    pub version: String,
    pub publisher: String,
    pub provenance: String,
    pub role: Role,
    pub operation: Operation,
    pub requested_capabilities: Vec<Capability>,
    pub budgets: Budgets,
    pub lifecycle: Lifecycle,
    pub dependencies: Vec<String>,
    pub filesystem_scopes: Vec<String>,
    pub network_scopes: Vec<String>,
    pub credentials: Vec<String>,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Role {
    Document,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Operation {
    NormalizeWhitespace,
    WordCount,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Capability {
    CallerText,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Lifecycle {
    Manual,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Budgets {
    pub input_bytes: usize,
    pub output_bytes: usize,
}

impl Manifest {
    pub fn from_json(bytes: &[u8]) -> Result<Self, Error> {
        if bytes.len() > MAX_MANIFEST_BYTES {
            return Err(Error::ManifestTooLarge);
        }
        let manifest: Self = serde_json::from_slice(bytes).map_err(|_| Error::InvalidManifest)?;
        manifest.validate()?;
        Ok(manifest)
    }

    pub fn validate(&self) -> Result<(), Error> {
        if self.manifest_version != MANIFEST_VERSION || self.api_version != API_VERSION {
            return Err(Error::Incompatible);
        }
        validate_id(&self.id)?;
        version(&self.version)?;
        if !label(&self.publisher, 96) || !label(&self.provenance, 240) {
            return Err(Error::InvalidManifest);
        }
        if self.requested_capabilities.as_slice() != [Capability::CallerText]
            || !self.dependencies.is_empty()
            || !self.filesystem_scopes.is_empty()
            || !self.network_scopes.is_empty()
            || !self.credentials.is_empty()
        {
            return Err(Error::UnsupportedScope);
        }
        if !(1..=MAX_TEXT_BYTES).contains(&self.budgets.input_bytes)
            || !(1..=MAX_TEXT_BYTES).contains(&self.budgets.output_bytes)
        {
            return Err(Error::InvalidManifest);
        }
        Ok(())
    }
}

fn label(value: &str, max_bytes: usize) -> bool {
    !value.trim().is_empty() && value.len() <= max_bytes && !value.chars().any(char::is_control)
}

pub(crate) fn validate_id(id: &str) -> Result<(), Error> {
    let valid = id.len() <= 96
        && id.split('.').count() >= 3
        && id.split('.').all(|segment| {
            segment.starts_with(|first: char| first.is_ascii_lowercase())
                && !segment.ends_with('-')
                && segment
                    .bytes()
                    .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
        });
    if valid {
        Ok(())
    } else {
        Err(Error::InvalidId)
    }
}

pub(crate) fn version(text: &str) -> Result<[u32; 3], Error> {
    if text.len() > 32 {
        return Err(Error::InvalidManifest);
    }
    let mut parts = text.split('.');
    let mut version = [0; 3];
    for number in &mut version {
        let part = parts.next().ok_or(Error::InvalidManifest)?;
        if part.is_empty()
            || (part.len() > 1 && part.starts_with('0'))
            || !part.bytes().all(|byte| byte.is_ascii_digit())
        {
            return Err(Error::InvalidManifest);
        }
        *number = part.parse().map_err(|_| Error::InvalidManifest)?;
    }
    if parts.next().is_some() {
        return Err(Error::InvalidManifest);
    }
    Ok(version)
}
