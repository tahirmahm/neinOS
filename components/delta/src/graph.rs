use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};

pub const MAX_VALUE_BYTES: usize = 64 * 1024;
const MAX_NODES: usize = 128;
const MAX_SOURCES: usize = 64;
const SOURCE_READ: &str = "source.read";
const MODEL_REASON: &str = "model.reason";
pub(crate) const ARTIFACT_CREATE: &str = "artifact.create";

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("invalid intent: {0}")]
    Invalid(&'static str),
    #[error("intent or node not found")]
    NotFound,
    #[error("intent is paused")]
    Paused,
    #[error("intent is revoked")]
    Revoked,
    #[error("permission rejected: {0}")]
    Denied(String),
    #[error("source is missing, uncertain or expired: {0}")]
    Unavailable(String),
    #[error("source changed during execution: {0}")]
    SourceChanged(String),
    #[error("permission epoch changed")]
    EpochChanged,
    #[error("intent or run was superseded")]
    Superseded,
    #[error("effect destination already exists or is reserved")]
    Conflict,
    #[error("effect was rejected because broker observations or permissions changed")]
    StaleEffect,
    #[error("effect outcome requires review")]
    Uncertain,
    #[error("budget exceeded: {0}")]
    Budget(&'static str),
    #[error("deterministic verification failed at {0}")]
    Verification(String),
    #[error("reasoner rejected the request")]
    Reasoner,
    #[error("runtime storage error: {0}")]
    Sqlite(#[from] rusqlite::Error),
    #[error("runtime record error: {0}")]
    Json(#[from] serde_json::Error),
    #[error("runtime I/O error: {0}")]
    Io(#[from] std::io::Error),
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Budget {
    pub max_model_calls: u32,
    pub max_model_input_bytes: usize,
    pub max_model_output_bytes: usize,
    pub max_run_ms: u64,
}

impl Default for Budget {
    fn default() -> Self {
        Self {
            max_model_calls: 8,
            max_model_input_bytes: 32 * 1024,
            max_model_output_bytes: 8 * 1024,
            max_run_ms: 60_000,
        }
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Intent {
    pub id: String,
    pub scope: String,
    pub objective: String,
    pub constraints: Vec<String>,
    pub authorized_sources: Vec<String>,
    pub required_capabilities: Vec<String>,
    pub update_triggers: Vec<String>,
    pub budget: Budget,
    pub nodes: Vec<Node>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Node {
    pub id: String,
    pub dependencies: Vec<String>,
    pub operation: Operation,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Operation {
    Source {
        name: String,
        allow_missing: bool,
    },
    Literal {
        text: String,
    },
    NormalizeWhitespace,
    SumIntegers,
    VerifyAtMost {
        maximum: i64,
    },
    Concat {
        separator: String,
    },
    Reason {
        template_version: String,
        instruction: String,
    },
    /// Publishable content is the first dependency. Additional dependencies must be verification nodes.
    Artifact,
}

impl Intent {
    pub(crate) fn validate(&self) -> Result<(), Error> {
        if !valid_id(&self.id)
            || !valid_id(&self.scope)
            || !bounded_text(&self.objective, 4096)
            || self.constraints.len() > 16
            || self
                .constraints
                .iter()
                .any(|text| !bounded_text(text, 1024))
            || self.update_triggers.len() > 16
            || self
                .update_triggers
                .iter()
                .any(|text| !bounded_text(text, 128))
            || self.authorized_sources.len() > MAX_SOURCES
            || self.nodes.is_empty()
            || self.nodes.len() > MAX_NODES
        {
            return Err(Error::Invalid("invalid fields or graph size"));
        }
        let budget = &self.budget;
        if budget.max_model_calls > 16
            || !(1..=MAX_VALUE_BYTES).contains(&budget.max_model_input_bytes)
            || !(1..=MAX_VALUE_BYTES).contains(&budget.max_model_output_bytes)
            || !(1..=120_000).contains(&budget.max_run_ms)
        {
            return Err(Error::Invalid("invalid budget"));
        }
        let sources: BTreeSet<_> = self.authorized_sources.iter().collect();
        if sources.len() != self.authorized_sources.len()
            || sources.iter().any(|source| !valid_id(source))
        {
            return Err(Error::Invalid("invalid authorized sources"));
        }
        let capabilities: BTreeSet<_> = self
            .required_capabilities
            .iter()
            .map(String::as_str)
            .collect();
        if capabilities.len() != self.required_capabilities.len()
            || capabilities
                .iter()
                .any(|cap| !matches!(*cap, SOURCE_READ | MODEL_REASON | ARTIFACT_CREATE))
        {
            return Err(Error::Invalid("unknown or duplicate capability"));
        }

        let mut seen: BTreeMap<&str, &Operation> = BTreeMap::new();
        let mut needed = BTreeSet::new();
        for node in &self.nodes {
            if !valid_id(&node.id) || seen.contains_key(node.id.as_str()) {
                return Err(Error::Invalid("invalid or duplicate node id"));
            }
            let deps: BTreeSet<_> = node.dependencies.iter().map(String::as_str).collect();
            if deps.len() != node.dependencies.len()
                || deps.len() > 32
                || deps.iter().any(|id| !seen.contains_key(id))
            {
                return Err(Error::Invalid(
                    "dependencies must be distinct earlier nodes",
                ));
            }
            let count = deps.len();
            match &node.operation {
                Operation::Source { name, .. } if count == 0 && sources.contains(name) => {
                    needed.insert(SOURCE_READ);
                }
                Operation::Literal { text } if count == 0 && text.len() <= MAX_VALUE_BYTES => {}
                Operation::NormalizeWhitespace | Operation::VerifyAtMost { .. } if count == 1 => {}
                Operation::SumIntegers if count > 0 => {}
                Operation::Concat { separator } if count > 0 && separator.len() <= 128 => {}
                Operation::Reason {
                    template_version,
                    instruction,
                } if count > 0
                    && valid_id(template_version)
                    && bounded_text(instruction, 4096)
                    && budget.max_model_calls > 0 =>
                {
                    needed.insert(MODEL_REASON);
                }
                Operation::Artifact
                    if count > 0
                        && node.dependencies[1..].iter().all(|id| {
                            matches!(seen.get(id.as_str()), Some(Operation::VerifyAtMost { .. }))
                        }) =>
                {
                    needed.insert(ARTIFACT_CREATE);
                }
                _ => return Err(Error::Invalid("operation or dependency arity is invalid")),
            }
            seen.insert(&node.id, &node.operation);
        }
        if needed != capabilities {
            return Err(Error::Invalid("capabilities do not match graph operations"));
        }
        Ok(())
    }
}

pub(crate) fn valid_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 160
        && id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_' | b'.' | b'/'))
        && id
            .split('/')
            .all(|segment| !matches!(segment, "" | "." | ".."))
}

fn bounded_text(text: &str, max: usize) -> bool {
    !text.trim().is_empty() && text.len() <= max
}

pub(crate) fn valid_destination(path: &str) -> bool {
    !path.is_empty()
        && path.len() <= 240
        && !path
            .chars()
            .any(|character| character.is_control() || character == '\\')
        && path.split('/').all(|part| !matches!(part, "" | "." | ".."))
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum ObservationValue {
    Available { text: String },
    Missing,
    Uncertain,
}

/// A named source snapshot supplied by a trusted, scope-aware adapter.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Observation {
    pub identity: String,
    pub revision: String,
    pub observed_ms: u64,
    pub expires_ms: Option<u64>,
    pub value: ObservationValue,
}

impl Observation {
    pub fn available(identity: String, revision: String, text: String) -> Self {
        Self {
            identity,
            revision,
            observed_ms: unix_ms(),
            expires_ms: None,
            value: ObservationValue::Available { text },
        }
    }

    pub(crate) fn verify(&self, name: &str) -> Result<ObservationStamp, Error> {
        if !bounded_text(&self.identity, 256)
            || !bounded_text(&self.revision, 256)
            || self.observed_ms > unix_ms()
            || self
                .expires_ms
                .is_some_and(|expiry| expiry < unix_ms() || expiry < self.observed_ms)
        {
            return Err(Error::Unavailable(name.to_owned()));
        }
        let digest = match &self.value {
            ObservationValue::Available { text } if text.len() <= MAX_VALUE_BYTES => {
                Some(sha256(text.as_bytes()))
            }
            ObservationValue::Missing => None,
            ObservationValue::Available { .. } => return Err(Error::Budget("observation size")),
            ObservationValue::Uncertain => return Err(Error::Unavailable(name.to_owned())),
        };
        Ok(ObservationStamp {
            identity: self.identity.clone(),
            revision: self.revision.clone(),
            expires_ms: self.expires_ms,
            digest,
        })
    }

    pub(crate) fn bytes(&self) -> usize {
        match &self.value {
            ObservationValue::Available { text } => text.len(),
            ObservationValue::Missing | ObservationValue::Uncertain => 0,
        }
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub struct ObservationStamp {
    pub identity: String,
    pub revision: String,
    pub expires_ms: Option<u64>,
    /// None denotes a confirmed missing source.
    pub digest: Option<String>,
}

pub fn unix_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis()
        .min(u128::from(u64::MAX)) as u64
}

pub fn sha256(bytes: &[u8]) -> String {
    let digest = ring::digest::digest(&ring::digest::SHA256, bytes);
    let mut hex = String::with_capacity(64);
    for byte in digest.as_ref() {
        write!(hex, "{byte:02x}").expect("writing to a String succeeds");
    }
    hex
}

pub struct ReasonRequest<'a> {
    pub objective: &'a str,
    pub constraints: &'a [String],
    pub instruction: &'a str,
    pub template_version: &'a str,
    pub inputs: &'a [String],
    pub max_output_bytes: usize,
    pub deadline: Instant,
}

#[derive(Clone, Debug)]
pub struct ReasonResult {
    pub text: String,
    /// Report from the actual backend when it provides these values.
    pub input_tokens: Option<u64>,
    pub output_tokens: Option<u64>,
}

/// Integrations supply a trusted identity for the exact provider/model configuration.
/// Implementations must enforce the deadline for calls and limit received bytes.
pub trait Reasoner {
    fn identity(&self) -> &str;
    fn evaluate(&mut self, request: ReasonRequest<'_>) -> Result<ReasonResult, Error>;
}

pub struct NoReasoner;

impl Reasoner for NoReasoner {
    fn identity(&self) -> &str {
        "disabled"
    }
    fn evaluate(&mut self, _: ReasonRequest<'_>) -> Result<ReasonResult, Error> {
        Err(Error::Reasoner)
    }
}

/// Caller-owned authorization and observation boundary for trusted local execution.
/// A broker must independently revalidate the effect's scope, permissions and
/// observed versions at publication. It must not replace an existing destination.
pub trait Environment {
    fn authorize(&mut self, scope: &str, capability: &str) -> Result<(), Error>;
    fn permission_epoch(&mut self, scope: &str) -> Result<u64, Error>;
    fn evaluation_version(&self) -> &str;
    fn observe(&mut self, scope: &str, source: &str) -> Result<Observation, Error>;
    fn create_new(&mut self, request: EffectRequest<'_>) -> Result<(), EffectError>;
}

pub struct EffectRequest<'a> {
    pub scope: &'a str,
    pub destination: &'a str,
    pub content: &'a [u8],
    pub digest: &'a str,
    pub permission_epoch: u64,
    pub observations: &'a BTreeMap<String, ObservationStamp>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EffectError {
    Denied,
    Stale,
    Conflict,
    /// The broker cannot prove whether publication occurred.
    Uncertain,
}

pub(crate) fn capabilities(
    intent: &Intent,
    env: &mut impl Environment,
    include_artifact: bool,
) -> Result<(), Error> {
    for capability in &intent.required_capabilities {
        if capability != ARTIFACT_CREATE || include_artifact {
            env.authorize(&intent.scope, capability)?;
        }
    }
    Ok(())
}
