# ARM64 installed candidate v2 observations

Candidate `neinos-delta-arm64-v2.qcow2` was 947,257,344 bytes and its recorded
SHA-256 was
`9d9fb1b9c559856d262c366f1446ab9a04a8dc6d97cc0e211f1cdd01a83c76ab`.
The guest ran from a writable QA child of that sealed disk, using AArch64
QEMU TCG, the `max` CPU model, four vCPUs, 4 GiB RAM, VirtIO GPU, 1280×800
framebuffer, EDK2, and no NIC. The parent disk remained unchanged. Later
candidates use different checksums and require their own verification.

## Observed

- Foundation's direct EFI cold boot reached the actual desktop and launched
  native Foot with Super+Return. The terminal reported `aarch64`, ext4 on
  `/dev/vda1`, active `neinosd`, and healthy v1 IPC with 21 registered
  capabilities.
- In the QA child, Ctrl+Alt+F2 exposed local account setup. Entering
  `SETUP` and choosing a new test-only password completed the prompt.
  Subsequent local serial login under the unprivileged user succeeded.
- Ordinary Firefox ESR launched via the packaged `neinos-shell open browser`.
  It created a fresh `~/.config/mozilla/firefox/profiles.ini`. The real browser
  rendered the synthetic local page served on loopback. Guest HTTP logs
  recorded two successful GET requests. The screenshot also showed a separate
  startup network-error tab. There was no visible Profile Missing dialog.
- The GTK Control Center failed at startup when GdkPixbuf could not recognize
  the SVG used by `window.set_icon_from_file`. This gate did not pass.
- A configured private memory root contained a one-link regular fixture owned
  by the guest user. After restarting the packaged daemon, the live process
  environment included the exact root. Explicit `memory.refresh '{}'`
  reported `indexed=0, skipped=1, watch_healthy=false`. Both a plain word and a
  unique fixture search returned no hits. The persisted SQLite catalog had
  zero indexed documents.
- A direct unconfined Python check on the same guest successfully invoked
  `openat2` for the scoped root, a relative directory and a relative document,
  then read the exact synthetic file through the held descriptor. That
  establishes that the running kernel supports the scoped path operation.

## Artifacts

The captures remain in the QA workspace. The hashes identify the original
framebuffers rather than re-encoded copies.

| Original capture | Workspace path | SHA-256 |
| --- | --- | --- |
| EFI-booted native Foot and health | `/workspace/work/phase2-build/qa-v2/health.png` | `2742680236ae2ad256f5c5f5a5853d844471e9cadd16bb588ce5b8eff34e21db` |
| Local account setup completed | `/workspace/work/phase2/verification-runs/arm64/v2/setup-after.png` | `b7b833732e840a3d7635344638e3757788d3af67d7405354f8a7f5306866efc5` |
| Actual Firefox loopback page | `/workspace/work/phase2/verification-runs/arm64/v2/browser-visible.png` | `c59664b3d89685b4a497f7d510711ce957d1ae5bb6514ab7741388193681a3e6` |
| Control Center error evidence | `/workspace/work/phase2/verification-runs/arm64/v2/control.png` | `39a16fdf3e194f32eb7c5a132d8dc13f50453e1d13d123a19c441919cf561248` |

## Service property diagnosis

systemd returns `ENOSYS` for every `openat2` call under
`RestrictSUIDSGID=yes`. Its seccomp program cannot inspect the indirect
`open_how` structure and blocks the whole system call. This explains how the
daemon service can fail closed while unconfined calls in the same guest work.
Confirm by comparing the syscall in two otherwise equivalent transient user
services with the property enabled and omitted. [Upstream implementation](https://github.com/systemd/systemd/blob/v257.9/src/shared/seccomp-util.c#L2306-L2338)

The narrowly scoped service change is to allow `openat2` by removing that one
incompatible property. Keep `NoNewPrivileges=yes`, `LockPersonality=yes`,
`PrivateTmp=yes` and the private umask. Keep descriptor-scoped operations and
avoid a pathname fallback that weakens traversal protection. This change
preserves the no-gain privilege rule. The unit ceases to globally prevent
setting SUID and SGID bits, which must be considered separately from the
typed broker's fixed write permissions.

## Unverified in v2

The memory prerequisite blocked the combined persistence probe before reboot.
The v2 child was stopped to make resources available for the next exact
candidate. Clean guest shutdown, rebooted settings, persistent memory,
workflow replay after cold boot, ordinary profile reuse across boots, ARM64
file-manager and editor interaction, connected browsing, and Apple Silicon
UTM remain outside this v2 run.
