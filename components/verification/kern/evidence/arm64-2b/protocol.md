# Packaged 2B Searchlight trial

The test starts at image source `ddd351fe2ff61c31ef0da0382cd7f2bb648bf42f`. The two packaged models use the same held-out request and oracle in [case.json](case.json). For honey harvest, the three independent expected results are 79, 103 and 84. Each is the product of the crate count and jars per crate, less samples.

## Sealed disk and EFI boot

```bash
cd /workspace/work/images
sha256sum --check complete-2b-internal.qcow2.sha256
qemu-img check complete-2b-internal.qcow2
qemu-img info --output=json complete-2b-internal.qcow2
qemu-img create -f qcow2 -F qcow2 -b "$PWD/complete-2b-internal.qcow2" /workspace/work/qa2b/persistent.qcow2
cd /workspace/work/kern-qualify-2b
NEINOS_QA_NEON=1 components/foundation/run-delta-arm64-vm.sh /workspace/work/qa2b/persistent.qcow2 /workspace/work/qa2b/first
```

QEMU ran with software TCG, four ARM64 CPUs, 4 GiB, normal ARM EFI, VirtIO disk and display, and no NIC, shared directories or provisioning device. See [the recorded process arguments](first-qemu.json). Guest `uname -m`, `nproc`, `ls /sys/class/net` and `findmnt -n -o SOURCE,FSTYPE /` reported aarch64, 4, lo and /dev/vda1 ext4. The first boot had ID `980e53c4-6d77-45da-8c03-d9f468f5165f`. The installed Qt core and PySide QtCore Debian packages reported versions `6.8.2+dfsg-9+deb13u2` and `6.8.2.1-4`. The user service reported `WorkingDirectory=/usr/lib/neinos/llama` and `NoNewPrivileges=yes`. [Guest profile](first-boot-profile.png)

## Independent graphical procedure

Choose Open desktop in Setup. Read the packaged model's status without changing a preference. Start timing before clicking Generate workspace in the native Searchlight creation page. Observe the actual screen while the request runs. A terminal in a different workspace sampled guest memory and the server's own kernel high-water RSS. The same host ran other work during this session. Its cgroup CPU budget was 400000 microseconds per 100000 microseconds for all jobs. Timings are specific to this TCG environment.

```bash
cat /proc/sys/kernel/random/boot_id > boot1
python3 /usr/share/neinos-kern/models.py status > model1
while sleep 3; do
    echo T $(date +%s) $(awk '/MemAvailable/{print $2}' /proc/meminfo) \
        $(awk '/VmHWM/{print $2}' /proc/$(pgrep -xo llama-server)/status 2>/dev/null)
done > samples &
```

The account started with Qwen3.5 2B selected and the runtime ready. No one installed, imported or selected a model during setup or submission. QMP delivered ordinary keyboard and pointer events and captured the full 1280×800 framebuffer. The capture records occasional black/gray blocks along the top edge of Searchlight. This path does not independently establish compositor refraction. [Submitted request](request.png) · [Native pending state](generating.png) · [Active process and memory](inference-process.png)
## Honey-harvest outcome

Searchlight accepted the full request and started a real server from the preinstalled model. The last pending frame was 371.612 seconds after clicking Generate. The first captured error was at 375.883 seconds. Searchlight reported “The local model connection ended or timed out. Check memory or select a smaller model.” The user received no draft to edit or save. The committed synthesis client sets a 360-second request deadline, including integrity checks and model startup. The visible interval also includes GUI submission, teardown, display and observation.

The QEMU process accumulated 776.20 CPU-seconds across a 376.04-second sampled interval. The simultaneous 0.8B image and development guest contributed to the host load. QEMU CPU time includes the whole guest. The process reading is separate from the server RSS and guest MemAvailable. The GUI path does not expose a generated-token counter or successful response timings for this failure. [Outcome and timing data](harvest.json) · [Native timeout](timeout.png)

After clean powerdown, the child passed its consistency check. A read-only filesystem inspection recovered the first boot ID and model status file and found zero rows in the Objective table. The highest sampled llama-server VmHWM was 1,415,444 KiB. Minimum sampled guest MemAvailable was 3,244,280 KiB out of 4,004,948 KiB. The resulting 760,668 KiB of total minus available memory is a different measure from process RSS because Linux counts reclaimable file-backed pages as available. [Guest memory samples](first-memory.txt) · [Installed model catalog](first-model-status.json) · [Child image check](first-child-check.txt)

## Shorter seed-library request on a second cold boot

Boot the same child again via the runner with a new run directory. The kernel assigned boot ID `cbde158f-16eb-4ec9-8591-027ac397693c`. Both boot IDs and the selected local 2B model appeared together in the guest terminal. Boot two still had the original default configuration when the seed request started. [Second guest profile](second-boot-profile.png) · [Second QEMU invocation](second-qemu.json)

The expected results were 25, 28 and 23 with the requested input changes. The second model trial likewise returned the connection-ended-or-timed-out error. The last pending frame was 368.516 seconds after clicking Generate, and the error was visible by 372.173 seconds. The process reached at least 1,417,436 KiB VmHWM. Minimum guest MemAvailable was 3,267,316 KiB across 87 observations within that interval. The whole QEMU process accumulated 825.81 host CPU-seconds in the measurement interval. The other model was idle, although other guests and packaging tasks were active during parts of the run. [Request](seed-request.png) · [Timeout](seed-timeout.png) · [Timing and concurrency](seed.json) · [Guest samples](second-memory.txt)

I used Models → Disable synthesis and saw the native disabled state. After normal ACPI shutdown, the preference file read `disabled`, the application database still had zero Objectives, and the saved first boot ID and measurements matched their earlier readback byte for byte. Neither held-out request generated a draft. Saving, deterministic edit/reopen and correct edited outputs therefore remain unverified on this image. [Disabled model manager](disabled.png)
