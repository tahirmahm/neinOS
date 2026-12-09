#!/bin/bash
set -euo pipefail
template=$PWD/packaging/phase-a-image/download-template.sh
cd "$RUNNER_TEMP/phase-a"
tag=kern-phase-a-complete-download
git init -q publication
cd publication
git remote add origin https://github.com/tahirmahm/neinOS.git
git config credential.https://github.com.helper '!gh auth git-credential'
git config user.name Codex
git config user.email codex@users.noreply.github.com
mkdir -p downloads/Phase-A
cd downloads/Phase-A
split -b 1900M -d -a4 "../../../$IMAGE" "$IMAGE.part-"
sha256sum "$IMAGE".part-* > PARTS.sha256
cp "../../../evidence/$IMAGE.sha256" .
first=$(awk 'NR==1{print $1}' PARTS.sha256);second=$(awk 'NR==2{print $1}' PARTS.sha256)
test -n "$second" && test "$(wc -l < PARTS.sha256)" = 2
sed -e "s/neinos-0.4-kern-complete-arm64-ec2.qcow2/$IMAGE/g" -e "s!kern-ec2-download/downloads/EC2!$tag/downloads/Phase-A!g" -e "s/aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59/$IMAGE_SHA/" -e "s/ff2febf0df4b2b9fd9436d2b0b8cb412dc0fa400b7fd608b795e2e76cde49bb6/$first/" -e "s/a520e6319f35ff41852124521036f8ad992f38427b4715bd2dfcb9d151f7ab39/$second/" -e 's/EC2-download-parts/Phase-A-download-parts/g' "$template" >download.sh
for part in "$IMAGE".part-*; do
 sha=$(sha256sum "$part" | cut -d' ' -f1); size=$(stat -c %s "$part")
 obj="../../.git/lfs/objects/${sha:0:2}/${sha:2:2}/$sha"
 mkdir -p "$(dirname "$obj")"
 mv "$part" "$obj"
 git -c lfs.activitytimeout=240 lfs push --object-id origin "$sha"
 printf 'version https://git-lfs.github.com/spec/v1\noid sha256:%s\nsize %s\n' "$sha" "$size" >"$part"
done
cp -r ../../../evidence .
printf '%s\n' '*.part-* filter=lfs diff=lfs merge=lfs -text' >.gitattributes
git add . && git commit -qm 'Publish verified ready-to-boot Phase A Complete ARM64 engineering disk'
git tag "$tag"
git push origin "refs/tags/$tag"
