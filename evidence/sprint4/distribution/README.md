# ARM64 image evidence

The sealed internal QCOW2 files use a 16 GiB persistent disk and include a clean Debian ARM64 boot path. The manifest identifies each input source, edition, private model selection and exact output digest. Each disk passed `qemu-img check` after flattening. Testers boot writable children. None of these five disks is a final release.

| Candidate | Scope |
| --- | --- |
| Core graphics | Current native manager, empty weights catalog installation, signed compositor package closure and optional calibrated private renderer. The disk is 976,420,864 bytes. |
| Original Complete 0.8B and 2B | Cold UEFI with four vCPUs, 4 GiB, no NIC, no seeded credentials or shared folder. Each opened native Searchlight and automatically selected its local model. Both requests reached the 360-second limit on each image. [0.8B evidence](../../../components/verification/kern/evidence/arm64-internal/) · [2B evidence](../../../components/verification/kern/evidence/arm64-2b/) |
| Compact Complete 0.8B and 2B | Same committed source and held-out oracle, lower token representation, standard 360-second deadline. Count-only generation telemetry and automatic activation are packaged. Qualification uses new cold children. |

The founder default remains undecided. Real generation, semantic correctness on edited inputs, durable state after a new boot ID, cleanup and usability need to agree on the exact candidate. A local split/readback rehearsal on the 2B image verified both individual parts and their reconstructed full checksum. Delivery through the release service has its own readback gate. [Immutable disk manifest](internal-images.json) · [Local split/readback](part-readback.json)
