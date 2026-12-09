# Intelligence on the installed desktop

Open Intelligence from the dock or with Super+Space. The command pane opens ordinary apps and searches the authorized project without a model. Agents, Models and the active command share the native nein Liquid design module.

1. In Models, download the pinned Qwen 2.5 0.5B Q4_K_M release or import that exact GGUF. The installer checks the published byte count and SHA-256 before changing the installed file.
2. Start the model once to select it. You can also test and connect an explicitly entered model alias already served by a local OpenAI-compatible endpoint on `127.0.0.1:11434`.
3. Create a private project folder or choose an existing owned folder with owner-only access. Place the text files for the report inside that folder. Avoid files writable by other accounts.
4. In Agents, set the objective and new report filename. Review the exact draft and source list before saving. Use Cancel to discard a running or pending agent. The broker records completed outcomes and refuses existing destinations.

The packaged user model unit stays disabled at boot. With the verified model selected, Ask and new agent runs start the service on demand and wait for its local health response. Disabling inference switches the trusted daemon configuration off and stops the packaged service. A local server you manage separately has its own lifecycle.

## Packaging seams

Install this directory under `/usr/share/neinos-sprint3/intelligence/` and use the shared module at `../design`. Install `neinos-model.service` in the system-wide user unit directory and the pinned CPU llama.cpp executable and libraries in `/usr/lib/neinos/llama/`. Qt Quick Dialogs supplies the file and folder choosers. The daemon unit reads `intelligence.env` after any operator-managed `service.env`. The app writes `intelligence.env` privately and atomically. Project ownership and the runtime broker enforce actual scope. Changing the provider or project restarts the daemon and can interrupt unfinished work.

The on-demand server only binds IPv4 loopback, uses one inference slot and three CPU threads, and leaves global inference off by default. The release image carries the runner and integrity metadata. The user installs the approximately 469 MiB model separately.

Before launch, the unit verifies the model from its private model directory. The server runs from the installed runtime directory with the inherited `GGML_BACKEND_PATH` override cleared.

This setup handles local providers. Trust follows the existing logged-in user IPC boundary. The runtime keeps exact file publication private to the configured project and requires explicit approval after the draft. Cloud endpoint setup, recurring schedules and broader agent effects remain outside this UI.
