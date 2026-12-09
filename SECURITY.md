# Security boundary

## Sprint III desktop and model services

Graphical setup runs under the existing unprivileged user account. Password
recovery uses the existing guest console path. The default shell gives newly
created files private permissions. Project changes remain an explicit trusted
user action and restart the broker with the resulting scope. Clearing access
removes the previous index results and keeps the ordinary daemon APIs working.

The managed CPU model has a fixed user service and loopback address. Setup
verifies the entire model before activation, and the service checks its SHA-256
before starting. Its private environment file takes precedence over the
operator's older service file. The runtime starts only for explicit managed
model use. Its CPU niceness and memory limits bound the normal service.
The checkpoint's source-only unit change runs backend discovery from the
packaged runtime directory and clears the inherited `GGML_BACKEND_PATH`.
The Sprint III reference disk predates that unit change. Complete EC2 includes the hardened unit. A live EC2 test verified the working directory, removed inherited variable, loopback response and clean stop. [Packaged EC2 observation](components/verification/kern/evidence/arm64-internal/ec2-legacy-service/) [Model unit](components/liquid/intelligence/neinos-model.service)

Model-generated text never grants authority. The native report review exposes
the proposed bytes and new destination. The existing broker checks source
versions, exact approval, revocation and no-replace creation. Fabric's native
manager calls a local data-only catalog. Same-UID applications remain trusted
clients. Stronger isolation for hostile executables and autonomous browsing
remain outside the implemented boundary.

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

## KERN evaluator and managed publications

Searchlight treats model output as untrusted input. The trusted compiler accepts a bounded typed expression graph. It lowers parsed expressions through an explicit allowlist. Qt renders installed components and binds primitive values. A fresh worker loads installed code before reading its request, closes inherited descriptors, drops privileges available through exec and applies a libseccomp default-deny syscall policy. Requests and results travel through bounded pipes. CPU, address space and wall-clock limits bound each invocation. Failure to establish this boundary aborts the calculation. The native GUI, provider launcher, database and authenticated human remain trusted. Other same-UID applications and the older Core service retain the Sprint III boundaries above.

Managed Objective-to-Objective subscriptions pin exact source and target bindings, program semantics, budgets and expiry. The SQLite transaction checks the grant, observed revisions and active attempt before committing results. Published managed values have a different reuse scope from private literal-input records. Files managed by other processes, external APIs and executables have different consistency and authority requirements. [Runtime acceptance checks](components/kern/tests/test_maintenance.py) · [Evaluator boundary tests](components/kern/tests/test_sandbox.py)
