#!/bin/sh
# macOS or Linux. Run in the directory that should contain the assembled disk.
set -eu
image=neinos-0.4-kern-complete-arm64-ec2.qcow2
base=https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-ec2-download/downloads/EC2
digest=aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59
verify() {
    if command -v shasum >/dev/null 2>&1; then shasum -a 256 -c -; else sha256sum -c -; fi
}
if [ -e "$image" ]; then
    printf '%s  %s\n' "$digest" "$image" | verify
    exit 0
fi
cache=EC2-download-parts
mkdir -p "$cache"
for n in 0000 0001; do
    case "$n" in
        0000) part_sha=ff2febf0df4b2b9fd9436d2b0b8cb412dc0fa400b7fd608b795e2e76cde49bb6 ;;
        0001) part_sha=a520e6319f35ff41852124521036f8ad992f38427b4715bd2dfcb9d151f7ab39 ;;
    esac
    part="$cache/$image.part-$n"
    if [ ! -f "$part" ]; then
        curl -q --proto '=https' --proto-redir '=https' --fail --location --retry 4 --continue-at - --output "$part.partial" "$base/$image.part-$n"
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
