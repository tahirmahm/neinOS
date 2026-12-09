#!/bin/sh
set -eu

seed=/run/neinos-refresh
(
    cd "$seed"
    sha256sum --check SHA256SUMS
)
set -- "$seed"/*.deb
if [ -f "$1" ]; then
    dpkg -i "$@"
fi
tar --extract --file "$seed/runtime.tar" --directory / --no-same-owner
test -x /usr/bin/neinosd
test -x /usr/bin/neinos-shell
if [ -f "$seed/kern" ]; then
    printf '%s  %s\n' 2ce14ca8419467b2af6a9349c6d3c092b5cf633fa6a7fb30f5c38be899bee725 /usr/bin/neinosd | sha256sum --check
    test -x /usr/lib/aarch64-linux-gnu/tumbler-1/tumblerd
    test -r /usr/share/dbus-1/services/org.xfce.Tumbler.Thumbnailer1.service
    test -x /usr/bin/neinos-searchlight
    test -x /usr/lib/neinos/llama/llama-server
    test -r /usr/share/neinos-kern/release.json
    /usr/bin/python3 -I -c 'import ctypes, sqlite3; ctypes.CDLL("libseccomp.so.2")'
    /usr/bin/python3 -I -B /usr/share/neinos/qa/kern-installed-files.py
fi
if [ -f "$seed/sprint3" ]; then
    test -x /usr/bin/neinos-system
    test -x /usr/lib/neinos/llama/llama-server
    # The initramfs usually grows the partition already. Verify the device
    # size before and after the fallback and expand ext4 in the build guest.
    minimum_size=16106127360
    if [ "$(blockdev --getsize64 /dev/vda1)" -lt "$minimum_size" ]; then
        growpart /dev/vda 1
    fi
    test "$(blockdev --getsize64 /dev/vda1)" -ge "$minimum_size"
    resize2fs /dev/vda1
    root_size=$(df -B1 --output=size / | tail -n 1)
    test "$root_size" -ge "$minimum_size"
    printf 'SPRINT3_ROOT_BYTES %s\n' "$root_size"
fi
# Keep inherited cloud-base services off, even when the owner later enables networking.
systemctl --root=/ disable ssh.service ssh.socket unattended-upgrades.service 2>/dev/null || :
systemctl --root=/ mask ssh.service ssh.socket unattended-upgrades.service
rm -f /etc/ssh/ssh_host_*_key /etc/ssh/ssh_host_*_key.pub /var/lib/systemd/random-seed
truncate -s 0 /etc/machine-id
install -d -m 755 /usr/share/doc/neinos
dpkg-query -W -f '${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n' \
    > /usr/share/doc/neinos/BASE-PACKAGES.tsv
sync
mount -o remount,ro /
printf 'DELTA_RUNTIME_STAGE_PASS\n'
poweroff -f
