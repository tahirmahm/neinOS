# Foundation

Genesis ARM64 live media uses Fedora KDE Desktop Live 44-1.7 and the Fedora
dracut live updates hook. This keeps KWin Wayland, systemd, the Fedora kernel
and the firmware boot chain supplied by the base distribution. The build does
not require a privileged host, loop mounts or changes to a host bootloader.
The live image has an ephemeral writable layer. Persistent installation of the
Genesis payload is a separate operation.

## Build the image

Install Bash, coreutils, binutils, Python 3 with pip, curl, xorriso and
isomd5sum. On Debian, virtualization additionally requires qemu-system-arm and
qemu-efi-aarch64. The coordinator's cross-build supplies Linux AArch64
`neinosd` executable. Staging also includes `neinosctl` if supplied.

Run these commands from the repository root with the correct binaries and unit
paths. The output directories given to the staging and VM scripts must be new.

```sh
foundation=components/foundation
"$foundation/fetch-base.sh" build
"$foundation/stage-arm64.sh" /path/to/arm64/binaries components/liquid packaging/neinosd.service build/arm64-stage
"$foundation/compose-arm64-iso.sh" build/Fedora-KDE-Desktop-Live-44-1.7.aarch64.iso build/arm64-stage build/neinos-0.1-genesis.arm64.iso
(cd build && sha256sum --check neinos-0.1-genesis.arm64.iso.sha256)
checkisomd5 build/neinos-0.1-genesis.arm64.iso
```

Staging verifies the ELF machine type and the hashes of the Python wheels. It
installs the isolated Qt for Python runtime below `/usr/lib/neinos/python`.
ISO composition verifies the base digest, pins filesystem timestamps with
`SOURCE_DATE_EPOCH`, replays the original EFI layout and embeds the generated
media checksum. Artifact hashes apply to the particular tool versions and inputs
used for the build.

## Verify the guest

Run the VM in one terminal and capture actual guest pixels in another.

```sh
components/foundation/run-arm64-vm.sh build/neinos-0.1-genesis.arm64.iso build/arm64-guest
components/foundation/qmp.py build/arm64-guest/qmp.sock capture build/arm64-guest/desktop.ppm
```

The packaged ISO starts from the first GRUB entry automatically. For a comparable
Fedora baseline, select the first GRUB entry on the unmodified ISO (its default
entry includes a media scan). Use the same QEMU version, four emulated QEMU max-model ARM
vCPUs, 4 GiB RAM and the same sampling procedure for both images. QEMU serial
logs are written to the run directory and the guest has no network device.
The private `tty.sock` also exposes the serial console when the guest enables it.
For other firmware layouts, set `NEINOS_ARM64_FIRMWARE` to an AArch64 EDK2 ROM.

At the guest desktop, start neinOS Palette from the application menu. In Konsole,
check `systemctl --user status neinosd` and use the CLI to exercise the daemon
socket. Capture guest screenshots and save test evidence separately from sources.

The QMP helper can send a single key or a chord with `keys KEY [KEY ...]` and
stop the disposable VM with `quit`.
