# Native Searchlight generation and model-disabled replay

An independent tester drove the installed Qt controls using real keyboard and pointer events on x86-64 Debian. The offline 2B Q4_K_M model compiled a held-out printing worksheet in 52.601 seconds. The unsaved draft showed 443 for 15 sheets × 31 copies − 22 spoiled impressions. The Objective store had no new entry before Save. The tester clicked Save, persisted the model manager's disabled setting and started a new native process. The saved workspace then displayed 883 for 26 × 34 − 1. Its Objective ID and program digest remained identical across the change, and the revision advanced from 1 to 2. [Request](request.png) · [Draft](generated.png) · [Saved](saved.png) · [Edited](updated.png) · [Created record](generate.json) · [Edited record](edit.json)

The tester staged UI 9d1b722, model a38027d, execution cbe32d0 and isolation 4e2f86e. The Qt offscreen software renderer used a 1280×800 logical screen and a real QQuickWindow. The libraries were Debian Qt 6.8.2 and PySide6 6.8.2.1. Each process ran in a new loopback-only network namespace with a shared user directory, the install paths for the model and runtime, and llama.cpp b13077 x86-64. This trial covered a process restart. Cold boot and ARM64 are separate tests.

From the verification worktree, these were the three invocations, with the original staging directory and wrapper paths.

```sh
qa=/workspace/work/qa-sprint4
QA_KERN_STAGE=verify-big nice -n 8 "$qa/debqt/host" final-gui-home env \
    QT_QPA_PLATFORM=offscreen:configfile="$qa/display.json" /usr/bin/python3 \
    components/verification/kern/native_trial.py generate \
    --evidence "$qa/final-gui-create" --seed 7509243 --family printing
QA_KERN_STAGE=verify-big "$qa/debqt/host" final-gui-home \
    /usr/bin/python3 /usr/share/neinos-kern/models.py disable
QA_KERN_STAGE=verify-big "$qa/debqt/host" final-gui-home env \
    QT_QPA_PLATFORM=offscreen:configfile="$qa/display.json" /usr/bin/python3 \
    components/verification/kern/native_trial.py edit \
    --evidence "$qa/final-gui-edit" --generated "$qa/final-gui-create/generate.json"
```
