# KERN System Settings and Control Centre

System Settings opens an overview of the actual display, account and appearance, with a searchable navigation sidebar. The rounded Settings frame provides native move, resizing, maximize, minimize and close. Personalization can select a local image with the native file chooser or restore the packaged Alpine wallpaper. The timed display-scale confirmation still runs its separate watchdog. Desktop & Dock configures size, spacing, alignment, hover magnification and auto-hide. AI Workspace opens Searchlight synthesis models and the separate Sprint III model and project settings.

The compact Control Centre reads Bluetooth state through BlueZ, network state through NetworkManager, sound through WirePlumber and Focus through mako. Physical panel brightness appears only when a Linux backlight is present and uses session-authorized logind changes. Unavailable guest hardware is identified in context. Open Customize modules to change visibility or order, select panel width, keep it pinned or restore defaults. Settings persists the layout with the existing atomic preferences store.

## Sprint III service contracts


The installed `neinos-system` entry point opens System Settings. `neinos-system control` opens the compact Control Centre. `neinos-system setup` opens the guided preferences flow. The native window identities are `org.neinos.Settings`, `org.neinos.ControlCentre` and `org.neinos.Setup` for compositor rules.

## Service connections

- Appearance, reduced motion and first-run completion share `neinos-shell/settings.json` with the desktop. Writes preserve unknown keys and use a shared lock and atomic replacement. Existing display output values remain compatible with Delta.
- The material panel uses the live `neinos-materials` capability probe. It falls back to Solid when unsupported profiles cannot be verified.
- Displays query `wlr-randr`. A preview starts a detached 15-second rollback process before applying the scale. System Settings uses the compositor's maximized work area during a scale increase from a floating window. Reverting restores the floating window. Keeping the change retains the larger view and persists the new scale. The watchdog survives a normal close or forced quit of the Settings window. It avoids overwriting a different current scale and cannot persist an expired approval.
- Sound controls query and update the real WirePlumber default sink through `wpctl`. Dummy sinks and missing audio services display an unavailable state.
- Connectivity comes from NetworkManager. The Wi-Fi switch appears only when a managed Wi-Fi device is present. Network editing uses the ordinary system connection editor where installed.
- Do Not Disturb uses the active mako mode and its installed mode config. The optional shutdown control requires `CanPowerOff` from logind and a second dialog confirmation.
- Setup configures the current session, appearance, scale and networking and links to optional Intelligence setup. Guest password enrollment uses the separately provided account or recovery path. Model and Plugin Settings links appear only when their launchers are available.

No QML view freezes while waiting for a device command. The displayed content follows current device state and bounds command timeouts. All application launches are fixed commands with typed local inputs. External network credentials are handled by the system editor rather than passed to Settings.

## Verification

```sh
PYTHONPATH=components/liquid/settings python3 -m unittest discover -s components/liquid/settings/tests
```

The primary GUI journeys also require the native Wayland session and installed shared design module. Check Settings, Control Centre and setup at 100%, 125% and 150%. Confirm that changing theme updates open neinOS surfaces, then test both keeping and timing out a scale change. Check output volume, Wi-Fi and shutdown only on a test guest or isolated device graph with the corresponding service.

The native interface, macOS interaction and Liquid Glass review guides apply to the Settings surfaces. Settings content is opaque. The Control Centre uses a compact original continuous-corner panel, content-driven height, a bounded scroll area and short controls. Keyboard Escape and window focus loss dismiss the panel. Setup keeps its footer outside the scroll view and reserves 86 logical pixels below its viewport after a live scale change.
