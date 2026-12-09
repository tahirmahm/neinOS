# Experimental native application redesign

This isolated visual trial provides new native Qt Quick Settings and Intelligence fronts for the same application controllers. It stages the original launchers and service modules alongside the parallel QML views. The four-corner frame, compact palette, searchable settings rail and expanded report view are experimental and await founder acceptance.

## Preview entry points

With the shared visual module at `components/liquid/rebuild/design`, run the preview in a private native graphical session using `python3 components/liquid/rebuild/apps/preview.py settings appearance` or `python3 components/liquid/rebuild/apps/preview.py intelligence command`. Intelligence also accepts `agents` and `models`. Set `NEINOS_VISUAL_DESIGN` to the shared visual module directory when working in a separate worktree. The legacy design module and icons are located beside that module's `rebuild` directory.

The preview bootstrap provides an alpha-capable Qt window and can attach the isolated compositor adapter through its `WindowBackdrop` API. It uses Solid before a working compositor effect is reported. The retained frames below show that Solid state.

## Retained native evidence

The captures are from an independent headless Wayland session with labwc 0.8.3, Pixman, Debian Qt 6.8.2 and PySide 6.8.2.1 using Inter. The physical output was 1280 × 800. The captured application windows are actual native clients on the approved Alpine wallpaper.

- The original Settings controller loaded the separate light and dark views. A native pointer selection wrote the Dark scheme to the isolated preferences file. [Light Settings](evidence/settings-1280.png) · [Dark Settings](evidence/settings-dark-1280.png)
- The original display service reported an actual 125% Wayland output after the pointer selection. The full confirmation remained visible. [Display confirmation at 125%](evidence/settings-125-preview.png)
- The original Intelligence controller loaded the focused command field and application list. [Intelligence palette](evidence/intelligence-1280.png)

The matched PySide runtime lacked QtTest for the attempted report smoke. Report approval, live compositor effects through the added bootstrap and 1440 × 900 comparison remain pending. The private sessions are closed. No complete operating system image was built from this trial.
