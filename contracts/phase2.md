# DELTA integration contracts

Keep the Genesis Unix JSON v1 framing, socket, methods and response shapes.
Use the private same-UID socket solely for trusted user clients. No network
listener, worker credentials or ability for a model or plugin to access that
socket. Server-side dispatch supplies identity and checks operation authority.
Unknown parameters and methods fail closed.

## Workstreams and integration seams

| Owner | Paths | Interface |
| --- | --- | --- |
| Foundation | components/foundation | Rootless ARM64 persistent VM build, pinned inputs, compositor session, conventional apps, UEFI/QEMU evidence |
| Liquid | components/liquid | `neinos-shell` native user launcher, Wayland shell configuration and offline dock, desktop APIs, optional Core IPC |
| Core | components/core | Existing `Registry::register`, optional typed schema descriptions, bounded event queries and local diagnostics |
| Mind and Swarm | components/mind, components/swarm | Router JSON request and a typed bounded planner/executor library. One integration-owned dispatcher validates every proposed tool call |
| Memory | components/memory | Preserve `Memory::open`, `refresh`, `search`. Add event-driven scoped refresh and a bounded optional semantic API |
| Hands and Web | components/hands | Fixed apps for the selected session and a descriptor-owned private project root. Scoped text snapshot and create-new artifact. Separate ordinary browser profile. Agent web disabled without verified isolation |
| Guard | components/guard | Server-owned authorization, capability-scoped subject grants, permission epochs, effect approvals and revocation |
| Fabric | components/fabric | Versioned plugin manifests, bounded local plugin lifecycle, explicit broker enforcement. No native arbitrary plugin process |
| Delta | components/delta | Independent persistent Intent/observation/DAG evaluator with conservative dependencies, verified version keys and DeltaBench |
| Verification | components/verification | Independent process/GUI/VM, persistence, performance and negative tests with output and exact settings |

Agent 00 owns `integration/`, `packaging/`, `contracts/`, release
documentation and final evidence. Specialists commit exclusively in their
assigned worktrees. Changes to a seam go through Agent 00. Components are
independently buildable. Agent 00 wires dependencies in the integration crate.

## First integrated agent execution

The local user starts a scoped document task. A per-run identifier, an
immutable project scope, bounded documents, time and model-step budgets
belong to the runtime. No arbitrary shell, URI handler or runtime package
execution is offered to the planner. The planner produces typed proposals.
Only the runtime calls a fixed tool allowlist. Models can ask to read a
scoped document or propose a report. A report remains a draft until a
separate trusted-client request confirms its exact destination and content.
A source version change, cancellation, revocation or existing output blocks
commit. New artifacts are atomically created at an authorised relative path.
External effects and unattended scheduling stay disabled pending isolation.

The initial project root is configured by the operator as an absolute
`NEINOS_PROJECT_ROOT`. No implicit home-directory scope is used. Agent file
names are UTF-8 relative paths in that scope. Repository-local data for demos
is created in disposable, private fixtures. Model transmission of project
content requires an explicit configured local provider; cloud document
execution requires separate, verified consent.

## Coordination

Use `/workspace/work/phase2/<workstream>` independent worktrees. Keep large
build outputs and tool caches under `/workspace/work`. Toolchain is available
with `CARGO_HOME=/workspace/work/neinos-toolchain/cargo`,
`RUSTUP_HOME=/workspace/work/neinos-toolchain/rustup` and
`$CARGO_HOME/bin` on PATH. Shared Rust dependencies should prefer existing
locked versions. No host storage, boot or account modifications.

## Local project API

With a private project root configured, `files.read {path}` returns a bounded
text snapshot and version. `agents.start {objective,output}` starts a task and
returns `{id,state}`. The user chooses an output relative to the project root.
The model sees only the approved project catalog and the bounded contents it
selects. `agents.list {}` and `agents.status {id}` report actual progress.
Review `draft.text` and `draft.path` before sending `agents.approve {id,proposal}`;
the proposal binds the exact bytes, output and observed source versions.
`agents.cancel {id}` and `permissions.revoke {id}` revoke the in-memory grant.

Persisted agent metadata and receipts omit source contents, prompts and draft
text. Restart interrupts unfinished tasks and discards draft authority. If a
process ends while publishing, the stored state remains uncertain and no effect
is retried automatically. Creation refuses to overwrite a file even if another
writer creates it while the task is running. Source versions are checked just
before publication. This check is not an atomic multi-file transaction with
arbitrary writers outside the runtime.

## Persistent Intents and plugins

`intents.save {intent}` validates a scoped DAG for `configured-project`.
`intents.repair {id,full?}` reports versioned observations and reasons for reuse
or recomputation. `intents.inspect {id}` returns the definition and recent
history. `intents.set_status {id,revision,status}` checks the saved revision.
`intents.prepare {id,node,output}` returns a live, revalidated artifact preview.
`intents.approve {id,proposal}` consumes the matching server-side preview.
Expiry, revision changes, revoked status, source changes and existing
destinations are checked independently at publication.

Fabric inherits no ambient authority. The trusted local client installs a
versioned data-only `plugins.install {manifest}`, activates it separately with
`plugins.activate {id}`, and passes text explicitly to `plugins.invoke {id,text}`.
`plugins.revoke {id}` blocks later invocation. A revoked manifest can only be
trusted again through removal and a fresh installation. Updates suspend the
plugin until the user activates it. Manifest declarations cannot request
process execution, system credentials, network or filesystem access.
