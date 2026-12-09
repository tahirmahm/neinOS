# Sprint IV engineering handover

EC2 is the current internal Complete image for the founder’s physical test. Its immutable source and image digests are recorded below. Later integration commits retain the evidence from qualifying those installed bytes. The physical machine is an 8 GB M1 MacBook Air. Keep the sealed download and boot a separate writable disk. Start with the [M1 import instructions](utm-internal-candidate.md) and [acceptance ledger](../../evidence/sprint4/gates.md).

## Recover a precise starting point

| Item | Identifier |
| --- | --- |
| Official source branch | `sprint3/checkpoint` at `7a72e055dbd563a42ddcc5a93e1c68efe1db6dbb` |
| Integration | `sprint4/integration` in `tahirmahm/neinOS` |
| Sprint III installed donor | `neinos-0.3-sprint3-arm64.qcow2`, SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`, draft 474770892, asset 854078508 |
| EC2 Complete source | `957a189f2b1e60f70b5fa90a8569c97f2322ec46`, verified in the installed ARM64 system. [Package audit](../../evidence/sprint4/distribution/ec2/installed-files.json) |
| EC2 standalone disk | `neinos-0.4-kern-complete-arm64-ec2.qcow2`, 2,239,758,336 bytes, SHA-256 `aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59`. [Anonymous download](https://github.com/tahirmahm/neinOS/tree/kern-ec2-download/downloads/EC2) · [Verified readback](https://github.com/tahirmahm/neinOS/actions/runs/48274942129) |
| EC2 native ARM64 userspace | The preinstalled 2B synthesized two different worksheets in 18.248 s and 15.981 s. The optional 0.8B took 8.387 s and 8.117 s. Both models gave the correct initial and edited values and reopened in a second process with synthesis disabled. The machine had four ARM64 CPUs and a 4 GiB memory limit. [Full within-case comparisons](../../components/verification/kern/evidence/arm64-ec2-native/) |
| EC1 image source | `0d6a1390399cc992df5ab789cc74dd473b72788f` |
| Public EC1 download | Tag `kern-ec1-download` at `24430ce5ff315a1e2eea59102508db25b9f966fa`. [Tagged files](https://github.com/tahirmahm/neinOS/tree/kern-ec1-download/downloads/EC1) · [Anonymous external reconstruction](https://github.com/tahirmahm/neinOS/actions/runs/48271297829) |
| EC1 packaging provenance | [Authenticated draft asset manifest](../../evidence/sprint4/distribution/ec1/remote-readback.json) · [Verified publishing run](https://github.com/tahirmahm/neinOS/actions/runs/48266594821) |
| EC1 standalone disk | `neinos-0.4-kern-complete-arm64-ec1.qcow2`, 2,231,762,944 bytes, SHA-256 `f4e230d9105e2a14e74b5537d1bfbd41ed5142099230245e2e51dedbc8e5f221` |
| Full EC1 virtual-machine trial | ARM64 UEFI boot on x86 QEMU TCG, normal Setup and Searchlight, four virtual CPUs, 4096 MiB, and only loopback. After 128 prompt tokens and zero output tokens, the seed-library request expired. [Guest evidence](../../components/verification/kern/evidence/arm64-ec1/) |
| Native ARM64 EC1 userspace | The external job mounted the verified disk read-only and ran its own Searchlight and local weights using the host kernel. With four CPUs and a 4 GiB cap, the request generated a draft in 9.369 s. Edits and a fresh process with synthesis disabled returned 25, 28 and 23 across the three states. [Official run](https://github.com/tahirmahm/neinOS/actions/runs/48271432006) · [Artifact digest](../../evidence/sprint4/distribution/ec1/native-artifact-readback.log) |

The donor was built at a different Sprint III revision. The Sprint IV source history starts at the official checkpoint. The builder checks the donor's full digest and installs the current checkpoint-derived shell and runtime over a writable child. Its final flattened disk has no external backing file. [Sprint III handover](../sprint3-handover.md) · [All sealed image identities](../../evidence/sprint4/distribution/internal-images.json)

```sh
git clone --branch sprint4/integration https://github.com/tahirmahm/neinOS.git
cd neinOS
git fetch origin sprint3/checkpoint sprint4/integration
git merge-base --is-ancestor 7a72e055dbd563a42ddcc5a93e1c68efe1db6dbb HEAD
git log -1 --format='%H %s'
```

In the shared Cloud workspace the repository is `/workspace/work/neinOS`. All specialist worktrees, guests and source model caches are under `/workspace/work`. Preserve the existing worktrees; a fresh clone only serves a new machine. The original directive, ten PNGs and SHA256SUMS are extracted under `docs/kern/neinOS-KERN-handoff/` in each relevant worktree. Restore that directory from the founder ZIP on a fresh machine, run `sha256sum --strict -c SHA256SUMS` inside it and keep the original boards out of the public branch. [Asset manifest, original names and hashes](design-references.md) · [Specialist file-access record](../../evidence/sprint4/design-reference-access.json)

## Immutable engineering checkpoints

| Commit | Implementation or evidence |
| --- | --- |
| `d01a023` | Integrated Searchlight, typed Objective execution and native shell |
| `ef89e84` | Grant and evaluator version fencing |
| `63757bb` | Actual neural extensions and native version/rollback evidence |
| `9069219`, `d22ace6` | Selected ARM64 Wayfire graphics stack and reproducible private optical module |
| `6d80be0` | Shared VEKTOR scheduling, real worker dispatch, deadline benchmark |
| `3ac4272` | Matched KERNBench against a fused reusable library |
| `d8c4a90`, `0ab012d`, `1e9addf` | Bounded numeric collections, native charts, independent real model and replay trials |
| `b16b37a`, `1ed5005` | Native Mission Control with actual state, inline arithmetic |
| `422771a`, `a6db382` | Display rollback recovery and tuned filtered native chrome |
| `cfef760` | Compact compiler restricts result references and distinguishes interrupted generation |
| `16ea2f9`, `76d926b`, `573c3bf` | Twelve native Wayfire frames, independent Core boot, exact EC1 timeout and cleanup |
| `8cae0db` | Atomic, SHA-256-addressed immutable Objective revisions and native inspection |
| `d7c75da`, `d1cd102` | Transitive managed-source validation, fresh-by deadlines, lease recovery, aging and transactional publication |
| `bbdfad1` | Compact native Thunar and separate wide-screen placement for Files and Control Centre |
| `0669306` | Process-shared deterministic execution with Linux OFD locks, crashed producer recovery and bounded waits |
| `59e4919`, `d220013`, `c6a8726` | Selected standard typed synthesis with adaptive deadlines, numeric-list routing and matched model evidence |
| `b08b997`, `9e37025`, `eb565c1` | Floating Settings scale correction, bounded material detection and native Tumbler file-preview service |
| `957a189f2b1e60f70b5fa90a8569c97f2322ec46` | Frozen EC2 source, Qwen3.5 2B Q4_K_M, standard typed worksheet source and adaptive bounded generation |
| `a669b41` | Sealed model-free Core booted twice from the same writable child. Native Searchlight reopened an imported real model-generated printing Objective and reached 883 after offline edits. |
| `08f9347`, `551239f`, `183be38` | Managed-source fan-out, deadlines, freshness, fairness and p95 measured against matched shared incremental schedulers. |
| `d220013`, `59e4919`, `28f0334` | Natural-language numeric-array routing, standard typed compiler selected with 2B for Complete, and matched held-out correctness and latency records. |

The disk's release manifest identifies exactly which changes it contains. Commits after the disk source need their own sealed candidate. [Architecture](architecture.md) · [Contracts](../../contracts/sprint4.md) · [Security boundary](../../SECURITY.md)

## Rebuild and verify from the shared environment

Use new stage, image and build paths. Each output is private until checked. The donor, verified model files, hashed upstream Debian packages and byte-reproducible private Wayfire library are already present on this machine. For a rebuild on another host, acquire the donor from the Sprint III draft, the precise GGUF from the pinned catalog and the calibrated library from the EC1 build-inputs archive. EC2 also uses the exact Debian Tumbler dependencies in the tree. Leave the local Debian cache variable unset on a connected build machine to fetch and verify all upstream archives. [Pinned package digests](../../components/liquid/materials/wayfire/arm64-packages.sha256) To use the sealed EC1 disk directly, follow the public HTTPS procedure. [Mac download](utm-internal-candidate.md) The renderer can also be rebuilt from the pinned upstream sources. The root filesystem inherits the pinned ARM64 llama.cpp b13077 from the donor. [Model sources, licenses and SHA-256](../../components/kern/models/catalog.json) · [Wayfire build](../../components/liquid/materials/wayfire/README.md)

```sh
cd /workspace/work/pack-ec2
test "$(git rev-parse HEAD)" = 957a189f2b1e60f70b5fa90a8569c97f2322ec46
source /workspace/work/guest/env
dest=$(mktemp -d /workspace/work/images/kern-rebuild.XXXXXX)
export NEINOS_WAYFIRE_DEBS=/workspace/work/optics/arm/archives
export NEINOS_WAYFIRE_PRIVATE_BASE=/workspace/work/optics/final-package/libwayfire-blur-base.so
export NEINOS_KERN_SYNTHESIS_PROFILE=adaptive
export NEINOS_KERN_COMPACT_BUILD=1
packaging/stage-kern-runtime.sh complete "$dest/stage" qwen3.5-2b /workspace/work/model-cache/Qwen3.5-2B-Q4_K_M.gguf
components/foundation/build-kern-arm64.sh /workspace/work/artifacts/sprint3.qcow2 "$dest/stage" "$dest/candidate.qcow2" "$dest/build"
(cd "$dest" && sha256sum -c candidate.qcow2.sha256 && qemu-img check candidate.qcow2 && qemu-img info candidate.qcow2)
qemu-img create -f qcow2 -F qcow2 -b "$dest/candidate.qcow2" "$dest/writable.qcow2"
NEINOS_QA_NEON=1 components/foundation/run-delta-arm64-vm.sh "$dest/writable.qcow2" "$dest/first-boot"
```

The commands use the preserved EC2 checkout. To recreate it elsewhere, run `git worktree add --detach /path/to/pack-ec2 957a189f2b1e60f70b5fa90a8569c97f2322ec46` from the integration checkout. A rebuild can have a different disk hash because filesystem metadata can vary. For an EC1-equivalent build use the EC1 source and the `compact` synthesis profile in a separate worktree. The Complete profile uses the standard typed source, 64-token prefill batches, a 1,200-second total ceiling, a 300-second first-progress watchdog and a 150-second progress-stall watchdog. The `compact` synthesis profile enforces 360 seconds. `tcg-evaluation` is a distinct progress-watched compact evaluation profile, capped at 1200 seconds. Always record the selected profile, the full image digest and the total observed wall time. The ordinary verification boot has no provisioning medium, shared folder, development relay or virtual NIC. The direct-kernel installer boot is separate.

On a powered-off trial child, `components/verification/kern/image_readback.py DISK --work NEW_OR_EXISTING_TEMP_DIR` uses qemu-img and debugfs to inspect the partition and database. For comparisons use identical user prompts, independent default and edited results, selected model identity, real model call count, guest/worker RSS, clean shutdown and a second distinct boot ID. Use the same writable child for restart tests. See [native trials and guest observers](../../components/verification/kern/) and [published artifacts](../../evidence/sprint4/distribution/).

## Regression and research commands

```sh
cd /workspace/work/neinOS
PYTHONPATH=components/kern /usr/bin/python3 -W error::ResourceWarning -m unittest discover -s components/kern/tests -p 'test_*.py'
for test in native_workspace draft_review remote_models number_series mission_control inline_calculator synthesis_status; do
  QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software PYTHONPATH=/workspace/work/qt-host68 /usr/bin/python3 "components/kern/ui/tests/$test.py" || exit 1
