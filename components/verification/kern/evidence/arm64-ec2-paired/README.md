# Model selection on EC2's native ARM64 userspace

**Keep Qwen3.5-2B Q4_K_M as KERN Complete's preinstalled synthesis model.** It produced a correct executable worksheet with every requested field and output label in 12 of 14 cases. Its other two requests ended in validation errors. The 0.8B candidate was faster and used less memory. It returned five validated worksheets with incorrect behavior, making it the lower-memory option for users who choose it. Both models completed the same offline trial under a four-CPU, 4 GiB limit. [Official run](https://github.com/tahirmahm/neinOS/actions/runs/48276541608) · [Recomputable summary](summary.json)

| Outcome | Preinstalled 2B | Optional 0.8B |
| --- | ---: | ---: |
| Validated executable returned | 12 / 14 | 13 / 14 |
| Correct defaults and all three semantic observations | 12 / 14 | 8 / 14 |
| Correct semantics and all labels verbatim | 12 / 14 | 6 / 14 |
| Correct semantic and exact-label cases, original eight | 6 and 6 | 4 and 2 |
| Correct semantic and exact-label cases, subsequent six | 6 and 6 | 4 and 4 |
| Correct observations out of all registered points | 36 / 42 | 24 / 42 |
| Program returned with incorrect semantics | 0 | 5 |
| Generation rejected | 2 | 1 |

The scorer checked editable field and output counts, typed defaults, and outputs at the original settings and two independently specified edits. It checked verbatim field and output labels separately. Each scored observation used EC2's installed deterministic worker. Unreturned programs and incompatible port counts earned zero correct observations. [2B scores](complete-2b/suite/scores.json) · [0.8B scores](optional-08/suite/scores.json)

| Whole-request latency or model memory | 2B | 0.8B |
| --- | ---: | ---: |
| Median request time | 17.22 s | 8.41 s |
| Middle 50% | 16.96–18.64 s | 8.30–10.03 s |
| 95th percentile | 36.90 s | 17.07 s |
| Range | 16.72–41.65 s | 8.21–17.28 s |
| Median model-worker peak RSS | 1,457,702 KiB | 717,592 KiB |
| Highest model-worker peak RSS | 1,457,848 KiB | 724,520 KiB |

Times include weight integrity verification, model startup, generation, any built-in repair and cleanup. The 2B and 0.8B ran on separate standard GitHub ARM64 runners. Filesystem caches could remain warm across requests. Each request started its own three-thread inference server and reaped it. Percentiles use linear interpolation over 14 observations per model. The JSON summary includes per-group and whole-suite time and RSS distributions. [2B measurements](complete-2b/suite/measurements.jsonl) · [0.8B measurements](optional-08/suite/measurements.jsonl)

**Automatic repairs.** Each model used the one permitted retry on two requests. All 12 semantic passes for 2B and all eight for 0.8B came on the first attempt. On the darkroom request, both models tried to concatenate numbers and their retries failed type validation. The 2B kiln worksheet referred to an undeclared firing-charge input on both attempts. The smaller model returned an executable lightbox program on its second attempt, but its displayed dimensions were wrong at all three points. Neither model recovered a semantic pass through a retry. [2B returned programs and failures](complete-2b/suite/programs.jsonl) · [0.8B returned programs and failures](optional-08/suite/programs.jsonl)

**Original scores and targeted rerun.** The earlier single-thread x86 standard-compiler run scored 2B at 11 semantic and 11 exact-label passes. Its separate post-hoc rerun of `balance` succeeded after the numeric-list routing fix. The corresponding 0.8B primary scores were eight semantic and five exact-label passes, with a successful separate `balance` rerun. The native figures above come from one fresh evaluation of every original prompt on the sealed EC2 compiler, including its shipped routing fix. Both models passed `balance` in that evaluation. On ARM64 the smaller model also lost the earlier `kiln` pass and gained exact labels on `pottery`. The two environments differed in architecture, thread count and profile. [Earlier matched results](../../../../kern/evidence/compact-followup/README.md) · [Historical targeted rerun](../../../../kern/evidence/compact-followup/router-standard-retest.json)

**Execution scope.** Both runners reconstructed the same public EC2 QCOW2, verified its SHA-256, mounted ext4 read-only, and ran its installed b13077 ARM64 executable, Q4_K_M weights, standard typed compiler, adaptive streaming profile and evaluator. The product selected routing from each unmodified prompt. Each run had 4,294,967,296 bytes of cgroup memory, zero swap, four allowed CPUs, a 400% quota, an unprivileged user, loopback only, and kernel-level denial of IPv4 and IPv6 socket creation. The eight original supported prompts included the preregistered numeric-list mean replacement for the unsupported min/max control. Six subsequent cases completed the fourteen. The files and original scorer were digest-checked. Only the scorer's evaluator import was redirected to the installed isolated worker. The two genuine graphical EC2 trials per model are reported separately. These userspace measurements used the runner kernel; guest boot, UEFI replay and physical Mac performance have separate evidence. [Frozen original oracle](../../../../kern/evidence/compact-pair/oracle.json) · [Replacement](../../../../kern/evidence/compact-pair/oracle-extra.json) · [Six subsequent cases](../../../../kern/evidence/compact-followup/new-holdout.json) · [Native GUI trials](../arm64-ec2-native/README.md)

Each retrieved ZIP matched GitHub's published digest. The per-model directories contain the original programs, model identities, environment, request measurements and scores. Run `python3 summarize.py` from this directory to reproduce the aggregates. [Workflow and runner](https://github.com/tahirmahm/neinOS/tree/1dc58118b4f98a52a0d28fc235d136c1c6430ed5/components/verification/kern/native_arm64) · [Artifact IDs and archive hashes](artifacts.json) · [Extracted-file digests](SHA256SUMS)
