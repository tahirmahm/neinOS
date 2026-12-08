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
