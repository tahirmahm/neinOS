# Security boundary

The Unix socket authenticates a local UID. It is a trusted-client boundary
and does not prove a person clicked a control. An execution plan, provider
reply, document and plugin manifest are data. They cannot grant authority.
The runtime assigns identities, checks scopes and reauthorizes every effect.

Keep the core offline by default. Local project roots are opt-in. Disable
general-purpose shell and external effects, arbitrary browser automation
and untrusted executable plugins until the relevant isolation and approval
controls are verified. No plaintext secrets belong in Git, logs or images.

Use GitHub private vulnerability reporting if enabled, or contact the
repository maintainer privately with reproduction and impact details.

## DELTA behavior

Agent run slots remain leased until workers exit, including on cancellation.
An opt-in private project uses descriptor-relative text access and strong
content digests. The user approves a proposal that binds its sources and exact
artifact bytes. Source versions are checked after staging and just before a
descriptor-bound atomic create-new publish. The operation cannot overwrite an
existing destination. This is not an atomic transaction with independent
processes that edit sources or rename directories after the final check.

The packaged user unit keeps `NoNewPrivileges`, `PrivateTmp`, `LockPersonality`
and a private umask. The systemd `RestrictSUIDSGID` filter denies `openat2`, which
is required by the descriptor-relative broker. The broker fails closed when
that syscall is unavailable. The daemon runs as the unprivileged user and
creates artifacts with owner-only permissions through the typed broker.

The engine persists intent revisions, dependency identities and pending or
completed effect records. An uncertain effect requires inspection and never
replays automatically. The base runtime does not make signed attestations of
human intent or isolate hostile clients that already possess the same UID.

Fabric admits bounded data-only plugins with no system handles. Arbitrary
executable plugins, agent-controlled browsing, consequential external
actions and remote Core listeners are disabled. The human Firefox profile
has separate desktop launch semantics. Loopback scope is necessary for the
local provider and does not by itself authenticate that provider.
