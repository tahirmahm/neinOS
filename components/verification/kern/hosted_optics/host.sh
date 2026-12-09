#!/bin/bash
set -euo pipefail
tool=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OPTICAL_RUN/evidence" "$OPTICAL_RUN/media"
cd "$OPTICAL_RUN"
curl -fL --retry 3 -o download.sh https://raw.githubusercontent.com/tahirmahm/neinOS/6a0c8a64a578acb1b639783c25f23b819d1a60ed/downloads/EC2/download-ec2.sh
echo '103d373c760a9dcb33c827f2295ca62f98d97d4c4411bfeeaf1baeea9e6f3916  download.sh' | sha256sum --check
sh download.sh
curl -fL --retry 3 -o grim.deb 'https://deb.debian.org/debian/pool/main/g/grim/grim_1.4.0+ds-2+b2_arm64.deb'
echo '1b1b3feabc6b1283bf7c1747811e42428a847dd52fab64855b92deea3ef1658b  grim.deb' | sha256sum --check
dpkg-deb -x grim.deb observer
cp observer/usr/bin/grim media/grim
cp "$tool"/guest/*.py media/
xorriso -as mkisofs -V KERNTEST -J -R -o qa.iso media
Xvfb "$DISPLAY" -screen 0 1600x1000x24 -nolisten tcp -noreset -auth /dev/null >evidence/xvfb.log 2>&1 &
xpid=$!
trap 'kill "$xpid" 2>/dev/null || true' EXIT
for n in {1..20}; do if xdpyinfo >/dev/null 2>&1; then break; fi; sleep .3; done
glxinfo -B >evidence/host-glx.txt
qemu-system-aarch64 --version >evidence/qemu-version.txt
qemu-system-aarch64 -device help >evidence/qemu-devices.txt
grep -q 'virtio-gpu-gl-pci' evidence/qemu-devices.txt || { echo 'QEMU lacks the virtio-gpu GL plugin'; exit 1; }
/usr/bin/python3 "$tool/host.py"
