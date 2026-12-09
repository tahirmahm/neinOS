#!/bin/bash
# Private mount, PID and network namespaces; no inherited checkout or token.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$1 uid=$2 gid=$3
root="$work/root"
out="$work/evidence"
group=$(awk -F: '$1=="0" {print $3}' /proc/self/cgroup)
[[ -n $group && $group != / ]]
mount -t proc -o nosuid,nodev,noexec proc "$root/proc"
mount -t tmpfs -o mode=755,nosuid,nodev tmpfs "$root/sys"
mkdir -p "$root/sys/fs/cgroup"
mount --bind "/sys/fs/cgroup$group" "$root/sys/fs/cgroup"
mount -o remount,bind,ro "$root/sys/fs/cgroup"
mount -t tmpfs -o mode=755,nosuid tmpfs "$root/dev"
for name in null zero random urandom; do
    touch "$root/dev/$name"
    mount --bind "/dev/$name" "$root/dev/$name"
done
mkdir -m 1777 "$root/dev/shm"
mount -t tmpfs -o mode=1777,nodev,nosuid tmpfs "$root/tmp"
install -o root -g root -m 444 "$here/trial.py" "$root/tmp/trial.py"
install -o "$uid" -g "$gid" -m 700 -d "$root/tmp/runtime"
mount --bind "$work/private-home" "$root/home/neinos"
mount --bind "$out" "$root/mnt"
status=0
for phase in generate reopen; do
    env -i PATH=/usr/bin:/bin HOME=/home/neinos USER=neinos LANG=C.UTF-8 XDG_RUNTIME_DIR=/tmp/runtime \
        QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QUICK_CONTROLS_STYLE=Basic \
        /usr/sbin/chroot --userspec="$uid:$gid" --groups="$gid" "$root" \
        /usr/bin/setpriv --no-new-privs /usr/bin/python3 -I -B /tmp/trial.py "$phase" \
        > "$work/$phase.private-log" 2>&1 || status=$?
    python3 "$here/telemetry.py" "$work/$phase.private-log" "$out/$phase-runtime.json"
    [[ $status == 0 ]] || break
    if [[ $phase == generate ]]; then
        jq -e '(.outcomes | length) == 1 and .outcomes[0].child_reaped and (.outcomes[0].peak_model_rss_kib > 0) and any(.events[]; .predicted_tokens > 0)' "$out/$phase-runtime.json" >/dev/null
    else
        jq -e '.outcomes == [] and .events == []' "$out/$phase-runtime.json" >/dev/null
    fi
done
exit "$status"
