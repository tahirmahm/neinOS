# Extending a real generated workspace through Searchlight

The tester reopened the previously generated printing Objective from its saved revision 2 in a private copy of the user's database. Through Inspect and Extend the tester requested an editable Shifts field initially set to 3, and a weekly result equal to usable impressions × Shifts. The 2B Q4_K_M model produced an additive revision. In the native preview, all original fields and values survived, the old result remained 883 and the new result was 2,649. The saved program and input values stayed unchanged during review. Clicking Apply extension published capability version 2 as revision 3 of the same Objective. The independent automated check used the original output as a numeric oracle. Generation took 278.776 seconds on the x86-64 host with multiple simultaneous ARM TCG guests and lower scheduler priority. [Request](request.png) · [Preview](preview.png) · [Applied](applied.png) · [Proposal and saved record](extension.json)

The tester disabled the real model manager, then opened the saved Objective in a fresh native process. Changing Shifts from 3 to 5 recomputed the weekly result as 4,415. The tester used Inspect, Versions, Restore and the Yes confirmation to restore the prior capability. The new revision had the original program, all three original input values and both original results, including 883 usable impressions. The checked record contains the Objective ID, input hashes, program version and output provenance. [Recomputed result](recomputed.png) · [Confirmation](confirmation.png) · [Restored](restored.png) · [Edited and restored records](restored.json)

This trial used the previous native trial's environment, with model code from 68dd6d8. The original source database and evidence remained intact. The patch request was new to the preexisting code. Both trials drove QML controls using real pointer and keyboard events.

```sh
qa=/workspace/work/qa-sprint4
QA_KERN_STAGE=patch-big nice -n 8 "$qa/debqt/host" patch-home env \
    QT_QPA_PLATFORM=offscreen:configfile="$qa/display.json" /usr/bin/python3 \
    components/verification/kern/extension_trial.py --prior "$qa/final-gui-edit/edit.json" \
    --evidence "$qa/extension-real-2"
QA_KERN_STAGE=patch-big "$qa/debqt/host" patch-home \
    /usr/bin/python3 /usr/share/neinos-kern/models.py disable
cp -a "$qa/patch-home" "$qa/patch-replay-2-home"
QA_KERN_STAGE=patch-big "$qa/debqt/host" patch-replay-2-home env \
    QT_QPA_PLATFORM=offscreen:configfile="$qa/display.json" /usr/bin/python3 \
    components/verification/kern/extension_trial.py --prior "$qa/final-gui-edit/edit.json" \
    --applied "$qa/extension-real-2/extension.json" --evidence "$qa/extension-edit-2"
```
