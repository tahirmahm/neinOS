# Sprint III foundation

The image is composed over the exact distributed Delta V5 disk. The builder checks its SHA-256 before creating a disposable writable QCOW2 child. A read-only recovery seed supplies the runtime overlay and an exact Debian package closure. The resulting image is flattened for distribution and normal cold boot uses UEFI and GRUB without the seed.

## Reproduce the image

Install the build tools listed in [Delta foundation](DELTA.md), Zig 0.15.2 and Rust with the `aarch64-unknown-linux-musl` target. Check out the source commit listed on the image's release page. Place the checksum-matched Delta V5 disk and the [pinned ARM64 llama.cpp archive](https://github.com/ggml-org/llama.cpp/releases/download/b13077/llama-b13077-bin-ubuntu-arm64.tar.gz) in `build/` before running the build. The stage script verifies the runtime archive and the image builder verifies the Delta disk.

```sh
f=components/foundation
stage=build/sprint3-stage
base=build/neinos-0.2-delta-arm64.qcow2
image=build/neinos-0.3-sprint3-arm64.qcow2
packaging/build-arm64.sh
packaging/stage-sprint3-runtime.sh \
  integration/target/aarch64-unknown-linux-musl/release "$stage" \
  build/llama-b13077-bin-ubuntu-arm64.tar.gz
"$f/fetch-sprint3-debs.sh" "$stage/packages"
"$f/refresh-sprint3-arm64.sh" "$base" "$stage" "$image" build/sprint3-refresh
qemu-img create -f qcow2 -F qcow2 -b "$(realpath "$image")" build/sprint3-trial.qcow2
"$f/run-delta-arm64-vm.sh" build/sprint3-trial.qcow2 build/sprint3-trial
```

The `sprint3-packages.sha256` manifest pins the exact additions selected by APT against Delta V5's installed package status. The source is Debian's `20261208T155000Z` Trixie snapshot. Sequoia verified the signed InRelease records, and the uncompressed ARM64 Packages hashes matched those signatures before the manifest was generated. The 35 packages total 5,061,792 download bytes. They add the GtkLayerShell introspection adapter, Qt Quick Dialogs, Qt SVG image loaders, and the GVfs and UDisks paths used by removable media. The builder checks every archive against the manifest and leaves unrelated files out of the seed.

The builder grows the disposable disk to 16 GiB and verifies ext4 capacity before sealing it. Its graphical session uses a private umask for newly created files. First-run Settings appears from the normal unprivileged user session until the user completes it. A rebuild has its own checksum because partition and filesystem metadata can vary. Console account recovery remains available as documented in [Delta foundation](DELTA.md).

## UTM trial and model setup

Download the QCOW2 and its `.sha256` file into the same folder. In macOS Terminal, change to that folder and run:

```sh
shasum -a 256 -c neinos-0.3-sprint3-arm64.qcow2.sha256
```

Use the QEMU ARM64 engine with hardware virtualization enabled on Apple Silicon. Select UEFI, VirtIO GPU display, four vCPUs and 4 GiB RAM. Add a writable copy of the QCOW2 as the VirtIO system disk and keep the original as a clean backup. Start from that disk without an installation ISO. Add a shared-network device if you want to use Firefox online or download the optional model.

The Settings first-run page links to Models. Select the pinned local model using the download or import option, then check the connection in that pane. The release image carries the CPU server. Model files are stored in the user's private directory after verification. Reopen Intelligence after configuring a model and an authorized project folder. Use the same writable VM disk on reboot to retain settings and model state.

## Independent emulation checks

Use writable children of the final release file and record its SHA-256 before testing. The normal QA runner uses QEMU TCG with no network. Use `NEINOS_QA_NETWORK=1` for an explicit outbound browsing or model-download test. `NEINOS_QA_AUDIO=1` adds a virtual audio sink for GUI volume-state testing. `NEINOS_QA_READ_ONLY_CDROM=/absolute/path/to/model.iso` adds an optional read-only transfer CD for an ordinary import through Files and the model picker. Leave the disposable recovery seed argument empty for user-facing acceptance tests.

For x86 Cloud testing of the local model, `NEINOS_QA_NEON=1` with the same runner disables emulated SVE and SME and exercises the packaged ASIMD/NEON backend. This is a QEMU TCG test profile. The Apple Silicon UTM instructions above use the host's virtualized ARM64 CPU features.

Separate normal EFI cold boots, changes across restart, model configuration, visual inspection and interaction timings in the evidence. Report whether a sink was emulated or physical and whether the model arrived over the network or removable media. Apple Silicon acceleration and founder testing require the actual target machine.
