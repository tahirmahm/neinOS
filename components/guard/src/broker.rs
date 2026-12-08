use crate::{Denied, Origin};
use std::collections::BTreeMap;
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::{Duration, Instant};

const MAX_GRANTS: usize = 256;
const MAX_APPROVALS: usize = 256;
const MAX_SCOPE_BYTES: usize = 1024;
const MAX_PATH_BYTES: usize = 4096;
const MAX_APPROVAL_TTL: Duration = Duration::from_secs(300);

/// Identity class assigned when the server creates a subject.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SubjectKind {
    Agent,
    Plugin,
}

/// Scoped operations supported by the permission broker.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Capability {
    ReadDocument,
    CreateArtifact,
}

/// Exact parameters of an artifact effect. The broker binds the checked digest
/// to the approved relative destination. Supply the digest of the bytes that
/// will actually be committed under the resulting permit.
pub struct WriteEffect<'a> {
    pub scope: &'a str,
    pub relative_path: &'a str,
    pub digest: [u8; 32],
}

/// Opaque server-owned subject identity and permission epoch.
#[derive(Clone)]
pub struct Grant {
    broker: Arc<()>,
    id: u64,
    epoch: u64,
    kind: SubjectKind,
}

impl Grant {
    pub fn kind(&self) -> SubjectKind {
        self.kind
    }
}

/// Opaque server-owned approval. Copies retain the same one-shot identity.
#[derive(Clone)]
pub struct Approval {
    broker: Arc<()>,
    id: u64,
    epoch: u64,
}

/// Holds permission stable until a synchronous scoped operation finishes.
/// Release before any further calls into this broker.
#[must_use = "hold the permit through the scoped operation"]
pub struct Permit<'a> {
    _state: MutexGuard<'a, State>,
}

struct Policy {
    scope: String,
    capabilities: Vec<Capability>,
}

struct ApprovedEffect {
    subject: u64,
    scope: String,
    path: String,
    digest: [u8; 32],
    expires: Instant,
}

#[derive(Default)]
struct State {
    epoch: u64,
    sequence: u64,
    grants: BTreeMap<u64, Policy>,
    approvals: BTreeMap<u64, ApprovedEffect>,
}

impl State {
    fn next_id(&mut self) -> Result<u64, Denied> {
        self.sequence = self.sequence.checked_add(1).ok_or(Denied)?;
        Ok(self.sequence)
    }
}

/// In-process policy storage. Grants and approvals are invalidated on restart.
/// Keep this instance and its handles inside the trusted daemon.
#[derive(Default)]
pub struct PermissionBroker {
    brand: Arc<()>,
    state: Mutex<State>,
}

impl PermissionBroker {
    pub fn new() -> Self {
        Self::default()
    }

    /// Issue rights from server-validated policy following a trusted user request.
    pub fn issue(
        &self,
        origin: Origin,
        kind: SubjectKind,
        scope: &str,
        capabilities: &[Capability],
    ) -> Result<Grant, Denied> {
        require_local(origin)?;
        if !valid_scope(scope) || capabilities.is_empty() || capabilities.len() > 2 {
            return Err(Denied);
        }
        let mut state = self.lock()?;
        if state.grants.len() == MAX_GRANTS {
            return Err(Denied);
        }
        let id = state.next_id()?;
        state.grants.insert(
            id,
            Policy {
                scope: scope.to_owned(),
                capabilities: capabilities.to_vec(),
            },
        );
        Ok(Grant {
            broker: Arc::clone(&self.brand),
            id,
            epoch: state.epoch,
            kind,
        })
    }

