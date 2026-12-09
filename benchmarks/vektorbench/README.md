# VEKTORBench on the host

Across three seeded trials with overlapping inputs, the combined FIFO policy dispatched 18 isolated workers and evaluated 54 nodes for 36 committed revisions. Full FIFO needed 36 workers and 216 nodes for the same results. With disjoint inputs, both policies needed 36 workers. The combined policy reduced evaluated nodes to 168. All 432 Objective revisions across the comparisons passed the independent arithmetic oracle and SQLite readback. [Raw measurements](host-results.json)

## Reproduction

Run from the repository root on x86-64 or ARM64 Linux with the packaged Python interpreter and libseccomp available to the worker.

```sh
nice -n 15 python3 benchmarks/vektorbench/run.py --output /tmp/vektorbench.json
python3 benchmarks/vektorbench/verify.py /tmp/vektorbench.json
python3 benchmarks/vektorbench/verify.py benchmarks/vektorbench/host-results.json
```

The measured runtime was commit `e6b09a256446f7421351e2f3585ed6512dd56457` on x86-64 Linux 6.18.64. The driver used Python 3.12.14 and each evaluator used system Python 3.13.5. The host cgroup had a four-CPU quota and a 16 GiB memory ceiling. The process ran at nice 15 in a shared build environment. SQLite used temporary databases on the host overlay filesystem. The evidence includes individual runtime file hashes, the harness hash and every verified output digest. The raw file SHA-256 is `94f8853400e1c17cb7386e6756fdbbfc6f0193d063d74c483698adbdb35a4369`.

## Workload and accounting

Each trial starts a fresh process and database. Four local production estimates each have six typed arithmetic nodes over six integer inputs. Each Objective commits three revisions. Creation is followed by a units change and a labor-hours change. The harness independently computes all six expected outputs, reads the committed record through a fresh SQLite connection, and checks inputs, outputs and revision. All inputs are user-owned literals and all work uses one security domain. Each verified revision has unit weight.

The overlap workload has three consumers with equal inputs and a fourth with a different fee. Their graphs contain both exact and partial reuse opportunities. The disjoint workload offsets every input for each consumer to prevent cross-Objective exact hits. Both retain intra-Objective reuse opportunities across edits. Seeds 977, 1439 and 2039 determine input values, mutations and deadline assignments. Policy runs use identical seeded work and the harness shuffles trial order with seed 731.

The harness exercises `Store.create`, `Store.update` and `Store.get` through SQLite and the production evaluator. For full mode it clears the scheduler's previous-revision and exact-lookup inputs and disables cache publication. Exact mode enables the persistent signature cache and performs full graph eligibility checks without previous-revision repair. Incremental mode uses the previous Objective snapshot and disables the signature cache. Combined mode uses both production mechanisms. A process-local counter observes successful launches of the actual worker executable. A separate counter measures the number of submitted node operations. Each job checks both against its stored trace. [Harness](run.py)

All four jobs in each revision batch become runnable together. The harness orders them by arrival or earliest deadline with one physical worker slot. Relative deadlines are 45, 100, 180 and 350 ms, assigned by seed before execution. Overdue jobs run to completion. The service clock runs from dispatch of the store operation through verified readback. Response latency also includes queue time. On-time goodput divides the number of unique verified revisions completed before their deadlines by the sum of batch elapsed seconds, including queueing and verification. Deadline ordering is a harness policy. The shipped Objective service has no corresponding deadline guarantee.

## Matched results

Each row aggregates 36 revisions across three trials. Response latencies use nearest-rank percentiles. With 36 observations, p99 equals the largest response. Raw service, repair and response percentiles, CPU time and per-process resource observations are in the evidence. [Raw measurements](host-results.json)

| Inputs | Policy | Workers | Nodes | Cross-Objective hits | On time / 36 | On time per s | Response p50 / p95 / p99, ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Disjoint | Full FIFO | 36 | 216 | 0 | 21 | 11.48 | 108 / 413 / 441 |
| Disjoint | Exact FIFO | 36 | 168 | 0 | 23 | 13.18 | 65 / 471 / 499 |
| Disjoint | Incremental FIFO | 36 | 168 | 0 | 24 | 15.73 | 72 / 385 / 540 |
| Disjoint | Combined FIFO | 36 | 168 | 0 | 26 | 23.73 | 64 / 166 / 174 |
| Disjoint | Full EDF | 36 | 216 | 0 | 30 | 20.15 | 70 / 382 / 411 |
| Disjoint | Combined EDF | 36 | 168 | 0 | 30 | 21.48 | 83 / 321 / 423 |
| Overlap | Full FIFO | 36 | 216 | 0 | 26 | 20.93 | 73 / 203 / 273 |
| Overlap | Exact FIFO | 18 | 54 | 144 | 31 | 52.99 | 29 / 119 / 143 |
| Overlap | Incremental FIFO | 36 | 168 | 0 | 26 | 20.78 | 79 / 217 / 307 |
| Overlap | Combined FIFO | 18 | 54 | 114 | 26 | 22.66 | 38 / 272 / 335 |
| Overlap | Full EDF | 36 | 216 | 0 | 19 | 6.65 | 85 / 776 / 817 |
| Overlap | Combined EDF | 18 | 54 | 114 | 31 | 44.01 | 58 / 125 / 129 |

On the overlap workload, combined FIFO cut physical dispatches in half but met the same 26 deadlines as full FIFO. Its p95 response was 272 ms versus 203 ms for full FIFO. Exact-only FIFO and combined FIFO performed the same number of operations, yet their measured on-time throughput differed substantially. Some hits counted as cross-Objective in exact-only mode are already available from the local prior revision in combined mode. The hit count depends on which reuse mechanism serves a node.

Full EDF met 30 deadlines with disjoint inputs and 19 with overlapping inputs. The full evaluator performs identical amounts of arithmetic in both cases. Run-to-run scheduling and storage delays on the shared host limit what the timings establish. The reproducible result here is the amount of work eliminated for these graphs. More repetitions on reserved hardware would be needed to compare scheduling policies by tail latency or goodput.

This benchmark covers small deterministic integer graphs, creation and two updates per Objective, and a single synchronous execution slot. It makes no model calls. The run did not exercise managed-source revocation, models, validity horizons, admission rejection, in-flight joining, multi-worker fairness, ARM64 guest memory pressure, GUI response or M1 hardware. Those require separate measurements. [Independent evidence verifier](verify.py)

A separate managed-source comparison ran 27 seeded trials against 20 independent sources, 20 subscribers of one source, and bursts that combined expiry, short deadlines and background demand. The production scheduler and two shared incremental baselines used the same native publication fences and isolated workers. [Measured goodput, p95, misses and fairness](MANAGED_FANOUT.md)
