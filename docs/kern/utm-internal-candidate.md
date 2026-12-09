# Open a KERN internal candidate in UTM on an M1 MacBook Air

These settings apply to the installed Debian 13 ARM64 QCOW2 on the 8 GB M1 MacBook Air. Physical M1 boot, graphics, interaction speed and founder visual approval remain pending. The 4 GiB offline cloud trials used QEMU software emulation. The standard and compact 2B disks started their bundled model on demand, but the tested requests produced no saved workspace. [2B packaged results](../../components/verification/kern/evidence/arm64-2b/protocol.md) · [Compact 2B result](../../components/verification/kern/evidence/arm64-2b/compact/protocol.md)

## 1. Verify and preserve the disk

For EC1, sign in with repository write access and open the [GitHub engineering draft](https://github.com/tahirmahm/neinOS/releases/tag/untagged-10889660943cfd06f705). Download both files ending in `.part-0000` and `.part-0001`, plus `PARTS.sha256` and the file ending in `.qcow2.sha256`. Put them together in a fresh folder. Alternatively, with GitHub CLI signed in on the Mac:

```sh
mkdir KERN-EC1 && cd KERN-EC1
gh release download v0.4.0-kern-internal-ec1 --repo tahirmahm/neinOS --pattern '*.part-*' --pattern '*.sha256'
```

Open macOS Terminal in the download folder. These commands create the standalone, writable QCOW2:

```sh
image=neinos-0.4-kern-complete-arm64-ec1.qcow2
shasum -a 256 -c PARTS.sha256 &&
cat "$image.part-0000" "$image.part-0001" > "$image" &&
shasum -a 256 -c "$image.sha256"
```

EC1 is 2,231,762,944 bytes and its SHA-256 is `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221`. Expect one `OK` line for each part and one for the full disk. Other builds have distinct names and digests.

Duplicate the verified QCOW2 in Finder and name the duplicate `KERN-working.qcow2`. Store the verified original separately. The guest sees a 16 GiB virtual disk. Reserve space on the Mac for the download, working disk and guest writes as it grows. [Image metadata](../../components/verification/kern/evidence/arm64-2b/compact/image-info.json)

## 2. Create and configure the VM

1. In UTM on macOS, choose **Create a New Virtual Machine → Virtualize → Linux**. Use **QEMU** with Apple Silicon hardware virtualization enabled. Leave “Use Apple Virtualization” off if the Linux wizard presents that choice. Set the architecture to **ARM64 / aarch64** and the machine to ARM **virt**. Keep the virtual CPU at the host/default setting.
2. Set **4 CPU cores** and **4096 MiB RAM**. Enable **UEFI Boot**. Use ordinary disk boot with the installation media empty. If the wizard offers a blank Linux disk, complete the wizard and open the powered-off VM’s **Edit → Drives**.
3. In **Drives → Import**, choose `KERN-working.qcow2`. Set the imported drive type to **Disk Image**, interface **VirtIO**, writable and first in the boot order. Remove only the wizard-created empty disk if present. Leave boot ISO, removable model media and direct-kernel fields empty.
4. Add one **Display**. Start with **VirtIO GPU** for the compatibility path. Use a single 16:10 display and try **1280×800** at 100% in the guest for the first boot. The Mac panel is 2560×1600 physical. Record the guest resolution and scale separately from macOS Retina/window scaling.
5. For the offline Complete trial, remove the VM's **Network** device. Leave **Shared Directory** empty and virtual clipboard sharing off. Use the VM's ordinary keyboard and pointing device. Save the settings and start the VM. [Foundation boot settings](../../components/foundation/SPRINT_III.md#utm-trial-and-model-setup) · [Exact offline test invocation](../../components/verification/kern/evidence/arm64-2b/compact/first-qemu.json)

**Graphics trial.** With the VM fully shut down, UTM builds that offer a 3D-capable **VirtIO GPU / GL acceleration** can be tested using that display configuration. Keep a single display and the same working disk. The graphics-enabled KERN build attempts Wayfire on a usable DRM render node and can recover to labwc if its shell fails to start. Ordinary VirtIO display or Solid appearance provides a fallback. If the GL trial yields a black screen or an unusable desktop, power down, restore the ordinary VirtIO display and boot again. UTM display labels vary by version. The measured live blur/refraction trial used guest VirGL with a software-rendered Linux host. The M1 renderer and effects need direct inspection. [Compositor selection](../adr/0004-kern-desktop.md) · [Measured graphics configuration](../../components/verification/kern/evidence/arm64-optics/README.md)

## 3. First boot and an offline check

The EFI/GRUB disk boots into the local **neinos** graphical session. On a fresh image, choose an appearance in Setup and select **Open desktop**. The account starts with a locked password and uses automatic initial graphical login. The image ships without a shared login password. [Account and session configuration](../../components/foundation/DELTA.md)

Use **Super+Space** with the guest keyboard focused, or select Searchlight from the top bar. Choose **Create a workspace**, enter a calculation, then choose **Generate workspace**. A Complete image should select its bundled model on demand. A visible model name proves installation only. A successful trial also needs a generated draft with correct results when an input changes. Use **Test inputs**, then **Save**, and shut the guest down cleanly. Boot the same writable VM, open **Manage objectives**, and check the saved inputs and result. Model-independent execution can be checked by choosing **Models → Disable synthesis**, reopening the Objective, editing another input and selecting **Apply**.

In the guest terminal, `cat /usr/share/neinos-kern/release.json` identifies the installed edition, build, model and profile when provided. `ls /sys/class/net` should show only `lo` during the offline trial. `cat /proc/sys/kernel/random/boot_id` yields a different identifier after each cold boot. Record both IDs, the displayed result or error, the selected UTM graphics device and any observed slowdown with the disk digest.

## 4. Local console and recovery

- For local password enrollment, send **Ctrl+Alt+F2** to the guest. Use UTM's send-key control if macOS intercepts the function key. At the local enrollment prompt enter uppercase `SETUP`, then choose the password for `neinos`. The packaged helper enables local sudo. Return to the desktop with **Ctrl+Alt+F1** and start a fresh login session before using the new group membership. The earlier image verification established graphical autologin. This console enrollment procedure comes from the packaged service and is separate from physical M1 verification. [Console helper](../../components/foundation/delta-root/usr/lib/neinos/delta-account-setup) · [tty2 service](../../components/foundation/delta-root/etc/systemd/system/neinos-account-setup.service)
- For early boot diagnostics, an optional UTM QEMU **Serial** terminal connected to the ARM machine's first serial console can display the guest kernel and login messages at **115200** on `ttyAMA0`. The serial login uses the enrolled local account. The dedicated enrollment prompt is on the graphical VM's tty2. GRUB’s advanced entries retain the donor cloud kernel for text recovery. Use the normal non-cloud ARM64 kernel for the graphical desktop. [GRUB configuration](../../components/foundation/delta-root/etc/default/grub.d/95-neinos-delta.cfg)
- If EFI cannot find the OS, power off and check ARM64, UEFI, VirtIO disk interface and boot order. If the desktop fails, use the display fallback above. On supervised Wayfire builds, `~/.local/state/neinos-shell/session.log` records compositor startup and fallback when available. To return to the initial state, create a **new** working copy of the verified original and attach that copy. Keep the previous working disk if it contains work to recover. [Boot and recovery](../../components/foundation/DELTA.md#boot-and-recovery)
