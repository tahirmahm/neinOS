# Genesis benchmark

Run on Linux with Python 3.11 or later and the compiled integrated daemon.

```sh
python3 benchmarks/genesis.py --daemon integration/target/release/neinosd > daemon.json
python3 benchmarks/genesis.py --baseline > baseline.json
```

The daemon run creates 32 read-only synthetic text documents and a fresh private
runtime directory. It disables inference and leaves the logged-in user’s data
alone. It measures process launch through a successful IPC ping, idle system
memory and CPU, daemon RSS and PSS, daemon CPU, IPC round trips, and a persisted
two-step ping and FTS search workflow. Startup results use a fresh database each
time and can benefit from the operating system page cache. Startup and workflow
observations include up to one 2 ms polling interval under normal scheduling.
IPC timings include socket creation, framing, and JSON decoding. System memory
usage is `MemTotal - MemAvailable`. System busy percentage is averaged across
vCPUs. Daemon CPU is measured as a percentage of one vCPU. Small idle CPU
values are limited by Linux’s process tick resolution.

To compare Fedora KDE images, boot the upstream reference and customized Genesis
images with the same Fedora version, architecture, VM firmware, acceleration,
vCPU count, RAM, display configuration, network state and virtual storage. After
the KDE desktop appears, let the guest become idle for the same interval. Keep
the same applications open in both runs. Prevent another instance of the daemon
from running during the benchmark on Genesis because the script starts its own.
Run the baseline command in the upstream guest and the daemon command in Genesis.
Repeat both from fresh guest boots, report the settings and sample counts, and
retain the JSON results. Compare system idle metrics across guests. Report IPC
and workflow timings only for Genesis because the upstream guest has no
equivalent service. Compare Linux userspace boot times using `systemd-analyze time`
inside each guest, recording KDE readiness independently if a desktop startup
comparison is required. The benchmark’s daemon startup metric is separate
from VM and desktop startup.

A host run identifies the shell environment where it ran and does not stand in
for a Fedora guest comparison.
