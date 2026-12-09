# Sprint III authenticated image delivery

## Revision 2

GitHub draft `474770892` targets `2b7e23c31c6355dd1029aae001ed639847adc4d8`. Its `neinos-0.3-sprint3-arm64.qcow2` asset ID is `854078508`. The checksum sidecar asset ID is `854079845`. Both assets reached the uploaded state. [Draft and assets](https://github.com/tahirmahm/neinOS/releases/tag/untagged-1cf0f9725fcad21f6972)

The official workflow at `42cedd8154b644b505ce8bb66078b786cdbc008b` recovered the original LFS bytes, verified size and SHA-256, and attached the image and sidecar with the Actions token. The attachment succeeded. [Distribution run](https://github.com/tahirmahm/neinOS/actions/runs/48244499164)

The authenticated GitHub CLI readback downloaded all 972,488,704 bytes. The verification compared each chunk with the sealed disk and computed SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`. The separately downloaded checksum sidecar matched exactly. The byte-matched sealed disk passed `qemu-img check`. Repository users with push access can retrieve the draft. [ARM64 QCOW2](https://github.com/tahirmahm/neinOS/releases/download/untagged-1cf0f9725fcad21f6972/neinos-0.3-sprint3-arm64.qcow2) · [SHA-256 sidecar](https://github.com/tahirmahm/neinOS/releases/download/untagged-1cf0f9725fcad21f6972/neinos-0.3-sprint3-arm64.qcow2.sha256) · [UTM setup](../../components/foundation/SPRINT_III.md)

## Candidate 1

GitHub draft `474751650` targets `efd2b2a13476bf7b52194e33d78fa413c1290c67`. Its `neinos-0.3-sprint3-arm64.qcow2` asset ID is `853998290`. The checksum sidecar asset ID is `853999726`. GitHub reports both as uploaded. [Draft and assets](https://github.com/tahirmahm/neinOS/releases/tag/untagged-785078cd21f44d5726e0)

The draft receives assets from the official repository’s distribution workflow at `71282d7db792484e7bf41ee49172d8ed6e3cf56e`. The managed Git credentials uploaded the original LFS bytes. The GitHub Actions token downloaded, hashed and attached them on the verified draft ID. The attachment step succeeded and the Actions artifact fallback was skipped. [Distribution run](https://github.com/tahirmahm/neinOS/actions/runs/48241173488)

An authenticated GitHub CLI download retrieved both complete files into a fresh directory. It verified the full 972,292,096 bytes and SHA-256 `6e2ac73643e9ae62994587e03db97fa918bcbb0774881532d3192878d723161c` against the attached sidecar and the sealed build. `qemu-img check` found no errors in the downloaded copy. Repository users with push access can open the draft. [ARM64 QCOW2](https://github.com/tahirmahm/neinOS/releases/download/untagged-785078cd21f44d5726e0/neinos-0.3-sprint3-arm64.qcow2) · [SHA-256 sidecar](https://github.com/tahirmahm/neinOS/releases/download/untagged-785078cd21f44d5726e0/neinos-0.3-sprint3-arm64.qcow2.sha256) · [UTM setup](../../components/foundation/SPRINT_III.md)