    /// Authorize a read. Artifact commits require a separate exact approval
    /// and can only obtain a permit through [Self::consume].
    pub fn check(
        &self,
        grant: &Grant,
        scope: &str,
        capability: Capability,
    ) -> Result<Permit<'_>, Denied> {
        if capability != Capability::ReadDocument {
            return Err(Denied);
        }
        let state = self.lock()?;
        self.require(&state, grant, scope, capability)?;
        Ok(Permit { _state: state })
    }

    /// Authorize one exact effect for a short time from a trusted confirmation.
    pub fn approve(
        &self,
        origin: Origin,
        grant: &Grant,
        effect: &WriteEffect<'_>,
        ttl: Duration,
    ) -> Result<Approval, Denied> {
        require_local(origin)?;
        if ttl.is_zero() || ttl > MAX_APPROVAL_TTL || !valid_path(effect.relative_path) {
            return Err(Denied);
        }
        let mut state = self.lock()?;
        self.require(&state, grant, effect.scope, Capability::CreateArtifact)?;
        let now = Instant::now();
        state.approvals.retain(|_, entry| entry.expires > now);
        if state.approvals.len() == MAX_APPROVALS {
            return Err(Denied);
        }
        let id = state.next_id()?;
        state.approvals.insert(
            id,
            ApprovedEffect {
                subject: grant.id,
                scope: effect.scope.to_owned(),
                path: effect.relative_path.to_owned(),
                digest: effect.digest,
                expires: now.checked_add(ttl).ok_or(Denied)?,
            },
        );
        Ok(Approval {
            broker: Arc::clone(&self.brand),
            id,
            epoch: state.epoch,
        })
    }

    /// Atomically consume an exact approval while rechecking current policy.
    /// Keep the returned permit through the effect transaction. Any retry must
    /// obtain fresh confirmation, including after an effect fails or is interrupted.
    pub fn consume(
        &self,
        grant: &Grant,
        approval: &Approval,
        effect: &WriteEffect<'_>,
    ) -> Result<Permit<'_>, Denied> {
        let mut state = self.lock()?;
        self.require(&state, grant, effect.scope, Capability::CreateArtifact)?;
        if !Arc::ptr_eq(&self.brand, &approval.broker) || approval.epoch != state.epoch {
            return Err(Denied);
        }
        let entry = state.approvals.get(&approval.id).ok_or(Denied)?;
        if entry.subject != grant.id
            || entry.scope != effect.scope
            || entry.path != effect.relative_path
            || entry.digest != effect.digest
            || entry.expires <= Instant::now()
        {
            return Err(Denied);
        }
        state.approvals.remove(&approval.id);
        Ok(Permit { _state: state })
    }

    /// Remove one subject and invalidate all its approvals.
    pub fn revoke(&self, origin: Origin, grant: &Grant) -> Result<(), Denied> {
        require_local(origin)?;
        let mut state = self.lock()?;
        self.policy(&state, grant)?;
        state.grants.remove(&grant.id);
        state.approvals.retain(|_, entry| entry.subject != grant.id);
        Ok(())
    }

    /// Invalidate every existing subject and approval after a policy change.
    pub fn rotate_epoch(&self, origin: Origin) -> Result<(), Denied> {
        require_local(origin)?;
        let mut state = self.lock()?;
        state.epoch = state.epoch.checked_add(1).ok_or(Denied)?;
        state.grants.clear();
        state.approvals.clear();
        Ok(())
    }

    fn lock(&self) -> Result<MutexGuard<'_, State>, Denied> {
        self.state.lock().map_err(|_| Denied)
    }

    fn policy<'a>(&self, state: &'a State, grant: &Grant) -> Result<&'a Policy, Denied> {
        if !Arc::ptr_eq(&self.brand, &grant.broker) || grant.epoch != state.epoch {
            return Err(Denied);
        }
        state.grants.get(&grant.id).ok_or(Denied)
    }

    fn require(
        &self,
        state: &State,
        grant: &Grant,
        scope: &str,
        capability: Capability,
    ) -> Result<(), Denied> {
        let policy = self.policy(state, grant)?;
        if policy.scope == scope && policy.capabilities.contains(&capability) {
            Ok(())
        } else {
            Err(Denied)
        }
    }
}

fn require_local(origin: Origin) -> Result<(), Denied> {
    if origin == Origin::LocalUser {
        Ok(())
    } else {
        Err(Denied)
    }
}

fn valid_scope(scope: &str) -> bool {
    !scope.is_empty() && scope.len() <= MAX_SCOPE_BYTES && !scope.chars().any(char::is_control)
}

