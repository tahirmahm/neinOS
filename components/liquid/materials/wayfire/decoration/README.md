# Wayfire native window controls

The private plugin uses Debian Wayfire 0.9.0’s existing decorator, scene graph, hit testing and window manager. Build with the matching Wayfire sources, `wayfire-dev=0.9.0-5`, a C++17 compiler and the Cairo/Pango development headers.

```sh
./build.sh /path/to/wayfire-0.9.0 /path/to/staging/usr/lib/neinos/wayfire/decoration
```

The script verifies the upstream decoration sources before applying the patch. The Wayfire license is in the parent directory. For cross compilation, set `CXX` to a target compiler and `WAYFIRE_SYSROOT` to the staged Debian development root.

Each 12 logical pixel circle sits in its own 20 px hit target. The titlebar supports normal move and double-click maximize. Green changes the compositor fullscreen state. To exit, move the pointer to the upper-left edge of the fullscreen output, then click green. Right-click green for the native window menu. Its keyboard-accessible buttons operate on that window’s numeric ID through the installed Wayfire grid plugin. Inactive buttons use neutral fills.

Thunar uses its upstream toolbar in a standard decorated window when launched with `GTK_CSD=0` and `misc-use-csd=false`. The update records the previous absent/false/true value per user, without changing unrelated Xfconf values. Run `python3 /usr/share/neinos-shell/thunar_defaults.py --restore-decoration` as that user before removing the update. A later explicit user selection takes precedence over rollback. GTK applications that enforce their own client headerbars, browser custom chrome, and legacy X11 clients can choose different decorations. Qt KERN surfaces manage their own window buttons.
