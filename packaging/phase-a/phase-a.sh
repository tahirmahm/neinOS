#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
    install)
        exec sudo /usr/bin/python3 -I ./update.py install ;;
    rollback)
        if [ "$(id -u)" -eq 0 ]; then
            echo "Run the rollback as the signed-in desktop user; sudo is requested only for system files." >&2
            exit 2
        fi
        sudo -v
        if [ -f /var/lib/neinos-phase-a/originals.json ] || sudo test -f /var/lib/neinos-phase-a/originals.json; then
            /usr/bin/python3 /usr/share/neinos-shell/thunar_defaults.py --restore-decoration
        fi
        exec sudo /usr/bin/python3 -I ./update.py rollback ;;
    report) exec /usr/bin/python3 ./session-report.py ;;
    *) echo 'Usage: sh phase-a.sh install|rollback|report' >&2; exit 2 ;;
esac
