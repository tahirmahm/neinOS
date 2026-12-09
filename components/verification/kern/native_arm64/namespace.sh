#!/bin/bash
# Private mount, PID and network namespaces; no inherited checkout or token.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$1 uid=$2 gid=$3 name=$4 variant=$5
root="$work/root"
out="$work/evidence/$name"
group=$(awk -F: '$1=="0" {print $3}' /proc/self/cgroup)
[[ -n $group && $group != / ]]
mount -t proc -o nosuid,nodev,noexec proc "$root/proc"
mount -t tmpfs -o mode=755,nosuid,nodev tmpfs "$root/sys"
mkdir -p "$root/sys/fs/cgroup"
mount --bind "/sys/fs/cgroup$group" "$root/sys/fs/cgroup"
mount -o remount,bind,ro "$root/sys/fs/cgroup"
mount -t tmpfs -o mode=755,nosuid tmpfs "$root/dev"
for device_name in null zero random urandom; do
    touch "$root/dev/$device_name"
    mount --bind "/dev/$device_name" "$root/dev/$device_name"
done
mkdir -m 1777 "$root/dev/shm"
mount -t tmpfs -o mode=1777,nodev,nosuid tmpfs "$root/tmp"
install -o root -g root -m 444 -t "$root/tmp" "$here/trial.py" "$here/ec2-cases.json"
install -o "$uid" -g "$gid" -m 700 -d "$root/tmp/runtime"
mount --bind "$work/private-home/$name" "$root/home/neinos"
mount --bind "$out" "$root/mnt"
if [[ $variant == optional-08 ]]; then
    touch "$root/tmp/alternative.gguf"
    mount --bind "$work/../alternative.gguf" "$root/tmp/alternative.gguf"
    mount -o remount,bind,ro "$root/tmp/alternative.gguf"
fi
if [[ $name == suite ]]; then
    sources="$here/../../../kern/evidence"
    install -m 444 -t "$root/tmp" "$here/oracle_suite.py" "$sources/compact-pair/oracle.json" \
        "$sources/compact-pair/oracle-extra.json" "$sources/compact-pair/score.py" "$sources/compact-followup/new-holdout.json"
    env -i PATH=/usr/bin:/bin HOME=/home/neinos USER=neinos LANG=C.UTF-8 XDG_RUNTIME_DIR=/tmp/runtime \
        /usr/sbin/chroot --userspec="$uid:$gid" --groups="$gid" "$root" \
        /usr/bin/setpriv --no-new-privs /usr/bin/python3 -I -B /tmp/oracle_suite.py "$variant" \
        2> "$work/suite.private-log"
    exit 0
fi
status=0
for phase in generate reopen; do
    env -i PATH=/usr/bin:/bin HOME=/home/neinos USER=neinos LANG=C.UTF-8 XDG_RUNTIME_DIR=/tmp/runtime \
        QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QUICK_CONTROLS_STYLE=Basic \
        /usr/sbin/chroot --userspec="$uid:$gid" --groups="$gid" "$root" \
        /usr/bin/setpriv --no-new-privs /usr/bin/python3 -I -B /tmp/trial.py "$phase" "$name" "$variant" \
        > "$work/$name-$phase.private-log" 2>&1 || status=$?
    python3 "$here/telemetry.py" "$work/$name-$phase.private-log" "$out/$phase-runtime.json"
    [[ $status == 0 ]] || break
    if [[ $phase == generate ]]; then
        jq -e '(.outcomes | length) == 1 and .outcomes[0].child_reaped and (.outcomes[0].peak_model_rss_kib > 0) and any(.events[]; .predicted_tokens > 0)' "$out/$phase-runtime.json" >/dev/null
        if [[ $variant == complete-2b ]]; then
            python3 "$here/export_state.py" "$work/private-home/$name" "$out"
        fi
    else
        jq -e '.outcomes == [] and .events == []' "$out/$phase-runtime.json" >/dev/null
    fi
done
exit "$status"
