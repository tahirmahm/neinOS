# Delta baseline reproduction

The founder successfully booted the independently downloaded Delta disk on the M1 MacBook Air and opened Firefox. The founder rejected the appearance, Control Centre and dock and was unable to run agents or workflows. These product observations are accepted as reported.

The Sprint III cloud reproduction used the distributed 956,760,064-byte v5 disk with SHA-256 `da1b1757ea0ac4b63e4ab7ae1bc890c260fef26f919548d6e8da528a1625c05e`. A writable child booted through ordinary UEFI in QEMU 10.0.13 TCG at 4 GiB, four vCPUs and 1280×800. The test excluded the previous development inference relay. The original disk remained a read-only backing file.

- The native Delta command palette opened through its documented shortcut. [Framebuffer](delta-default-palette.png)
- `system.health` reported `ok` and 21 registered capabilities on the fresh account. There was no configured service environment file and `agents.list` returned `method_unavailable`. The Delta daemon registers project execution only when the operator starts it with a valid private project root. The default installation contains neither a ready model nor a native provider setup path.
- `workflow.list` returned `method_unavailable`. Direct submission and status of a single deterministic `system.ping` workflow succeeded. This verifies the scheduler's default low-level path. It leaves the founder's reported GUI failure open for the redesigned workflow manager and fresh-image acceptance. [Diagnostic framebuffer](delta-default-diagnosis.png)
- Local user shutdown logged `reboot: Power down` and exited normally.
