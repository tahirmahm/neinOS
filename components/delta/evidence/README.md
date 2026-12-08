# DeltaBench reference run

The two benchmark lanes evaluated the same Intent, source state, reasoning
configuration and capabilities in separate SQLite databases. The full lane
recomputed all graph nodes. The selective lane reused results whose validity
conditions still held. Execution order alternated between cases. Each lane
produced byte-identical reports in all seven cases. Fixture checks compared the
exact city fields, integer total, optional note and collection membership.

These release-profile runs used Debian 13 x86-64 on a shared AMD EPYC 9V74
executor with a four-core cgroup quota and Rust 1.100.1. The measured DeltaBench
binary SHA-256 was
`1041c4cc9894e807c58748fdc78f50916f524169f72bdf0d6a2b9f70da38442c`.
The loopback model server used llama.cpp b13077, commit `9b2d8001a`, with two
CPU threads and no GPU offload. Model weights used upstream
Qwen2.5-0.5B-Instruct Q4_K_M from revision
`9217f5db79a29953eb74d5343926648285ec7e67` with SHA-256
`74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
Build and invocation commands are in the [component README](../README.md).
[Qwen weights and license](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) · [llama.cpp source revision](https://github.com/ggml-org/llama.cpp/tree/9b2d8001a)

| Real local Qwen case | Full → selective model calls | Full → selective input tokens | Full → selective repair time |
| --- | ---: | ---: | ---: |
| Initial report | 2 → 2 | 216 → 216 | 637.244 → 504.947 ms |
| One document edited | 2 → 1 | 216 → 108 | 503.078 → 359.592 ms |
| Integer data changed | 2 → 0 | 216 → 0 | 453.750 → 1.931 ms |
| Optional source added | 2 → 0 | 216 → 0 | 708.776 → 1.715 ms |
| Optional source removed | 2 → 0 | 216 → 0 | 603.823 → 15.926 ms |
| Intent constraints edited | 2 → 2 | 224 → 224 | 442.765 → 466.219 ms |
| Permission epoch changed | 2 → 2 | 224 → 224 | 438.772 → 585.224 ms |

Across the seven comparable runs, the full and selective lanes made 14 and 7
model calls, sent 4,324 and 2,210 engine input bytes, and registered 1,528 and
772 backend prompt tokens. Output token counts were 48 and 24. Across the six
post-initial cases, prompt tokens changed from 1,312 to 556, a 57.6% reduction
for this fixture sequence. Backend prompt-token counts include cached prefix
accounting. Engine input bytes count the serialized reasoning request fields.
Elapsed times include observational reads and transaction commit and omit
preview, check and publication latency. Both timing and backend computational
cost depend on model cache state and shared-host load. Zero-call raw entries
carry null token counts because the backend was unused.

The deterministic run made zero model calls. All seven exact equivalence
checks passed in both workloads. The benchmark process peaked at 4,636 KiB RSS
in the deterministic run and 5,512 KiB with local inference. Those readings
exclude the separate llama.cpp process. Idle runtime memory, multi-user
contention and high-percentile latency require separate measurements.

Eight adversarial cases passed per workload. They covered expired observations,
a failed verification predicate, concurrent source edits, stale permissions,
an existing human file and an uncertain publication outcome. A separate
automated test interrupted the broker immediately after writing and verified
that the persistent pending reservation blocks replay. Other tests cover
two concurrent publishers, a competing Intent edit, lifecycle changes and
invalid graph/path rejection. The synthetic report and derived cost artifact
were both atomically published and checked against the exact approved bytes.

The initial SmolLM2 pilot echoed an objective in place of the required
supplier city. Fixture validation rejected the run before publication.
The reference benchmark contains one synthetic task family and one release
run per mode. It covers full recomputation and selective repair using the same
graph. Conventional agents, naive memoization and workflow replay require
separate baselines. Unseen real projects, external API transactions, real
process crashes and a steady-state memory comparison remain unverified.

- [Deterministic raw run](deterministic.json)
- [Local Qwen raw run](qwen-local-model.json)
- [Persisted Intent and repair history after reopen](intent-inspection.json)
- [Published report](sample-report.txt) and [derived total](sample-cost-total.txt)
- [SmolLM2 pilot failure](smollm2-failure.json)
- [Evidence checksums](SHA256SUMS)
