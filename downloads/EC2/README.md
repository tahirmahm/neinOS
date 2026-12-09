# KERN Complete ARM64 EC2

Internal engineering candidate for 4 GiB ARM64 virtual machines. This standalone QCOW2 contains the local qwen3.5-2b model. The disk is 2,239,758,336 bytes and has SHA-256 `aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59`. The installed release record identifies source revision `957a189f2b1e60f70b5fa90a8569c97f2322ec46`. [Source revision](https://github.com/tahirmahm/neinOS/commit/957a189f2b1e60f70b5fa90a8569c97f2322ec46)

## Download on macOS or Linux

Open a terminal in a folder with at least 5 GB free and run the two commands below. The helper downloads two resumable parts over anonymous HTTPS, checks both, assembles the disk and verifies its full SHA-256.

```sh
curl -fLO https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/download-ec2.sh
sh download-ec2.sh
```

Open `neinos-0.4-kern-complete-arm64-ec2.qcow2` as a writable duplicate in UTM. Select ARM64 virtualization, EFI, 4 GiB RAM, four CPU cores and a VirtIO system drive. Use the complete disk as the system drive. Keep the verified original for recovery.

## Individual parts

- Part 1 of 2 is 1,992,294,400 bytes. [Download part 1](https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/neinos-0.4-kern-complete-arm64-ec2.qcow2.part-0000)
- Part 2 of 2 is 247,463,936 bytes. [Download part 2](https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/neinos-0.4-kern-complete-arm64-ec2.qcow2.part-0001)
- The manifests cover both pieces and the assembled disk. [Part checksums](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/PARTS.sha256) · [Disk checksum](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/neinos-0.4-kern-complete-arm64-ec2.qcow2.sha256)

For a manual macOS download, save both parts and both checksum manifests together, then run these commands in that folder.

```sh
shasum -a 256 -c PARTS.sha256 &&
cat neinos-0.4-kern-complete-arm64-ec2.qcow2.part-0000 neinos-0.4-kern-complete-arm64-ec2.qcow2.part-0001 > neinos-0.4-kern-complete-arm64-ec2.qcow2 &&
shasum -a 256 -c neinos-0.4-kern-complete-arm64-ec2.qcow2.sha256
```

[UTM setup and recovery](https://github.com/tahirmahm/neinOS/blob/957a189f2b1e60f70b5fa90a8569c97f2322ec46/docs/kern/utm-internal-candidate.md)
