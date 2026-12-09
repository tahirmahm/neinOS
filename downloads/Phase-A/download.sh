#!/bin/sh
# macOS or Linux. Run in the directory that should contain the assembled disk.
set -eu
image=neinos-0.5-phase-a-complete-arm64.qcow2
base=https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-phase-a-complete-download/downloads/Phase-A
digest=1843d0b3053ec6123adc6cbdea3fc81dd06f3bc9376d2205767695b119bc701e
verify() {
    if command -v shasum >/dev/null 2>&1; then shasum -a 256 -c -; else sha256sum -c -; fi
}
if [ -e "$image" ]; then
    printf '%s  %s\n' "$digest" "$image" | verify
    exit 0
fi
cache=Phase-A-download-parts
mkdir -p "$cache"
for n in 0000 0001; do
    case "$n" in
        0000) part_sha=e2e29f2868293a05352966efaf05bdc4f860ede8b991766cd25a7ce59da7562b ;;
        0001) part_sha=08f3edff1fcea2763c33971a3548ebb190f7523b8a2f6384c2b7db4b403d5168 ;;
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
