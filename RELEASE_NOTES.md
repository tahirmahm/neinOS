# neinOS 0.3 Sprint III engineering reference

Build source `2b7e23c31c6355dd1029aae001ed639847adc4d8` on the verified Delta baseline `d9f7fc826f72dc718e68a090ceb28d305988fac8`. The 16 GiB persistent ARM64 disk is delivered as `neinos-0.3-sprint3-arm64.qcow2`, exactly 972,488,704 bytes. SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`. GitHub authenticated readback matched the complete image. [Revision 2 draft](https://github.com/tahirmahm/neinOS/releases/tag/untagged-1cf0f9725fcad21f6972) · [Delivery verification](evidence/sprint3/delivery.md#revision-2)

The native desktop adds a centered dock, real window switching, Control Centre, searchable Settings and graphical display/appearance setup. Intelligence offers authorized project search and optional guest-local Qwen through Models. Workflows handles saved searches and scoped reports. Live Projects exposes the deterministic Delta repair path. The system uses Solid materials on labwc, with separate native gallery examples for Frost and Liquid. Core shares the local user's trust boundary.

Verify the image before booting a writable copy with four ARM64 vCPUs, 4 GiB RAM, UEFI, VirtIO disk and VirtIO GPU display. The founder rejected the Sprint III appearance. This image remains a draft engineering reference, with Apple M1 acceptance pending. [Engineering handover](docs/sprint3-handover.md) · [UTM, recovery and image build](components/foundation/SPRINT_III.md) · [Release gates](RELEASE_GATES.md) · [Known limitations](KNOWN_LIMITATIONS.md)

## Archived Delta development notes

# neinOS 0.2 Delta development build

The preserved [Genesis tag](https://github.com/tahirmahm/neinOS/tree/genesis-baseline)
records the previous release. DELTA uses a persistent ARM64 Debian disk with
labwc, Waybar, the native Qt palette, an ordinary Firefox ESR profile and
a signed package closure. The independent runtimes target Linux ARM64 and
x86-64. The x86-64 archive is a userspace package.

## ARM64 artifact

The v5 QCOW2 is 956,760,064 bytes and contains an 8 GiB virtual disk. Its
SHA-256 is `da1b1757ea0ac4b63e4ab7ae1bc890c260fef26f919548d6e8da528a1625c05e`.
It reached the branded labwc desktop from a cold UEFI boot in QEMU TCG on
x86-64. A clean reboot of a writable copy retained the 125% scale, scoped
memory and a saved workflow. See the [guest capture](evidence/phase2/arm64-v5-desktop.png)
and [persistence check](evidence/phase2/arm64-v5-persistence.json).

The deliverables also include userspace archives, a standalone Delta SDK,
source, an installed-package inventory, a CycloneDX SBOM and checksums.
[Toolchain source and supplemental notices](licenses/toolchain/) accompany
the image separately.

## Verify and boot

Use the exact artifact checksums alongside the downloads. Import a writable copy
of the ARM64 qcow2 into an ARM64 UEFI VM with 4 GiB RAM, 4 vCPUs, a VirtIO system
disk and VirtIO GPU display. Source instructions and a guest-only recovery path
are in [Foundation](components/foundation/DELTA.md). Do not use the test disk as
a host device or bootloader target.

## Workflows

The shell works with the daemon stopped. The Reports tab can propose an output
from an explicitly authorised local project when a local model is configured.
Review the exact output text and destination before approval. Pure Fabric
plugins and deterministic Intents can run offline. See [runtime setup](README.md)
and [DeltaBench](components/delta/README.md).

A packaged ARM64 test used a pinned Qwen server on the QA host through a
private relay. It selected two scoped reads and produced an approved report
with the expected facts. [ARM64 report verification](components/verification/evidence/arm64-v5-model-observations.md)

The [mandatory release gates](RELEASE_GATES.md) record the current verdicts.
See [known limitations](KNOWN_LIMITATIONS.md) for the UTM, security, desktop
configuration and distribution boundaries.
