# EC1 Searchlight on a native ARM64 runner

EC1 generated the preregistered seed-library worksheet in **9.369 seconds** on a standard GitHub-hosted ARM64 runner. The installed Searchlight window showed 25 packets from 17 returned and eight donated. Editing the returned count to 20 produced 28. After saving and disabling synthesis, a fresh Searchlight process reopened the same Objective. Editing donations to three produced 23 and committed revision 2. Each displayed number matched the stored calculation. [Generation](generate.json) · [Fresh process](reopen.json) · [Official run](https://github.com/tahirmahm/neinOS/actions/runs/48271432006)

The job restored the distribution's immutable LFS objects, verified both sealed part digests and checked the reassembled QCOW2 SHA-256 `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221`. It mounted the EC1 ext4 root read-only through NBD. Two unprivileged application processes used the image's Python, Qt, QML, llama.cpp, Qwen3.5-2B weights, evaluator and SQLite store with a separate writable user home. Qt Quick's offscreen software renderer captured the 560×440 request window and 720×540 workspace/model windows. [Host](host.json) · [Qualification harness](https://github.com/tahirmahm/neinOS/tree/cb51c51fb972cc22fb34eb406863b44a3f8511b4/components/verification/kern/native_arm64)

| Observation | Measurement |
| --- | --- |
| Runner kernel and architecture | Linux 7.0.0-1020-azure, aarch64 |
| Process limits | Four allowed CPU IDs, 400% quota, 4 GiB memory, zero swap |
| Isolation | UID 1000, zero effective capabilities, no new privileges, loopback only, zero IPv4 routes, IPv4/IPv6 socket creation denied |
| Generation | One attempt, 164 prompt tokens processed, 29 predicted tokens, 28 content chunks |
| Startup | 2.327 s weight integrity verification, 0.807 s runtime startup |
| Resources | Peak model RSS 1,457,820 KiB, peak cgroup memory 1,664,139,264 bytes, three model threads, child reaped |
| Disabled replay | Same Objective, different process ID, same host boot ID, zero model stream events and zero model outcomes |

Searchlight used the runner's shared kernel. The second process started on the same host boot. KVM was unavailable. The separately booted UEFI/TCG EC1 guest reached its 360-second deadline on the same preregistered request. The runner test establishes behavior for this prompt and this constrained native userspace environment. A successful full-image cold boot, generation and reboot replay remain open as a combined acceptance test. [Exact EC1 UEFI trial](../arm64-ec1/README.md) · [Generation counters](generate-runtime.json) · [Replay counters](reopen-runtime.json)

The attached PNGs are the unmodified Qt client-window captures. They show the submitted request, generated calculation, explicit save, disabled model and reopened edit. [Request](request.png) · [Draft](generated.png) · [Revision 1](saved.png) · [Disabled model](disabled.png) · [Revision 2](reopened-edit.png)

The initial read-only release API request returned HTTP 403. The subsequent LFS job restored the image and stopped in its preflight assertion before inference. Its artifact retained an incomplete profile. The final job recorded the full profile, verified system-level internet socket denial, and passed. Both available artifact archive digests matched GitHub's published checksums after download. [Run and artifact IDs](artifacts.json) · [Earlier preflight](initial-run/generate.json) · [Extracted-file digests](SHA256SUMS)
