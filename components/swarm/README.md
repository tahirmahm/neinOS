# neinOS Swarm

Swarm is a Rust library for executing deterministic workflows inside Core. The
workflow compiler accepts only strict `system.ping` and `memory.search` steps.
A workflow has one to sixteen steps. Search queries are limited to 512 bytes
and each search requests at most twenty results.

`Scheduler::open(path, concurrency, dispatch)` runs on a Tokio runtime.
Keep the SQLite file in a private, user-owned directory. Each dispatcher call
receives a typed `Step`. Route it through the same authorization and validation
used for direct calls. Do not pass an authorization decision from workflow
submission or inference to the dispatcher.

SQLite records queue state, step timings, and outcomes. Results of up to 2 KiB
per step are retained in the private database. Error text is discarded.
The queue accepts up to 128 outstanding tasks with one to eight workers.
Cancellation stops queued work immediately and excludes later steps of a
running task. An in-flight read-only step can finish before the task settles.

Queued tasks resume after a restart. Interrupted running tasks become failed,
and interrupted cancelling tasks become cancelled. `replay(id)` submits the
saved steps under a new ID and invokes the dispatcher again under current policy.

## Verify

```sh
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
```

## Model-directed document runs

`document::run_document_workflow_with_schema` drives a local provider through
a typed proposal loop. A trusted broker implements `DocumentTools` with
bounded discovery and stable reads. The model sees only the run's fixed
catalog and selected excerpts. Every proposal returns exactly one `read`
of an unread catalog ID or a `draft` containing report text. This runtime
validates requests even if the configured provider claims schema support.
Malformed actions and unavailable documents can result in another bounded
model turn. A broker denial stops the run.

For each turn, send its prompt and schema via
`neinos_mind::Router::ask_local_schema`. An embedding caller may instead use
the plain JSON variant, `run_document_workflow`. With either variant, only a
configured local provider should receive project content. Prefer checking this
before invoking discovery.

Execution is bounded to 16 catalog entries, 4 reads, 7 model calls, 300 seconds
overall and 120 seconds per model turn. Tool calls use the supplied synchronous
broker, which must bound its own read latency. Each document contributes a
UTF-8 excerpt of at most 1,400 bytes. Subsequent execution checks remain subject
to the request's original scope. Cancellation drops an in-flight model request
and stops before issuing the next tool call.

Keep the resulting draft private and ephemeral until the integration layer
has staged it. Approval, effect verification, output paths and filesystem
writes belong to the separate broker. `SourceVersion` records the stable
whole-file version of each document read, including when the excerpt was
truncated. Revalidate it before committing any artifact. History contains
counts and anonymous catalog IDs. Caller-visible draft text, source names and
versions are separate fields and may contain private data.
