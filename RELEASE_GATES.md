# Sprint IV release gates

The current engineering verdicts, including qualification still in progress, are in the [Sprint IV gate ledger](evidence/sprint4/gates.md).

# Sprint III release gates

These product gates replace the Delta judgments. The founder's rejection reopens visual coherence, usability, intelligence, workflows and distribution for 0.3.

| Gate | Required Sprint III evidence | Status |
| --- | --- | --- |
| 1 Visual coherence | The founder rejected Sprint III’s appearance. Visual work closed and complete image packaging stopped at staging. The native trials remain archived for their technical evidence. [Engineering handover](docs/sprint3-handover.md#archived-visual-experiments) | Fail |
| 2 Genuine materials | Solid is implemented in the installed labwc compositor. Frost and Liquid render their own image in the native gallery. Desktop backdrop blur and refraction are pending. [Renderer evidence](docs/adr/0003-upstream-shell-materials.md) | Fail |
| 3 Everyday usability | Native setup, scale, Control Centre, Files, durable document save and Firefox local rendering passed. Revision 2 launched a persistent real editor from Command. Graphical password enrollment and public UTM browsing remain open. [Guest evidence](evidence/sprint3/) | Partial |
| 4 Standalone intelligence | The exact revision 2 disk installed its model offline, cancelled one run without writing, and created an approved two-document report using three model calls under the NEON QEMU profile. The default SVE2 TCG profile timed out. [Independent runtime verification](components/verification/evidence/sprint3-candidate-2-guest-review.md) | Pass for the scoped NEON trial |
| 5 Workflows | The packaged GUI saved, ran and replayed an offline search workflow, opened its real match and replayed it again after cold restart with the model inactive. Cancellation and report workflows require separate packaged verification. [Restart replay](evidence/sprint3/candidate-1/workflow-after-restart.png) | Partial |
| 6 Delta | Independent revision 2 GUI verification changed a source, retained two results, recomputed four and approved a corrected artifact. The original and corrected files were both read back. [Packaged selective repair](evidence/sprint3/candidate-2/#live-projects) | Pass for the deterministic recipe |
| 7 Security | Separate-process broker checks passed authorization, approval, cancellation, revocation and conflict handling. Same-UID callers share the local trust boundary. [Security](SECURITY.md) · [Revision 2 fixture](evidence/sprint3/guard-fixture-candidate-2.json) | Fail for isolation |
| 8 Performance and persistence | Host pointer latency and emulated preflight rates are recorded. Representative hardware load and the complete persistence sweep remain pending. [Measurements](PERFORMANCE.md) | Partial |
| 9 Distribution | The revision 2 GitHub draft contains the sealed engineering disk and checksum. Authenticated closeout readback matched every byte and the SHA-256. [Delivery verification](evidence/sprint3/delivery.md#revision-2) · [UTM setup](components/foundation/SPRINT_III.md) | Pass for the engineering draft |
| 10 Founder acceptance | Actual M1 MacBook Air UTM trial by the founder. | Pending founder test |

## Archived Delta results

# Phase II release gates

The v5 ARM64 disk is an internal development artifact. Each verdict below
uses the current evidence and the alpha acceptance criteria.

| Gate | Verdict | Evidence and remaining checks |
| --- | --- | --- |
| 1 Usability | **FAIL** | Three UEFI launches reached the desktop. The packaged terminal, launcher, Control Center and palette responded. Firefox created a writable profile and displayed a local page. The full fresh-user sweep, graphical setup, connected browsing, device checks and UTM stress test remain open. [Firefox run](evidence/phase2/arm64-v5-firefox.txt) · [Guest checklist](components/verification/guest-acceptance.md) |
| 2 Visual identity | **PASS** | Native v5 framebuffer shows the n/9 mark, branded top panel, mountain wallpaper, floating dock and original pictograms. [ARM64 desktop](evidence/phase2/arm64-v5-desktop.png) |
| 3 Intelligence | **PASS** | On the exact ARM64 image, the packaged daemon used the pinned Qwen backend over a private model-only relay. It selected two authorised documents, verified their facts and created the reviewed output. The founder's isolated web-research workflow remains open. [ARM64 model test](components/verification/evidence/arm64-v5-model-observations.md) |
| 4 Extensibility | **FAIL** | The packaged ARM64 runtime installs, discovers, activates, invokes, revokes and removes data-only manifests selecting compiled transforms. General third-party plugin execution, isolation and agent-selected capability invocation remain open. [Guest IPC checks](evidence/phase2/arm64-v5-offline-smoke.txt) |
| 5 Delta | **PASS** | Persistent Intent revision, changed-source invalidation, selective repair, digest-equivalent recomputation and stale-effect denial were observed through real IPC. A live local model showed reuse and a subsequent rerun. [Live Intent](evidence/phase2/qwen-intent-smoke.txt) · [DeltaBench](components/delta/evidence/) |
| 6 Security | **FAIL** | Broker tests passed default deny, scope, cancellation, revocation, stale source and destination conflict. The Unix socket trusts same-UID applications. Broader process isolation and third-party plugin containment are unverified. [Security boundary](SECURITY.md) |
| 7 Performance | **FAIL** | ARM64 TCG timing and exact artifact sizes are recorded. Matched whole-system trials, GUI response distributions and Apple Silicon load testing remain open. [Measurements](PERFORMANCE.md) |
| 8 Persistence | **PASS** | A clean reboot of the same installed v5 disk changed the boot ID and preserved the 125% Wayland setting, authorised FTS result and saved workflow. The service started automatically and replayed the saved workflow. [Reboot records](evidence/phase2/arm64-v5-persistence.json) |
| 9 Distribution | **FAIL** | The boot-verified persistent disk has a checked SHA-256, recovery instructions and an authenticated founder download during the Cloud environment's lifetime. GitHub rejected release asset upload with HTTP 401. Durable binary distribution and the UTM trial remain open. [VM guide](components/foundation/DELTA.md) |
