# Sprint III independent ARM64 candidate review

Candidate `neinos-0.3-sprint3-arm64.qcow2` was built from `efd2b2a13476bf7b52194e33d78fa413c1290c67`. The sealed distribution file measured 972,292,096 bytes with SHA-256 `6e2ac73643e9ae62994587e03db97fa918bcbb0774881532d3192878d723161c`. The tester verified the entire file against that checksum. QEMU reported a 16 GiB virtual disk with no backing file. The test guest's changes went to a separate writable QCOW2 child of the sealed file.

The host was x86-64 Codex Cloud with a four-CPU quota. The ARM64 guest ran in QEMU 10.0.13 TCG with EDK2, four emulated vCPUs, 4 GiB RAM, VirtIO GPU, a 1280×800 framebuffer and VirtIO sound. The fresh child used no NIC and had a read-only removable disk with the real pinned Qwen GGUF. The application imported the model through the normal GUI and verified its integrity. No private inference service was available. This environment leaves M1/UTM and hardware acceleration unverified.

The visual audit uses the repository-local `apple-ui`, `liquid-glass` and `macos-app-design` skills, the approved neinOS identity and Apple HIG. The assessed layers include the shell's navigation surfaces, Qt app content, compositor titlebars, safe device state and visible focus. [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/) · [Materials](https://developer.apple.com/design/human-interface-guidelines/materials) · [Designing for macOS](https://developer.apple.com/design/human-interface-guidelines/designing-for-macos)

## First cold boot and GUI

- The first saved framebuffer with Setup was captured 84.793 seconds after launching QEMU. This is an upper bound on the time to the visible welcome frame. The n/9, display and Models pictograms render in the Qt surfaces. Dark appearance recolored the top bar, dock and original labwc decorations. After keeping 125%, Setup remained fully reachable and its footer cleared the dock. Setup completed through Connect and Optional Intelligence into the local `neinos` session. No account or password enrollment step was presented.
- The centered dock launched Files and switched from the running editor back to the existing Intelligence window. The packaged Control Centre displayed the actual VirtIO sink and numeric volume, showed disconnected networking, and fit into the 125% framebuffer with the footer visible. Changing the slider from 40% to 80% and switching on Do Not Disturb set `wpctl` volume to `0.80` and enabled the `do-not-disturb` Mako mode. The Dark model chooser's breadcrumb has dark-theme primary text (`#F7F6F1`) on white, approximately 1.08:1 contrast. Transient black and grey rectangles appeared over the bar, launcher and Control Centre during fractional updates and cleared in later frames. The cause was unresolved during the review.
- Before selecting a model, asking for a summary gave a clear Models recovery message. The normal graphical authoring path used Models to create a private project folder and Mousepad to create the two document inputs. Intelligence found the exact content of `release.txt` through deterministic project search while inference was disabled. The palette's first editor launch attempt during GGUF installation reported a generic failure. Mousepad opened through the application launcher.
- Files mounted the read-only model media. Models imported the 491,400,032-byte Qwen GGUF and displayed the ready state for `qwen2.5` after the user chose Start local model. The real agent accepted an objective using the two authorized files and entered Working. At 34.729 seconds after the start click, the captured terminal state was `document execution timed out`, with no approval proposal. A separate single-document retry failed the same way. Read-only Core `agents.status` confirmed that both attempts timed out. The model service was active and its journal gave no matching evaluation-timing lines. The standalone agent gate failed on this candidate.
- Workflows created and saved an Offline `Project inventory` recipe with one project file search. The initial run completed at 06:15:45 UTC with one matching file. Replay saved steps completed at 06:16:14 UTC and Show current matches identified `release.txt`. The model service was resident during those deterministic steps. A model-free replay after restart is a separate observation.
- With the model server resident, multiple native windows open and no guest swap, the guest reported 1,270 MiB used and the server RSS was 716,936 KiB. This is a mixed-workload snapshot. The reported process CPU figure was cumulative since launch.

## Second cold boot

The first guest shut down through the normal system power event. The new UEFI process booted the same writable child with the model disc removed and the ordinary QEMU shared-network device enabled. The new boot ID was distinct. Setup did not recur, and the Dark scheme and 125% layout remained visible. With the diagnostic terminal as the only open application, the guest used 354 MiB, `neinosd` proportional set size was 5,448 KiB and the model service was inactive. The three one-second post-initial `vmstat` samples showed 99%, 93% and 99% guest CPU idle. This snapshot includes the terminal and differs from the earlier model-resident session.

The saved `Project inventory` workflow and both earlier runs remained available. Replay completed at 06:24:00 UTC and matched one file. The model service remained inactive after the replay. A dock-drag attempt did not change the order in this run, so drag and dock order persistence remain open.

