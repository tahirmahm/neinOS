# neinOS 0.1 Genesis candidate

Genesis layers the neinOS native Qt palette and Rust user service on Fedora
KDE 44. The palette launches Dolphin and Konsole, searches explicitly indexed
documents and submits or replays typed local workflows. Inference is optional.
See [build status](BUILD_STATUS.md) for audited test results and [Foundation
build instructions](components/foundation/README.md) for the offline ARM64 live
image. Use the runtime bundle or source installer on an existing KDE system.

## Known limitations

- The ARM64 live image uses an ephemeral overlay. Persistent installation of
  the neinOS user-space runtime uses the separate installer on an existing
  Linux system. The x86-64 deliverable is a Linux runtime bundle.
- The daemon reindexes configured roots on startup. Search uses SQLite FTS5
  lexical matching. Embeddings and background indexing are outside this build.
- The scheduler accepts explicit ping and scoped-search workflows. The workflow
  broker denies application launches and inference in saved tasks.
- The daemon's IPC boundary authenticates the local user UID. It cannot attest
  that a request came from a person at the keyboard. Model output has no
  capability authority.
- Browser control stays disabled pending verified profile isolation. The image
  includes no model weights or inference server. Local CPU inference was tested
  separately on Linux, and live cloud provider validation remains pending.
- The desktop uses Fedora's Plasma workspace and the packaged native palette.
  Translucent palette modes use Qt composition and do not require a compositor
  blur effect.
- Third-party notices and redistribution details accompany the build. See
  [licenses](licenses/README.md) and
  [Foundation notices](components/foundation/THIRD_PARTY.md).
