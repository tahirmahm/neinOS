# Sprint III foundation preflight

This intermediate artifact paired the runtime stage at `909a7356220214a3873208244491fd9ea6870c94` with the foundation builder at `79c471c`. It used the authenticated 34-package closure current at that revision. The sealed Delta V5 disk was the unchanged input identified by SHA-256 `da1b1757ea0ac4b63e4ab7ae1bc890c260fef26f919548d6e8da528a1625c05e`.

| Observation | Result |
| --- | --- |
| Image | `neinos-0.3-preflight.qcow2` at 973,078,528 bytes. SHA-256 `7d96ae56db3a9fbd136c091735bdccfd9b90c2f43c51a6e5121af60498ff9370`. QEMU image check passed. |
| Filesystem | 16 GiB virtual disk. 16,694,517,760 bytes of ext4 filesystem capacity at build time. About 13 GiB available after cold boot. |
| First run | Native graphical onboarding opened after normal UEFI boot from a fresh writable child. First-run image was observed within 90.823 seconds of the host launch. The operator completed the wizard through its controls. |
| Appearance and display | The dark preference changed the original menu bar, dock and Settings content. Server-decorated window titlebars remained light. Actual display scaling previewed 125%, reverted to 100% once without confirmation and kept 125% on a second trial. The floating dock overlapped the left footer area of the first-run window at 125%. |
| Audio | Native Control Centre identified `Virtio 1.0 sound (QEMU) Stereo`. The slider change was read back as `Volume: 0.76` using `wpctl`. This measures a software-backed virtual sink and UI/service integration. |
| Guest checks | `aarch64`, login shell umask `0077`, cloud-init disabled and SSH service, SSH socket and unattended upgrade service masked. The installed model server reported build 13077, commit `9b2d8001a` and Linux aarch64. |
| Model install | The packaged Files app mounted an optional read-only optical disc. The native Models picker selected the exact 491,400,032-byte GGUF and displayed its verified-installed state within 58.269 seconds of selection. |
| Model start | The packaged Start local model control activated the real `neinos-model` user service. An unprivileged request to `http://127.0.0.1:11434/v1/models` listed `qwen2.5`. The response was captured within 60.308 seconds of the click, including operator actions and frame capture. |
| Memory with model | A single readback with Thunar, Intelligence, Foot and the model active showed 1,019 MiB used of 3,911 MiB. `llama-server` had 688,168 KiB RSS. |
| Shutdown | `systemctl poweroff` shut down the writable child and QEMU exited cleanly. The original preflight SHA-256 verified afterward. |

QEMU 10.0.13 used four emulated ARM64 vCPUs, 4 GiB assigned RAM, the native VirtIO GPU display, virtual sound backed by QEMU's `none` audio driver and an optional read-only CD. The guest had no network device. The managed model ran inside the guest, using the installed service and runtime. The host retained the QA media and screenshots as separate inputs and evidence.

The missing Qt SVG image decoder was observed in the installed guest. The subsequent package manifest adds the authenticated `qt6-svg-plugins` archive. Full report execution, the final artifact, persistence across retry and Apple Silicon UTM performance require their own verification.
