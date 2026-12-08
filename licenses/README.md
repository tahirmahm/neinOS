# Third-party release inputs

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
