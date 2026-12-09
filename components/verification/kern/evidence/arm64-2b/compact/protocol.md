# Compact 2B packaged comparison

This independent trial uses a freshly sealed Complete image produced from `076d62bb263dd4dc138baed1cad434e7f7c5113f`. Its immutable profile selects the compact worksheet wire format under the standard 360-second hard limit. Source validation lowers the compact reply to the existing deterministic SIS. This is a different image from the two earlier 2B trials. The installed model is the same pinned Qwen3.5 2B Q4_K_M. The natural-language seed-library prompt and its independent arithmetic oracle are identical to the earlier second boot. The expected initial result is 25. Changing returned packets from 17 to 20 should yield 28. Subsequently changing donations from 8 to 3 should yield 23.

The 2,230,648,832-byte image passed `sha256sum --check compact-2b-internal.qcow2.sha256` and `qemu-img check compact-2b-internal.qcow2`. Its SHA-256 was `060a493f1a048fb0e02600ceda6be405b1762e362258c9a09ff9d8d264fcb8b2`. A fresh writable child booted using normal EFI/TCG, the NEON profile, four vCPUs, 4 GiB, VirtIO disk/display, no NIC and no seed/host share. The first cold boot had ID `d73eed75-bf34-4219-8d8d-f521c637948e`. [Image check](qemu-check.txt) · [QEMU process arguments](first-qemu.json) · [Installed selection and image manifest](installed-profile.png)

The guest opened Setup → Open desktop without model configuration. From an ordinary terminal I ran the same command as the Super+Space shortcut, with Searchlight's stderr redirected to an ordinary user file for model progress capture. In the native Searchlight UI I chose Create a workspace. Two attempts to type the prompt directly through QEMU produced repeated characters in the visible editor. I cleared both before submitting. I placed the original request on the guest's Wayland clipboard from its terminal, verified the literal SHA-256 `bcdbc62b3465637c4f5a5ea7a07b53ec48b33fdc2b48a301b667dff0a9e842e5`, pasted it into the native editor and verified the complete displayed text. I clicked Generate on the correct request. Model selection and limits stayed at their packaged defaults. [Visible request](seed-request.png) · [Native pending state](seed-pending.png)

```bash
neinos-shell activate searchlight 2> compact.log
# In another guest workspace
tail -f compact.log
```

The live application stderr emitted the compact provider's structured submission event, visible in the second workspace. The same read-only memory sampler as the original test recorded available memory and server VmHWM. [Live stream submission](stream-submission.png)

## Cold generation outcome

The first stream processed all 149 prompt tokens. It emitted its first content at 166.17 seconds, reported 33 predicted tokens and 32 content chunks at stream end, then entered the single repair pass. The second stream ended 43.15 seconds later with zero reported prompt tokens and zero content chunks. Verification took 45.408 seconds and server startup 13.454 seconds. The provider reaped the child and reported peak RSS of 1,457,252 KiB with three inference threads. The sum of the measured phases closely matches the packaged 360-second hard limit. [Actual compiler trace](seed-compiler.log) · [Native progress console](terminal-stream.png)

The GUI reported “The selected model produced two invalid candidates.” The trace documents only one attempt with emitted content. The package does not log the specific first validation error or retain the response text. The last pending frame was 365.887 seconds after clicking Generate, with the error visible by 369.420 seconds. After clean powerdown the child database contained zero Objectives. There was no draft to test, save or reopen. [Native error](seed-error.png) · [Timing and resources](seed.json) · [Independent guest memory samples](seed-memory.txt)
