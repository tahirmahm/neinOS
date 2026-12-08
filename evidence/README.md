# Verification evidence

The three palette captures came from the native Qt frontend talking to the
integrated x86-64 Linux daemon through its real Unix socket. The test clicked
the palette, searched an authorized directory with a synthetic document,
executed a workflow and replayed the stored workflow. Qt used the offscreen
platform and software renderer. See `components/liquid/tests/live_palette.py`
for reproduction.

The x86-64 smoke and benchmark used the release daemon on Debian 13. The
benchmark ran during ARM64 builds and VM tests, with about 80% host CPU busy.
Its timings describe that run. Use the matched Fedora procedure in
`benchmarks/README.md` for a desktop baseline comparison.

The AArch64 runtime smoke used QEMU user-mode emulation on Debian. It ran the
actual statically linked release ELF and passed the same IPC and SQLite checks.
Full Fedora ARM64 VM verification is tracked separately in BUILD_STATUS.md.

The ARM64 guest screenshot was captured from QEMU's framebuffer after the
candidate booted into an offline Fedora KDE session. It shows the packaged
palette and a Konsole window opened by `neinosctl app.launch` after restarting
the first candidate daemon with Plasma's display environment. The two
`arm64-guest-smoke.txt` PASS lines came from the actual guest daemon over its
private IPC socket. A subsequent image binds startup to the graphical session.

`arm64-guest-shortcut.png` shows the palette opened by a QMP
`Meta+Shift+Space` keypress in the second ARM64 guest. The accompanying
`arm64-launch-and-shortcut.txt` records both the shortcut and a separate
controlled launch test of the patched AArch64 daemon with its display
environment deliberately unset.

`arm64-final-desktop.png` is the framebuffer from the final checksummed optical
image. Konsole came from `app.launch` against the untouched packaged daemon.
The palette came from the guest's `Meta+Shift+Space` shortcut. The framebuffer
was captured during Plasma startup.

`arm64-final-daemon-benchmark.json` measures the packaged release daemon from
the final Fedora ARM64 guest. The synthetic workload passed under heavy guest
load. The JSON reports the busy percentage and daemon memory separately.
