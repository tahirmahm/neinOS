# Try the Phase A desktop on EC2

Use the existing Complete EC2 VM and retain its current working disk. Shut the VM down before making a copy or UTM snapshot. This update changes the installed desktop files and preserves the existing model, Objectives and user documents.

1. On the Mac, download the [Phase A update ISO](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-phase-a-review/downloads/phase-a/kern-phase-a.iso) and [SHA-256 file](https://raw.githubusercontent.com/tahirmahm/neinOS/kern-phase-a-review/downloads/phase-a/SHA256SUMS). Use `shasum -a 256 -c SHA256SUMS` in the same folder to check the ISO.
2. In UTM, attach the ISO as a removable CD/DVD **after** the existing EC2 VirtIO system disk. Boot from the existing system disk. A network connection is unnecessary.
3. In the guest, open the update disc in Files. Open a terminal in the folder containing `phase-a.sh`, then run the following command as the signed-in desktop user. It requests sudo for the system files. If the guest account has never been enrolled for sudo, follow the existing [local account enrollment procedure](../kern/utm-internal-candidate.md#4-local-console-and-recovery) first.

```sh
sh phase-a.sh install
```

Restart the guest or log out and back in. Start at 1280×800 guest resolution and 100% scale. Test the traffic lights on Files and a generated workspace. Click green to enter fullscreen. In a fullscreen Wayfire server-decorated window, move the pointer to the upper-left edge to reveal the controls and click green again. Right-click green for the separate maximise, restore and tile operations.

For the review, record the UTM and macOS versions, selected display device, Retina setting and visible glitches. From a terminal in the mounted update disc, the following command records the guest toolkit and output scales, render node, a short CPU sample and the user service state. It takes no screenshot and changes no display setting.

```sh
sh phase-a.sh report > "$HOME/phase-a-display.json"
```

## Roll back

Use the same disc and run this command from the graphical login as the same user. Then restart the guest. The updater saves original files, verifies hashes and refuses to discard subsequently modified files. Retain the disc until the trial is finished.

```sh
sh phase-a.sh rollback
```
