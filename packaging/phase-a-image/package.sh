#!/bin/bash
set -euo pipefail
repo=$PWD
w="$RUNNER_TEMP/phase-a"
mkdir -p "$w"/{evidence,root,iso}
cd "$w"
curl -fsSLo download-base.sh https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/download-ec2.sh
sh download-base.sh
base=neinos-0.4-kern-complete-arm64-ec2.qcow2
echo "aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59  $base" | sha256sum -c -
rm -r EC2-download-parts
(cd "$repo/downloads/phase-a" && sha256sum -c SHA256SUMS)
xorriso -osirrox on -indev "$repo/downloads/phase-a/kern-phase-a.iso" -extract / "$w/iso"
qemu-img convert -O raw "$base" system.raw
offset=$(python3 -c 'import struct;f=open("system.raw","rb");f.seek(1056);print(struct.unpack("<Q",f.read(8))[0]*512)')
sudo mount -o loop,offset="$offset" system.raw root
trap 'sudo umount root || true' EXIT
sudo /usr/bin/python3 -I -c 'import runpy,sys,pathlib;m=runpy.run_path("iso/update.py");sys.argv=["update","install"];m["main"](pathlib.Path("root").resolve())'
sudo umount root
sudo mount -o ro,noload,loop,offset="$offset" system.raw root
sudo python3 "$repo/packaging/phase-a-image/audit.py" "$repo/evidence/sprint4/distribution/ec2/installed-files.json" >evidence/installed.json
sudo umount root
trap - EXIT
qemu-img convert -c -O qcow2 system.raw "$IMAGE"
rm system.raw
qemu-img check "$IMAGE" | tee evidence/disk-check.txt
qemu-img info --output=json "$IMAGE" | tee evidence/image-info.json | jq -e 'has("backing-filename")|not'
sha256sum "$IMAGE" | tee "evidence/$IMAGE.sha256"
echo "IMAGE_SHA=$(cut -d' ' -f1 "evidence/$IMAGE.sha256")" >> "$GITHUB_ENV"
