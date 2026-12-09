# Workflows and Live Projects

Launch `neinos-workflows` from the application menu. `neinos-workflows live-projects` opens the Live Projects tab. The application uses native PySide6 and Qt Quick controls with the sibling nein Liquid module.

## Workflows

Create a named offline workflow with one or more **Find project files** or **Check system service** steps. The move buttons order the saved steps. A run uses the installed scheduler and current authorization. The run log records actual match counts. **Show current matches** requests a fresh read of the authorized index and shows filenames at the time of that request. Old runs can be replayed through the scheduler without inference.

A **Project report** recipe stores an objective and a destination filename. Set up a local model and authorize a project folder in Intelligence. The recipe waits for the selected managed model to be ready before starting the report. Inspect the exact proposed text, destination and source list, then approve or cancel. Each new report run needs its own review. Choose a new filename to publish a second version.

## Live Projects

Create a project with an existing brief and a separate amounts file containing one whole number on each line. Use visible files in the authorized project folder with filenames such as `brief.txt` and `amounts.txt`. **Check for changes** repairs the persistent Intent and reports the measured reuse and recomputation. **Preview output** shows the recomputed report. **Approve and save** creates a new file under the verified broker approval. An existing output is preserved. If a source changes during review, check again and review the new result.

## Security and persistence

The GUI checks for the private same-user socket and uses the existing v1 broker. Authority, budgets, cancellation, revocation and one-time approvals remain server-owned. Workflow recipes, compact run references and Live Project metadata are stored in a private local SQLite library. Draft contents and approval seals remain in memory. Report creation and Live Project publication use the broker's create-new behavior. Executions retain their saved step definitions for accurate history and replay.

The exposed actions are deliberately bounded. Report inference needs an optional local model. The current Live Project recipe uses deterministic calculation. Workflow scheduling, arbitrary program execution, external effects and the general graph editor are outside these screens.

## Native test

In an isolated Wayland session, run the packaged application sources and shared design module against the daemon:

```sh
python3 components/liquid/workflows/tests/live_workspace.py \
  --daemon integration/target/release/neinosd --captures build/workflow-captures
```

The test uses disposable synthetic project files and Qt input events on the actual native window. It verifies saved recipes, live matching files, replay, stale approval rejection, selective repair, exact publication, and reopened state. With inference disabled it verifies the model setup message. Pass `--model qwen2.5` with a real local provider on `127.0.0.1:11434` to test a report, cancel it, and approve a new draft. The model check compares the actual artifact with the reviewed text and checks the relevant source files and facts. Host tests establish behavior for that configuration. The release image and its UTM configuration need their own acceptance tests.
