# Sprint III native visual redesign

The approved neinOS identity and desktop boards are the visual acceptance reference. The founder rejected the appearance of the latest packaged desktop. Native redesign, measured compositor evaluation and the founder's approval precede further complete image packaging. The verified development image and its backend evidence remain available for engineering reference. [Reopened release gates](../RELEASE_GATES.md)

## Native scenes for founder review

| Surface | Required look and interaction |
| --- | --- |
| Desktop | Full-bleed Alpine wallpaper with a cool, photographic background. Show a restrained top bar and a centered floating dock. A quiet workspace is the default. |
| Menu bar | One thin 28–32 px functional layer with the original n/9, short native menu labels and a right-aligned status cluster. Use backdrop-aware glass, legible type and no full-width flat opaque slab in the reference scene. |
| Dock | A single continuous floating tray, 52–60 px high, with approximately 44 px hit targets and 22–24 px monochrome pictograms. Use a fine illuminated rim, graded optical material and subtle running markers. The n/9 has the selected position. Provide actual launch and focus through the available compositor adapter. |
| Control Centre | Place a roughly 340–360 px panel below its status control. Group connectivity and appearance at the top. Use a real volume slider and concise audio output controls. Expose implemented system state. Place quick controls on the optical functional layer and give content clear foreground contrast. |
| Settings | Use a roughly 196–216 px searchable sidebar, a quiet detail canvas and 34–40 px standard controls. Keep the material on the functional layer. Use a continuous outer silhouette, consistent title bar and complete visible display confirmation at supported scales. |
| Intelligence | Begin with a centered concise command field, an original n/9 icon and useful application results. An expanded view shows the actual objective, sources, task state and review controls in the same visual language as Settings. Keep the body readable over varied wallpapers. |
| Window frame | Match the four corners, inner clipping, title bar foreground and window actions on original neinOS windows. Record compositor support separately for third-party decorations. Use a continuous silhouette in native visual captures. |

Use the approved Inter and IBM Plex Mono typography, original n/9 and monochrome Schiphol-inspired pictograms. Use a 4 px grid with 8, 12, 16, 24 and 32 px spacing. Default to 14–15 px body, 12–13 px metadata and 20–25 px section titles. Use restrained steel-grey, frost and ink, with approval yellow for an actionable decision. Photographic wallpaper, material, rim and shadow should read as one optical surface. Controls and content need visible keyboard focus, readable selected states and deliberate alignments. Keep text and controls within the viewport and respect reduced motion. [Approved design-system baseline](../DESIGN_SYSTEM.md) · [Apple HIG materials](https://developer.apple.com/design/human-interface-guidelines/materials)

## Material and performance evaluation

Run the relevant upstream code or an eligible minimal port in an isolated native compositor session. Pin source and licenses, guard the compositor ABI and save actual raw screenshot evidence. Compare MacShell and HyprGlass on a matched Hyprland stack, the KWin glass effect on a compatible KWin stack, and the usable liquid-rust shader or texture pipeline. A Wayland compositor with established blur is eligible for a measured comparison. Preserve the existing package and backend boundaries. Inspection of external code and local package installation stay independent of the product image.

For each trial record compositor, renderer, host architecture, acceleration, packages, PSS and frame observation. On a high-contrast background compare the same edges with effects enabled and disabled. A compositor blur must soften the real background outside the application's own buffer. Refraction must displace an identifiable background feature through the sampling path. Review alpha and clipping at every outer corner, edge highlights, readable foreground content and response while opening a control. Record separately the operations that run inside the client. A gallery sample or fallback can inform engineering and remains outside the founder's desktop material acceptance.

## Ownership and seams

| Workstream | Exclusive edit location | Output |
| --- | --- | --- |
| KWin implementation trial | `components/liquid/rebuild/compositor/kwin/` | Runtime and effect compatibility, active blur/refraction pixel evidence and resource measurements |
| Hyprland and MacShell implementation trial | `components/liquid/rebuild/compositor/hyprland/` | Matched native shell/effect trial and actionable reusable component interface |
| Material implementation and compositor comparison | `components/liquid/rebuild/compositor/materials/` | Executable liquid-rust study and native blur compositor cross-check |
| Native shell | `components/liquid/rebuild/shell/` | Menu bar, dock and Control Centre with native input and service adapters |
| Native applications | `components/liquid/rebuild/apps/` | Redesigned Settings and Intelligence using the existing service and daemon interfaces |
| Independent verification | `components/verification/` | Comparably captured scenes and a critical native visual and interaction audit |

Agent 00 owns `components/liquid/rebuild/design/`, preview staging, renderer selection, shared visual and native service adapters, product docs and release. Keep all trials and their dependencies outside the installed image. Isolated native runtimes may use `/dev/shm` for their toolchains and prepared roots. Use a separate Wayland socket and throwaway XDG directories. Leave the user's desktop and shared QEMU slot to its assigned owner.

Import the shared visual module from `../design` for shell code and `../../design` for application subdirectories. Keep existing service and IPC boundaries. Useful fixed actions include opening `neinos-system`, `neinos-intelligence`, `neinos-workflows`, Files, Firefox and Terminal. Preserve scope checks and agent state in the existing clients. Window, workspace and effect protocols go through the selected compositor adapter. Use original artwork from `components/liquid/design/`. Capture actual native UI with normal window and layer protocols. Keep production runtime free of screen capture used as an optical effect.

## Approval sequence

1. Run isolated native implementations and compare compositor compatibility, real effects and resource usage.
2. Integrate the redesign onto the selected measured runtime and exercise actual pointer and keyboard interaction.
3. Capture the native desktop, dock, Control Centre, Settings and Intelligence at 1280×800 and 1440×900 where feasible. Inspect contrast, type, geometry, feedback, motion and supported scaling. Record all unresolved issues.
4. Present those actual captures to the founder. Founder approval is required before another complete image is packaged.
