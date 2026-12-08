#!/usr/bin/env bash
# Drive the controlled 1280×720 labwc session created by native_shell_check.sh.
set -euo pipefail

output=$1
server=
browser=
cleanup() {
    if [[ -n "$browser" ]]; then kill "$browser" 2>/dev/null || true; fi
    if [[ -n "$server" ]]; then kill "$server" 2>/dev/null || true; fi
}
trap cleanup EXIT

for tool in wtype wlrctl firefox-esr; do command -v "$tool" >/dev/null; done
firefox-esr --version > "$output/firefox-version.txt" 2>&1
cd "$HOME"
printf '%s\n' '<!doctype html><meta charset=utf-8><title>Local neinOS QA</title><h1>Local neinOS QA</h1><p>Verified synthetic page in ordinary Firefox.</p>' > local-neinos-qa.html
python3 -u -m http.server 18743 --bind 127.0.0.1 > "$output/http.log" 2>&1 &
server=$!

click() {
    wlrctl pointer move -3000 -3000
    wlrctl pointer move "$1" "$2"
    sleep 0.3
    wlrctl pointer click
}

wtype -M logo -k space -m logo
sleep 1
grim "$output/launcher-shortcut.png"
wtype Mousepad
wtype -k Return
sleep 1
wtype 'Delta QA typed through Wayland'
# Mousepad File, Save, and the GTK Save button in this test layout.
click 339 134
sleep 0.5
click 364 310
sleep 0.8
wtype -s 250 -d 32 edited-by-wayland.txt
click 1197 55
for _ in {1..100}; do
    if [[ -f edited-by-wayland.txt ]]; then break; fi
    sleep 0.1
done
grim "$output/editor-saved.png"
grep -Fx 'Delta QA typed through Wayland' edited-by-wayland.txt > "$output/editor-readback.txt"
wtype -M alt -k F4 -m alt

neinos-shell open browser > "$output/firefox.log" 2>&1 &
browser=$!
profile=
for _ in {1..150}; do
    profile=$(find "$HOME" -name profiles.ini -type f -print -quit)
    if [[ -n "$profile" ]]; then break; fi
    kill -0 "$browser"
    sleep 0.15
done
test -n "$profile"
sleep 3
firefox-esr http://127.0.0.1:18743/local-neinos-qa.html
for _ in {1..120}; do
    if grep -Fq 'GET /local-neinos-qa.html HTTP/1.1" 200' "$output/http.log"; then break; fi
    sleep 0.15
done
grep -F 'GET /local-neinos-qa.html HTTP/1.1" 200' "$output/http.log"
sleep 2
grim "$output/firefox-page.png"
grep -E '^(Path|Default)=.+' "$profile" > "$output/profile-before.txt"

# Restart the test process. This does not claim clean browser exit or session restore.
kill "$browser"
wait "$browser" || true
browser=
sleep 2
neinos-shell open browser > "$output/firefox-reopen.log" 2>&1 &
browser=$!
sleep 4
kill -0 "$browser"
grep -E '^(Path|Default)=.+' "$profile" > "$output/profile-after.txt"
cmp "$output/profile-before.txt" "$output/profile-after.txt"
grim "$output/firefox-reopen.png"
