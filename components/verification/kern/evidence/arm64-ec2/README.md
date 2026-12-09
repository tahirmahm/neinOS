# Exact EC2 offline qualification

The 2,239,758,336-byte sealed Complete disk passed independent SHA-256 and QCOW2 checks. Its SHA-256 is `aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59`. A fresh persistent child of that disk booted via UEFI with four vCPUs, 4096 MiB, one system disk and no NIC, shared directory or provisioning media. The host used x86-64 QEMU TCG with NEON and VirtIO graphics. [Full QMP CPU, disk and memory record](first-qemu.json) · [Firmware and Debian serial boot](first-efi.log)

The operator completed first-run Setup with **Open desktop** and used the installed Searchlight launcher. The helper used ordinary USB keyboard/pointer events, the desktop clipboard and native controls. It staged observability through the terminal in the disposable guest. It performed no model install, selection, service override or remote configuration. The request asks the OS to add 17 returned and eight donated seed packets. The expected preview is 25, followed by 28 and 23 on the two prescribed edits. The operator clicked **Generate workspace** at 09:51:06.897 UTC. [Preregistered arithmetic cases](preregistration.json) · [Native request](primary-request.png) · [Native generation feedback](primary-pending.png)

## Result on the sealed disk

Searchlight returned a native, editable draft titled **Seed Library Packet Count**. The first captured completed draft was at 10:06:08.087 UTC, 901.190 seconds after the Generate click. The compiler recorded one attempt, 279 prompt tokens, 120 generated tokens and a completed stream at 849.4 seconds. It measured 20.082 seconds verifying the model and 21.992 seconds starting the local server. The child process was reaped and peak model RSS was 1,458,416 KiB. Of 364 guest memory samples, the lowest Linux MemAvailable was 3,112,732 KiB. Model memory includes file-backed mappings. The two measurements use different Linux accounting conventions. The run used x86-to-ARM software emulation and provides no physical ARM latency measurement. [Installed release](release.json) · [Compiler trace](seed-compiler.log) · [Guest memory samples](guest-memory.txt) · [Observed native progress](progress-observations.tsv)

| Action in native Searchlight | Returned packets | Donated packets | Result | Evidence |
| --- | ---: | ---: | ---: | --- |
| Review draft, then press Save | 17 | 8 | 25 at revision 1 | [Draft](seed-preview.png) · [Explicit save](seed-saved.png) |
| Change returned packets and press Apply | 20 | 8 | 28 at revision 2 | [First boot edit](seed-revision2.png) |
| Open saved Objective after second EFI boot | 20 | 8 | 28 at revision 2 | [Reopened worksheet](reopened.png) |
| Change donated packets and press Apply | 20 | 3 | 23 at revision 3 | [Cold edit](seed-revision3.png) |

The installed manager showed Qwen3.5 2B selected before the operator used **Disable synthesis**. Both the UI and the stored preference confirmed the change. QEMU exited cleanly and a fresh QEMU process booted the same persistent system disk via UEFI. The first boot ID was `749d5da4-599f-4bc4-8de3-22f8f65d1a38` and the second was `9ef77450-d9e1-4a92-acc5-77b0232f6962`. The second guest recorded the disabled provider, no remote configuration, an empty process lookup for `llama-server` and only the loopback interface. After the successful edit, a separate native request received “Synthesis is disabled. Choose an installed model in KERN Models.” [Model selected](preinstalled.png) · [Model disabled](model-disabled.png) · [Cold model status](cold-model.json) · [Rejected new request](disabled-submission.png) · [Cold QMP hardware](second-qemu.json)

Both readbacks used the fully powered-off child through read-only block access. QCOW2 checks succeeded after each shutdown. SQLite contains one Objective with the same stable ID and exactly the three historical records above. The first two stored records, including their SHA-256 digests, are byte-identical across the two closed images. The third uses the same SIS program and dispatches its addition once. Each of the two editable fields was varied independently. No program, arithmetic correction or fixture was supplied to this guest. During generation, some QMP scans showed a stale terminal buffer. Refocusing the existing native window restored the complete frame. Some later terminal diagnostics repeated keystrokes under load. The comparison below reads the closed database and boot records directly. [First disk check](first-child-check.txt) · [Second disk check](cold-child-check.txt) · [Assessed snapshots](assessed-snapshots.json)

Reproduce the evidence check with Python 3.10 or later from this directory.

```sh
python3 verify_replay.py
```

The independent ferry holdout is reserved for a separate full guest. The seed result covers one preregistered sum and two deterministic edits. Other model-quality, cross-project and source-coherence trials have their own reports.
