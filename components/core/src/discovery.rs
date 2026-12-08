use crate::events::{DEFAULT_PAGE, MAX_PAGE, MAX_WAIT_MS};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

pub(crate) const BUILT_INS: &[&str] = &[
    "capability.describe",
    "capability.list",
    "events.query",
    "system.health",
    "system.ping",
];

/// Version and permission requirements of one canonical, registered method.
/// The handler and its broker enforce permissions independently of metadata.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CapabilityDescriptor {
    pub id: String,
    pub version: u16,
    pub input_schema: Value,
    pub output_schema: Value,
    pub permissions: Vec<String>,
}

impl CapabilityDescriptor {
    pub(crate) fn validate(&self) -> Result<(), &'static str> {
        if self.version == 0
            || self.permissions.len() > 16
            || self.permissions.iter().any(|permission| {
                permission.is_empty()
                    || permission.len() > 128
                    || !permission.bytes().all(|byte| {
                        byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b':' | b'-')
                    })
            })
            || [&self.input_schema, &self.output_schema]
                .iter()
                .any(|schema| !schema.is_object() || schema.to_string().len() > 8192)
            || self.input_schema.get("type").and_then(Value::as_str) != Some("object")
        {
            return Err("invalid capability descriptor");
        }
        Ok(())
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct DescribeParams {
    pub(crate) method: String,
}

fn object(properties: Value, required: &[&str]) -> Value {
    json!({
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": false,
    })
}

pub(crate) fn builtin_descriptor(method: &str) -> Option<CapabilityDescriptor> {
    let empty = || object(json!({}), &[]);
    let status = || json!({"const": "ok"});
    let count = || json!({"type": "integer", "minimum": 0});
    let (input_schema, output_schema) = match method {
        "system.ping" => (empty(), object(json!({"status": status()}), &["status"])),
        "capability.list" => (
            empty(),
            object(
                json!({"methods": {"type": "array", "items": {"type": "string"}}}),
                &["methods"],
            ),
        ),
        "capability.describe" => (
            object(
                json!({"method": {"type": "string", "maxLength": 128}}),
                &["method"],
            ),
            object(
                json!({
                    "id": {"type": "string"},
                    "version": {"type": "integer", "minimum": 1},
                    "input_schema": {"type": "object"},
                    "output_schema": {"type": "object"},
                    "permissions": {"type": "array", "items": {"type": "string"}},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "audit": {"enum": ["dispatch_metadata", "none"]},
                }),
                &[
                    "id",
                    "version",
                    "input_schema",
                    "output_schema",
                    "permissions",
                    "aliases",
                    "audit",
                ],
            ),
        ),
        "system.health" => (
            empty(),
            object(
                json!({
                    "status": status(),
                    "protocol_version": {"const": 1},
                    "capabilities": count(),
                    "events_recorded": count(),
                    "events_retained": count(),
                }),
                &[
                    "status",
                    "protocol_version",
                    "capabilities",
                    "events_recorded",
                    "events_retained",
                ],
            ),
        ),
        "events.query" => (
            object(
                json!({
                    "after": {"type": "integer", "minimum": 0, "default": 0},
                    "limit": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE, "default": DEFAULT_PAGE},
                    "wait_ms": {"type": "integer", "minimum": 0, "maximum": MAX_WAIT_MS, "default": 0},
                }),
                &[],
            ),
            object(
                json!({
                    "events": {
                        "type": "array", "maxItems": MAX_PAGE, "items": object(json!({
                            "sequence": {"type": "integer", "minimum": 1},
                            "topic": {"type": "string"},
                            "outcome": {"enum": ["succeeded", "rejected", "interrupted"]},
                        }), &["sequence", "topic"]),
                    },
                    "next_after": count(),
                    "latest": count(),
                    "missed": {"type": "boolean"},
                    "cursor_ahead": {"type": "boolean"},
                }),
                &["events", "next_after", "latest", "missed", "cursor_ahead"],
            ),
        ),
        _ => return None,
    };
    Some(CapabilityDescriptor {
        id: method.to_owned(),
        version: 1,
        input_schema,
        output_schema,
        permissions: vec!["local.same_uid".to_owned()],
    })
}

pub(crate) fn is_audited(method: &str) -> bool {
    !matches!(method, "events.query" | "system.health")
}
