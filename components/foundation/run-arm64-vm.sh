#!/usr/bin/env bash
# Run a Fedora-derived ISO in a disposable, offline ARM64 VM.
set -euo pipefail

if [[ $# != 2 ]]; then
    printf 'Usage: %s VERIFIED_ISO NEW_RUN_DIRECTORY\n' "$0" >&2
    exit 2
fi

iso=$(realpath -e -- "$1")
firmware=${NEINOS_ARM64_FIRMWARE:-/usr/share/qemu-efi-aarch64/QEMU_EFI.fd}
qemu=${NEINOS_QEMU_ARM64:-qemu-system-aarch64}
output_dir=$2
if [[ ! -r "$iso" || ! -r "$firmware" ]]; then
    printf 'A readable ISO and ARM64 EFI firmware are required.\n' >&2
    exit 1
fi

mkdir -m 700 -- "$output_dir"
run=$(realpath -e -- "$output_dir")
# QEMU's option parser uses commas as delimiters. Keep the QMP socket path short.
if [[ "$iso$run" == *,* || ${#run} -gt 85 ]]; then
    printf 'Use comma-free paths and a run directory path no longer than 85 characters.\n' >&2
    exit 1
fi

# Fedora ARM64 live media is a hybrid image. Expose it as a block device
# so the guest can rediscover its live filesystem after the UEFI handoff.
exec "$qemu" \
    -machine virt,gic-version=3 -accel tcg,tb-size=512 -cpu max -smp 4 -m 4096 \
    -bios "$firmware" -nodefaults -no-reboot \
    -device virtio-gpu-pci -device qemu-xhci -device usb-kbd -device usb-tablet \
    -drive "if=none,id=live,format=raw,readonly=on,file=$iso" \
    -device virtio-blk-pci,drive=live,bootindex=0 \
    -display none -nic none \
    -qmp "unix:$run/qmp.sock,server=on,wait=off" \
    -chardev "socket,id=serial,path=$run/tty.sock,server=on,wait=off,logfile=$run/serial.log" \
    -serial chardev:serial
