# DELTA ARM64 toolchain and linked runtime provenance

These companion notices supplement the Rust `COPYRIGHT-library.html` and
`licenses/` directory already distributed with the candidate. The existing V5
disk does not embed these supplemental copies.

## Build and link provenance

- `rustc -vV` reports Rust 1.100.1, commit
  `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`, host
  `x86_64-unknown-linux-gnu` and LLVM 23.1.5. The final linker is Rust's
  `rust-lld`. Its version output reports LLVM fork revision
  `0a5579eb649d3634a9c30ac873300cc2944fa070`, also the LLVM submodule
  recorded by the Rust commit. [Rust source](https://github.com/rust-lang/rust/tree/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf).
  [Exact LLVM fork source](https://github.com/rust-lang/llvm-project/tree/0a5579eb649d3634a9c30ac873300cc2944fa070).
- Zig 0.15.2 supplies the cross C compiler and archiver in
  `packaging/build-arm64.sh`. The script selects Rust `rust-lld` for the
  final link targeting `aarch64-unknown-linux-musl`. Zig's executable and
  standard library are not shipped. The ARM64 runtime uses the Rust target's
  prebuilt self-contained libc and startup support. `readelf` found no
  interpreter or dynamic section in the V5 staged `neinosd`.
  [Zig 0.15.2 source and MIT license](https://github.com/ziglang/zig/blob/0.15.2/LICENSE).
- The installed Rust distribution manifest dated 2026-11-27 records the
  [ARM64 musl Rust standard library archive](https://static.rust-lang.org/dist/2026-11-27/rust-std-1.100.1-aarch64-unknown-linux-musl.tar.xz)
  SHA-256 `af15016b12ee0e63c54c6142c4dd141a6cdbd98cba2ccecbc1e1ab22eadc7353`.
  The installed self-contained `libc.a` contains the musl version `1.2.5`
  and hashes to `de9524828066f315bfa9d27b399e1df5383326f5bdc1e30403bccbe10547bdd0`.
  The bundled `libunwind.a` hashes to
  `3ff5dcd17b4fe703ac91edf8ed0434ffa66c9ccd33701e940cfb8daab1dfda23`.
  ELF comments in the startup objects include GCC 9.4.0, including in
  GCC's `crtbegin*` and `crtend*` objects. Rust's release build
  uses the pinned musl-cross-make revision with GCC 9.4.0 and adds musl
  patches listed by the build script.
  [Rust ARM64 musl distribution build](https://github.com/rust-lang/rust/blob/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/src/ci/docker/host-x86_64/dist-arm-linux-musl/Dockerfile).
  [Pinned musl toolchain recipe and patch list](https://github.com/rust-lang/rust/blob/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/src/ci/docker/scripts/musl-toolchain.sh).
  [Pinned musl-cross-make versions](https://github.com/richfelker/musl-cross-make/blob/3635262e4524c991552789af6f36211a335a77b3/Makefile).
  [GCC 9.4.0 runtime source](https://gcc.gnu.org/pub/gcc/releases/gcc-9.4.0/).
  [GCC Runtime Library Exception 3.1](https://www.gnu.org/licenses/gcc-exception-3.1.html).

## Exact notice copies

| Local file | Source | SHA-256 |
| --- | --- | --- |
| [musl-1.2.5-COPYRIGHT](musl-1.2.5-COPYRIGHT) | Full `COPYRIGHT` extracted without modification from [musl 1.2.5 release tarball, Alpine mirror](https://distfiles.alpinelinux.org/distfiles/v3.20/musl-1.2.5.tar.gz). The archive matched both [Alpine's package SHA-512](https://gitlab.alpinelinux.org/alpine/aports/-/blob/3.20-stable/main/musl/APKBUILD) and [the SHA-1 in the build toolchain repository](https://github.com/richfelker/musl-cross-make/blob/3635262e4524c991552789af6f36211a335a77b3/hashes/musl-1.2.5.tar.gz.sha1). | `f9bc4423732350eb0b3f7ed7e91d530298476f8fec0c6c427a1c04ade22655af` |
| [LLVM-libunwind-LICENSE.txt](LLVM-libunwind-LICENSE.txt) | [Exact LLVM revision's libunwind license](https://github.com/rust-lang/llvm-project/blob/0a5579eb649d3634a9c30ac873300cc2944fa070/libunwind/LICENSE.TXT) | `b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d` |
| [LLVM-compiler-rt-LICENSE.txt](LLVM-compiler-rt-LICENSE.txt) | [Exact LLVM revision's compiler-rt license](https://github.com/rust-lang/llvm-project/blob/0a5579eb649d3634a9c30ac873300cc2944fa070/compiler-rt/LICENSE.TXT). Retained as supplemental runtime attribution without a per-object link map. | `1a8f1058753f1ba890de984e48f0242a3a5c29a6a8f2ed9fd813f36985387e8d` |

The Rust distribution's existing notices include its generated library
copyright report, GPL-3.0-or-later and GCC Runtime Library Exception 3.1 texts.
Keep those files and these supplements together with the runtime.
The build has no per-object linker map, so the component inventory records
the identified runtime inputs and gives no claim about which individual
members were selected from each archive. The internal review does not
establish public image redistribution readiness. The public release review
still needs to verify the exact installed Debian source and notice coverage,
the applicable GCC runtime exception and source requirements, notice delivery
for the verified bytes, and source access and replacement or relinking terms
for any applicable Qt artifacts.
