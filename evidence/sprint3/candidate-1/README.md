# ARM64 candidate 1

The 972,292,096-byte QCOW2 has the checksum in [image.sha256](image.sha256). Source `efd2b2a13476bf7b52194e33d78fa413c1290c67`. The independent reviewer used a writable child of the sealed disk under QEMU 10.0.13 TCG, four ARM64 vCPUs, 4 GiB RAM, VirtIO GPU and audio, 1280×800 pixels and normal EFI boot. The initial boot had no NIC. The only supplemental medium was a read-only copy of the exact supported model.

The first graphical frame was recorded 84.793 seconds after launching the normal EFI boot. At 125% the original icons loaded, the dark window decoration updated and the setup footer remained clear of the dock. The reviewer completed setup and opened the real audio, appearance and display controls. [First run](first-run-100.png) · [Dark 125% setup](dark-scale-125.png) · [Control Centre](control-centre-125.png)

The reviewer authorized a new private folder, created two documents in the native editor and retrieved one through Intelligence with no model active. The native picker imported the pinned 491,400,032-byte GGUF and the managed ARM64 service became ready with the NIC absent. The native picker breadcrumb had low contrast in dark mode. [Model ready](model-active-offline.png) · [No-model search](authorized-search-no-model.png) · [Picker contrast issue](dark-file-picker-issue.png)

Two real GUI agent attempts failed with the earlier document execution timeout. The first failed frame was observed within 34.729 seconds of Start. A separate read-only query confirmed that both stored runs failed and produced no approval draft. [Agent timeout](agent-deadline.png)

The native workflow editor created and saved an offline file-search recipe, executed it, replayed it and opened its `release.txt` match. [Workflow editor](workflow-editor.png) · [Replayed match](workflow-replay.png)

A clean restart retained Dark appearance, 125% scale, the project document and saved workflow history. The workflow replayed again while the model service stayed inactive. Firefox rendered the exact saved local file. The VirtIO NIC acquired a DHCP address and default route. A public HTTPS page failed under Cloud, and the same direct HTTPS request also failed on the host. [Restart desktop](restart-desktop.png) · [Restart replay](workflow-after-restart.png) · [Firefox local document](firefox-persisted-document.png) · [Independent guest review](../../../components/verification/evidence/sprint3-candidate-1-guest-review.md)
