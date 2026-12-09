#!/bin/bash
# The host inspector observes /proc only. The runner's private database and model are never opened.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(realpath -e "$1"); disk="$work/neinos-0.4-kern-complete-arm64-ec2.qcow2"; root="$work/root"; evidence="$work/evidence"
[[ $EUID == 0 && $(uname -m) == aarch64 ]]
qemu-img check -f qcow2 "$disk" | tee "$evidence/qemu-img-check.txt"
qemu-img info --output=json -f qcow2 "$disk" | jq -e '.format == "qcow2" and ."backing-filename"==null and ."virtual-size"==17179869184'
mkdir "$root"
qemu-img convert -f qcow2 -O raw -S 4096 "$disk" "$work/guest.raw"
dev=$(losetup --find --show --read-only --partscan "$work/guest.raw")
cleanup() {
    if mountpoint -q "$root"; then umount -R "$root"; fi
    losetup --detach "$dev"
}
trap cleanup EXIT
udevadm settle --timeout=20
mapfile -t roots < <(lsblk -lnpo NAME,PARTTYPE "$dev" | awk 'tolower($2)=="b921b045-1df0-41c3-af44-4c6f280d3fae"{print $1}')
[[ ${#roots[@]} == 1 && $(blockdev --getro "$dev") == 1 ]]
mount -o ro,noload,nosuid,nodev -t ext4 "${roots[0]}" "$root"
kern="$root/usr/share/neinos-kern"
cp "$kern/release.json" "$evidence/"
jq -e '.source_commit=="957a189f2b1e60f70b5fa90a8569c97f2322ec46" and .edition=="complete"' "$evidence/release.json"
(cd "$kern"; sha256sum --strict -c "$here/installed.sha256")
cp "$here/installed.sha256" "$evidence/installed.sha256"
uid=$(awk -F: '$1=="neinos"{print $3}' "$root/etc/passwd"); gid=$(awk -F: '$1=="neinos"{print $4}' "$root/etc/passwd"); [[ $uid =~ ^[1-9][0-9]*$ && $gid =~ ^[1-9][0-9]*$ ]]
mount --bind /proc "$root/proc"
mount -t tmpfs -o mode=755,nosuid tmpfs "$root/dev"
touch "$root/dev/null"
mount --bind /dev/null "$root/dev/null"
mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs "$root/tmp"
mkdir -p "$root/tmp/checks/tests" "$root/tmp/observation"
chown "$uid:$gid" "$root/tmp/observation"
install -m 444 "$here/client.py" "$root/tmp/checks/client.py"
assertion_file="$here/../../../kern/tests/test_sandbox.py"
printf '%s  %s\n' 2e2ee442b06d94edd1ae3e8239d1c156ba0cd264fe1d7335887d51853c3d5553 "$assertion_file" | sha256sum --strict -c -
install -m 444 "$assertion_file" "$root/tmp/checks/tests/test_sandbox.py"
for name in sandbox.py _kern_worker.py engine.py; do ln -s "/usr/share/neinos-kern/$name" "$root/tmp/checks/$name"; done
run_as_user() {
    env -i PATH=/usr/bin:/bin LANG=C.UTF-8 /usr/sbin/chroot --userspec="$uid:$gid" --groups="$gid" "$root" /usr/bin/python3 -I -B -S "$@"
}
run_as_user /tmp/checks/tests/test_sandbox.py -v > "$evidence/regressions.txt" 2>&1 || { cat "$evidence/regressions.txt"; exit 1; }
cat "$evidence/regressions.txt"
run_as_user /tmp/checks/tests/test_sandbox.py --inspect-filter > "$evidence/normal-denials.txt"
grep -Fxq 'four denied calls' "$evidence/normal-denials.txt"
run_as_user /tmp/checks/client.py > "$evidence/client.json" &
client=$!
python3 "$here/observe.py" "$root/tmp/observation" "$client" "$uid" "$gid" "$evidence/kernel-observation.json"
wait "$client"
cat "$evidence/client.json" "$evidence/kernel-observation.json"