Firefox opened through the packaged dock. Using the native Open File dialog, Firefox displayed the exact saved `release.txt` sentence after the restart. The guest VirtIO NIC was up with a DHCP IPv4 address and default route. The public page check returned `Unable to connect`. The coordinator reproduced direct HTTPS failure on the Cloud host while its configured proxy returned HTTP 200 for the same public resource. The Cloud trial leaves ordinary upstream browsing under UTM unverified. The first automatic browser latency detection was discarded because it detected the prior terminal closing.

## Candidate 1 gate recommendations

| Gate | Finding |
| --- | --- |
| 1 Visual coherence | **Partial.** Native navigation and content share the neinOS design. The Dark chooser contrast and transient repaint issues remain. The full packaged sweep at 150% and founder review remain open. |
| 2 Genuine materials | **Fail.** Consistent Solid is visible. There is no packaged Frost or Liquid compositor effect. |
| 3 Everyday usability | **Partial.** Graphical use of the core controls, file manager, editor, project scope and Firefox local rendering succeeded. Account/password setup, dock reorder and the real-network browser journey remain open. |
| 4 Standalone intelligence | **Fail.** Native offline model installation and start worked. Two real report-agent attempts timed out. |
| 5 Workflows | **Partial.** Create, save, run, re-open and replay succeeded, including a replay with the model inactive. Packaged GUI cancellation and approved model-backed replay remain open. |
| 6 Delta | **Unverified on this image.** A packaged selective-repair and reviewed save still need to be exercised. |
| 7 Security | **Partial.** The GUI used the normal private project scope. Separate broker evidence and explicit same-user trust limits record security coverage. This run produced no approval artifact and does not establish a comprehensive security gate. |
| 8 Performance and persistence | **Partial.** Retained 125%, Dark mode and saved workflow after a clean cold restart. Measured light idle footprint under QEMU TCG. Full responsiveness, load and hardware tests remain open. |
| 9 Distribution | **Unverified in this review.** The local sealed image hash matched. A durable download of the chosen candidate needs its own readback. |
| 10 Founder acceptance | **Pending.** Apple M1/UTM and the founder's personal review are outstanding. |

## Selected evidence hashes

The originals are QMP guest framebuffer captures in the independent verification workspace. Files named `diagnostic` or `state` are operator measurements after the ordinary GUI journeys began.

| Capture | SHA-256 |
| --- | --- |
| `01-first-run.png` | `0354c152eb959fb0ef6475e6cd571b10aa6dff82c1270773b6876d4ecf4b14b8` |
| `05-scale-kept.png` | `e478aaab868c6c90c90eaf1c81a0a4fa1129cd1923beee49b17661039843a36a` |
| `15-model-import-picker.png` | `b7fce4b0715afa9a98dab7708a92fc284f4763a4ea7496b3b222da7d4d88b5fa` |
| `25-search-no-model.png` | `ef9eda35cf190b3b6cdb31ee171bb918337f6f8e3cb9630c710840a7e4836ed6` |
| `28-control-centre-125.png` | `f710ef4b271c965ed3fefcaf5130f5ca5185a2b61c4f53a57ff5e6079f29ce40` |
| `30-model-active.png` | `277ecc57bd9036c6d3c5d9a8f2ac402c4c893aad3135262e5ec561d5d3066566` |
| `34-agent-result.png` | `a3f96a4a7649529051da212259efc4ae3138fd99b1c00fe6fc6ffce6e2aad1c1` |
| `41-workflow-saved.png` | `283c257fd83b8eddc54c8eee814cf9e481113ec78d4ca557d3c0062e2ab2a02a` |
| `43-workflow-result.png` | `34e406dab86651195a8e5dfbf8060210bdf8d80dc76e2617361ca60240d88ba1` |
| `45-workflow-matches.png` | `3ba839472d9260b8776136d2c9eb3f59930941c4d62dbd9d333576c182eb9afa` |
| `48-agent-status-diagnostic.png` | `91e7192c4552f8fd8cdc89bc795eeed3955cee5eed6c0d9b6672534aafd3eff8` |
| `49-before-restart-state.png` | `7a3dfd3fd65266b2fcef42b807e123ab8d2c3a1eb7adbc93d8da809a643fc2d5` |
| `51-restart-desktop.png` | `4966805fe1abf17866eb4a97b8aadf716113ac3998693542f2cf590e88f23af2` |
| `52-restart-idle.png` | `c833414e072612093748a9ee6df2aef448b5fabd293b5351707769d1aa8c8743` |
| `55-browser-public-page.png` | `5398139265b9531ae584402650b0b62449c89550f0f0c30fdb27fbadaffd23fe` |
| `58-workflow-replayed-after-restart.png` | `bbb9abb74da4be0e86124d511f5bb159b143dda0ff0ab99848e0557907e6f10e` |
| `60-restart-network-state.png` | `71992ebf44b1b0a02cc9dcd30a8bea67cc4eab589e9d1678bf1a7b2a061a72fe` |
| `62-browser-local-content.png` | `e5af5b32cd51704e6d17fb7f40e371d1e10dffbcff9aca03deeeb2dc59e361d4` |
