# Phase A founder checkpoint

The founder rejected Complete EC2 on a physical M1 MacBook Air. This update is for evaluation against that verdict. It targets the existing installed system at `957a189f2b1e60f70b5fa90a8569c97f2322ec46`; the Sprint V integration branch descends from handover `0397e04463a2aa4b64bd32e2de30ccc18f066049`. EC2 and its archived evidence remain available. No complete image was rebuilt.

## Display diagnosis

EC2's dock allocated a 92 px layer surface in a 1280×800 guest before the new client was loaded. The old shared controls also specified 44 px height, 15 px body type and a 40 px Settings title bar. These values contributed to the large interface at scale 1. In a separate EC2 virtual display test the compositor reported 2560×1600 scale 2 and Qt reported 1280×800 at DPR 2. A Phase A native labwc fixture at 1280×800 reported Qt DPR 1 and GTK scale 1. No toolkit scale overrides were set in that fixture. Neither observation establishes the effective scale on the founder’s Mac. [EC2 display readback](../../components/liquid/shell/tests/evidence/arm64-ec2-optical/retina.json) · [Phase A session](../../evidence/sprint5/phase-a/qt/session.json)

The software fixture recorded 136 Qt frame intervals with a 16.04 ms median and 25.25 ms maximum during a short animation. These are client frame submissions on headless labwc/Pixman. They cannot establish physical presentation latency, dropped frames in UTM or M1 GPU acceleration. Earlier EC2 GTK-host VirGL trials failed during EGL initialization, while SDL/GLX worked. The physical glitch cause remains undetermined. The MOV exceeded the 32 MiB transfer limit and was not inspected. [Raw frame intervals](../../evidence/sprint5/phase-a/qt/pacing.json) · [EC2 graphics configurations](../../components/liquid/shell/tests/evidence/arm64-ec2-optical/)

## Changes against the references

| Reference | Updated native surface and review observations |
| --- | --- |
| 01, 06, 07 — system, wallpaper and idle desktop | Original alpine wallpaper is used directly. The menu bar is 27 logical px. Colored application identities provide contrast against the grayscale mountain. The reference compositions include warmer skies than the separate official wallpaper. |
| 02, 07 — dock | The seven-item dock measures 351×58 at 1280×800 with 42 px regular icon faces. Size and hover magnification are independent. This produces a narrower tray than board 07. Physical hover smoothness is for founder review. |
| 04, 08 — Searchlight | The floating window is 640 px wide on the primary viewport. The three entry routes remain, and the light command surface admits more background when Wayfire confirms filtering. Solid uses a readable opaque surface. Searchlight and generated workspaces have upper-left window controls. |
| 03, 09 — Control Centre | The native compact panel measures about 300×250 on the software fixture. Device availability determines the visible rows. The richer media and module configurations depicted in the reference remain outside this geometry change. |
| 05, 10 and supplementary Files reference | Native Files uses blue folders, a cool sidebar and denser toolbar. Settings uses a 180–192 px navigation rail and 32 px rows. Files retains upstream GTK layout, selection and file operations. The combined scene and supplementary illustration have different compositions. |

In native host tests, clicking green entered real compositor fullscreen, a second click restored the window, yellow minimized it and red closed it. An early build changed the compositor state but painted a partial-height Searchlight. Releasing both dimension bindings and repeating the test produced a full 1280×800 surface. Normal command controls remain compact in fullscreen. Changing Settings from 100% to 150% on labwc produced an 853×533 logical viewport with a visible confirmation. Clicking Revert restored 100%. Keep across reboot and floating scaling on the founder’s Wayfire/UTM configuration still require evidence. [Native interaction frames](../../evidence/sprint5/phase-a/integration/) · [Settings test](../../evidence/sprint5/phase-a/qt/settings-150-preview.png) · [Shell measurements](../../evidence/sprint5/phase-a/shell/native-shell-receipt.json)

Phase A ends at founder review. Browser playback, unified intelligence and the broader desktop workflow gates belong to subsequent approved phases. No product acceptance is claimed here.

## Compositor differences

Native Qt clients request fullscreen, minimization and closure through Qt’s Wayland window API. Their tile actions use the installed Wayfire grid for the caller's own mapped toplevel. On labwc, the Qt tile entries are disabled. The labwc server decoration has a native contextual menu for maximise, restore and edge tiling. The green server button entered compositor fullscreen in the tested foot terminal. Labwc hides server decorations in fullscreen; Super+F11 restores the window. An application that forces its own chrome can override the server decoration. Control Centre and the dock intentionally remain transient shell surfaces.
