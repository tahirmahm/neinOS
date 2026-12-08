# DELTA verification

Run from the repository root. Start a new evidence directory for each artifact
and report its SHA-256, source commit, host acceleration and guest settings.
Record a failed or unavailable check independently of steps that actually
passed.

## Separate-client runtime

Linux with Python 3.11 or later, a built DELTA daemon, and unused loopback
port 11434 is sufficient. The following example isolates the test network
namespace so other model services on the host are unaffected. Some hosts
disable unprivileged user namespaces. In that case run directly in a
disposable environment with no model server on the port.

```sh
unshare -Urn -- sh -ec '
ip link set lo up
python3 components/verification/runtime_checks.py integration/target/debug/neinosd build/runtime-evidence
'
```

The Python client and daemon are separate processes. The test owns a temporary
project, writes only synthetic fixtures, and uses an explicitly fake loopback
provider to control proposed actions and hold one inference for cancellation.
The same-UID socket, scoped path denial, single-use exact review, changed-source
rejection, existing-file preservation, revocation, restart, and deterministic
workflow replay are observed through real IPC and checks of actual disk contents.
The fake provider cannot demonstrate quality of model reasoning. This check also
does not exercise a different OS user, compromised same-UID process, adversarial
filesystem races, or a full system security audit.

[Recorded x86-64 check](evidence/x86-64-runtime-fixture.json) used integrated
debug binary from commit `a98a100`. The tester contributed Mind/Swarm and is
independent of the capability, data and integration brokers assessed by this
harness. Planner algorithm tests belong to that component's own verification.

## Native host desktop

Use actual installed native apps and compositor. The second argument is the
host-native prefix containing labwc, Xwayland, waybar, swaybg, fuzzel, foot,
wlr-randr and grim. Also install the host equivalents of Thunar, Mousepad,
Python GI and GTK3. Supply only packages for the current host architecture.

```sh
components/verification/native_shell_check.sh components/liquid /usr build/native-evidence
```

This stages the current sources, creates a new private home/runtime and
session D-Bus, starts the real labwc compositor with its headless backend,
and captures native pixels through Wayland screencopy. View each original
image to confirm it shows the named control or app. Distinct image hashes
alone establish that pixels changed. The host's app catalog naturally differs
from the packaged OS. These captures leave visible interaction, browser
profile, performance, ARM64 boot and persistence checks open.

[Recorded x86-64 capture hashes](evidence/x86-64-native-shell.json) came from
the Liquid worktree that produced `f363e98` and extracted Debian host-native
labwc dependencies. The active output was 1280×720 and wlroots used pixman.
At capture time the native, visually confirmed surfaces were the branded
desktop, fuzzel launcher, GTK Control Center, Thunar, foot and Mousepad.
The Control Center showed Intelligence unavailable without an API backend.
Toolbar, taskbar and wallpaper supplied by the staged neinOS Liquid worktree
were visible. Interaction latency and temporary mount persistence were
outside that run.

## Standalone plugin lifecycle

```sh
python3 components/verification/fabric_check.py \
  components/fabric/target/debug/neinos-fabric \
  components/fabric/examples/normalize-whitespace.json > build/fabric-evidence.json
```

The script executes the real standalone binary with a private catalog and
compares the transform output after activation. It also checks denial before
activation, after revocation and after removal.
[Recorded x86-64 lifecycle](evidence/x86-64-fabric-cli.json) used the Fabric
reference manifest and the component's standalone CLI at `952a007` on Debian
13. Integrated agent/plugin invocation and RBAC still need separate evidence.

## Persistent image guest

Launch a new disposable writable overlay from the exact candidate. Keep
that overlay between cold boots. Change an actual setting through the GUI,
then prepare a uniquely named synthetic document in an explicitly authorized
memory scope. Make sure the document is indexed through the normal service.
Use a trusted guest terminal or console to package evidence. Run the scripts
from this directory inside the guest:

```sh
python3 persistence_probe.py before \
  --record "$HOME/delta-persistence-fixture.json" \
  --settings "$HOME/.config/neinos-shell/settings.json" \
  --memory-term deltafixture37 --memory-document deltafixture.txt
```

Shut down the guest cleanly, power it on using the same installed disk, sign
in, and observe the actual desktop setting. Run the same command with
`after`. The probe requires a new boot ID, rejects temporary root filesystem
types, compares the settings digest, checks search and verifies old and
replayed workflows. It does not configure system access for the tests or copy
files into the guest. Record at least three cold boots in total and use the visual
checklist for usability, online behavior and performance.

## Claims

Use [guest acceptance checks](guest-acceptance.md) for image-level evidence.
Results from x86-64 native, software-emulated ARM64 QEMU, and hardware-assisted
Apple Silicon/UTM are distinct. A repository unit test or host framebuffer
capture cannot stand in for all three.

## Supplemental host interaction and brokered plugin checks

Set `NEINOS_QA_INTERACTION_TOOLS` to an additional host-native bin directory
containing ordinary Firefox ESR, wtype and wlrctl. Run the native desktop
harness inside a new loopback-only network namespace and keep the original
UID in a nested user namespace. The interaction layout assumes 1280×720 and
the default GTK theme. Keep real browser profiles outside this test.

```sh
export NEINOS_QA_INTERACTION_TOOLS=/path/to/host/bin
export qa_uid=$(id -u) qa_gid=$(id -g)
unshare -Urn sh -ec '
ip link set lo up
exec unshare --user --map-user="$qa_uid" --map-group="$qa_gid" \
  components/verification/native_shell_check.sh components/liquid /usr build/interaction-evidence
'
```

[Recorded host interactions](evidence/x86-64-native-interactions.json) open
the launcher via its real keyboard shortcut, find Mousepad, type into it and
save through the Wayland GUI. The script confirms edited file bytes. Firefox
153 ESR starts from the ordinary launcher in that same fresh home. A local
page is passed to the running browser and returns HTTP 200. After SIGTERM
and relaunch, the default profile descriptor matches and the original
captures visibly show the test page and the normal new tab surface. This
test leaves clean browser exit, restored pages, online browsing, browser
isolation for agents and installed ARM64 checks open.

Pass `--plugin-manifest components/fabric/examples/normalize-whitespace.json`
to the separate-client runtime harness when using a daemon with Fabric.
[Recorded brokered lifecycle](evidence/x86-64-runtime-plugin-fixture.json)
observed inactive denial, rejection of a supplied plugin origin, explicit
activation and real output, workflow denial, revocation and removal over
the private v1 socket. This covers trusted-client invocation, not agents
selecting and invoking plugins.
