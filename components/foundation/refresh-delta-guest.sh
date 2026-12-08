#!/bin/sh
set -eu

seed=/run/neinos-refresh
(
    cd "$seed"
    sha256sum --check SHA256SUMS
)
for package in "$seed"/*.deb; do
    if [ -f "$package" ]; then
        dpkg -i "$package"
    fi
done
tar --extract --file "$seed/runtime.tar" --directory / --no-same-owner
test -x /usr/bin/neinosd
test -x /usr/bin/neinos-shell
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
