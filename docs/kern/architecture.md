# KERN architecture and verification boundaries

KERN turns an explicitly requested computation into a persistent, inspectable Objective. Searchlight is one client. Each Objective owns its request, typed input and result ports, executable program, current bindings, revision and provenance. The native workspace is a view of that record. Opening it or changing an input requires only the deterministic runtime. The bounded instruction set supports scalar forms and finite numeric collections, including editable rows and signed charts. The Sprint III broker remains responsible for authorized files, workflows, Live Projects and external effects.

## Compilation and execution

1. Searchlight sends an explicit creation request to the configured synthesis provider. Complete specifies a locally installed, integrity-pinned GGUF. Core offers the native model manager. Provider credentials and the existing broker socket are outside the generated program.
2. llama.cpp constrains candidate syntax. Trusted validation checks types, operator arity, reference scope, acyclicity and bounds. A syntactically valid but irrelevant calculation is still a compiler failure in accuracy testing. Bounded repair can use a validation error. Failed synthesis leaves the Objective library intact.
3. The Objective store assigns identity and revision and commits validated code, inputs and evaluated outputs together. Two clients editing the same revision cannot silently replace each other's changes. Composition creates a new, independently editable snapshot and records its contributing Objective revisions.
4. VEKTOR uses the typed dependency graph to determine evaluation order and the descendants affected by an edit. Saved outputs may be reused only when their bound snapshot and interpreter version are valid. A stale revision must be reopened. Deterministic work is isolated from model execution.
5. The native host renders a numeric editor, text editor, checkbox or bounded list editor for each typed field and presents the computed outputs. Only the installed component registry resolves UI and execution bindings. The model supplies data. It cannot register native code, QML, shell commands or capabilities.

The implementation and tests determine the available subset of this specification. Port names and module ownership are in the [integration contract](../../contracts/sprint4.md).

## Trust and coherence

The user session owns the private Objective database. The GUI, native runtime and store are trusted software. A bounded child evaluates typed values with restricted syscalls, resource budgets and a response deadline. Installing system-provided code and reading the database are outside its role. Same-UID hostility toward the GUI, database, broker and model server is a separate boundary. Existing user services, approval requirements, revocation and workflow replay retain their Sprint III contracts.

The graph contains no node for reading a changing external file. Compiled composition pins source capability versions. Separately, an authorized live binding follows a managed source port and rechecks revisions, authority and budget before publishing the repaired target. Sprint III DELTA remains the live repair implementation for authorized external observations. The graph scheduler applies the established dependency and validation principles recorded in the [DELTA research note](../../components/delta/RESEARCH.md). Claims about faster computation require comparable full and selective runs on the same inputs.

## Desktop and distribution

The graphical foundation uses GTK layer shell, Qt Quick, Thunar and ordinary Debian services. A supervised Wayfire session provides measured optical effects on compatible VirtIO 3D guests. Native-shell readiness and a usable render node govern startup. labwc supplies the software fallback. Apply Optical Monochrome on the shipped native controls and use compositor alpha on eligible shell surfaces. An optical-displacement claim requires a moving independent background, before/after framebuffer measurements and identification of the actual compositor renderer. The prior 19 px KWin result was measured on X11. The archived Qt and Mesa probes used client-owned input. [Archive findings](../sprint3-handover.md#archived-visual-experiments)

A pinned Sprint III distribution disk provides Debian, the ARM64 runtime, llama.cpp and the previously verified applications. Its checksum and build source differ from the Sprint IV source checkpoint. Reinstall the checkpoint's current native clients and model service into the new stage. Preserve the source-built Sprint III path for rebuilding the underlying system. Core and Complete share the KERN installation, with a verified selected model added for Complete. The original sealed input is read-only. Use disposable children for development and independent guest checks.

## Evidence required for distribution

Keep the founder's full directive, reference provenance and independent review accessible alongside each candidate. Compare native captures with the corresponding scene or board and record residual discrepancies. Obtain the founder's designated visual approval before final packaging.

Use the same held-out requests, server revision, quantization class, CPU profile and context settings for the 2B and 0.8B trial. For each, validate the executable result on changed inputs, record peak server memory and end-to-end cold latency, and distinguish retries from first-pass success. Report software emulation separately. A license or a successful server start is insufficient to select the shipping model.

After sealing, verify the disk hash, boot a writable child without a NIC, generate through Searchlight, change and persist actual native bindings and check the values. Reboot the same disk, disconnect inference and repeat the edit. Record two different boot IDs, the Objective ID/revision, results, server state and the exact installed versions. Repeat the 150% Settings confirmation and model working-directory checks. Record regressions independently of the visual gate.

## Reconciliation with the consolidated directive

The initial SIS v1 scalar DAG and snapshot composition implement the first vertical slice. The consolidated directive additionally specifies immutable capability versions, linked capability calls, semantic extensions with data preservation, closed-window authorized maintenance, cross-Objective demand sharing and managed commit-time authority. Per-Objective reuse alone does not establish those properties. The release comparison must use the full A–J sequence in section 9 of the founder's directive. The user-facing title is Searchlight, including in states labelled KERN Command on the boards. [Verified reference manifest](design-references.md)


## Integrated runtime and materials

The register stores immutable capability definitions, structural signatures and provenance. Applying an additive program change preserves the Objective ID and current editable values. Restoring a prior definition creates a new revision. A linked composition can route a typed result into another acquired capability. The maintenance service watches the private SQLite directory, claims bounded work, evaluates outside the write transaction, then checks the input snapshot and grant again before committing. A content signature may reuse a computed operation across Objectives. The evidence records actual worker execution and stale-result rejection. [Runtime APIs](../../contracts/sprint4.md)

Wayfire's calibrated stock plugin blurs a scoped background before blending real GTK or Qt surfaces. Its optional pinned library applies a spatially localized displacement to that same compositor texture. The live material report authenticates the compositor socket and checks configuration, loaded code and user mode. Searchlight uses opaque content while a filtered backdrop is unavailable. The calibrated ARM64 development guest used host llvmpipe for virgl. [Independent pixel measurements](../../components/verification/kern/evidence/arm64-optics/) · [First-run readability regression](../../components/verification/kern/evidence/fallback-setup/)

The optional remote provider uses a separately enabled HTTPS profile. The configured local provider remains the standard Complete path. Candidate validation, constrained syntax, native component resolution, persistence and deterministic replay use the same local runtime for both. [Model settings and trust boundary](../../components/kern/MODELS.md)

## Committed Objective revisions

Each new Objective revision writes its canonical record into an append-only, SHA-256-addressed SQLite table in the same transaction that advances the current pointer and publishes the registry change. A managed update uses that transaction after the grant, generation and lease checks. Both the derived values and the derivation that produced them are in the archived bytes. Reading a current Objective checks its digest and equality with its archived revision. A failed archive insert rolls back publication. An older installation can contribute only the revisions it still has when first migrated.

Searchlight's **Inspect → Versions** shows the eight recent revision receipts alongside the existing capability version controls. A receipt exposes the revision and its digest. There is no global result lookup by digest. The archive is private to the user account, is retained with the database and grows with committed revisions. Its integrity model trusts the operating account and the store writer. Changes to ordinary external files and HTTP services have their existing, separate commit boundaries.
