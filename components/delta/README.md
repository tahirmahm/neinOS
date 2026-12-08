# nein Delta

Delta persists an Intent, evaluates a typed dependency graph and explains which
results were reused or recalculated. The runtime verifies observations and
permission state before saving a repaired snapshot and before offering an
artifact for publication.

## Run DeltaBench independently

Build with Rust 1.89 or newer and a C compiler on Linux. Commands run from
`components/delta`.

```sh
cargo test --locked --all-features
cargo run --locked --release --bin deltabench -- --workdir /tmp/nein-delta-demo
cargo run --locked --release --bin deltabench -- --inspect /tmp/nein-delta-demo/selective.sqlite supplier-report
cat /tmp/nein-delta-demo/project/report.txt /tmp/nein-delta-demo/project/cost-total.txt
```

Choose a work directory that does not exist. Omitting `--workdir` runs the same
deterministic fixture in an automatically cleaned private directory. The JSON
includes the two algorithms' elapsed times, outputs' hashes, operation counts,
per-node reasons and observed versions. Normalization, integer sums and
predicate verification are deterministic operations.

To exercise live inference, start an OpenAI-compatible llama.cpp server on IPv4
loopback with the chosen local model. For the reference benchmark use llama.cpp
b13077 and Qwen2.5-0.5B-Instruct Q4_K_M. See the [benchmark evidence](evidence/README.md)
for measured results, input identities and limitations.

```sh
llama-server --host 127.0.0.1 --port 11444 \
  --model /path/to/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --alias qwen2.5-0.5b-instruct --ctx-size 1024 --threads 2 --n-gpu-layers 0
```

```sh
cargo run --locked --release --features local-model --bin deltabench -- \
  --workdir /tmp/nein-delta-model-demo \
  --local-model qwen2.5-0.5b-instruct \
  --model-version 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db \
  --loopback-port 11444
```

The displayed model digest is a caller-supplied identity. Verify the GGUF
locally with `sha256sum` before starting the server. DeltaBench sends only
synthetic fixture text to the configured loopback server and compares
independently validated report bytes.

## Library integration

1. Open a SQLite store in an existing user-owned private directory. Save a
   validated topologically sorted `Intent` with `Store::save_intent`. Revisions
   protect edits, pause and revocation.
2. Implement the trusted `Environment` scope, capability and observation adapter.
   Supply the model adapter through `Reasoner` only for intentional inference.
   `Store::repair` snapshots sources, evaluates or reuses nodes, and atomically
   saves a successful generation after checking the sources and revision again.
3. Build a server-owned `Draft` using `Store::prepare`. Get the provisionally
   authorized content with `Store::preview`. Ask the trusted client to approve
   that exact relative path, digest and bytes. Use `Store::commit` only after
   approval.
4. Broker publication with scoped source/version/epoch validation, a temporary
   file and an atomic create-new operation. Fresh permission checks and the
   create-new rule belong in the adapter as well as the runtime. Never handle
   untrusted commands, unrestricted paths or network effects through this seam.

`Store::inspect` exposes the intent definition, statuses, the last 32 successful
runs and effect history to a trusted caller. It omits captured payloads and
provider credentials. The SQLite database retains the latest node values and
can contain private source text. Operator-defined objectives and constraints
can also be private. Keep that file and its parent directory private and
review user-authored text before exporting an inspection.

For the reuse algorithm, publication guarantees and prior-art review, see the
[research note](RESEARCH.md).
