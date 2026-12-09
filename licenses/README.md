# Third-party release inputs

## Sprint III desktop font and model runtime

The installed Inter comes from the signed Debian package. IBM Plex Mono Regular
is the unmodified Open Font License 1.1 font from Google Fonts revision
`633f3200539c52ee0aba2dfd7f46921417a81877`. Its font SHA-256 is
`6a3412f058c7d8dfd9170c41e85ade48e5156ecb89356110ca57a0a27734af46`.
The IBM copyright and OFL text accompany the font under the installed
neinOS documentation. [Pinned font and license](https://github.com/google/fonts/tree/633f3200539c52ee0aba2dfd7f46921417a81877/ofl/ibmplexmono)

The image includes a pinned CPU-only llama.cpp server and its necessary shared
libraries from release `b13077`. The stage verifies the vendor archive's
SHA-256 and installs its license and source location. The optional Qwen weights
are verified separately by the native Models installer. [Runtime source](https://github.com/ggml-org/llama.cpp/tree/b13077)

## Integrated daemon

Generate the target-specific inventory from the source checkout used for the build.
The report includes the published Rust dependency archives' notice texts. Review any
crate the generator flags before redistributing binaries.

```sh
python3 licenses/generate-daemon-notices.py \
    --target aarch64-unknown-linux-musl \
    --target x86_64-unknown-linux-gnu \
    --output daemon-third-party-notices.txt
```

Keep the report with the released binaries. For a statically linked ARM64 build,
record the compiler and linker versions and include the corresponding Rust runtime,
musl, and applicable LLVM runtime notices from those source distributions. Rust
dependency metadata does not inventory system or toolchain libraries.

- [Rust source and licenses](https://github.com/rust-lang/rust)
- [musl copyright and license](https://git.musl-libc.org/cgit/musl/tree/COPYRIGHT)
- [LLVM runtime license](https://github.com/llvm/llvm-project/blob/main/LICENSE.TXT)

## Fedora KDE media

Use the exact base image and checksum pinned by Foundation. Upstream Fedora live
media contains RPMs with their own terms, notices and corresponding source
packages. A customized image inherits those obligations. Preserve the installed
license files and use the exact installed RPM list and release repositories to
identify corresponding source. Independently review Fedora's trademark terms
for redistribution of a modified image under the neinOS identity.

- [Fedora KDE images](https://fedoraproject.org/kde/download)
- [Fedora package sources](https://src.fedoraproject.org/)
- [Fedora trademark guidelines](https://docs.fedoraproject.org/en-US/legal/trademarks/)

## Qt for Python

If an image carries PySide6 Essentials wheels or installed libraries, record their
exact versions and digests, including shiboken6. Preserve each distribution's
`.dist-info` notices and applicable Qt module notices. Identify the corresponding
PySide and Qt source revisions and include the required source and replacement or
relinking information for the license terms used by the build. When releases use
an unmodified distribution package, retain the RPM package metadata and notices.

- [PySide6 Essentials package](https://pypi.org/project/PySide6-Essentials/)
- [shiboken6 package](https://pypi.org/project/shiboken6/)
- [Qt for Python licensing](https://doc.qt.io/qtforpython-6/considerations.html)
- [Qt LGPL obligations](https://www.qt.io/licensing/open-source-lgpl-obligations)

## DELTA release inventory

From the checkout used to build the release, use Python 3.11 or newer. Capture
the package snapshot **inside the final Debian guest** after provisioning.
Retain the original snapshot alongside the CycloneDX 1.6 SBOM.

```sh
LC_ALL=C dpkg-query -W \
  -f='${binary:Package}\t${Version}\t${Architecture}\t${source:Package}\t${source:Version}\t${db:Status-Status}\n' \
  > installed-debian.tsv
```

Generate the inventory in the release build checkout. Pass the snapshot copied
from the verified image, or omit `--dpkg-list` for a source-only inventory.

```sh
python3 licenses/generate-sbom.py \
  --cargo-lock integration/Cargo.lock \
  --release 0.2.0-delta \
  --revision "$(git rev-parse HEAD)" \
  --dpkg-list installed-debian.tsv \
  --output neinos-delta.cyclonedx.json
```

The report includes the SHA-256 of both inputs, locked Cargo package checksums
where available, Cargo dependency edges and Debian binary and source package
versions. Its Cargo section covers all resolved targets and dependency kinds in
the lockfile. Use the separate target-filtered daemon notice generator to
identify enabled primary build dependencies. Inventory output is reproducible
from the same inputs and revision. The Debian section inventories installed
dpkg packages, without their dependency edges. It does not infer a distro
package license from package names.

List separately any binaries, wheels, firmware, fonts, media or model files
staged outside dpkg. Record the exact published bytes and digest for each of
those items. This tool does not inventory individual filesystem files, review
license obligations or establish that a listed crate was linked into a binary.
Run the offline generator checks with `python3 licenses/test-sbom.py`.

## Debian and DELTA desktop redistribution

Keep the exact image build instructions, repository suite and snapshot, the
installed package inventory, and each binary package's notices. Debian
copyright files normally live in `/usr/share/doc/<binary-package>/copyright`.
For each license that requires corresponding source, make the exact source
available via a permitted distribution method. Use the recorded **source**
package and **source** version with matching `deb-src` indexes, including
security, updates and archived versions where applicable. A binary rebuild
suffix such as `+b1` may differ from the source version. Keep the signed
`.dsc`, referenced upstream and Debian source files, and the patches, scripts
and configuration needed by the applicable license. Retain the package's
license and source availability information with the image. Verify coverage
against the final ARM64 guest snapshot before claiming redistribution review
is complete.
[Debian Policy copyright files](https://www.debian.org/doc/debian-policy/ch-docs.html#copyright-information).
[Debian archive snapshots](https://snapshot.debian.org/).

Waybar's upstream code is MIT. Keep the license for the version in the guest
and review Debian's copyright record for any packaged file with different
terms. Other Wayland desktop packages such as labwc, Foot, Thunar, Mousepad
and Firefox ESR have their own notice and source requirements. Their exact
installed copyright files and source versions govern the package review.
[Waybar upstream license](https://github.com/Alexays/Waybar/blob/master/LICENSE).
[Waybar Debian sources and copyright](https://sources.debian.org/src/waybar/).

Keep the OFL and copyright notices with the exact Inter and IBM Plex Mono
fonts **if included**. Respect reserved names under the terms of each font's
license when distributing modifications. Verify the files and versions in the
image before listing them as installed. Example usage of a font family in a
theme does not confirm the font was distributed.
[Inter OFL](https://github.com/rsms/inter/blob/master/LICENSE.txt).
[IBM Plex OFL and reserved name](https://github.com/IBM/plex/blob/master/LICENSE.txt).

For packaged Qt and PySide, use the installed Debian package notices or the
exact wheel and Qt module records as applicable. LGPL and GPL obligations
depend on the actual module and build. Preserve source access, user
replacement or relinking instructions and notices where required. Keep any
bundled shiboken notices. Do not copy Qt module conclusions from the Fedora
Genesis artifact into a Debian inventory without inspection.
[Qt for Python licensing](https://doc.qt.io/qtforpython-6/considerations.html).
[Qt LGPL obligations](https://www.qt.io/licensing/open-source-lgpl-obligations).

## Local model verification inputs

These records identify the fixtures verified during development. Include model
files in a release inventory only if the release actually distributes them.

| Input | Exact revision and file | SHA-256 and size | Upstream evidence |
| --- | --- | --- | --- |
| Qwen2.5 0.5B Instruct GGUF | Official Qwen revision `9217f5db79a29953eb74d5343926648285ec7e67`, `qwen2.5-0.5b-instruct-q4_k_m.gguf` | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`, 491400032 bytes, matched local SHA and LFS metadata | Apache-2.0. Preserve license and applicable attribution and NOTICE requirements when redistributing. [Pinned license](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/9217f5db79a29953eb74d5343926648285ec7e67/LICENSE) |
| BGE small English v1.5 GGUF | CompendiumLabs revision `d32f8c040ea3b516330eeb75b72bcc2d3a780ab7`, `bge-small-en-v1.5-q4_k_m.gguf` | `363a0a4855dff6c653e06efe3209157debcf7f74e52d0d7c71e2747cd523043e`, 24808576 bytes, matched local SHA and LFS metadata | The conversion and base model cards declare MIT. Resolve exact copyright and license text before any redistribution. [Conversion card](https://huggingface.co/CompendiumLabs/bge-small-en-v1.5-gguf/tree/d32f8c040ea3b516330eeb75b72bcc2d3a780ab7) · [BAAI model card](https://huggingface.co/BAAI/bge-small-en-v1.5) |

The visual references supplied with the brief, other unverified media and
their possible upstream rights are outside this audit. Preserve the license
record for every original or verified redistributable asset actually staged
into the final artifact.
