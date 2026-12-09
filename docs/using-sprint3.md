# Using the Sprint III development image

The ARM64 disk contains an installed system and a writable home directory. Verify the SHA-256, keep a clean copy, and attach a writable copy as the system disk. Use ARM64 UEFI, VirtIO disk and display, four vCPUs and 4 GiB RAM. Add networking for ordinary online browsing or model downloads. [UTM setup and recovery](../components/foundation/SPRINT_III.md)

## Start using the desktop

Graphical Setup opens on the established local account. Choose appearance and display scale, then keep the scale only if the preview is comfortable. Open the desktop at any point. The right end of the bar opens Control Centre. The Settings dock icon opens searchable System Settings. Sound controls appear when an audio output exists. [Design system](../DESIGN_SYSTEM.md)

The dock opens or focuses Files, Firefox, Terminal, Intelligence and Settings. Open other applications from the bar's launcher. The dock context menu lists available window and pin actions. Display scale and dock changes belong to your writable VM disk.

## Set up local Intelligence

1. Open Intelligence with Super+Space and choose **Models**.
2. Select **Download verified model** while connected, or **Import GGUF** to use an original copy of the supported Qwen 2.5 0.5B Q4_K_M file. The installer verifies the complete file before use. [Pinned model and license](../licenses/README.md#local-model-verification-inputs)
3. Activate the installed model. Configure a private folder under **Project access**. Create a private project through the pane or choose an existing user-owned private folder. Save project documents there using the normal editor.
4. Open **New agent**, enter the objective and a name for the new report, and start it. When a draft is ready, read its entire proposed content and source list before choosing **Approve and save**. The report stays within the authorized folder.

The managed CPU server starts when requested. A local OpenAI-compatible provider can also be selected by its model name. The packaged model runs inside the VM; it uses only the authorized document scope. File access and the launcher work without a model.

## Save a workflow or a Live Project

Open **Workflows** through the launcher. Create a named workflow, choose a supported action and set its inputs. Saved searches can run and replay with the local index. A report workflow requires a working provider and uses the same review and approval path as an agent.

Open **Live Projects** to work with a persistent brief and numeric input. Register private source files, preview the generated report, then edit one source in the normal editor. Repair shows which previously computed parts it reused before the next preview. Choose a new output name when a report already exists.

## Restore access

Keep updates and tests in a writable copy of the original QCOW2. The documented guest console recovery remains available for initial password setup. The first-run desktop uses the existing local account and graphical setup for system appearance and intelligence. [Limits](../KNOWN_LIMITATIONS.md) · [Sprint III verification](../RELEASE_GATES.md)
