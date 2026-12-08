# DELTA ARM64 Foundation

DELTA uses the pinned official Debian 13 ARM64 genericcloud disk for its
UEFI partition layout and ext4 root, with the standard Debian ARM64 kernel,
labwc and Liquid. The donor cloud kernel lacks virtio GPU DRM support. The
standard kernel supplies the driver and becomes the primary GRUB entry. The
original cloud kernel remains available for text-mode recovery.

The minimal Fedora route remains viable if a persistent signed build pipeline
is established. The Genesis Fedora KDE image ran heavy live-root, Plasma and
update-service workstreams. The Debian route was chosen because it supplies a
small persistent UEFI starting disk and a signed, snapshot-resolvable ARM64
package closure for the proposed labwc session. A same-resource performance
comparison with a purpose-built minimal Fedora image remains pending.

The desktop is native Wayland. greetd opens one local, unprivileged user
session at each boot and the normal greeter handles login after logout. Its
`neinos` account starts with a locked password, and the image contains no
credentials. The root filesystem and `/home/neinos` persist on the disk.
You can set a local password and enable local sudo from the VM console on
tty2. Use Ctrl+Alt+F2, enter `SETUP`, and follow the system password prompts.
Ctrl+Alt+F1 returns to the graphical session. The setup service is one-shot
once the password has been set.

## Reproduce the build

On Debian, install qemu-utils, qemu-system-arm, qemu-efi-aarch64, curl,
xorriso, e2fsprogs, dpkg-dev, Python 3 and debian-archive-keyring. Build tools
run as the task user. The production stage provided to Foundation contains
`usr/bin/neinos-shell`, `usr/bin/neinosd`, the daemon's user unit and the
associated Liquid files. Only its `usr` and `etc` trees are installed.

```sh
f=components/foundation
disk=build/debian-13-genericcloud-arm64-20261208-2686.qcow2
"$f/fetch-delta-base.sh" build
"$f/prepare-delta-debs.sh" "$disk" build/delta-debs
"$f/build-delta-arm64.sh" "$disk" build/delta-debs /path/to/stage build/neinos-delta-arm64.qcow2 build/provision
qemu-img create -f qcow2 -F qcow2 -b "$(realpath build/neinos-delta-arm64.qcow2)" build/delta-cold.qcow2
"$f/run-delta-arm64-vm.sh" build/delta-cold.qcow2 build/delta-cold
```

The cache scripts extract the donor package status from the digest-pinned
ext4 root without mounting it. APT verifies Debian's signed snapshot
indexes, resolves the ARM64 closure against that status, and each archive
is checked against the signed Packages SHA-256. A read-only NoCloud seed
carries that cache and the software stage into the disposable build guest.
The provisioning NIC is a guest-private QEMU user network with
`restrict=on` and no port forwards. It serves the donor's initial DHCP
configuration. Package installation uses the seed files and requires no
guest Internet access. The final VM runner starts with no NIC or seed and
the provisioned disk disables cloud-init. Ordinary Debian APT sources stay
available for signed package updates once the user enables networking.

The scripts make the inputs and package closure reproducible. State created
by guest installers can vary across runs. Verify each artifact using its own
SHA-256 sidecar. A Foundation-only test can set `NEINOS_DELTA_BASE_ONLY=1`
while staging Liquid and leaving the runtime out of the platform test.

## Boot and recovery

For a UTM trial on Apple Silicon, use UTM's QEMU backend with ARM64 hardware
virtualization enabled. Attach a clean writable copy of the qcow2 as the
VirtIO system disk, enable UEFI, and choose a VirtIO GPU display. Leave the
boot media empty and use four vCPUs and 4 GiB RAM for parity with cloud
verification. The cloud QEMU runner uses software emulation. UTM hardware
virtualization performance requires a separate test on an Apple Silicon host.

Keep an unmodified copy of the qcow2 before updates or trials. Restore that
copy to roll back the guest disk, including the user profile. GRUB retains
the donor cloud kernel for console recovery. No instructions here modify
host storage, macOS partitions or the host bootloader.

## Refresh a sealed platform

A platform-only build can be reused after its desktop and persistent storage
are verified. The refresh copies and validates only the staged application
layer. It boots a disposable writable child with the platform's ARM64 kernel
and initramfs through an explicit local recovery run, overlays the read-only
seed within the guest, powers off, and flattens the child. No staging service
or recovery kernel arguments are installed in the output.

```sh
f=components/foundation
"$f/refresh-delta-arm64.sh" build/neinos-delta-base.qcow2 /path/to/complete-stage build/neinos-delta-arm64.qcow2 build/refresh
qemu-img create -f qcow2 -F qcow2 -b "$(realpath build/neinos-delta-arm64.qcow2)" build/final-cold.qcow2
"$f/run-delta-arm64-vm.sh" build/final-cold.qcow2 build/final-cold
```

Cold verification boots a fresh writable child through EFI and GRUB without
the seed. QEMU opens the release disk read-only as the child's backing file.
The release checksum stays valid while test settings persist in the child.
