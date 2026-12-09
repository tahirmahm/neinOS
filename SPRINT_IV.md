# neinOS 0.4 KERN

The integration branch starts at the official [Sprint III checkpoint](docs/sprint3-handover.md). Searchlight compiles a natural-language request into typed executable software, exposes its formulas for review and opens a native editable workspace. Saved Objectives execute through a constrained local worker. Open the Objective library to compose, extend or manage saved functionality. KERN Models manages synthesis independently of the Sprint III Intelligence provider.

The complete founder directive and original review images are available under `docs/kern/neinOS-KERN-handoff/` in each campaign worktree. The SHA-256 manifest and provenance are tracked in [Design references](docs/kern/design-references.md). See the [architecture](docs/kern/architecture.md), [runtime contracts](contracts/sprint4.md), [model catalog and runtime](components/kern/MODELS.md) and [independent acceptance procedure](components/verification/kern/README.md).

## Internal ARM64 candidates

Complete EC2 and Core EC2 are available over anonymous HTTPS for internal testing. Complete includes the verified 2B model. Its exact sealed disk generated a real worksheet offline, reopened the persisted Objective after a complete shutdown with the model disabled and correctly applied the next edit. EC1 remains available for comparison. [Downloads, checksums and UTM setup](docs/kern/utm-internal-candidate.md) · [Cold-boot evidence](components/verification/kern/evidence/arm64-ec2/) · [Core model manager](components/verification/kern/evidence/arm64-core-ec2/)

Use a fresh destination for each stage, build and VM run. The donor is the Sprint III revision 2 disk at SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`. Its installed ARM64 runtime is verified again during refresh. The KERN stage reinstalls the checkpoint's current native applications and user service.

```sh
packaging/stage-kern-runtime.sh core build/kern-core-stage
components/foundation/build-kern-arm64.sh build/sprint3.qcow2 \
  build/kern-core-stage build/neinos-0.4-kern-core-arm64.qcow2 build/core-refresh

packaging/stage-kern-runtime.sh complete build/kern-complete-stage qwen3.5-2b \
  build/Qwen3.5-2B-Q4_K_M.gguf
components/foundation/build-kern-arm64.sh build/sprint3.qcow2 \
  build/kern-complete-stage build/neinos-0.4-kern-complete-arm64.qcow2 build/complete-refresh
```

The Complete build uses the selected 2B model with the adaptive deadline and standard typed compiler. On the fixed 14-task native ARM64 comparison its exact-label score was 12/14. [Matched ARM64 scores](components/verification/kern/evidence/arm64-ec2-paired/) To evaluate the smaller candidate, use catalog ID `qwen3.5-0.8b` and its matching Q4_K_M file. Staging verifies model bytes against the pinned catalog and license. Complete stages exactly one automatically selected local model. Core stages the same runtime and native manager without model weights. Use the existing [ARM64 UEFI and QA runner](components/foundation/SPRINT_III.md) to boot a disposable writable child. The default QA command attaches no NIC. The source-built Sprint III path remains available separately.

## Research and review status

The independent engineering evidence records incorrect model outputs alongside correct ones. A structural validation pass is distinct from a correct answer to the user's request. The interactive draft displays actual formulas and supports comparison with expected values. [Host trials](components/verification/kern/evidence/host-worksheet/observations.md) · [Sprint III regression rerun](evidence/sprint4/checkpoint-regressions.json)

Sprint IV closed at EC2. Its normal ARM64 guest passed offline synthesis and persisted editing after cold boot. The calibrated Wayfire path passed on Linux SDL/VirGL. Floating 150% Settings failed, and the founder retains physical M1 and visual acceptance. [Gate ledger](evidence/sprint4/gates.md)

## Compositor and guest profiles

The image stage fetches checksum-pinned Debian packages for Wayfire, screen locking and native file previews. An offline build can use a populated archive cache supplied through `NEINOS_WAYFIRE_DEBS`. The deferred private refractor is optional. For an engineering build, set `NEINOS_WAYFIRE_PRIVATE_BASE` to the calibrated ARM64 library built by the [compositor build procedure](components/liquid/materials/wayfire/). The guest installer verifies the component archives and registers them with Debian's package manager. In a usable VirtIO 3D session, Auto selects Frost. Selecting Liquid requires the calibrated private library. A software display uses labwc.

To reproduce the Linux 3D guest test, make a writable qcow2 child, configure a host OpenGL display and set `NEINOS_QA_VIRGL=1 NEINOS_QA_VIRGL_DISPLAY=sdl`. The SDL frontend rendered the real EC2 Wayfire session. The default `gtk` frontend encountered a host EGL context error in two EC2 trials. Supply those variables for `components/foundation/run-delta-arm64-vm.sh`. With only the child and new run directory as arguments the guest gets four vCPUs, 4 GiB, EFI and no network or shared folder. The Linux runner uses TCG. The native Apple Silicon UTM trial requires its own observations. [Current gate ledger](evidence/sprint4/gates.md)

## Split delivery for a large image

A Complete image can exceed GitHub's 2 GiB limit for one release asset. Use `python3 packaging/split-kern-image.py IMAGE.qcow2 ORIGINAL_SHA256 NEW_PARTS_DIRECTORY` to produce 1,900 MiB parts, per-part checksums and the original whole-image checksum. Reassembly uses standard tools. From a new directory containing all downloaded assets, substitute the delivered basename below.

```sh
shasum -a 256 -c PARTS.sha256
cat IMAGE.qcow2.part-* > IMAGE.qcow2
shasum -a 256 -c IMAGE.qcow2.sha256
qemu-img check IMAGE.qcow2
```

Check the published asset count, read back every downloaded part, verify the reassembled disk and keep the original as an immutable base for writable UTM copies. Final release delivery requires a specific image and founder visual approval.
