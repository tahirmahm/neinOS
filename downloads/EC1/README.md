# KERN Complete ARM64 EC1 — internal engineering candidate

This mirror provides anonymous HTTPS access to the same sealed disk as the founder draft. EC1 boots Debian 13 ARM64 with the local Qwen3.5-2B model and calibrated Wayfire renderer. The cold synthesis request on the 4 GiB software-emulated guest timed out. Physical M1 testing and visual acceptance remain open.

On the Mac, open Terminal in a folder with at least 5 GB free and run:

```sh
curl -fLO https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/download-ec1.sh
sh download-ec1.sh
```

The script downloads two parts, verifies their SHA-256 digests and creates the standalone file `neinos-0.4-kern-complete-arm64-ec1.qcow2`. It can resume an interrupted transfer. Keep the final file and use a duplicate as the writable UTM disk. The complete file is 2,231,762,944 bytes, SHA-256 `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221`.

For manual downloads, use [part 1](https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/neinos-0.4-kern-complete-arm64-ec1.qcow2.part-0000), [part 2](https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/neinos-0.4-kern-complete-arm64-ec1.qcow2.part-0001), [part checksums](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/PARTS.sha256) and [disk checksum](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/neinos-0.4-kern-complete-arm64-ec1.qcow2.sha256). In the same folder:

```sh
shasum -a 256 -c PARTS.sha256 &&
cat neinos-0.4-kern-complete-arm64-ec1.qcow2.part-0000 neinos-0.4-kern-complete-arm64-ec1.qcow2.part-0001 > neinos-0.4-kern-complete-arm64-ec1.qcow2 &&
shasum -a 256 -c neinos-0.4-kern-complete-arm64-ec1.qcow2.sha256
```

[UTM import and recovery](https://github.com/tahirmahm/neinOS/blob/sprint4/integration/docs/kern/utm-internal-candidate.md) · [Engineering and acceptance evidence](https://github.com/tahirmahm/neinOS/blob/sprint4/integration/docs/kern/continuation.md)
