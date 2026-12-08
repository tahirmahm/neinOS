# Known limitations

- The primary hardware target is Apple M1 in UTM. Cloud ARM64 tests use QEMU
  software emulation and do not establish actual M1 usability or graphics
  performance. Release gates remain tracked separately.
- Ordinary browsing uses a writable human Firefox profile. Agent-controlled
  browsing, web forms, consequential external actions, MCP connectors and
  executable plugins are disabled or unimplemented.
- Real local-model report generation is bounded to an explicitly authorised
  text project. The integrated demonstration covers local files and approved
  create-new output. The flagship online research demonstration is pending.
- Delta evaluates declared dependencies conservatively. It does not infer a
  model's independence from uninstrumented inputs or promise atomicity across
  unrelated files. Model revision must be supplied by the operator.
- FTS reads common text formats. Optional semantic search ranks a bounded set
  of text prefixes through an explicitly configured local embedding provider.
  General office/PDF parsing, large-corpus embedding indexes and automatic
  retention are pending.
- The dock switches real windows and offers pinned apps. Comprehensive dock
  rearrangement, compositor-rendered optical effects, full Studio customization
  and a complete native plugin manager are pending. The Control Center
  clips the lower edge of its footer buttons at 125% in the QEMU guest.
- The account socket trusts the shared Unix UID. Security tests establish
  stated process and approval boundaries, not isolation from a hostile client
  running with the same account privileges.
- The preconfigured VM uses an unprivileged local account with a locked
  password. Initial password setup uses the guest console. A graphical
  first-run wizard and a complete installed VM application sweep are pending.
- The current verified image uses a persistent QCOW2. An ARM64 installer ISO
  and x86-64 boot image were deferred. GitHub accepted the source but returned
  HTTP 401 on release asset upload. Binary retrieval currently depends on the
  authenticated Cloud environment.
