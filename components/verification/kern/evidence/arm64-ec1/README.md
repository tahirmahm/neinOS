# EC1 exact-image boot smoke

The sealed `neinos-0.4-kern-complete-arm64-ec1.qcow2` passed its SHA-256 sidecar check and `qemu-img check`. The 2,231,762,944-byte image has SHA-256 `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221`. Its build source was `0d6a1390399cc992df5ab789cc74dd473b72788f`. We attached a fresh writable child with the sealed disk as its backing image and booted normal ARM64 EFI with 4 GiB, four vCPUs and no NIC, shared directories or provisioning device. QEMU used TCG and the NEON profile. [Seal check](hash-check.txt) · [QCOW2 check](qemu-check.txt) · [QEMU process arguments](qemu.json)

The firmware selected the VirtIO disk. Debian reported an ext4 root at boot, reached the ttyAMA0 login prompt, and opened the graphical first-run Setup over the supplied wallpaper and dock. [Boot record](boot.json) · [Serial boot log](efi-serial.log) · [Initial desktop](efi-desktop.png) · [First-run Setup](first-setup.png)

```bash
sha256sum --check neinos-0.4-kern-complete-arm64-ec1.qcow2.sha256
qemu-img check neinos-0.4-kern-complete-arm64-ec1.qcow2
qemu-img create -f qcow2 -F qcow2 -b "$PWD/neinos-0.4-kern-complete-arm64-ec1.qcow2" /workspace/work/qa2b/ec1/persistent.qcow2
NEINOS_QA_NEON=1 /workspace/work/neinOS/components/foundation/run-delta-arm64-vm.sh /workspace/work/qa2b/ec1/persistent.qcow2 /workspace/work/qa2b/ec1/first
```
