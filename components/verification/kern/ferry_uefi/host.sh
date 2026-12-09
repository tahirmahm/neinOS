#!/bin/bash
set -euo pipefail
probe=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$FERRY_RUN/evidence"
cd "$FERRY_RUN"
curl -fsSL --retry 3 'https://raw.githubusercontent.com/tahirmahm/neinOS/6a0c8a64a578acb1b639783c25f23b819d1a60ed/downloads/EC2/download-ec2.sh' -o download.sh
echo '103d373c760a9dcb33c827f2295ca62f98d97d4c4411bfeeaf1baeea9e6f3916  download.sh' | sha256sum --strict -c -
sh download.sh
xorriso -as mkisofs -V KERNTEST -J -R -o qa.iso "$probe/media"
qemu-system-aarch64 --version > evidence/qemu-version.txt
exec /usr/bin/python3 "$probe/host.py"
