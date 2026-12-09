# Local model engineering trials

All files in this directory record x86-64 CPU runs in Debian 13 on an AMD EPYC 9V45 virtual machine. The CPU cgroup allowed four CPU-equivalents across five logical CPUs. Other compilation, verification, native UI and QEMU processes shared the machine. Every generation started a new llama.cpp b13077 process and verified the selected GGUF. The OS page cache was warm. Latencies include hashing, process startup, decoding, validation and cleanup. VmHWM is the model process's kernel-recorded peak resident size. Guest OS memory, installed-image observations and the independent reviewer's seeded trials belong in the separate verification evidence.

The five developer prompts checked initial and edited results. Four were first used after the initial packing grammar was designed. Their outcomes were subsequently visible during development of the formula compiler. Later repeats measure regressions. Independent prompts provide a separate quality test. A case only passed when both the defaults and new typed inputs produced the expected outputs.

| Compiler and environment | Model | Correct / 5 | Calls | Median seconds | Max model KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| Initial canonical instruction generation | 0.8B | 4 | 5 | 4.410 | 718140 |
| Canonical instruction generation, per-process 4 GiB address limit | 0.8B | 4 | 5 | 10.676 | 718180 |
| Canonical instruction generation, same limit | 2B | 4 | 5 | 12.405 | 1449680 |
| Nested formula grammar, three model threads, same limit | 0.8B | 3 | 7 | 15.315 | 717960 |
| Nested formula grammar, three model threads, same limit | 2B | 5 | 5 | 11.897 | 1450100 |
| Nested formula grammar, one permitted logical CPU, same limit | 0.8B | 3 | 8 | 19.472 | 716860 |
| Nested formula grammar, one permitted logical CPU, same limit | 2B | 5 | 5 | 28.081 | 1448932 |

The older canonical sampler missed the round-trip formula on both models. In the initial 0.8B trial it squared the one-way time, producing 9 instead of 6 and 16 instead of 8. The nested compiler accepts a single mathematical formula with multiple operations and checks the resulting instruction graph. The three-thread 2B trial took 9.644–15.456 seconds per worksheet. The three-thread 0.8B sign test hit its 360-second limit after CPU affinity was reduced mid-case to free host capacity for ARM emulation. In the one-thread repeat, the 0.8B route calculation was wrong and the sign request exhausted its validator retry. The one-thread 2B trial ranged from 14.631 to 149.604 seconds as competing workloads changed. These shared-host times cannot rank single-user hardware speed.

The pinned buffer reports at context 2048 show 497.39 MiB of mapped model data for 0.8B and 1211.05 MiB for 2B. Each has 24.00 MiB KV cache, 19.27 MiB recurrent state and 0.95 MiB output buffers. Compute buffers are 5.50 MiB and 7.25 MiB respectively. The allocated buffer values are subsets of the process memory measurements. The complete GGUF downloads were 532,517,120 bytes and 1,280,835,840 bytes. The exact revisions, upstream sources, SHA-256 digests and checked license accompany the catalog.

The 2B model first failed twice to generate an additive change because it redeclared old fields. The store kept the old Objective. Restricting fresh declaration names and presenting the old typed interface as read-only corrected the same request. The model added a reserve of 5 to a 9-crate worksheet with 108 mugs, yielding 103 available. After reopening the store in the same login with synthesis disabled, changing the reserve to 8 yielded 100. A second held-out extension of the twice-versioned interface added a price of 3.25 per available mug. With 103 available, the new output changed from 334.75 to 412 when the price changed to 4. The second test used the pure evaluation oracle. The replay script below also ran both changes through the isolated store API at source e888b39. Its three records show 108 mugs, 103 remaining, revenue of 334.75, and a disabled-provider edit yielding 412. A separate cross-process Disable operation interrupted an in-flight real request and reaped the server. Its wall time includes the time before cancellation was issued.

## Reproduction and provenance

The `x64-qwen*` files retain canonical-sampler results. The `formula-x64*` files retain the first formula trial. The `final-x64*` files include per-attempt proposed source, usage and validation errors. The 2B one-CPU run used `a38027d`. The 0.8B one-CPU run began after `8a3c353` extended the same deadline to the file hashing loop. Their prompts, sampler, grammar and compiler match. File digests in each capture identify the exact inputs of the run. `x64-patch-initial.json` records the failure before the extension fix. The successful extension sources are at `68dd6d8`.

From an integrated checkout with the verified catalog GGUFs and unpacked b13077 binary, run each candidate serially:

```sh
PYTHONPATH=components/kern taskset -c 4 nice -n 8 prlimit --as=4294967296 \
  python3 components/kern/bench_models.py \
  --models /path/to/verified-models --runtime /path/to/llama-b13077/llama-server \
  --candidate qwen3.5-2b --output /tmp/2b.json
```

Substitute `qwen3.5-0.8b` and a different output path for the smaller candidate. Choose an allowed CPU on another system. The first three-thread trials allowed the process CPU affinity of the original machine. To repeat both extension checks:

```sh
PYTHONPATH=components/kern taskset -c 3 prlimit --as=4294967296 \
  python3 components/kern/evidence/repeat_extensions.py \
  --models /path/to/verified-models --runtime /path/to/llama-b13077/llama-server
```

[Model configuration and license sources](../MODELS.md) · [Machine-readable model catalog](../models/catalog.json)
