# Phase II verification evidence

The native shell and Firefox captures here are real Linux x86-64 Wayland
sessions from a headless labwc compositor. The editor, launcher and browser
interaction scripts and individual framebuffer hashes are in
`components/verification/`. This host evidence is separate from the packaged
ARM64 guest proof.

The report captures show the actual Qt interface and a local Qwen-driven task.
The standalone CLI smoke used the same broker and freshly created synthetic
project files with this configuration:

- llama.cpp b13077 bound to IPv4 loopback.
- Qwen2.5 0.5B Instruct Q4_K_M pinned to HF revision
  `9217f5db79a29953eb74d5343926648285ec7e67`.
- Model SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
- Embeddings use the separately configured BGE-small fixture in
  [Memory verification](../../components/memory/README.md).

[DeltaBench raw and failure data](../../components/delta/evidence/) are stored
separately from desktop performance measurements.
