# KERN and VEKTOR research record

KERN asks whether a small unchanged language model can acquire executable capabilities and reuse them on later tasks with lower total cost. The evaluated subset compiles typed computations and presents native editable workspaces. Reopening or evaluating saved code is deterministic. Correct syntax, correct semantics, successful unattended acquisition, reuse of code and reuse of a computed value are separately observable outcomes.

## Evidence

| Experiment | Observation | Scope |
| --- | --- | --- |
| New requests after compiler freeze | On the matched three-task set the 2B model passed all three two-state oracles and the 0.8B model passed none. | x86-64 llama.cpp b13077, seed 7509243, bounded worksheet compiler. [Requests, failures and raw results](components/verification/kern/evidence/formula-host/) |
| Acquired capability transfer | The reading and printing programs composed to obtain 980 and 1,568 without another model call. The printing price required an operator correction and the link was operator-specified. | Two acquired definitions, one transfer task. [Transfer evidence](components/verification/kern/evidence/formula-host/transfer/) |
| KERNBench | Four deterministic strategies produced correct results on 90 edits each. Both linked KERN and the fused library launched 60 evaluators. Median edit latency was 31.1 ms for KERN and 25.3 ms for the fused library. | Shared x86 host, same acquired programs and supplied link, fresh processes. No general speed advantage established. [Harness, raw cases and exclusions](benchmarks/kernbench/) |
| VEKTORBench | On the matched overlapping workload combined FIFO used 18 workers and evaluated 54 nodes, compared with 36 and 216 for full FIFO. Both met 26 deadlines. The combined policy had higher p95 response latency in this trial. | 36 shared-host runs, three seeds, 432 verified revisions and 378 real worker launches. [Raw measurements, policies and verifier](benchmarks/vektorbench/) |
| ARM64 material sampling | The calibrated compositor tracked a 17 px move of an independent window and shifted the edge approximately 2.25 px near each rim, with zero measured shift in the center. | Debian 13 ARM64 development guest, virgl, host llvmpipe. [Independent pixel analysis](components/verification/kern/evidence/arm64-optics/) |

The initial sealed ARM64 Complete tests exposed failure to generate within the six-minute budget on software-emulated CPUs. The release gate records exact disk-specific results. These workloads and machine profiles do not establish production readiness, superiority over a strong library, or physical Mac performance. [Engineering gates](evidence/sprint4/gates.md)

## Prior work and interpretation

DreamCoder demonstrates program synthesis with a learned reusable library. Adapton demonstrates demand-driven incremental computation. These are established precedents for two mechanisms that KERN combines in a desktop product. The held-out transfer and execution experiments above concern this implementation. They do not resolve whether its integration yields a general research contribution. [DreamCoder, PLDI 2021](https://doi.org/10.1145/3453483.3454080) · [Adapton, PLDI 2014](https://doi.org/10.1145/2594291.2594324)

The earlier DELTA work records validity conditions, external observation scope, deterministic replay, optimistic commit and the current limitations of filesystem effects. Cross-Objective sharing and the closed-window managed binding must be evaluated against the stronger baselines under matched authority and resource budgets. [DELTA research and prior-art discussion](components/delta/RESEARCH.md)

## Bursts, fan-out and fairness

Twenty-seven further matched host trials included 612 demand outcomes and 273 observed evaluator launches. Under a burst of urgent arrivals, production VEKTOR served all four background grants at decision four. It returned 64 of 84 fresh results on time, versus 57 for the combined incremental earliest-horizon baseline and 58 for incremental FIFO. Its burst p95 was 1,412 ms, compared with 3,216 ms for earliest-horizon and 1,130 ms for FIFO. On steady inputs all three produced all 60 fresh results. Each used 60 workers for disjoint sources and 15 for 20-way fan-out across the measured repetitions. These are three seeds on one x86 CPU. The observed deadline gain came with a tail-latency tradeoff. [Methods, raw outcomes and reproduction](benchmarks/vektorbench/README.md)
