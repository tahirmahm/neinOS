# Maintenance candidate builder

Each candidate starts with the official Sprint III donor (SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`) and the renderer inputs pinned by the Core EC2 builder. The Complete job recovers the 1,280,835,840-byte Qwen3.5-2B Q4_K_M file from the published EC2 image through a read-only mount. Both packaging and readback check the model against SHA-256 `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223`. The Core job checks the whole installed filesystem for zero GGUF files.

After the Settings/display repair passes, use its already-pushed full commit and the passing evidence reference. On the existing `distribution/kern-maintenance` branch, run

```sh
python3 packaging/maintenance/freeze.py --source "$FROZEN_SOURCE" --settings-evidence "$PASSING_EVIDENCE"
git add packaging/maintenance/build-request.json
git commit -m 'Freeze the qualified maintenance candidate'
git push origin HEAD:refs/heads/distribution/kern-maintenance
gh run list -R tahirmahm/neinOS --branch distribution/kern-maintenance --workflow build-kern-maintenance.yml
```

Creating the branch and changing the builder leave the jobs dormant. A subsequent commit changing the request starts two read-only-permission `ubuntu-24.04` jobs with 70-minute limits. Each artifact name includes the full source commit and edition. The image filenames include the first twelve characters. The workflow retains images for seven days and evidence for thirty days. Release publication is a separate operation.

Each job checks that Settings files in the staged tree match the sealed filesystem, verifies source and edition metadata, and reaches a normal EFI login from a writable child with its NIC removed. These checks cover installation integrity and boot. Qualify the actual display repair and Searchlight workflow again on the resulting QCOW2 before assigning any user-visible release status.
