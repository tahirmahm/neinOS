# Sprint III integration contracts

The Delta v1 Unix socket remains the trusted user-client interface. Do not expose it to an agent, plugin or network. Server-owned subjects, bounded typed calls and separately reviewed effects remain mandatory. Existing IPC names and responses continue to work.

## Ownership and seams

| Workstream | Exclusive edit paths | Integration |
| --- | --- | --- |
| Design | `components/liquid/design/` | QML module, original artwork, gallery and tokens |
| Materials | `components/liquid/materials/` | Runtime material capability probe, compositor experiments and evidence |
| Desktop | `components/liquid/shell/` | Dock, bar, workspace, window rules, shell startup |
| Settings | `components/liquid/settings/` | Settings, Control Centre, guided setup and real service adapters |
| Intelligence | `components/liquid/intelligence/`, `components/mind/` | Native agent workspace, managed model runtime, local setup and test |
| Workflows | `components/liquid/workflows/` | Native saved workflow lifecycle and Live Projects via existing APIs |
| Fabric and Guard | `components/liquid/plugins/`, `components/fabric/`, `components/guard/` | Data-only plugin UI, security review and typed restrictions |
| Foundation | `components/foundation/` | ARM64 packages, guest services, image, VM and measurements |
| Verification | `components/verification/` | Independent acceptance harness and evidence for exact artifacts |

Agent 00 owns `integration/`, `packaging/`, `components/liquid/install.sh`, shared `components/liquid/runtime/`, top-level docs and release engineering. Coordinate changes to other paths. Worktrees are under `/workspace/work/sprint3/<workstream>`, with branches `sprint3/<workstream>`. Runtime toolchains and existing verified guests are available under `/workspace/work`. Keep caches, screenshots before review and build outputs outside Git.

## Native applications

Each new UI directory is installed to `/usr/share/neinos-sprint3/<workstream>`. It exposes `launch.py` for coordinator-owned `neinos-<app>` entry points. An application can take a fixed mode argument such as `control`, `setup` or `agents`. Qt applications import `../design` as `Liquid`. That directory supplies a `qmldir`, `Tokens`, `Panel`, `ActionButton`, `IconButton`, `ControlRow` and `StatusLine`. Use Qt Quick Controls internally and keep custom components accessible. A worktree may point at coordinator-staged shared assets for testing. The desktop uses the same palette, spacing, iconography and geometry through its Wayland adapter.

- Desktop activation targets are `neinos-system`, `neinos-system control`, `neinos-intelligence`, `neinos-workflows` and `neinos-system setup`. Commands are fixed argv. Select existing native app windows when known. Super+Space opens Intelligence and Super opens the applications launcher when those shortcuts can be bound cleanly.
- Preserve `~/.config/neinos-shell/settings.json` and the existing `appearance` and `outputs` keys. Appearance values are `Auto`, `Liquid`, `Frost`, `Solid`. Optional `scheme` is `light`, `dark` or `system`. Optional `reducedMotion` is boolean. Optional `dock` is a JSON object. Preserve unknown keys and unrelated state using atomic same-directory updates.
- Intel and workflow clients use the v1 socket at `$XDG_RUNTIME_DIR/neinos/core.sock`. Requests are asynchronous from the UI; errors become human-readable actionable states. Project configuration is opt-in. Authorization belongs to the broker. Keep provider credentials in mode-0600 private configuration or protected credential storage. No default provider or developer relay.
- Model configuration retains the existing Core service environment contract. The local provider endpoint is `127.0.0.1:11434`, with a fixed unprivileged user service and no credentials. Distinct GUI setup can install an integrity-pinned CPU model or validate an explicit configured provider. Coordinate signed runtime dependencies and start/reload behavior with Foundation and Agent 00.
- A workflow may persist a typed graph or ordered descriptors and invoke real `workflow.submit`, `workflow.status`, `workflow.cancel`, `workflow.replay`, `agents.*` or `intents.*` as appropriate. Reauthorize at execution. The user sees the action name and input descriptions. Persist identifiers behind the UI. Prevent duplicate writes and never silently replay an effect.

## Acceptance order

The founder's subsequent visual rejection and closeout direction end Sprint III appearance work. The [engineering handover](../docs/sprint3-handover.md) records the verified checkpoint and archived native trials.

1. Compare independent Delta reproduction and native gallery at 1280×800 and 1440×900. Confirm scaled content, focus, contrast and low-motion fallback.
2. Package an exact ARM64 image. Verify boot, no-model desktop, graphical setup, Control Centre, Settings, app switching, dock persistence and ordinary files/Firefox.
3. Configure an inference runtime through the installed UI and complete a real scoped report with exact approval. Exercise cancellation and denial. Verify a saved offline workflow and a changed-input Delta repair through their installed interfaces.
4. Check idle and representative workload memory, input-to-visible latency, cold boot, and state across the same-disk reboot. Label software-emulation measurements. Review independent evidence against all ten gates before durable draft distribution. Founder acceptance requires the founder's M1 test.
