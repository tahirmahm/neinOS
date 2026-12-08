# ARM64 Fedora comparison

Two QEMU 10.0.13 TCG runs used ARM64 UEFI, four emulated CPUs, 4 GiB RAM,
OverlayFS and no network device. The reference was the original Fedora KDE
44-1.7 AArch64 ISO (`61b39df9…e833a94`) with transient OverlayFS and console
arguments. The Genesis ISO was `3e5fff77…c9bd1c`. Both sampled a running
Plasma shell. Genesis had confirmed desktop windows. The stock run provided
the serial measurements during Plasma startup.

| Observed measurement | Fedora KDE 44 | Genesis |
| --- | ---: | ---: |
| Kernel startup | 8.567 s | 14.029 s |
| Initrd startup | 49.916 s | 170.500 s |
| systemd userspace startup | 159.884 s | 179.585 s |
| Total reported by `systemd-analyze time` | 218.367 s | 364.115 s |
| Available RAM before → after sample | 2,309,864 → 2,224,836 KiB | 2,115,156 → 2,024,232 KiB |
| Swap used before → after sample | 256 → 252 KiB | 428,700 → 503,032 KiB |
| Mean CPU idle over ten one-second intervals | 3.5% | 1.0% |

These are single-run loaded observations. Startup totals exclude UEFI, GRUB
interaction and Plasma readiness. The raw samples show ongoing CPU work in
both guests. A stable desktop idle measurement was outside these runs.
The final Genesis initrd applies the staged live payload before switching root.

The Genesis daemon workload used five fresh startups, 1,000 socket pings
and 20 persisted ping/search workflows. Median startup was 858.64 ms
(p95 3,202.30 ms), ping was 9.850 ms (p95 101.808 ms) and workflow completion
was 344.27 ms (p95 1,124.87 ms). The daemon used 3,152 KiB PSS. Guest CPU
was 99.36% busy during that measurement window. Stock Fedora supplies no
equivalent IPC daemon for this workload.

- [Genesis guest sample](arm64-genesis-console-benchmark.txt)
- [Stock Fedora guest sample](arm64-fedora-console-benchmark.txt)
- [Genesis daemon JSON](arm64-final-daemon-benchmark.json)
- [Benchmark reproduction](../benchmarks/README.md)
