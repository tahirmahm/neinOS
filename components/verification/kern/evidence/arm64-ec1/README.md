# EC1 exact-image boot smoke

The sealed `neinos-0.4-kern-complete-arm64-ec1.qcow2` passed its SHA-256 sidecar check and `qemu-img check`. The 2,231,762,944-byte image has SHA-256 `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221`. Its build source was `0d6a1390399cc992df5ab789cc74dd473b72788f`. We attached a fresh writable child with the sealed disk as its backing image and booted normal ARM64 EFI with 4 GiB, four vCPUs and no NIC, shared directories or provisioning device. QEMU used TCG and the NEON profile. [Seal check](hash-check.txt) · [QCOW2 check](qemu-check.txt) · [QEMU process arguments](qemu.json)

The firmware selected the VirtIO disk. Debian reported an ext4 root at boot, reached the ttyAMA0 login prompt, and opened the graphical first-run Setup over the supplied wallpaper and dock. [Boot record](boot.json) · [Serial boot log](efi-serial.log) · [Initial desktop](efi-desktop.png) · [First-run Setup](first-setup.png)

```bash
sha256sum --check neinos-0.4-kern-complete-arm64-ec1.qcow2.sha256
qemu-img check neinos-0.4-kern-complete-arm64-ec1.qcow2
qemu-img create -f qcow2 -F qcow2 -b "$PWD/neinos-0.4-kern-complete-arm64-ec1.qcow2" /workspace/work/qa2b/ec1/persistent.qcow2
NEINOS_QA_NEON=1 /workspace/work/neinOS/components/foundation/run-delta-arm64-vm.sh /workspace/work/qa2b/ec1/persistent.qcow2 /workspace/work/qa2b/ec1/first
```

## Cold Searchlight acceptance smoke

**Failed on this emulated guest.** Through the normal first-run desktop, we opened Searchlight and pasted the preregistered seed-library worksheet request. The guest clipboard SHA-256 matched the registered prompt. The model was already selected and installed. We clicked Generate workspace at 09:02:49.218 UTC. The last visibly pending frame was 368.017 seconds later. The first captured outcome was 375.535 seconds after the click and read “The synthesis time limit expired before a worksheet was ready. Try a shorter request or choose another model.” [Request](seed-request.png) · [Generation in progress](seed-generating.png) · [Native error](seed-expired.png) · [Oracle and timing](seed.json)

The 2B model took 35.137 seconds for weight verification and 29.354 seconds for startup. The first server request reported 128 prompt tokens after 282.12 seconds and was interrupted at 296.69 seconds. It reported zero predicted tokens and zero content chunks. The native 360-second deadline ended the attempt before a candidate reached validation. The three-thread model process peaked at 1,415,600 KiB RSS and was reaped. The minimum sampled guest MemAvailable was 3,173,408 KiB. From submission to the observed outcome, the whole QEMU process accumulated 915.30 user and 18.61 system CPU seconds on the host. These timings describe the shared x86 host with ARM64 TCG translation. Other model trials were paused during this run. [Model status](installed-model.json) · [Installed release](installed-release.json) · [Compiler trace](seed-compiler.log) · [Three-second guest samples](guest-memory.txt)

After clean ACPI shutdown, we checked the writable child and read its ext4 filesystem via a read-only NBD export. SQLite returned zero stored Objectives. Preview, editable results, explicit save and cold-boot replay remain unverified on this EC1 image. [Child integrity check](child-check.txt)
