//! Method authorization for the neinOS alpha daemon.

mod broker;
pub use broker::{Approval, Capability, Grant, PermissionBroker, Permit, SubjectKind, WriteEffect};

use std::{error::Error, fmt};

/// Trusted dispatch provenance assigned by the server.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Origin {
    /// A client admitted to the authenticated same-user IPC socket.
    LocalUser,
    /// A deterministic step executed by the scheduler.
    Workflow,
    /// Model-generated content has no capability authority.
    Model,
}

/// A capability is unavailable to the dispatch origin.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Denied;

impl fmt::Display for Denied {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("capability denied")
    }
}

impl Error for Denied {}

/// Enforce the method allowlist before each dispatch, including workflow replay.
///
/// The caller assigns the origin and separately validates the typed arguments
/// and operation-specific scopes.
pub fn authorize(origin: Origin, method: &str) -> Result<(), Denied> {
    match (origin, method) {
        (Origin::LocalUser | Origin::Workflow, "system.ping" | "memory.search")
        | (
            Origin::LocalUser,
            "capability.list" | "app.launch" | "inference.ask" | "workflow.submit"
            | "workflow.status" | "workflow.cancel" | "workflow.replay" | "agents.start"
            | "agents.list" | "agents.status" | "agents.cancel" | "agents.approve"
            | "permissions.revoke" | "memory.refresh" | "memory.semantic" | "files.read"
            | "intents.save" | "intents.inspect" | "intents.repair" | "intents.prepare"
            | "intents.approve" | "intents.set_status" | "plugins.install" | "plugins.list"
            | "plugins.invoke" | "plugins.remove" | "plugins.update" | "plugins.activate"
            | "plugins.suspend" | "plugins.revoke",
        ) => Ok(()),
        _ => Err(Denied),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checks_each_declared_method_against_each_origin() {
        for method in ["system.ping", "memory.search"] {
            assert_eq!(authorize(Origin::LocalUser, method), Ok(()));
            assert_eq!(authorize(Origin::Workflow, method), Ok(()));
            assert_eq!(authorize(Origin::Model, method), Err(Denied));
        }
        for method in [
            "capability.list",
            "app.launch",
            "inference.ask",
            "workflow.submit",
            "workflow.status",
            "workflow.cancel",
            "workflow.replay",
            "agents.start",
            "agents.list",
            "agents.status",
            "agents.cancel",
            "agents.approve",
            "permissions.revoke",
            "memory.refresh",
            "memory.semantic",
            "files.read",
            "intents.save",
            "intents.inspect",
            "intents.repair",
            "intents.prepare",
            "intents.approve",
            "intents.set_status",
            "plugins.install",
            "plugins.list",
            "plugins.invoke",
            "plugins.remove",
            "plugins.update",
            "plugins.activate",
            "plugins.suspend",
            "plugins.revoke",
        ] {
            assert_eq!(authorize(Origin::LocalUser, method), Ok(()));
            assert_eq!(authorize(Origin::Workflow, method), Err(Denied));
            assert_eq!(authorize(Origin::Model, method), Err(Denied));
        }
    }

    #[test]
    fn denies_undeclared_or_noncanonical_methods() {
        for method in [
            "",
            "app.launch ",
            "App.Launch",
            "memory.search.more",
            "memory.search\0",
            "shell.exec",
            "network.fetch",
            "filesystem.write",
            "browser.control",
        ] {
            for origin in [Origin::LocalUser, Origin::Workflow, Origin::Model] {
                assert_eq!(authorize(origin, method), Err(Denied));
            }
        }
    }
}
