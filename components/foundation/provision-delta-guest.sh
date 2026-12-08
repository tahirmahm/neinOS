#!/usr/bin/env bash
# Executed only by cloud-init in the disposable ARM64 build VM.
set -euo pipefail

exec >/dev/ttyAMA0 2>&1
trap 'printf "DELTA_PROVISION_FAIL line=%d status=%d\n" "$LINENO" "$?"' ERR
printf 'DELTA_PROVISION_START\n'
seed=/run/neinos-seed
(
    cd -- "$seed/debs"
    sha256sum --check SHA256SUMS
)
printf 'deb [trusted=yes] file:%s/debs ./\n' "$seed" > /run/neinos-build.list
mkdir -p /run/neinos-apt-lists/partial
apt_args=(
    -o Dir::Etc::sourcelist=/run/neinos-build.list
    -o Dir::Etc::sourceparts=-
    -o Dir::State::lists=/run/neinos-apt-lists
    -o Acquire::Languages=none
)
export DEBIAN_FRONTEND=noninteractive
if [[ ! -e /usr/sbin/policy-rc.d ]]; then
    printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
    chmod 755 /usr/sbin/policy-rc.d
    temporary_policy=yes
fi
apt-get "${apt_args[@]}" update
mapfile -t packages < "$seed/delta-packages.txt"
apt-get "${apt_args[@]}" -o Dpkg::Options::=--force-unsafe-io --yes --no-install-recommends install "${packages[@]}"
if [[ ${temporary_policy:-} == yes ]]; then
    rm -f /usr/sbin/policy-rc.d
fi

if ! id neinos >/dev/null 2>&1; then
    useradd --create-home --shell /bin/bash neinos
fi
chmod 700 /home/neinos
install -d -m 700 -o neinos -g neinos /home/neinos/.mozilla
tar --extract --file "$seed/delta-stage.tar" --directory / --no-same-owner
sed -i 's/^127\.0\.1\.1[[:space:]].*/127.0.1.1 neinos-delta/' /etc/hosts
printf 'neinos-delta\n' > /etc/hostname

systemctl disable systemd-networkd.service systemd-networkd.socket systemd-networkd-wait-online.service
systemctl enable NetworkManager.service greetd.service neinos-account-setup.service
systemctl disable NetworkManager-wait-online.service
systemctl disable apt-daily.timer apt-daily-upgrade.timer
systemctl disable ssh.service ssh.socket unattended-upgrades.service 2>/dev/null || :
systemctl mask ssh.service ssh.socket unattended-upgrades.service
systemctl set-default graphical.target
update-grub

# Leaving the seed detached cannot activate cloud-init on future boots.
touch /etc/cloud/cloud-init.disabled
rm -rf /var/lib/cloud/instances /var/lib/cloud/seed
apt-get clean
rm -rf /var/lib/apt/lists/*
rm -f /etc/ssh/ssh_host_*_key /etc/ssh/ssh_host_*_key.pub /var/lib/systemd/random-seed
truncate -s 0 /etc/machine-id
install -d -m 755 /usr/share/doc/neinos
dpkg-query -W -f '${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n' \
    > /usr/share/doc/neinos/BASE-PACKAGES.tsv
sync
printf 'DELTA_PROVISION_PASS kernel=%s image=%s\n' "$(uname -m)" "$(df -h / | tail -1)"
poweroff
