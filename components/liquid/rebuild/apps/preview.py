#!/usr/bin/env python3
"""Run a native redesign with the existing application controller."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


APPS = {
    "settings": ("System.qml", "services.py"),
    "intelligence": ("Workspace.qml", "model_setup.py"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=APPS)
    parser.add_argument("app_args", nargs="*")
    args = parser.parse_args()

    views = Path(__file__).resolve().parent
    rebuild = views.parent
    original = rebuild.parent
    view_name, service = APPS[args.app]
    app_args = args.app_args if args.app == "intelligence" else ["settings", *args.app_args]
    design = Path(os.environ.get("NEINOS_VISUAL_DESIGN", rebuild / "design")).resolve()
    geometry = design.parents[1] / "design"

    # Keep both the controllers and their relative resource lookup intact.
    # The temporary parallel tree supplies only the new QML front end.
    with tempfile.TemporaryDirectory(prefix="neinos-visual-app-") as temporary:
        staging = Path(temporary)
        (staging / "design").symlink_to(geometry, target_is_directory=True)
        staged_visual = staging / "rebuild"
        staged_visual.mkdir()
        (staged_visual / "design").symlink_to(design, target_is_directory=True)
        staged_apps = staged_visual / "apps"
        staged_apps.mkdir()
        (staged_apps / "design").symlink_to(geometry, target_is_directory=True)
        shutil.copytree(views / "common", staged_apps / "common")
        staged_app = staged_apps / args.app
        staged_app.mkdir()
        shutil.copyfile(views / args.app / view_name, staged_app / view_name)
        for name in ("launch.py", service):
            shutil.copyfile(original / args.app / name, staged_app / name)

        environment = dict(os.environ)
        environment.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
        return subprocess.call(
            [sys.executable, str(views / "bootstrap.py"), str(staged_app / "launch.py"), *app_args],
            env=environment,
        )


if __name__ == "__main__":
    raise SystemExit(main())
