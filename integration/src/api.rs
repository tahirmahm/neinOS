use neinos_core::CapabilityDescriptor;
use serde_json::{json, Value};

pub fn describe(
    id: &str,
    input_properties: Value,
    required: &[&str],
    output_properties: Value,
    permissions: &[&str],
) -> CapabilityDescriptor {
    CapabilityDescriptor {
        id: id.into(),
        version: 1,
        input_schema: json!({
            "type": "object",
            "properties": input_properties,
            "required": required,
            "additionalProperties": false,
        }),
        output_schema: json!({ "type": "object", "properties": output_properties }),
        permissions: ["local.same_uid"]
            .into_iter()
            .chain(permissions.iter().copied())
            .map(str::to_owned)
            .collect(),
    }
}
