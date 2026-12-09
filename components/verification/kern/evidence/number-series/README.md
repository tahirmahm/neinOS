# A model-generated numeric series and native signed chart

The reviewer committed the English request, defaults and expected results at 2918204 before running inference. The user asked for a print registration worksheet with a signed numeric list, a cutoff and a result retaining values at or above the cutoff in their original order. The model chose a typed list field, one scalar number and the SIS operation `filter_at_least`. No correction or second prompt was needed. [Preregistered request and oracles](preregistered.json) · [Request as entered](request.png) · [Generated native draft](draft.png)

| Stage | Editable inputs | Independently checked result |
| --- | --- | --- |
| Draft and explicit Save, revision 1 | Offsets −3, 4, −1, 2 and cutoff −1 | 4, −1, 2 |
| New Searchlight process with the persisted model disabled, revision 2 | Change first row from −3 to 6 | 6, 4, −1, 2 |
| Same model-disabled process, revision 3 | Change cutoff from −1 to 3 | 6, 4 |

The draft left SQLite empty until native Save. Reopening recovered the identical Objective, program and inputs. Both Apply operations preserved its ID and increased its revision. The test read the rendered result text and verified the order, signed direction and heights of the native chart bars. In the first chart the positive 4 rose 42 pixels above the zero line, negative −1 extended 10.5 pixels below it and positive 2 rose 21 pixels. In the final chart both positive values rose from the lower baseline. [Created record and geometry](generate.json) · [Reopened window](reopened.png) · [First list edit](revision-2.png) · [Cutoff control](edit-2.png) · [Final chart](revision-3.png) · [Edited records and chart measurements](edit.json)

The frozen runtime was e52ee5f and the committed native interface was 0ab012d. A clean user directory automatically selected the preinstalled 2B Q4_K_M model. The real b13077 x86-64 llama.cpp process used one CPU thread on CPU 0 at nice 19. Its command line named a private Unix socket and `--offline`. The process's network namespace exposed only loopback. The matching installed binaries used Debian Qt 6.8.2/PySide6 6.8.2.1, the native offscreen Qt Quick software scene, and a 1280×800 logical display. The QQuickWindow captures are individual windows. ARM64 guests were competing for CPU during this measurement. [Observed inference process](observed-runner.json) · [Verified runtime and UI digests](sha256.json)

The first generation took 51.478 seconds on a snapshot of the in-progress UI. The committed launcher subsequently changed the spelling of an equivalent keyword call. A fresh user repeated the **same request** on the exact committed interface in 50.837 seconds. Both trials passed. They count as one distinct synthesis task. The first runner recorded interface names from host-mounted sysfs. The committed-interface repeat used the kernel socket API and also sampled the inference child's own namespace. [Earlier generation](pilot-generate.json) · [Earlier disabled replay](pilot-edit.json)

On the first committed-interface replay the row edit passed, then a pointer click immediately after scrolling failed to focus the lower Cutoff control; that driver stopped before the second edit. Replaying a private copy of the exact pre-edit user state, native keyboard traversal reached Cutoff after the pointer missed it. The tester entered 3 and applied it. The lower control is visible with its focus border in the screenshot. [Interrupted pointer-only trial](pointer-trial.json)

From the verification worktree the exact committed-interface generation and completed replay used the private install-layout wrapper. A new copy of the user state was taken after persisting Disable and before any edit.

```sh
qa=/workspace/work/qa-sprint4
QA_KERN_STAGE=series-final "$qa/debqt/host" series-final-home env \
  -u OPENAI_API_KEY -u HF_TOKEN -u ANTHROPIC_API_KEY \
  QT_QPA_PLATFORM=offscreen:configfile="$qa/display.json" QT_QUICK_CONTROLS_STYLE=Basic \
  taskset -c 0 nice -n 19 /usr/bin/python3 -B components/verification/kern/series_trial.py \
  generate --evidence "$qa/series-final-generate"
QA_KERN_STAGE=series-final "$qa/debqt/host" series-final-home \
  /usr/bin/python3 -B /usr/share/neinos-kern/models.py disable
cp -a "$qa/series-final-home" "$qa/series-final-verified-origin"
cp -a "$qa/series-final-verified-origin" "$qa/series-final-replay"
QA_KERN_STAGE=series-final "$qa/debqt/host" series-final-replay env \
  QT_QPA_PLATFORM=offscreen:configfile="$qa/display.json" QT_QUICK_CONTROLS_STYLE=Basic \
  taskset -c 0 nice -n 19 /usr/bin/python3 -B components/verification/kern/series_trial.py \
  edit --prior "$qa/series-final-generate/generate.json" --evidence "$qa/series-final-edited"
```

On an installed system the same verifier defaults to `/usr/share/neinos-kern/ui`. Use a fresh private destination for each phase. Packaged ARM64 generation of this collection and persistence through an actual OS cold boot remain separate qualifications.
