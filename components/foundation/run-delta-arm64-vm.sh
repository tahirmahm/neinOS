#!/usr/bin/env bash
# UEFI, writable qcow2, optional read-only provisioning media, no guest NIC.
set -euo pipefail
if [[ $# -lt 2 || $# -gt 3 ]]; then
    printf 'Usage: %s DISK_QCOW2 NEW_RUN_DIRECTORY [READ_ONLY_SEED_ISO]\n' "$0" >&2
    exit 2
fi

disk=$(realpath -e -- "$1")
firmware=${NEINOS_ARM64_FIRMWARE:-/usr/share/qemu-efi-aarch64/QEMU_EFI.fd}
qemu=${NEINOS_QEMU_ARM64:-qemu-system-aarch64}
cpu=max
if [[ ${NEINOS_QA_NEON:-0} == 1 ]]; then
    cpu=max,sve=off,sme=off
fi
mkdir -m 700 -- "$2"
run=$(realpath -e -- "$2")
graphics=(-device virtio-gpu-pci -display none)
if [[ ${NEINOS_QA_VIRGL:-0} == 1 ]]; then
    case ${NEINOS_QA_VIRGL_DISPLAY:-gtk} in
        gtk|sdl) graphics=(-device virtio-gpu-gl-pci -display "${NEINOS_QA_VIRGL_DISPLAY:-gtk},gl=on") ;;
        *) printf 'NEINOS_QA_VIRGL_DISPLAY must be gtk or sdl\n' >&2; exit 2 ;;
    esac
fi
media=()
boot=()
network=(-nic none)
audio=()
if [[ $# == 3 ]]; then
    seed=$(realpath -e -- "$3")
    [[ "$seed" != *,* ]]
    media+=(-drive "if=none,id=seed,format=raw,readonly=on,file=$seed"
            -device virtio-blk-pci,drive=seed)
    network=(-netdev user,id=provision,restrict=on -device virtio-net-pci,netdev=provision,romfile=)
fi
if [[ ${NEINOS_QA_AUDIO:-0} == 1 ]]; then
    audio=(-audiodev none,id=qa -device virtio-sound-pci,audiodev=qa)
fi
if [[ -n ${NEINOS_QA_READ_ONLY_CDROM:-} ]]; then
    [[ $# == 2 && -f "$NEINOS_QA_READ_ONLY_CDROM" ]]
    cdrom=$(realpath -e -- "$NEINOS_QA_READ_ONLY_CDROM")
    [[ "$cdrom" != *,* ]]
    media+=(-device virtio-scsi-pci,id=qa_scsi
            -drive "if=none,id=qa_cd,media=cdrom,format=raw,readonly=on,file=$cdrom"
            -device scsi-cd,bus=qa_scsi.0,drive=qa_cd)
fi
if [[ ${NEINOS_QA_NETWORK:-0} == 1 ]]; then
    [[ $# == 2 ]]
    network=(-netdev user,id=qa -device virtio-net-pci,netdev=qa,romfile=)
fi
if [[ -n ${NEINOS_DELTA_REFRESH_KERNEL:-} ]]; then
    [[ $# == 3 && -r "$NEINOS_DELTA_REFRESH_KERNEL" && -r "$NEINOS_DELTA_REFRESH_INITRD" ]]
    boot+=(-kernel "$NEINOS_DELTA_REFRESH_KERNEL" -initrd "$NEINOS_DELTA_REFRESH_INITRD"
          -append "root=/dev/vda1 rw init=/bin/sh console=ttyAMA0,115200")
    network=(-nic none)
fi
[[ "$disk$run" != *,* && ${#run} -le 84 ]]
exec "$qemu" \
    -machine virt,gic-version=3 -accel tcg,tb-size=512 -cpu "$cpu" -smp 4 -m 4096 \
    -bios "$firmware" -nodefaults -no-reboot \
    "${graphics[@]}" -device qemu-xhci -device usb-kbd -device usb-tablet \
    -drive "if=none,id=system,format=qcow2,file=$disk" \
    -device virtio-blk-pci,drive=system,bootindex=0 \
    "${network[@]}" "${audio[@]}" \
    -qmp "unix:$run/qmp.sock,server=on,wait=off" \
    -chardev "socket,id=serial,path=$run/tty.sock,server=on,wait=off,logfile=$run/serial.log" \
    -serial chardev:serial "${media[@]}" "${boot[@]}"
