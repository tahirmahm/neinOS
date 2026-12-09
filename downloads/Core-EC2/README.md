# KERN Core ARM64 EC2

[Download the Core disk (0.98 GB)](https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-core-ec2-download/downloads/Core-EC2/neinos-0.4-kern-core-arm64-ec2.qcow2) · [SHA-256 checksum](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-core-ec2-download/downloads/Core-EC2/neinos-0.4-kern-core-arm64-ec2.qcow2.sha256)

This internal engineering candidate includes Searchlight, the model manager and the local AArch64 inference runtime. Its filesystem contains zero GGUF weights. A local model must be installed before Searchlight can synthesize a new Objective. Saved Objectives can run on the deterministic evaluator.

The standalone, 16 GiB virtual disk downloads as 983,629,824 bytes. Open a terminal in an empty folder to download and verify it on macOS.

```sh
curl -fL --retry 4 -C - -o neinos-0.4-kern-core-arm64-ec2.qcow2 https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-core-ec2-download/downloads/Core-EC2/neinos-0.4-kern-core-arm64-ec2.qcow2
curl -fLO https://raw.githubusercontent.com/tahirmahm/neinOS/kern-core-ec2-download/downloads/Core-EC2/neinos-0.4-kern-core-arm64-ec2.qcow2.sha256
shasum -a 256 -c neinos-0.4-kern-core-arm64-ec2.qcow2.sha256
```

Expected SHA-256 is `3e61661336dee88998c84f26c809623e6ecd995cedb03c264b5e305a0e30105e`. On Linux, run `sha256sum -c neinos-0.4-kern-core-arm64-ec2.qcow2.sha256`. Use a writable copy as the VirtIO system drive in UTM with ARM64 virtualization, EFI, 4 GiB RAM and four CPU cores. [UTM setup and recovery](https://github.com/tahirmahm/neinOS/blob/957a189f2b1e60f70b5fa90a8569c97f2322ec46/docs/kern/utm-internal-candidate.md)

The external Linux builder installed source revision `957a189f2b1e60f70b5fa90a8569c97f2322ec46` over the verified donor, ran KERN’s installed-file audit inside the ARM64 guest and checked a read-only mount of the entire sealed guest root. A fresh child reached serial login through normal EFI with networking disabled. The available framebuffer shows Wayfire startup and a seatd socket fallback message. The graphical desktop was unverified at capture time. [External build](https://github.com/tahirmahm/neinOS/actions/runs/48275705103) · [Installed model inventory](evidence/model-inventory.txt) · [Boot console frame](evidence/normal-boot.png)
