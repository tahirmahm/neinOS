# Open a KERN internal candidate in UTM on an M1 MacBook Air

**Use KERN Complete EC2 for the current M1 trial.** It contains the 2B local model and compiler. Core EC2 offers the same model manager with an empty model inventory. EC1 is available at its original anonymous link for comparison. Keep the verified original and attach a writable copy to UTM. [Complete EC2](https://github.com/tahirmahm/neinOS/tree/kern-ec2-download/downloads/EC2) · [Core EC2](https://github.com/tahirmahm/neinOS/tree/kern-core-ec2-download/downloads/Core-EC2) · [Complete EC1](https://github.com/tahirmahm/neinOS/tree/kern-ec1-download/downloads/EC1)

## 1. Download, verify and preserve the disk

### Complete EC2

Use a separate folder for EC2. Its filename ends in `ec2.qcow2`. The external download test verified 2,239,758,336 bytes with SHA-256 `aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59`. It includes the standard worksheet compiler, preinstalled Qwen3.5 2B Q4_K_M and bounded progress monitoring. A second anonymous reconstruction succeeded with the standard tools on Apple M1 macOS. [EC2 download page](https://github.com/tahirmahm/neinOS/tree/kern-ec2-download/downloads/EC2) · [Linux readback](https://github.com/tahirmahm/neinOS/actions/runs/48274942129) · [macOS readback](https://github.com/tahirmahm/neinOS/actions/runs/48276954967)

```sh
curl -fLO https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec2-download/downloads/EC2/download-ec2.sh
sh download-ec2.sh
```

### Complete EC1

The public Git tag `kern-ec1-download` contains the download script, both disk parts and checksums. On the Mac, open Terminal and run the following in a new folder. The script downloads the two large parts over HTTPS, verifies each SHA-256, assembles the image and verifies the whole disk. It supports resuming an interrupted transfer by running it again in the same folder. [Public EC1 files](https://github.com/tahirmahm/neinOS/tree/kern-ec1-download/downloads/EC1) · [Download script](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/download-ec1.sh)

```sh
mkdir KERN-EC1 && cd KERN-EC1
curl -fLO https://raw.githubusercontent.com/tahirmahm/neinOS/kern-ec1-download/downloads/EC1/download-ec1.sh && sh download-ec1.sh
```

Look for three `OK` lines and `Ready: neinos-0.4-kern-complete-arm64-ec1.qcow2` on a fresh download. The finished disk is **2,231,762,944 bytes**, SHA-256 `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221`. An external GitHub-hosted job used an empty home and environment, fetched both parts anonymously, and checked this size and digest. [External readback](https://github.com/tahirmahm/neinOS/actions/runs/48271297829) · [Recorded checksum output](../../evidence/sprint4/distribution/ec1/anonymous-readback.log)

A separate external macOS 15.8.2 runner reporting Apple M1 (Virtual) downloaded both EC1 parts anonymously, assembled them with the commands above, and verified the complete QCOW2 using the system `shasum`. This was a file-transfer test on macOS. Physical UTM boot and graphics acceptance still require the founder's Mac. [macOS readback](https://github.com/tahirmahm/neinOS/actions/runs/48274862670)

### Core EC2

The lightweight Core disk is a single 983,629,824-byte download. Its SHA-256 is `3e61661336dee88998c84f26c809623e6ecd995cedb03c264b5e305a0e30105e`. Choose Complete for immediate offline synthesis. [Core QCOW2](https://media.githubusercontent.com/media/tahirmahm/neinOS/kern-core-ec2-download/downloads/Core-EC2/neinos-0.4-kern-core-arm64-ec2.qcow2) · [Independent Core readback](https://github.com/tahirmahm/neinOS/actions/runs/48277368306)

Duplicate the verified QCOW2 in Finder and name the duplicate `KERN-working.qcow2`. Store the verified original separately. The guest sees a 16 GiB virtual disk. Reserve space on the Mac for the download, working disk and guest writes as it grows. [EC2 disk metadata](../../evidence/sprint4/distribution/ec2/image-info.json)

## 2. Create and configure the VM

1. In UTM on macOS, choose **Create a New Virtual Machine → Virtualize → Linux**. Use **QEMU** with Apple Silicon hardware virtualization enabled. Leave “Use Apple Virtualization” off if the Linux wizard presents that choice. Set the architecture to **ARM64 / aarch64** and the machine to ARM **virt**. Keep the virtual CPU at the host/default setting.
2. Set **4 CPU cores** and **4096 MiB RAM**. Enable **UEFI Boot**. Use ordinary disk boot with the installation media empty. If the wizard offers a blank Linux disk, complete the wizard and open the powered-off VM’s **Edit → Drives**.
3. In **Drives → Import**, choose `KERN-working.qcow2`. Set the imported drive type to **Disk Image**, interface **VirtIO**, writable and first in the boot order. Remove only the wizard-created empty disk if present. Leave boot ISO, removable model media and direct-kernel fields empty.
4. Add one **Display**. For the optical trial, select the **3D-capable VirtIO GPU** if your UTM build offers it, and enable its GL acceleration option. Record the device name. Choose ordinary **VirtIO GPU** for the compatibility trial. Use a single 16:10 display and try **1280×800** at 100% in the guest for the first boot. The Mac panel is 2560×1600 physical. Record the guest resolution and scale separately from macOS Retina/window scaling.
5. For the offline Complete trial, remove the VM's **Network** device. Leave **Shared Directory** empty and virtual clipboard sharing off. Use the VM's ordinary keyboard and pointing device. Save the settings and start the VM. [Foundation boot settings](../../components/foundation/SPRINT_III.md#utm-trial-and-model-setup) · [Exact offline test invocation](../../components/verification/kern/evidence/arm64-ec2/first-qemu.json)

**Graphics trial.** With the VM fully shut down, UTM builds that offer a 3D-capable **VirtIO GPU / GL acceleration** can be tested using that display configuration. Keep a single display and the same working disk. The graphics-enabled KERN build attempts Wayfire on a usable DRM render node and can recover to labwc if its shell fails to start. Ordinary VirtIO display or Solid appearance provides a fallback. If the GL trial yields a black screen or an unusable desktop, power down, restore the ordinary VirtIO display and boot again. UTM display labels vary by version. The measured live blur/refraction trial used guest VirGL with a software-rendered Linux host. The M1 renderer and effects need direct inspection. [Compositor selection](../adr/0004-kern-desktop.md) · [Measured graphics configuration](../../components/verification/kern/evidence/arm64-optics/README.md)

At 1280×800, use **100%** for the initial test. The floating Settings window timed out twice when asked to switch to 150% and returned to 100%. A separate virtual-display test exercised 2560×1600 at 2× with 1280×800 logical geometry. The two settings exercise different paths. [Floating-window failure](../../components/verification/kern/evidence/arm64-internal/ec2-settings/) · [2× measurement and restoration](../../components/liquid/shell/tests/evidence/arm64-ec2-optical/retina.json)

## 3. First boot and an offline check

The EFI/GRUB disk boots into the local **neinos** graphical session. On a fresh image, choose an appearance in Setup and select **Open desktop**. The account starts with a locked password and uses automatic initial graphical login. The image ships without a shared login password. [Account and session configuration](../../components/foundation/DELTA.md)

Use **Super+Space** with the guest keyboard focused, or select Searchlight from the top bar. Choose **Create a workspace**, enter a calculation, then choose **Generate workspace**. A Complete image should select its bundled model on demand. A visible model name proves installation only. A successful trial also needs a generated draft with correct results when an input changes. Use **Test inputs**, then **Save**, and shut the guest down cleanly. Boot the same writable VM, open **Manage objectives**, and check the saved inputs and result. Model-independent execution can be checked by choosing **Models → Disable synthesis**, reopening the Objective, editing another input and selecting **Apply**.

For a short EC2 comparison, the following request has an independently verified result at each edit. It ran from the sealed image’s installed native userspace on a 4 GiB ARM64 runner. Use it to compare the physical Mac boot with the recorded calculation. [Native frames and scores](../../components/verification/kern/evidence/arm64-ec2-native/complete-2b/seed/)

> I run a seed library. Make me a worksheet that adds returned packets and donated packets so I can see how many packets arrived. Start with 17 returned packets and 8 donated packets.

Review the draft and press **Save** at **25**. Reopen the saved Objective if necessary, change the returned count to **20** and press **Apply**. The saved result should be **28**. Disable synthesis in Models, shut the guest down, and boot the same writable disk. Reopen the Objective, leave returned at **20**, and change donated to **3**. The result should become **23** without starting the model. Record the displayed results, elapsed generation time and both guest boot IDs. [Native screenshots and disk-backed revisions from both EFI boots](../../components/verification/kern/evidence/arm64-ec2/)

In the guest terminal, `cat /usr/share/neinos-kern/release.json` identifies the installed edition, build, model and profile when provided. `ls /sys/class/net` should show only `lo` during the offline trial. `cat /proc/sys/kernel/random/boot_id` yields a different identifier after each cold boot. Record both IDs, the displayed result or error, the selected UTM graphics device and any observed slowdown with the disk digest.

## 4. Local console and recovery

- For local password enrollment, send **Ctrl+Alt+F2** to the guest. Use UTM's send-key control if macOS intercepts the function key. At the local enrollment prompt enter uppercase `SETUP`, then choose the password for `neinos`. The packaged helper enables local sudo. Return to the desktop with **Ctrl+Alt+F1** and start a fresh login session before using the new group membership. The earlier image verification established graphical autologin. This console enrollment procedure comes from the packaged service and is separate from physical M1 verification. [Console helper](../../components/foundation/delta-root/usr/lib/neinos/delta-account-setup) · [tty2 service](../../components/foundation/delta-root/etc/systemd/system/neinos-account-setup.service)
- For early boot diagnostics, an optional UTM QEMU **Serial** terminal connected to the ARM machine's first serial console can display the guest kernel and login messages at **115200** on `ttyAMA0`. The serial login uses the enrolled local account. The dedicated enrollment prompt is on the graphical VM's tty2. GRUB’s advanced entries retain the donor cloud kernel for text recovery. Use the normal non-cloud ARM64 kernel for the graphical desktop. [GRUB configuration](../../components/foundation/delta-root/etc/default/grub.d/95-neinos-delta.cfg)
- If EFI cannot find the OS, power off and check ARM64, UEFI, VirtIO disk interface and boot order. If the desktop fails, use the display fallback above. On supervised Wayfire builds, `~/.local/state/neinos-shell/session.log` records compositor startup and fallback when available. To return to the initial state, create a **new** working copy of the verified original and attach that copy. Keep the previous working disk if it contains work to recover. [Boot and recovery](../../components/foundation/DELTA.md#boot-and-recovery)
