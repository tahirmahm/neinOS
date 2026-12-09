#!/bin/sh
set -eu

name=${0##*/}
assets=$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")/../share/neinos-sprint3" && pwd)
case "$name" in
    neinos-system) app=settings ;;
    neinos-intelligence) app=intelligence ;;
    neinos-agents) app=intelligence; set -- agents "$@" ;;
    neinos-workflows) app=workflows ;;
    neinos-live-projects) app=workflows; set -- live-projects "$@" ;;
    neinos-plugins) app=plugins ;;
    neinos-gallery) app=design ;;
    neinos-materials) exec python3 "$assets/materials/probe.py" "$@" ;;
    *) printf 'Unknown neinOS application: %s\n' "$name" >&2; exit 2 ;;
esac

export PYTHONPATH="$assets/runtime"
export QT_QUICK_CONTROLS_STYLE=${QT_QUICK_CONTROLS_STYLE:-Basic}
exec python3 "$assets/$app/launch.py" "$@"
