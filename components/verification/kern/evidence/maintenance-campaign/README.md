# Independent maintenance and revision verification

One offline session exercised F–J on integration commit `5ff0f8234d39e114ee8f98f74757feef4e3be486`. It includes the revision-receipt change `8cae0db` and strict ancestry change `13a5fcc`. The two SIS programs and additive patch came directly from earlier held-out, real Qwen3.5-2B acquisitions. Their source digests appear in the session log. The programs are the thesis reading planner and the printing worksheet. The operator bound the planner's numerical output to each of two separately saved print worksheets to exercise shared execution.

The run used Debian x86-64, Python 3.13, Qt 6.8.2, PySide6 6.8.2.1, the native Qt software renderer and a fresh home. Its network namespace contained only loopback, the installed model directory had no GGUFs, and the model manager was set to disabled. The entire descendant process tree ran at nice 19 on CPU 0. No new acquisition, packaged ARM64 cold boot or systemd login occurred in this session.

| Phase | Observed outcome |
| --- | --- |
| F | Two real Searchlight maintenance panels selected the same source revision, reviewed its output and authorized updates through the native button. The GUI process exited. The ordinary `maintenance.py serve` process then consumed the grants and entered `do_select` waiting for file events. A separate process edited the source while the GUI was closed. |
| G | Each new source generation caused two independent commits. Each generation's journal contains one physical dispatch and one shared subtraction. Linux traced exactly two isolated evaluator children of this daemon for those two batches. |
| H | On initial activation, both print worksheets computed 465 − 140 = 325. Changing days from five to six changed the source output from 140 to 168. Both targets retained the unchanged 465 and committed 297. The two traces identify the same subtract operation as the beneficiary of sharing. |
| I | After the ordinary daemon had stopped, the verifier held a real evaluated child candidate at the production publication boundary. An intervening root edit returned `stale_lineage` with the immediate parent unchanged. Both parents then refreshed. Revoking the parent's grant between a second child evaluation and commit returned `unauthorized` and suspended the child. Both rejected attempts left its original record and sole receipt intact. |
| J | A second native process reopened a persisted target with 269 displayed. Editing Sheets from 15 to 20 rendered 20 × 31 − 196 = 424. Its Inspector showed five revision digests. Attempting to generate another workspace displayed “Synthesis is disabled. Choose an installed model in KERN Models.” The number of saved Objectives stayed constant. |

The full process trace contains 17 successful execs, including 13 isolated deterministic evaluator launches across setup, maintenance, concurrency interleavings, editing and storage checks. It contains zero llama-server execs and zero connect calls. Two native UI processes used the ordinary application entry point. The harness selected combos by stable keys and invoked the real QML button method for authorizations. It used the real workspace input, paste and Apply controls for the final edit. The disabled synthesis attempt called the native application's generation slot. [Session log](session.json) · [OS process and network trace](child-process-network.strace)

## Revision publication

An injected SQLite archive write failure during an actual program extension rolled back every affected table. The verifier compared all rows of the Objective pointer, snapshots, capability definitions, capability state and literal computation cache before and after the failed transaction. A successful extension then calculated 1,329 from 443 × 3. Restoring version 1 returned the original program and result of 443 at revision 3. A stale writer could not create another receipt. The verifier independently hashed the raw BLOB for every retained snapshot and matched the public receipt list after reopening the store.

A separate real-time test let a two-second deadline expire after staging a fourth snapshot and registry writes in a writer transaction. The verifier read and rehashed that fourth snapshot inside the transaction. The final fence returned `late`, kept the journal entry for one dispatched worker and rolled back the staged writes. All five tables returned to their prior contents and revisions 3, 2 and 1 remained visible. This case inserted a delay at the publication boundary. All other clock readings, SQL and worker results were real.

## Reproduce

Run the following inside a fresh, disposable offline Linux guest or network namespace. Install the tested source tree at `/usr/share/neinos-kern` and make Debian Qt Quick, Python bindings, strace and the isolated evaluator available. Use a fresh home and empty KERN store. The harness intentionally requires an empty database and no installed model weights. To choose another source tree, set `QA_KERN_ROOT` to it. Native launch also needs its ordinary Sprint III design/workflow files and installed font configuration.

```sh
export QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QUICK_CONTROLS_STYLE=Basic
strace -f -qq -e trace=execve,connect -s 150 -o /tmp/kern-maintenance.strace \
    python3 -B components/verification/kern/maintenance_campaign.py session /tmp/kern-session
```

The recorded run pinned the instrumented process to CPU 0 with `nice -n 19 taskset -c 0` and used a 1280×800 Qt offscreen configuration at 96 dpi. Searchlight chose its normal 720×540 workspace and 685×440 generation window. File capture follows a short draw wait. Run the following installed-source suites with `PYTHONPATH=/usr/share/neinos-kern` to check the original cases as well. This verifier observed 22 maintenance/window, three observation-closure and 13 store tests pass.

```sh
python3 -B -m unittest discover -s /usr/share/neinos-kern/tests -p 'test_maintenance*.py'
python3 -B -m unittest discover -s /usr/share/neinos-kern/tests -p test_observation_closure.py
python3 -B -m unittest discover -s /usr/share/neinos-kern/tests -p test_objective_store.py
```
