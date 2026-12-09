# Compact compiler model comparison

The corrected compact 2B model produced the requested numerical behaviour on two of eight supported independent worksheets, including both edited inputs per worksheet. The 0.8B model passed none. Both models produced a plausible-looking worksheet for the unsupported collection reduction. Neither model qualified for unattended natural-language synthesis on this workload.

| Metric on the eight supported requests | Qwen3.5 0.8B | Qwen3.5 2B |
| --- | ---: | ---: |
| Returned a validated program | 8/8 | 6/8 |
| Correct defaults and numeric behaviour across all three settings | 0/8 | 2/8 |
| Correct numerical behaviour plus every quoted label | 0/8 | 0/8 |
| Correct observations, including partial successes | 1/24 | 6/24 |
| Needed the built-in second attempt | 2/8 | 4/8 |
| Median host request time | 3.54 s | 13.96 s |
| Host request range | 3.08–18.85 s | 6.27–36.19 s |
| Peak inference-worker RSS | 717,068 KiB | 1,457,316 KiB |

The 0.8B model reproduced the complete cutting worksheet from the system prompt on six supported requests, including arithmetic and collection tasks. It also copied that worksheet's formula into the drying-rack request. Its parcel worksheet expanded the three initial weights into individual scalar fields. Users could not replace them with a variable-length list.

The 2B model correctly handled a subtraction with negative and zero edited answers, and a mean over lists of three different lengths. Both results used labels different from the ones requested. It used the supplied defaults as literal operands on the first attempt for three supported requests. On the darkroom multiplication request its retry still used literals; the validator correctly rejected both attempts. Other errors included an extra overflow check with no floor at zero, a missing intermediate kiln charge, and treating output formulas as editable fields. For the unsupported list min/max control, both models returned graphs with the wrong inputs or outputs.

These observations identify two candidates for a future experiment: requiring at least one declared reference in each sampled formula, and revising the sole worked example that the small model frequently copied. Either change would need a new independently preregistered comparison and image-level measurements. This experiment preserved the frozen compiler and model selection.

## Reproduction

The primary [oracle](oracle.json) has SHA-256 `2c084f72ef7826d77e0574d650b1f7f85465cc30f5d599612568f94d848360e8`. The [supplemental oracle](oracle-extra.json) has SHA-256 `66afffc812d3acc9746720969ff7374f04daedc5dfb675747f362a025e592994`. The anonymous scores were hashed before unmasking: `4fd0873963a2f52248b6e13c2d27a209a340840329486dfbb8a60d23a4fe517b`. The [results](results.json) retain the generated source per attempt, validation result, compiled graph, token counts, process timing and every evaluated value.

Run on Linux x86_64 with an existing checkout containing the pinned commit, both cataloged GGUF files, the extracted runtime under `$MODEL_CACHE/x64/llama-b13077`, bubblewrap, taskset and Python 3. Choose a new output directory and an allowed logical CPU.

```sh
KERN_SOURCE=/path/to/checkout MODEL_CACHE=/path/to/model-cache \
  PAIR_OUT=/path/to/new-results CPU_ID=4 ./repeat.sh
```

## Method

The frozen product commit is `cfef7602c8c568f306c4a0007372c87666de326c`. Both models use its packaged compact scalar or numeric-collection grammar, 360-second deadline, same pinned b13077 x86_64 llama.cpp runtime and the cataloged Q4_K_M weights. Each request uses a fresh process and temporary model-manager home. File caches may be warm. The host is an AMD EPYC 9V45 with a four-core cgroup quota. This comparison uses one logical CPU (4) and the lowest ordinary scheduling priority. Timing includes model hash verification, worker startup, generation, any automatically requested repair and cleanup. RSS measures the inference worker’s Linux high-water mark.

An independent reviewer wrote the primary eight requests and their expected default and two edited outputs without consulting the compiler or either model. Files were hashed before inference. The initial minimum/maximum-of-a-list case exceeds the current SIS operation set. It is an unsupported control. The reviewer separately registered a ninth case using the supported mean reduction before any output from either model was inspected. The eight supported cases determine semantic scores. The collection requests exercise automatic routing through the normal `synthesize(prompt)` entry point, with no explicit collection flag.

The runner orders the original eight cases from the SHA-256 of their oracle, masks the model identity as X or Y and alternates which model runs first per case. The supplemental case comes last. Each request receives its prompt text only. The scorer sees a model alias and anonymous program or failure, plus expected results. It has no model identity, runtime measurements or generation source. It binds ports first by normalized name, then input defaults where unique, then declared order. Candidate operators, expected outputs and alternate output bindings play no role in binding. The grader runs the returned DAG with defaults and two sets of edits. Passing requires the right number of model-declared editable inputs and results, matching input defaults and correct typed answers at all three points. Lowered literal constants and intermediate steps are omitted from port counts. A second score also requires every quoted field and result label verbatim. Missing ports, failure to compile, unsupported requests that return an incorrect program and output errors are reported in the results.

The scorer evaluated the returned Objective and its defaults as generated. The paired run paused between completed requests during the independent ARM64 time-budget measurement. The runner resumed from complete rows. All synthesis takes place in a network namespace that contains the loopback interface only. The independent guest trials assess guest latency and the Complete-image release gate.
