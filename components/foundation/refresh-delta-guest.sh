#!/bin/sh
set -eu

seed=/run/neinos-refresh
(
    cd "$seed"
    sha256sum --check SHA256SUMS
)
tar --extract --file "$seed/runtime.tar" --directory / --no-same-owner
test -x /usr/bin/neinosd
test -x /usr/bin/neinos-shell
# Keep inherited cloud-base services off, even when the owner later enables networking.
systemctl --root=/ disable ssh.service ssh.socket unattended-upgrades.service 2>/dev/null || :
systemctl --root=/ mask ssh.service ssh.socket unattended-upgrades.service
printf 'DELTA_RUNTIME_STAGE_PASS\n'
sync
poweroff -f