done
/usr/bin/python3 -m unittest discover -s components/liquid/shell/tests
PYTHONPATH=components/liquid/settings /usr/bin/python3 -m unittest discover -s components/liquid/settings/tests
(cd components/liquid/materials/wayfire && sha256sum --strict -c evidence/SHA256SUMS)
(cd components/liquid/shell/tests/evidence/arm64-wayfire && sha256sum --strict -c SHA256SUMS)
```

The host Qt tests use Debian-compatible Qt 6.8 and PySide6. Host benchmark commands with their seeds and matching baselines are in [VEKTORBench](../../benchmarks/vektorbench/) and [KERNBench](../../benchmarks/kernbench/). The 36-trial VEKTOR workload verified 432 persisted revisions. With overlap, incremental sharing reduced FIFO worker launches from 36 to 18; the combined policy had higher p95. Fused KERN and the strong fused library both ran 60 workers for 90 correct transfer edits. The library had lower measured median latency. Transfer used one human correction to a model-proposed initial price. No general scientific advantage has been established. [Sprint III regression results](../../evidence/sprint4/checkpoint-regressions.json)

The managed-source campaign compared production VEKTOR with combined incremental FIFO and earliest-horizon baselines across 27 seeded runs. For high fan-out, every policy produced 60 verified results with 15 workers. Under the burst workload, VEKTOR verified 64/84 before the fresh deadline, FIFO 58/84 and earliest horizon 57/84. VEKTOR’s 1,412 ms burst p95 exceeded FIFO’s 1,130 ms. The disjoint workload used 60 workers per policy. These figures describe the shared host and supplied scheduling demands. [Managed fan-out design, baselines and raw measurements](../../benchmarks/vektorbench/MANAGED_FANOUT.md)

## Remaining acceptance work

1. **Complete cold persistence.** The exact EC1 UEFI/TCG trial expired before an output token. The separate native ARM64 userspace job generated, saved and reopened the same Objective in a fresh process on one host boot. A model-free Core guest separately cold-reopened an imported Objective and produced 883 after edits. The combined Complete test still needs local generation followed by a full power cycle and correct further edits on the same sealed-image lineage. [EC1 native job](https://github.com/tahirmahm/neinOS/actions/runs/48271432006) · [Two Core boots](../../components/verification/kern/evidence/arm64-core-replay/README.md)
2. **Qualify the selected compiler on the disk that ships it.** Integration selected standard typed source with Qwen3.5 2B. On 14 preregistered supported workspaces it passed 11 with correct defaults, both edited values and every requested label. A separately recorded numeric-list routing repair recovered the single affected case in a real rerun, giving 12 observed passes across those requests. 0.8B standard passed eight numerically and five with exact labels before that repair. The shorter function-call 2B diagnostic passed four with exact labels. EC1 contains the earlier compact variant. [Matched host comparisons and routing retest](../../components/kern/evidence/compact-followup/README.md) · [EC1 installed manifest](../../evidence/sprint4/distribution/ec1/release.json)
3. **Display and real optical session.** The 150% confirmation buttons fitted an earlier packaged display, and one live probe showed 1.5. Prove Keep across reboot and Revert on the corrected image. Native guest moving-window measurements establish live blur and bounded edge displacement under software-backed VirGL. The target UTM GPU path, latency, visual parity, interaction and founder acceptance are open. Compare real rendered scenes to the exact ten originals using two independent reviewers. [Native optical measurements](../../components/verification/kern/evidence/arm64-optics/) · [Native interactions](../../components/liquid/shell/tests/evidence/arm64-wayfire/)
4. **Flagship sequence and trust.** Trace A–J of the original directive, including real extension and transfer, background work shared by two Objectives, source mutation, stale or revoked work excluded at the commit, model-off replay. The native sandbox denies filesystem, process-creation and network syscalls for generated evaluators. The GUI, old broker, model launcher and same-UID applications have distinct boundaries. Limit claims to implemented SIS operations and authorized managed ports. External filesystem and HTTP effects do not gain SQLite transactions. [Maintenance policy](../../components/kern/MAINTENANCE.md) · [Limitations](../../KNOWN_LIMITATIONS.md)
5. **Physical acceptance.** Preserve any negative M1 observations alongside the UTM and macOS versions, exact device model, display device, Retina mode, actual guest scale, disk hash and boot ID. The founder owns the decision on visual acceptance. Use the native display fallback if a GL device cannot deliver a usable image. No production release or visual acceptance has been declared.
