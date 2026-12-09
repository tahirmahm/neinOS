# Sprint III performance

Actual results use the artifact and environment in the evidence record.

| Observation | Result | Configuration |
| --- | --- | --- |
| Native dock restores | Median 25.6 ms over five pointer-to-visible Foot restores | x86-64 labwc 0.8.3, pixman, 1280×800. Includes framebuffer capture and decode. |
| Native bar and dock process | 37,433 KiB PSS | Same host compositor after interactions |
| Preflight cold boot | First setup frame captured within 90.823 s of launch | ARM64 QEMU 10.0.13 TCG, four vCPUs, 4 GiB, VirtIO GPU, virtual sound, read-only model media |
| Preflight managed model | 688,168 KiB server RSS and 1,019 MiB total guest memory used | Model loaded and three GUI windows open. The model was installed through the real file picker. |
| Preflight download | 973,078,528 bytes | 16 GiB virtual writable disk. No model weights bundled. |

The dock time measures restoration of an existing window. The cold boot time is an observation bound. Final image steady-state and workload samples use separate records. Apple Silicon acceleration and input latency require a hardware run.
[Host latency records](evidence/sprint3/native-host-dock-latency.json) · [ARM64 preflight](components/foundation/evidence/sprint3-preflight.md)

## Archived Delta results

# Phase II performance

Genesis baseline data is preserved under `evidence/` at `genesis-baseline`.
Loaded TCG kernel, initrd and systemd time was 364.115 s for Genesis and
218.367 s for stock Fedora. Both guests were busy. Neither value measures
desktop readiness. Genesis ISO was 3,366,912,000 bytes.

## Packaged ARM64 candidate

The v5 persistent disk is 956,760,064 bytes compressed, with an 8 GiB virtual
disk. The download is 71.6% smaller than the Genesis ISO. That comparison
measures transfer bytes across two artifact formats.

The Cloud host is x86-64 with no KVM access, a four-CPU cgroup quota and
16 GiB cgroup memory limit. The v5 guest had four emulated ARM64 vCPUs, 4 GiB
RAM, EDK2, VirtIO GPU, a 1280×800 framebuffer at 100% and no NIC. It cold-booted
alone under QEMU 10.0.13 TCG on the non-GL VirtIO display. The guest ran
labwc 0.8.3 and Waybar 0.12.0 with Mesa EGL/Gallium 25.0.7 present. No model
was configured.
Separate measurements distinguish the first wallpaper, first styled shell
and actual application interaction.

Using two-second QMP polls over three normal UEFI launches, the wallpaper
was observed after about 68–77 s and the styled panel and dock after about
77–112 s. Two launches used fresh overlays and one restarted the same disk
at 125% scale. These are first observed frame times. The separate launcher
interaction established usability after the shell was visible. Genesis
measured systemd readiness. Its desktop-readiness time, steady idle and
app input latency are unavailable for a matched baseline.

| Metric | Genesis live ISO | DELTA persistent v5 |
| --- | ---: | ---: |
| Download bytes | 3,366,912,000 | 956,760,064 |
| System manager boot summary | 364.115 s, kernel/initrd/systemd | 31.602 s, kernel/userspace |
| Wallpaper first observed after launch | Unmeasured | 68.1–77.0 s over three launches |
| Styled panel and dock first observed | Unmeasured | 76.5–112.4 s over three launches |
| Guest RAM used, idle sample | Unmeasured | 326–331 MiB of 3,911 MiB visible |
| Daemon PSS at idle | No matched guest measurement | 3,896 KiB |

The idle sample ran after the desktop settled, with no guest swap. Ten
one-second `vmstat` intervals showed 96–100% idle guest CPU. Startup and
guest systemd time are measured on different clocks. The measurements cover
a single emulated configuration. Matched application latency, steady idle
and workload comparisons and the founder's M1/UTM performance remain
unverified. [Raw frame timings](evidence/phase2/arm64-v5-boot-times.txt)
· [Idle observation](evidence/phase2/arm64-v5-idle.txt)

## Model workload

Standalone DeltaBench on native x86-64 with real Qwen2.5 0.5B produced seven
digest-equivalent verified results. Selective repair reduced model calls
from 14 to 7, and prompt tokens from 1,528 to 772. The six cases after the
initial report consumed 556 tokens versus 1,312 for full recomputation.
Each workload passed eight adversarial cases. These counts apply to one
synthetic task family. [DeltaBench reports](components/delta/evidence/)
