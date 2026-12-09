#!/bin/sh
# macOS or Linux. Run in the directory that should contain the assembled disk.
set -eu
image=neinos-0.4-kern-complete-arm64-ec1.qcow2
base=https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-ec1-download/downloads/EC1
digest=f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221
verify() {
    if command -v shasum >/dev/null 2>&1; then shasum -a 256 -c -; else sha256sum -c -; fi
}
if [ -e "$image" ]; then
    printf '%s  %s\n' "$digest" "$image" | verify
    exit 0
fi
cache=EC1-download-parts
mkdir -p "$cache"
for n in 0000 0001; do
    case "$n" in
        0000) part_sha=8222983f7b8212d2f0a571915c0983f7f113f42f726e1a557879d3c90f2022fc ;;
        0001) part_sha=9688360a9d3c5f715545d73ba86320f9cb2478fd59d5ce6eb904b63a25a71d88 ;;
    esac
    part="$cache/$image.part-$n"
    if [ ! -f "$part" ]; then
        curl --fail --location --retry 4 --continue-at - --output "$part.partial" "$base/$image.part-$n"
        printf '%s  %s\n' "$part_sha" "$part.partial" | verify
        mv "$part.partial" "$part"
    else
        printf '%s  %s\n' "$part_sha" "$part" | verify
    fi
done
staged=$(mktemp "./$image.XXXXXXXX")
trap 'rm -f -- "$staged"' EXIT HUP INT TERM
cat "$cache/$image.part-0000" "$cache/$image.part-0001" > "$staged"
printf '%s  %s\n' "$digest" "$staged" | verify
# Install without overwriting a file that appeared during the download.
ln "$staged" "$image"
printf 'Ready: %s\n' "$image"
