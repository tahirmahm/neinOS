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
