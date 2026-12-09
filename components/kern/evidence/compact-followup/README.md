# Standard 2B led the matched worksheet comparison

Use the standard Qwen3.5 2B Q4_K_M compiler for Complete. On the 14 supported preregistered requests it met every requested numeric behaviour, quoted label and edit check in 11 cases. The shorter function-call compiler passed four. An independently verified routing repair restored one more standard case, bringing its observed total to 12 of 14. The two remaining standard failures returned bounded errors.

| Model and compiler | Original eight, semantic / exact labels | Fresh six, semantic / exact labels | Median host time, original / fresh | Highest worker RSS across the two groups |
| --- | ---: | ---: | ---: | ---: |
| 0.8B standard | 5 / 3 | 3 / 2 | 10.77 / 11.60 s | 717,120 KiB |
| 2B standard | 6 / 6 | 5 / 5 | 17.85 / 20.73 s | 1,449,228 KiB |
| 0.8B shorter function-call source | 0 / 0 | 0 / 0 | 9.17 / 29.09 s | 725,184 KiB |
| 2B shorter function-call source | 3 / 3 | 1 / 1 | 21.22 / 20.46 s | 1,457,432 KiB |

“Semantic” requires correct typed defaults, port counts and answers at three independently specified input settings. “Exact labels” also requires verbatim quoted labels. All rows use the frozen dispatch rules in place when the independent prompts were preregistered. The [method and sources](METHOD.md) describe masking, the worker and scoring.

The shorter source reduced 2B's median prompt size from 300.5 to 152 tokens in the original group and from 289 to 140 in the fresh group. Its median completion length increased from 118.5 to 131 tokens and from 130.5 to 178.5, respectively. It blocked constant-only formulas, but models still invented extra editable ports, duplicated inputs and misunderstood requested operations. The 2B standard source repeatedly chose text concatenation for a numeric product, and referred to an earlier calculated firing charge using an undeclared input name. The validator rejected those two requests. Both standard models also rejected the unsupported collection min/max control during bounded validation.

The fresh signed-list request specified an “editable list” with a bracketed numeric default. The original router selected the scalar-only grammar, and 2B produced four scalar fields. Commit `d220013` recognizes an explicit list, array or series accompanied by a bounded numeric array. This was the only routed differently among the 15 requests, including the unsupported control. On repeating the original prompt, both real models generated one numeric-list field, preserved its label and passed all three values on their first attempts. These post-hoc results are reported separately from the fresh-six scores. [Route probe](routing-probe.json) · [Real rerun](router-standard-retest.json)

On the known seed-library and porch-trays requests, standard 2B passed every edit on its first attempts. Seed took 279 prompt and 118 completion tokens. Porch took 258 prompt and 86 completion tokens. The shorter compiler passed seed at 130 and 123 tokens but rejected porch after two attempts. [Standard sentinels](standard-sentinels.json) · [Shorter source sentinels and ARM64 grammar checks](sentinels.json)

The comparison ran on x86_64 with one inference thread. A 4 GiB ARM64 guest must independently qualify the selected compiler's cold latency, memory and reliability.

| Frozen records | Original | Fresh holdout |
| --- | --- | --- |
| Standard | [Standard eight](standard-original.json) | [Standard six](standard-holdout.json) |
| Shorter function-call source | [Named-call eight](named-original.json) | [Named-call six](named-holdout.json) |
