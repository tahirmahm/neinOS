#!/bin/bash
# Host setup only. Run as root on the disposable official ARM64 runner.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -e "$1")
image="$work/neinos-0.4-kern-complete-arm64-ec1.qcow2"
root="$work/root"
out="$work/evidence"
[[ $(uname -m) == aarch64 && $EUID -eq 0 ]]
mkdir -m 755 "$root" "$out" "$work/private-home"
# Repeat verification before root mount, including callers outside Actions.
digest=$(sha256sum "$image" | cut -d ' ' -f1)
[[ $digest == f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221 ]]
qemu-img check -f qcow2 "$image"
qemu-img info --output=json -f qcow2 "$image" | jq -e '."backing-filename" == null and ."virtual-size" == 17179869184' >/dev/null
device=
mode=
cleanup() {
    if mountpoint -q "$root"; then umount "$root"; fi
    if [[ $mode == nbd ]]; then qemu-nbd --disconnect "$device"; fi
    if [[ $mode == loop ]]; then losetup --detach "$device"; fi
}
trap cleanup EXIT
if modprobe nbd max_part=16 && [[ -b /dev/nbd0 && ! -e /sys/block/nbd0/pid ]] &&
    qemu-nbd --format=qcow2 --read-only --connect=/dev/nbd0 "$image"; then
    mode=nbd
    device=/dev/nbd0
else
    qemu-img convert -f qcow2 -O raw -S 4096 "$image" "$work/ec1.raw"
    device=$(losetup --find --show --read-only --partscan "$work/ec1.raw")
    mode=loop
fi
partx --update "$device" || true
udevadm settle --timeout=20
mapfile -t roots < <(lsblk -lnpo NAME,PARTTYPE "$device" | awk 'tolower($2)=="b921b045-1df0-41c3-af44-4c6f280d3fae" {print $1}')
[[ ${#roots[@]} == 1 && $(blockdev --getro "$device") == 1 ]]
mount -t ext4 -o ro,noload,nosuid,nodev "${roots[0]}" "$root"
cmp "$root/usr/share/neinos-kern/release.json" "$here/../../../../evidence/sprint4/distribution/ec1/release.json"
uid=$(awk -F: '$1=="neinos"{print $3}' "$root/etc/passwd")
gid=$(awk -F: '$1=="neinos"{print $4}' "$root/etc/passwd")
[[ $uid =~ ^[1-9][0-9]*$ && $gid =~ ^[1-9][0-9]*$ ]]
chown "$uid:$gid" "$work/private-home" "$out"
chmod 700 "$work/private-home"
cpus=$(python3 -c 'import os; cpus=sorted(os.sched_getaffinity(0)); assert len(cpus)>=4; print(",".join(map(str,cpus[:4])))')
python3 - "$out/host.json" "$digest" "$mode" "$cpus" <<'PY'
import os, sys, json, fcntl, platform
from pathlib import Path
out, digest, mode, cpus = sys.argv[1:]
kvm = {"device_present": Path("/dev/kvm").exists(), "used": False}
try:
    with open("/dev/kvm", "rb", buffering=0) as device:
        kvm["api_version"] = fcntl.ioctl(device, 0xAE00, 0)
except OSError as exc:
    kvm["errno"] = exc.errno
Path(out).write_text(json.dumps({"scope": "Native EC1 userspace on the runner kernel; fresh application processes",
    "host_arch": platform.machine(), "host_kernel": platform.release(), "kvm": kvm, "qcow2_sha256": digest,
    "root_mount": mode + " read-only ext4 noload", "cpus_requested": cpus}, indent=2) + "\n")
PY
systemd-run --quiet --wait --pipe --collect --service-type=exec \
    -p MemoryMax=4294967296 -p MemorySwapMax=0 -p CPUQuota=400% -p "AllowedCPUs=$cpus" -p TasksMax=128 -p 'RestrictAddressFamilies=AF_UNIX AF_NETLINK' \
    /usr/bin/unshare --mount --pid --fork --kill-child --net --ipc --uts --propagation private \
    "$here/namespace.sh" "$work" "$uid" "$gid"
