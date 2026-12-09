# Sprint IV design authority

The [reference manifest](docs/kern/design-references.md) identifies the ten founder originals and their hashes. The native [framebuffer review](evidence/sprint4/native-desktop/) records observed differences.

# nein Liquid

The Sprint III implementation failed founder visual review. This specification and the original identity assets are retained as engineering reference. Sprint IV owns its separately approved visual system. [Engineering handover](docs/sprint3-handover.md)

The approved n/9 mark and monochrome Schiphol-inspired pictograms identify neinOS. Swiss labels, restrained information density and generous optical spacing make a coherent everyday desktop. The founder's reference boards guide composition and material quality. System artwork and control geometry use original neinOS assets.

## Tokens

| Token | Specification |
| --- | --- |
| Type | Inter, with a metric-compatible system sans fallback. IBM Plex Mono for technical values. Body 15 px, secondary 12 px, section 18 px, primary title 27 px. Minimum readable UI text 12 logical px. |
| Grid | 4 px base unit. Insets 12, 16, 20, 24 and 32 px. List and dock controls at least 40 px high. |
| Light | Background `#F2F1EE`, surface `#FBFAF7`, text `#181D20`, secondary `#525D63`, divider `#D8DBD8`. |
| Dark | Background `#161B20`, surface `#242B31`, text `#F7F6F1`, secondary `#BAC3C7`, divider `#3E484E`. |
| State | Approval yellow `#FFC83D` with ink foreground. Focus blue `#276A9B`. Failures have a short explanation, visible text icon and red accent `#9B382E`. Color complements the label. |
| Geometry | 28 px floating panel shoulders, 32 px dock, 24 px window panels, 10–12 px control radius. Continuous corners use a superellipse or original tangent-continuous curves with the same insets. |
| Motion | Hover 100 ms, press 80 ms, panels 160 ms, control transitions 140 ms. Reduced motion uses immediate state changes. Avoid persistent animation. |
| Focus | Keyboard-visible 2 px focus ring. Rows, icon buttons and switches retain a 40–44 px interactive target. Labels describe purpose in the accessibility tree. |

## Materials

Solid is an intentional opaque surface with stable contrast, a fine rim and restrained shadow. Frost requires sampled backdrop blur through a supported compositor path. Liquid adds measurable background displacement, highlights and correct clipping. The runtime exposes detected capabilities to Appearance settings. An unavailable effect is identified before it can be selected. A separate gallery can show application-local material specimens labeled with their actual rendering path.

## Surface specifications

| Surface | Layout and behavior |
| --- | --- |
| Desktop | Full-bleed still wallpaper, thin top bar and centered dock. Baseline 1280×800 and 1440×900 logical. Keep the center clear for work. |
| Menu bar | 32–36 px height. Left n/9 plus application or workspace access. Right aligns active service icons, Control Centre and short locale time. Explain unsupported devices in the panel. |
| Dock | One floating tray, 8 px outer padding, 48 px controls, 4–8 px internal gaps. Files, Browser, Terminal, Intelligence and Settings. Single resting running dot, short tooltip, quiet hover, keyboard focus. |
| Launcher | Centered search surface up to 600 px wide. Search field, name-first result rows, clear empty results and Return to open. |
| Intelligence | Start with one command field, accessible globally. Expand for visible source activity, explicit approval, cancellation, outputs and history. |
| Control Centre | Compact panel up to 380 px wide at the menu side where placement is supported. Group connectivity, appearance and sound by task. Hide unavailable hardware. Scroll before clipping. |
| Settings | Searchable sidebar around 220 px, detail pane with 24 px gutters, scrollable content under a pinned heading. Show only sections with real behavior. Use a timed keep/revert prompt for display changes. |
| Files | Start from the native file manager. Use the same icon language and clearly differentiate favorite places, real folders and selection. |
| Window overview | Actual windows or workspaces in an ordered list or grid with selected focus. Explain any compositor limitation in context. |
| Agent manager | Objective first, state and scoped activity beneath it, clear review and cancel actions. Result and permission panes use natural language. |
| Workflow editor | Ordered steps with action labels, readable inputs and move controls. History shows real runs and replay actions. Display requirements before a run. |
| Plugins | Name, purpose, lifecycle state and permissions on a simple list. Details include requested scope and activation or removal action. |
| Notifications | Compact stacked toasts with source and action, ordered by recency. A real quiet state governs delivery. |
| First run | Short, reversible steps for local session, display, appearance and optional model/project access. Ordinary computing is available immediately. |
| Lock | Native secure session transition. Match type and mark where the lock surface can do so without creating a fake lock affordance. |

The native component gallery exercises normal, hover, pressed, focused, disabled, busy and error states. Actual captures from native execution drive design review at 100%, 125% and 150% where usable. [Sprint evidence](evidence/sprint3/)
