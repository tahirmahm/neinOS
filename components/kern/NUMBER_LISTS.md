# Numeric collections in SIS v1

A `number_list` port carries an ordered JSON array of zero to 32 finite numbers. Every element must satisfy the scalar number rules. Booleans, nested lists, text and integers outside the exact 53-bit range fail validation. These limits apply to defaults, edits, worker results, intermediate nodes and cached values. The existing limit of 64 total fields and outputs also applies. Snapshotting input arrays protects the published revision from a caller editing its array during execution.

| SIS operation | Arguments | Result |
| --- | --- | --- |
| `sum` | list | Sum. An empty list gives zero. |
| `mean` | list | Arithmetic mean. An empty list raises a validation error during evaluation. |
| `count` | list | Number of elements, including repetitions. |
| `scale` | list, number | Multiply each element by the factor, preserving order. |
| `filter_at_least` | list, number | Keep each element greater than or equal to the threshold, preserving order and duplicates. |

`equals` compares lists element by element. `select` can choose between two list operands. Integer totals must fit the scalar integer range. Mixed-number sums and means use a bounded exact binary-rational accumulator and round once to binary64. A nonfinite result or out-of-range integer fails the execution and leaves the previous committed revision available.

A lowered formula such as `mean(filter_at_least(scale(in_readings,in_gain),in_floor))` becomes three typed DAG nodes. The semantic compiler accepts these five named collection operations. List comprehensions, arbitrary lambdas, mutation, subscripting and user-defined traversal are outside the language. Each list operation visits at most 32 elements. Conditional branches retain the existing eager DAG evaluation rules.

Store lookup supports `input_kind="number_list"` and `output_kind="number_list"`. A list output connects only to a compatible list field. An isolated repair can consume an unchanged list at its boundary. Canonical cache signatures include the element order, number representations and type. Managed-source scope, commit fencing and the existing user-private cache rules still apply. Addition and rollback use the original SIS versioning mechanism.

Use `synthesize(prompt, collections=True)` to request the collection grammar explicitly. A prompt asking for a “numeric list”, “number series” or “list of numbers” also selects it. An extension to a list-valued base selects it automatically. Standard and compact scalar requests retain their measured scalar prompt and grammar. Both the standard worksheet syntax and the compact positional schema support array defaults in collection mode.

The host regression suite exercises formula lowering, actual isolated arithmetic, empty and oversized inputs, persisted edits, rollback, exact reuse and typed composition. An additional process reopened an Objective written by the pre-collection runtime at `6d80be0c7d2ef38692548ea396eb4e9741087668` and appended a list calculation. The llama.cpp b13077 grammar parser loaded the standard and compact collection grammars without inference. Actual held-out list synthesis and ARM64 guest behavior require separate evidence. [Regression tests](tests/test_number_lists.py)
