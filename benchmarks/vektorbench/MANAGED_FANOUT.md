# Managed fan-out, deadlines and fairness

The comparison uses three seeded repetitions of each workload and policy. Each demand has unit weight. The production grant scheduler, shared incremental earliest-horizon baseline and shared incremental FIFO baseline all use the same graph repair, exact per-batch sharing, four admissions per batch, single physical worker slot, source and authority fencing, real child processes and SQLite commits. Each group runs in a fresh process and database. Only the admission ranking varies.

| Workload | Offered per seed | Source and demand pattern |
| --- | ---: | --- |
| Disjoint | 20 | Twenty separate sources, each with its own destination, distinct sample and multiplier. No cross-destination worker reuse is possible. |
| High fan-out | 20 | Twenty matching destinations watch one source revision. The unchanged fixed term survives each repair, and identical downstream operations can share a worker inside each batch. |
| Burst with expiring observations | 28 | Four long-deadline background grants, four volatile grants and four urgent grants arrive together. Four more urgent grants arrive before each of the next four admission decisions. The volatile source is over its one-second age limit before demand arrives. Urgent grants have a one-second deadline. Other windows are 60 seconds. A real 870 ms initial worker blackout leaves little slack for the first urgent wave. |

The combined earliest-horizon baseline orders by the earlier of freshness expiry and deadline, then priority, next eligibility and stable ID. The production policy uses the same keys until an eligible grant has been bypassed three times. It then admits the longest-bypassed grants first. FIFO uses actual authorization order. The harness changes the ranking function only in the two comparison arms. It reads the live database bypass counters directly before each admission decision and verifies each against the release wave and actual admission round.

Each worker PID comes from an observed successful launch of the actual isolated evaluator. The harness reconciles it with the attempt journal. A verified commit must contain the pinned source revision, exact lineage and fresh check, retained fixed term and three independently computed outputs. A rejected attempt must leave the original values and revision intact. Each grant allows one attempt. Models and GUI surfaces do not participate.

**Verified fresh goodput** counts one unique authorized revision if the durable result, journal and arithmetic oracle were read and verified before both its freshness and deadline windows closed. Throughput divides this count by elapsed monotonic time from first demand admission through final verification and the empty-queue check. It includes the burst blackout and admission overhead. Prebuilding local source/destination stores and aging the volatile reading occur before measurement. Response p95 uses nearest rank from each grant's release to verified readback, including queueing and rejection. The time series preserves claim, decision, release, deadline, observation and final verification timestamps for each demand.

## Results

All 612 demand outcomes matched their independent arithmetic oracles, including preservation of the prior revision on rejection. Across 27 trials the driver observed 273 actual child-worker launches and 539 verified fresh, on-time publications. The other 73 outcomes comprised 35 late rejections, 36 freshness rejections and two valid commits that missed the external verifier's readback window. [Raw traces and environment](managed-fanout-host.json)

| Workload | Scheduling policy | Verified fresh / offered | Fresh per second | p95 response, ms | Late / too old / readback misses | Workers | Maximum background bypasses |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Disjoint | Combined FIFO | 60 / 60 | 7.39 | 3,170 | 0 / 0 / 0 | 60 | — |
| Disjoint | Combined earliest horizon | 60 / 60 | 15.17 | 1,431 | 0 / 0 / 0 | 60 | — |
| Disjoint | VEKTOR | 60 / 60 | 14.97 | 1,700 | 0 / 0 / 0 | 60 | — |
| High fan-out | Combined FIFO | 60 / 60 | 44.94 | 624 | 0 / 0 / 0 | 15 | — |
| High fan-out | Combined earliest horizon | 60 / 60 | 30.13 | 1,088 | 0 / 0 / 0 | 15 | — |
| High fan-out | VEKTOR | 60 / 60 | 51.82 | 412 | 0 / 0 / 0 | 15 | — |
| Burst | Combined FIFO | 58 / 84 | 9.66 | 1,130 | 13 / 12 / 1 | 15 | 0 |
| Burst | Combined earliest horizon | 57 / 84 | 5.70 | 3,216 | 14 / 12 / 1 | 16 | 6 |
| Burst | VEKTOR | 64 / 84 | 13.89 | 1,412 | 8 / 12 / 0 | 17 | 3 |

The exact sharing behavior was identical across all three policies on the two steady workloads. Each arm needed 60 workers for 60 disjoint approvals and 15 for 60 high-fan-out approvals. Every destination retained its unchanged fixed term. The 45 fan-out beneficiaries per arm each shared two affected nodes. Wide variations in elapsed time even when dispatch counts were identical bound the interpretation of throughput.

In every burst seed, all four long-deadline background grants waited six admissions with combined earliest-horizon scheduling, three with VEKTOR, and zero with FIFO. Worst observed background response was 4,008 ms, 1,633 ms and 1,106 ms respectively. VEKTOR had the most verified fresh burst completions and the highest observed goodput. Its burst p95 exceeded FIFO by 282 ms, and it launched two more workers. On disjoint demand its goodput and p95 were slightly worse than the earliest-horizon baseline. These trials support a fairness and work-sharing observation, with no universal performance improvement.

The raw artifact SHA-256 is `73ae945be91e250cb9eb3111ca96d16ee6e4ac5310fc4ecd1194ee2e246cc367`. Its deterministic runtime source was integration commit `24156fb5dd7dbbcc65f8cb652f6c865e47c0675c`. [Measured harness](managed_fanout.py)

## Reproduction

```sh
nice -n 19 taskset -c 1 python3 -B benchmarks/vektorbench/managed_fanout.py --output /tmp/managed-fanout.json
python3 -B benchmarks/vektorbench/managed_fanout.py --verify /tmp/managed-fanout.json
```

Seeds 977, 1439 and 2039 determine source values and reproducible target identifiers. Seed 731 shuffles the order of the 27 trials. The raw artifact includes per-demand oracle outputs and hashes, target and source identities, successful child PIDs, shared node names and every scheduling outcome. The cohort-release protocol advances once per admission decision. Wall-clock arrival spacing therefore varies with each arm's own service time. That is a closed-loop stress test. Repeated externally timed arrivals under independent production traffic would be a different workload.

The measurement uses x86-64 Linux, one permitted CPU, nice 19, local SQLite and genuine seccomp-isolated Python workers. The other jobs on this shared host included guest emulation and model qualification. The producer count, admission order and committed results are directly observable. Small differences in latency and throughput require more repetitions on reserved target hardware. This scope leaves multi-worker joining, hard real-time guarantees, model memory contention, full UI response and physical ARM64 throughput open.
