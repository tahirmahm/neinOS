# KERN Sprint IV integration contract

The baseline is 7a72e055dbd563a42ddcc5a93e1c68efe1db6dbb. Read docs/sprint3-handover.md and docs/kern/design-references.md. Worktrees are siblings of the integration checkout under /workspace/work. Use Python 3 standard library for portable runtime code. Source directory components/kern is installed at /usr/share/neinos-kern, beside its ui subdirectory. Existing Sprint III IPC remains private to its existing trusted clients.

## Semantic instruction set, version 1

An Objective is the single persistent intent abstraction. The model emits only a candidate program. The service supplies Objective ID, original request, revision, created/updated metadata, state and dependency provenance. JSON example:

```json
{"version":1,"title":"Material estimate","fields":[{"id":"length","label":"Length","kind":"number","default":4},{"id":"width","label":"Width","kind":"number","default":3}],"outputs":[{"id":"area","label":"Area","op":"multiply","args":["length","width"]}]}
```

Fields have kind number, text or boolean and matching primitive defaults. Field/output IDs match [a-z][a-z0-9_]{0,31}, unique in a program. Operands name fields or outputs. Numeric add/subtract/multiply/divide/min/max have two arguments. concat takes two texts. equals takes two values of the same kind. select takes a boolean condition and two values of the same kind. References form a typed DAG. Validate on generation, storage and execution. Reject cycles, unknown keys, nonfinite values, invalid arities/types and resource limit violations. Graph code has no instructions for system access. Errors must leave the last committed revision intact. Bounds and grammar live with executable validation.

## Python contracts

- components/kern/engine.py supplies validate(program), evaluate(program, values) -> dict of all output IDs to values, both raising ValueError for invalid inputs. Store-backed execution must run through sandbox.py. components/kern/store.py supplies Store(path=None) with create(prompt, program), get(id), list(), update(id, values, revision), compose(title, objective_ids). Returns plain JSON dictionaries. A full record has id, prompt, program, values, results, revision. The list returns full records or records with id/title (title inside program also permitted). Composition snapshots source revisions with provenance and remaps identifiers. Reopening on a later system session uses the same durable state. Execution specialist owns these two modules, its tests, and scheduler modules. 
- components/kern/sandbox.py supplies run(program, values) -> output dict, delegating to engine.evaluate inside an isolated subprocess, fail closed. No access to files after startup, sockets, model services or process creation inside the evaluator. Security specialist owns this module and its tests. The parent remains trusted. Communicate isolation limits accurately.
- components/kern/synthesis.py supplies synthesize(prompt) -> validated SIS dict or actionable exception. Launch configured local model on demand, use llama.cpp grammar/schema constraints, bound retries/time, reclaim resources, keep optional stronger providers opt-in. Model specialist owns this module and adjacent model data, services, tests. Preserve the existing Sprint III inference service. Expose candidate selection to packaging.
- components/kern/ui/launch.py is Searchlight and generated workspace host. Import store and synthesis from the parent directory. Use an asynchronous worker for synthesis and execution. Store.create persists only after validated preview or explicit create intent. Reopen, edit and compose saved Objectives. Native editable fields and calculated outputs must have real bindings. UI specialist owns components/kern/ui.
- Desktop specialist owns components/liquid/shell and components/liquid/settings. Integrate Searchlight as neinos-searchlight. Keep existing application features, expose the existing model manager through normal navigation and use mature file management.
- Verification owns components/verification/kern. Capture evidence and independently inspect actual UI and exact guest when available. Founder visual approval precedes final packaging. Two independent visual reviewers verify reference access before reviewing.
- Agent 00 owns packaging, foundation image integration, top-level docs, release gates, and rebasing/merging tested checkpoints.

## Acceptance

Separate test fixtures, host inference, guest runs and release-image observations. Record exact source/image/model hashes, prompt, generated SIS, interactions, state after cold reboot with inference unavailable, guest RSS/peak memory and latency. Exercise a held-out prompt and compare candidates at 4 GiB. Keep distribution metadata fail-closed when measurements or the model license are missing. Preserve Sprint III regression and test the 150% Settings confirmation and packaged model service. Never substitute static scenes for live captures.

## Integrated Objective APIs

| Entry point | Behavior |
| --- | --- |
| `Store.versions(id)`, `Store.lookup(input_kind, output_kind)` | Discover installed immutable definitions and compatible ports. |
| `Store.apply_patch(id, patch, revision, values=None)` | Validate a bounded additive change, retain edited fields and publish against the expected revision. |
| `Store.rollback(id, version, revision)` | Restore a pinned definition under a new record revision. |
| `Store.compose(title, objective_ids, links=None)` | Create an independent compilable graph. A typed link pins its source and connects a result to a field. |
| `Maintenance.authorize(...)`, `suspend(id)`, `revoke(id)` | Bind managed Objective ports using a bounded grant. The daemon can update authorized records after clients close. A commit must still match its source, target, grant and budget. |
| `synthesize_patch(prompt, base_program)` | Return validated additions. Searchlight presents the original and proposed definitions before explicit application. |

Inspection returns concrete source versions, per-revision traces and committed field values. Restarting a client reads committed results from its private durable store. The native UI and database are trusted user-session components. The execution worker consumes sealed data and returns bounded values. [Worker boundary](../SECURITY.md) · [Executable contracts](../components/kern/tests/)
