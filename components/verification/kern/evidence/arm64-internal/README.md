# Complete 0.8B image review on ARM64 QEMU TCG

**The two ordinary Searchlight requests both reached the bundled model and failed before producing a draft.** No generated capability was available to save, edit or reopen. The disabled model preference survived a normal cold boot, and the native UI then explicitly rejected a new synthesis request. This is an internal research image.

## Exact guest

Build source `ddd351fe2ff61c31ef0da0382cd7f2bb648bf42f`. The independently checked, standalone `complete-08-internal.qcow2` is 1,489,305,600 bytes with 16 GiB virtual capacity. SHA-256 `d8169be5e2b52eac30ace2e4672dad0dd79037fb058f18ef16b5b98747625b08`. The builder sidecar and independent `qemu-img check` passed. A single child backed by the sealed disk was created before boot 1, checked after both poweroffs, then reused for boot 2. A second checksum verification of the base passed at the end.

The repository VM runner launched two separate QEMU 10.0.13 processes using normal ARM64 EFI, four vCPUs, 4 GiB, `max,sve=off,sme=off`, TCG, VirtIO GPU and the child disk. Both invocations omitted the seed option. The recorded arguments contain `-nic none`, no shared directories and no direct kernel boot. The installed read-only QA probe reported `aarch64`, `/dev/vda1 ext4`, only `lo`, four processors and `MemTotal` 4,004,948 KiB. Both serial logs ended in `reboot: Power down`. M1 performance remains unmeasured. [VM arguments and image identity](image.json)

## Native test results

| Test | Observation |
| --- | --- |
| Bundled provider | Searchlight’s model page showed Qwen3.5 0.8B selected with no download. The guest catalog reported the 532,517,120-byte bundled GGUF. The active process used `/usr/lib/neinos/llama/llama-server`, a private Unix socket, `--offline`, three threads and CPU inference. Two provider PIDs were sampled across the two submissions, with maximum sampled RSS of 686,200 KiB. This counts observed processes, not HTTP requests. |
| Honey harvest | The tester entered a new editable worksheet request targeting `7 × 12 − 5 = 79`. Searchlight showed generation, followed by “The local model connection ended or timed out.” The terminal and Settings occupied the foreground during part of this wait, so the exact error time was not observed. The image has a 360-second inference budget. Other CPU-bound processes were active on this four-core-quota host. |
| Seed library | The second request targeted `17 + 8 = 25`. The observed UI was still generating 363.646 seconds after host submission, then displayed the same timeout by 370.892 seconds. Another model guest ran during the first portion of this trial. It powered off before the final five minutes. |
| Saved state | Read-only disk inspection found zero saved Objectives after each shutdown. The second-boot Objectives page invited the user to create their first Objective. The initial result, live altered inputs, save and replay gates remain unverified. |
| Model disabled | The tester selected **Disable synthesis** through Searchlight before closing boot 1. On boot 2 the manager reported `selected: disabled` and a new native request returned “Synthesis is disabled. Choose an installed model in KERN Models.” A user-session sampler obtained 91 samples over 144 seconds including that request with zero `llama-server` observations. Boot IDs changed from `34d4bdce-74f7-4dec-9711-fdd941d74b90` to `0d9b0702-d5fd-41ae-baed-eceb34c23101`. |
| Settings at 150% | The installed Settings window exposed both **Revert** and **Keep changes** inside the 1280×800 framebuffer. The tester clicked toward Keep as the window shifted. A later guest `wlr-randr` observation showed `Virtual-1` at `1.500000`. Offline user preferences contained only `setupComplete: true`. Persisted confirmation and watchdog rollback remain unverified. Already-open Searchlight and Terminal extended beyond the right edge during the scale change. The tester returned the display to 100% using `wlr-randr` to review the error. |
| Legacy model unit | `systemctl --user show` reported `WorkingDirectory=/usr/lib/neinos/llama`, `UnsetEnvironment=GGML_BACKEND_PATH`, `NoNewPrivileges=yes` and the installed `/usr/lib/systemd/user/neinos-model.service`. Its installed SHA-256 matched the source unit. This checks the loaded Sprint III service configuration. The new Searchlight synthesis has a separate on-demand process path. |

The preregistered numeric inputs and independent oracles are in [challenges.json](challenges.json). No test routine supplied a formula or a Workspace record to the guest. The full 1280×800 PNGs are native QMP screendumps. The first launch was delayed and opened a second Searchlight instance while Setup remained underneath. Fast virtual-key typing into that extra instance lost characters. The extra instance was closed before submission and the exact submitted prompt was visually checked in the remaining Create dialog. The observer also discarded an unsubmitted terminal command after the host keymap rejected the tilde key. The successful observer operated as the unprivileged desktop user. The terminal or Setup beneath the translucent Searchlight remained legible through portions of its chrome.

[First boot disk readback](first-readback.json) · [Second boot disk readback](second-readback.json) · [Settings preference readback](settings-readback.json) · [Separate supervised Wayfire visual review](wayfire-visual.md)

## Reproduction

Use the sealed disk and checksum sidecar in the same directory. `NEINOS_ARM64_FIRMWARE` can point to the host’s ARM64 EFI firmware. Each runner invocation stays in the foreground until a clean poweroff. Complete the graphical actions before starting the next invocation. `image_readback.py` requires a powered-off child, `qemu-img`, `debugfs` and room for a temporary sparse raw copy. It opens the ext4 partition without mounting it and the resulting SQLite copy in read-only mode.

```sh
sha256sum --check complete-08-internal.qcow2.sha256
qemu-img check complete-08-internal.qcow2
qemu-img create -f qcow2 -F qcow2 -b "$(realpath complete-08-internal.qcow2)" child.qcow2
NEINOS_QA_NEON=1 components/foundation/run-delta-arm64-vm.sh child.qcow2 boot-1
python3 components/verification/kern/image_readback.py child.qcow2 --work . > boot-1.json
NEINOS_QA_NEON=1 components/foundation/run-delta-arm64-vm.sh child.qcow2 boot-2
python3 components/verification/kern/image_readback.py child.qcow2 --work . > boot-2.json
sha256sum --check complete-08-internal.qcow2.sha256
```
