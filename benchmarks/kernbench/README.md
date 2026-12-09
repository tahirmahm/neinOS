# KERNBench · reusable executable transfer

Four implementations reused the **same two programs** independently acquired from Qwen3.5-2B. The transfer task connects the weekly page count from a thesis reading planner to the sheet count of an exhibition printing budget. All four produced both correct outputs for 90 edits across five seeded trials. All reopened the saved result in a new interpreter without launching an evaluator or accessing a model. The two fused strategies dispatched the same number of isolated workers. [Raw runs, inputs, outputs, process counts and runtime hashes](results.json)

## Acquisition

The original model produced five days × 28 pages/day = 140 weekly pages. Its second valid program correctly multiplied sheets by price, but initialized the requested price of 7 as 0. **Unaided acquisition passed one of two source workspaces.** A reviewer corrected that single editable value and explicitly supplied the output-to-input link. The benchmark reuses the captured program definitions verbatim. It applies the same price correction and wiring for all four strategies. No strategy automatically discovered the domain mapping. The initial result was 140 pages and 980 currency units. [Actual instructions and generated programs](../../components/verification/kern/evidence/formula-host/transfer/acquired.json) · [Single input correction](../../components/verification/kern/evidence/formula-host/transfer/operator-inputs.json) · [Original linked transfer record](../../components/verification/kern/evidence/formula-host/transfer/reused.json)

Separately, both Q4_K_M candidates received identical prompts and budgets on three independently held-out task families. Inputs and outputs were verified before and after edits. Under the bounded formula compiler, 2B passed 3/3 in 45.529–73.668 seconds, with a maximum child RSS of 1,449,724 KiB. The 0.8B candidate passed 0/3 in 29.720–107.589 seconds, peaking at 723,616 KiB. Its failures were an incorrect label/formula, an incorrect numeric value and two rejected candidate programs. Earlier trials with a different compiler and seed yielded 0/3 on 2B and 1/3 on 0.8B. These samples concern different stages and are reported separately. Token counts and elapsed acquisition time for the specific planner and budget pair were not retained. [Formula compiler results](../../components/verification/kern/evidence/formula-host/observations.md) · [Earlier compiler results](../../components/verification/kern/evidence/host-worksheet/observations.md)

## Compared implementations

| Strategy | Stored functionality and treatment of edits |
| --- | --- |
| Separate generated capabilities | Two independent Objective instances retain their own programs, state and results. The benchmark's adapter reads the first result and passes it into the second application on each edit. Each application uses the production store, including exact-node caching. There is no persistent inter-application link. |
| Parameterized workflow | The same two validated SIS programs are stored as callable library entries in SQLite, keyed by their program digest. A handwritten workflow wires their typed arguments and returns both outputs. A persistent per-capability input/result cache skips repeated work, including price-only edits to the reading stage. |
| Fused parameterized workflow | The two reusable library definitions and reviewed link are compiled ahead of time into one SIS graph using the production compiler. The baseline uses the same incremental evaluator as KERN, persists the last snapshot in SQLite and memoizes complete input assignments. It omits the Objective registry, source revision checks and lineage retained by full KERN. |
| Linked KERN | The production store creates a new persistent Objective through `Store.compose`, retaining source IDs, definitions, versions, snapshot hashes and the typed link. Edits use normal `Store.update` and reopening uses `Store.get`. Source instances retain their original state as the composite changes. |

The two workflow baselines use SQLite with full synchronization, WAL and a connection retained by the application. The production Objective store opens connections per operation with its own journal choice and integrity checks. All four execute generated instructions only through the same bounded isolated SIS worker. Inputs and checked outputs are identical. These application paths have different persistence work and metadata. The separate-app strategy includes deterministic transfer glue to give it the same task and avoid charging simulated human latency.

## Measured transfer and edit costs

The trial changed days, pages/day and price using seeds 173204 through 173208. Each seed produced 18 states with upstream, downstream, combined, unchanged, previously seen and fresh inputs. Across all seeds there were 59 distinct assignments. An independent arithmetic oracle checked both weekly pages and total cost at every state. The original intent pair and formula were shared throughout. These 90 state checks cover **one transfer task**. They are not 90 independently acquired capabilities.

| Strategy | Correct edits | Evaluator launches during edits | Median setup ms | Median cold reopen ms | Edit median / P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate generated capabilities | 90/90 | 104 | 195.456 | 49.817 | 62.048 / 271.909 |
| Parameterized workflow | 90/90 | 104 | 490.911 | 63.881 | 42.897 / 234.047 |
| Fused parameterized workflow | 90/90 | 60 | 144.789 | 43.499 | 25.253 / 165.928 |
| Linked KERN | 90/90 | 60 | 433.506 | 50.708 | 31.069 / 214.096 |

Setup starts before creating a fresh interpreter, loading the captured programs, forming the workflow and storing the first correct result. It excludes historical language-model generation. The separate-app and KERN paths initialize the original Objectives and record the human edit as a distinct revision. The library paths bind the reviewed values directly. A second fresh interpreter rereads persisted state. The cold-reopen clock stops when it emits both saved results. This measures a cold application process with warm OS page cache. Each edit timer covers binding the values, completing any worker execution, reading the two results, and storing necessary state. A no-op costs less because no write is needed. The oracle and reporting run outside the edit timer. The P95 uses nearest rank over all 90 edits. Five cold observations per strategy are available in the raw results.

Per changed upstream or combined edit, the two unlinked stages generally dispatched two workers. Both fused paths dispatched one. All four avoided a worker on the repeated assignments and the deliberate no-ops. The strong fused library had the same launch count as KERN and lower observed median setup, reopen and edit times on this run. KERN additionally retains inspectable source and capability versions and independently mutable source Objectives. The data support a batching benefit on this transfer. They do not establish an execution advantage over reusable compiled workflows.

## Reproduction and limits

Use Python 3 on Linux with the KERN runtime's seccomp support. From the repository root, the following repeats the measured five-seed run. Choose a new output directory. The network namespace contains only loopback, and the audit hook rejects imports of the model path, outbound socket calls and child processes other than the isolated evaluator.

```sh
results=$(mktemp -d)
bwrap --unshare-net --ro-bind / / --bind "$results" "$results" --tmpfs /tmp \
  --dev /dev --proc /proc nice -n 7 /usr/bin/python3 -B benchmarks/kernbench/run.py \
  --runtime "$PWD/components/kern" --seed 173204 --repetitions 5 \
  --output "$results/results.json"
```

The measured host used Debian x86-64, Python 3.13.5, an AMD EPYC 9V45 and a four-CPU-equivalent cgroup. ARM64 guest emulation was active on the shared machine. SQLite state was on the benchmark process's private tmpfs. The four strategies ran in seeded, shuffled order within each trial. The seven runtime file digests match integration snapshot `d01a023da839ff4ebdf7341e149dc22b2c0350d7`. These numbers exclude interactive rendering, physical-disk synchronization, language-model retrieval and cold machine boot.

A broader benchmark still requires independent natural-language selection of reusable capabilities, more task families, fixed desktop tools, actual separate UI applications, full workflow replay and generation-from-scratch under matched model and token budgets. It also needs physical ARM64 storage and execution measurements, bounded-cache pressure, long-running maintenance costs, additional independent seeds and cases that require type conversion or nontrivial control flow. This slice does not establish general task coverage or scientific novelty.