fn valid_path(path: &str) -> bool {
    path.len() <= MAX_PATH_BYTES
        && !path.contains('\\')
        && !path.chars().any(char::is_control)
        && path.split('/').all(|part| !matches!(part, "" | "." | ".."))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{Barrier, TryLockError};

    const TTL: Duration = Duration::from_secs(30);
    const RIGHTS: &[Capability] = &[Capability::ReadDocument, Capability::CreateArtifact];

    fn grant(broker: &PermissionBroker, kind: SubjectKind, rights: &[Capability]) -> Grant {
        broker
            .issue(Origin::LocalUser, kind, "project", rights)
            .unwrap()
    }

    fn effect() -> WriteEffect<'static> {
        WriteEffect {
            scope: "project",
            relative_path: "out/report.txt",
            digest: [1; 32],
        }
    }

    #[test]
    fn only_trusted_origin_issues_confirms_or_revokes() {
        let broker = PermissionBroker::new();
        let agent = grant(&broker, SubjectKind::Agent, RIGHTS);
        for origin in [Origin::Workflow, Origin::Model] {
            assert!(broker
                .issue(origin, SubjectKind::Agent, "project", RIGHTS)
                .is_err());
            assert!(broker.approve(origin, &agent, &effect(), TTL).is_err());
            assert_eq!(broker.revoke(origin, &agent), Err(Denied));
            assert_eq!(broker.rotate_epoch(origin), Err(Denied));
        }
        assert!(broker
            .check(&agent, "project", Capability::ReadDocument)
            .is_ok());
    }

    #[test]
    fn grants_do_not_cross_brokers_scopes_or_capabilities() {
        let broker = PermissionBroker::new();
        let other = PermissionBroker::new();
        let agent = grant(&broker, SubjectKind::Agent, RIGHTS);
        let plugin = grant(&other, SubjectKind::Plugin, &[Capability::ReadDocument]);
        assert_eq!(plugin.kind(), SubjectKind::Plugin);
        assert!(other
            .check(&agent, "project", Capability::ReadDocument)
            .is_err());
        assert!(broker
            .check(&agent, "other", Capability::ReadDocument)
            .is_err());
        assert!(broker
            .check(&agent, "project", Capability::CreateArtifact)
            .is_err());
        assert!(other
            .approve(Origin::LocalUser, &plugin, &effect(), TTL)
            .is_err());
    }

    #[test]
    fn write_approval_is_bound_to_subject_scope_destination_and_digest() {
        let broker = PermissionBroker::new();
        let agent = grant(&broker, SubjectKind::Agent, RIGHTS);
        let plugin = grant(&broker, SubjectKind::Plugin, RIGHTS);
        let original = effect();
        let approval = broker
            .approve(Origin::LocalUser, &agent, &original, TTL)
            .unwrap();
        assert!(broker.consume(&plugin, &approval, &original).is_err());
        for request in [
            WriteEffect {
                scope: "other",
                ..effect()
            },
            WriteEffect {
                relative_path: "out/other.txt",
                ..effect()
            },
            WriteEffect {
                digest: [2; 32],
                ..effect()
            },
        ] {
            assert!(broker.consume(&agent, &approval, &request).is_err());
        }
        let other_broker = PermissionBroker::new();
        let other_agent = grant(&other_broker, SubjectKind::Agent, RIGHTS);
        let other_approval = other_broker
            .approve(Origin::LocalUser, &other_agent, &original, TTL)
            .unwrap();
        assert!(broker.consume(&agent, &other_approval, &original).is_err());
        let permit = broker.consume(&agent, &approval, &original).unwrap();
        assert!(matches!(
            broker.state.try_lock(),
            Err(TryLockError::WouldBlock)
        ));
        drop(permit);
        assert!(broker.consume(&agent, &approval, &original).is_err());
    }

    #[test]
    fn malformed_stale_and_expired_approvals_fail_closed() {
        let broker = PermissionBroker::new();
        let agent = grant(&broker, SubjectKind::Agent, RIGHTS);
        for path in [
            "",
            "/",
            "../other",
            "out//report",
            "out/./report",
            "out/\0bad",
            "out\\bad",
        ] {
            let request = WriteEffect {
                relative_path: path,
                ..effect()
            };
            assert!(broker
                .approve(Origin::LocalUser, &agent, &request, TTL)
                .is_err());
        }
        assert!(broker
            .approve(Origin::LocalUser, &agent, &effect(), Duration::ZERO)
            .is_err());
        assert!(broker
            .approve(
                Origin::LocalUser,
                &agent,
                &effect(),
                Duration::from_secs(301)
            )
            .is_err());

        let approval = broker
            .approve(Origin::LocalUser, &agent, &effect(), TTL)
            .unwrap();
        broker
            .lock()
            .unwrap()
            .approvals
            .get_mut(&approval.id)
            .unwrap()
            .expires = Instant::now();
        assert!(broker.consume(&agent, &approval, &effect()).is_err());
        let approval = broker
            .approve(Origin::LocalUser, &agent, &effect(), TTL)
            .unwrap();
        broker.rotate_epoch(Origin::LocalUser).unwrap();
        assert!(broker
            .check(&agent, "project", Capability::ReadDocument)
            .is_err());
        assert!(broker.consume(&agent, &approval, &effect()).is_err());
        let replacement = grant(&broker, SubjectKind::Agent, RIGHTS);
        assert!(broker.consume(&replacement, &approval, &effect()).is_err());
    }

    #[test]
    fn revocation_invalidates_approvals_and_leaves_other_subjects_active() {
        let broker = PermissionBroker::new();
        let agent = grant(&broker, SubjectKind::Agent, RIGHTS);
        let plugin = grant(&broker, SubjectKind::Plugin, RIGHTS);
        let approval = broker
            .approve(Origin::LocalUser, &agent, &effect(), TTL)
            .unwrap();
        broker.revoke(Origin::LocalUser, &agent).unwrap();
        assert!(broker.consume(&agent, &approval, &effect()).is_err());
        assert!(broker
            .approve(Origin::LocalUser, &agent, &effect(), TTL)
            .is_err());
        assert!(broker
            .check(&agent, "project", Capability::ReadDocument)
            .is_err());
        assert!(broker
            .check(&plugin, "project", Capability::ReadDocument)
            .is_ok());
    }

    #[test]
    fn concurrent_consumers_get_at_most_one_permit() {
        let broker = PermissionBroker::new();
        let agent = grant(&broker, SubjectKind::Agent, RIGHTS);
        let approval = broker
            .approve(Origin::LocalUser, &agent, &effect(), TTL)
            .unwrap();
        let ready = Barrier::new(2);
        let successes = std::thread::scope(|scope| {
            let attempt = || {
                ready.wait();
                broker.consume(&agent, &approval, &effect()).is_ok()
            };
            let first = scope.spawn(attempt);
            let second = scope.spawn(attempt);
            u8::from(first.join().unwrap()) + u8::from(second.join().unwrap())
        });
        assert_eq!(successes, 1);
    }
}
