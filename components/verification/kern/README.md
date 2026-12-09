# Independent KERN verification

The three held-out prompt families test chained numeric operations, a capped flow and conditional selection. Each case requests specific editable labels and defaults. The oracle evaluates an initial state and a changed state independently of the generated graph. Keep the same seed across both candidate models, run every family and retain failures. Use a seed chosen after the candidate program and inference prompt are frozen.

## Candidate comparison

Run one fresh process per trial with the candidate selected in KERN Models. The API path calls the actual synthesizer and commits both revisions through the Objective store and evaluator. It does not open Searchlight. Use a separate new database and evidence path for every invocation.

```sh
python3 acceptance.py api --runtime /usr/share/neinos-kern --seed 42119 \
    --family printing --state printing.sqlite3 --evidence printing.json
```

Record the installed candidate GGUF and image SHA-256, runtime version, CPU profile, guest memory, success count, complete response time and process high-water RSS. The reported child maximum is a per-process high-water observation of reaped children. Collect peak **whole-guest** usage during synthesis separately. On Linux the clean child process measurement is in KiB. Native host, TCG and Apple Silicon results belong in separate comparisons.

## Packaged Complete edition

Before boot, verify the SHA-256 of the entire sealed release QCOW2 against its published digest. Check the backing chain using `qemu-img info --backing-chain`. Create one fresh writable child. Boot it with the unchanged foundation runner at four vCPUs and 4096 MiB, without a provisioning seed, transfer disc or NIC. Keep both boot directories and the overlay. Record the QEMU command, CPU profile and firmware.

Run the probe as the same ordinary desktop user. The QA script can be staged before sealing or entered from the serial console. Its presence does not provide inference, model data or any Objective fixtures. Copy it identically for both trials. Capture the full display through QMP independently of this probe.

1. In the first installed boot, run `python3 acceptance.py guest issue --evidence "$HOME/kern-qa"`. Enter the printed request using the global Searchlight shortcut, then activate Generate. Inspect every requested field and check the rendered calculation against the expected result. Capture the unsaved draft before clicking Save. Capture the saved workspace, model identity, elapsed time and peak guest memory. Record a mismatch as a failed trial before any correction. No manual model setup, import, provider overrides or auxiliary inference servers may be used for this journey.
2. Run `python3 acceptance.py guest observe --evidence "$HOME/kern-qa"`. It reads the saved record and checks requested defaults and output. In KERN Models disable synthesis, then shut down cleanly.
3. Cold-boot the same writable disk through normal EFI, still with no NIC or transfer media. Run `python3 acceptance.py guest reopen --evidence "$HOME/kern-qa"`. This checks the changed kernel boot ID, original revision/program, offline guest and disabled model. Open the saved Objective in Searchlight, apply the printed edits and capture the recomputed result.
4. Run `python3 acceptance.py guest replay --evidence "$HOME/kern-qa"`. It checks the original program, persisted ID, newer revision and expected value. The probe checks the actual preference and process list before and after the edit. Preserve the captures with both records, then recheck the backing image digest after guest shutdown.

The probe verifies observed configuration and records. Inspection of the actual Searchlight controls, packaging inputs, model runtime and host boot commands provides the remaining provenance. Existing Sprint III tests for Settings preview at 150%, model service discovery, Core, Guard, Workflows and DELTA are separate regressions.

## Visual review

In the founder asset manifest, compare the idle desktop with 07, Searchlight with 08, Control Centre with 09 and the open Files application with 10. The authoritative default wallpaper is 06. Use the five board specifications for individual components. Identify source revision, renderer, native or guest capture, display resolution, scale, app state and capture method. Compare positions, text hierarchy, clipping and functions by using the controls. Independently verify whether the compositor can actually sample and blur a changing background. Keep an unmodified framebuffer for each conclusion. A cropped Qt window supports review of the window itself. Founder visual approval and M1 usability remain separate checks.
