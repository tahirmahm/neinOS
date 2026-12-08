# Phase II verification evidence

The native shell and Firefox captures here are real Linux x86-64 Wayland
sessions from a headless labwc compositor. The editor, launcher and browser
interaction scripts and individual framebuffer hashes are in
`components/verification/`. This host evidence is separate from the packaged
ARM64 guest proof.

- [Native editor save](native-editor-saved.png) shows the content that the
  verifier read back from disk.
- [ARM64 v2 Firefox](arm64-v2-firefox.png) shows successful loopback browsing
  from the packaged browser. A separate tab shows a startup connection error.
  See the [independent v2 observations](../../components/verification/evidence/arm64-v2-observations.md).
- [ARM64 v4 service diagnosis](arm64-v4-seccomp.png) shows the packaged native
  dock and the `openat2` result from the unprivileged graphical session and
  the restricted transient service. `-1 38` is `ENOSYS`.
- [ARM64 v5 desktop](arm64-v5-desktop.png) shows the first styled shell on
  the exact v5 artifact after a cold UEFI boot.
- [ARM64 v5 idle output](arm64-v5-idle.txt) records the package versions,
  guest systemd time, memory, `vmstat`, daemon PSS and display of that boot.
- [ARM64 v5 scale setting](arm64-v5-scale-setting.png) shows an actual
  Control Center setting change. The [settled settings capture after reboot](arm64-v5-scale-restored.png)
  and [before and after probe](arm64-v5-persistence.json) record its
  persistence alongside authorised memory and workflow replay.
- [ARM64 v5 offline IPC smoke](arm64-v5-offline-smoke.txt) ran the installed
  binary inside the guest, using a private scratch scope and `umask 077`.
- [ARM64 v5 native palette search](arm64-v5-palette-search.png) shows the
  synthetic file returned by the normal installed user service after reboot.
- [ARM64 v5 Firefox](arm64-v5-firefox.png) shows the offline page in the
  normal, newly created profile. The [browser result](arm64-v5-firefox.txt)
  records the profile descriptor and HTTP 200 response.
- [ARM64 v5 launch timings](arm64-v5-boot-times.txt) cover two clean children
  and the persistence reboot. [Third-launch Applications menu](arm64-v5-fresh-launcher.png)
  shows genuine selectable app entries from the packaged desktop.
- [ARM64 v5 real model smoke](../../components/verification/evidence/arm64-v5-model-observations.md) ran the installed
  executable as an unprivileged isolated daemon in a separate writable
  child of the sealed disk. An explicit model-only QEMU forwarding rule
  reached the pinned x86-64 Qwen server on loopback. The guest had no default
  network route. The standard image contains no provider or model weights.
- [Release IPC results](native-release-ipc.json) are from the distributed
  x86-64 binary with the independent verifier's scripted model fixture.

The report captures show the actual Qt interface and a local Qwen-driven task.
The standalone CLI smoke used the same broker and freshly created synthetic
project files with this configuration:

- llama.cpp b13077 bound to IPv4 loopback.
- Qwen2.5 0.5B Instruct Q4_K_M pinned to HF revision
  `9217f5db79a29953eb74d5343926648285ec7e67`.
- Model SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
- Embeddings use the separately configured BGE-small fixture in
  [Memory verification](../../components/memory/README.md).

[The live Intent smoke](qwen-intent-smoke.txt) records both model reuse and
one subsequent invalidation. The approved output joins a model-generated
color observation with a deterministic total. The model also added an
unsolicited statement about the cost information it received.

[DeltaBench raw and failure data](../../components/delta/evidence/) are stored
separately from desktop performance measurements.
