# Plugins

Open Plugins from the application launcher or the Plugins entry in System Settings. Select **Normalize whitespace** under **Available locally**, review its declared access and choose **Install plugin**. Choose **Allow and activate**, then enter text and select **Run**. The result appears below the input.

**Import manifest** opens a local Fabric v1 JSON declaration. Review its purpose, declared publisher, source and byte limits before installing. Fabric supports whitespace normalization and word counts. Activation is an explicit step after installation. Use **Suspend** to pause use, **Revoke permission** to block further runs, or **Remove** to delete the catalog entry. A revoked plugin requires a new installation and activation to run again.

The manager uses the local Core service and the persistent Fabric catalog. Each operation receives the text supplied by the user. The daemon enforces input and output limits and retains the manifest and lifecycle state. Publisher and source are manifest labels. See the [Fabric trust boundary](../../fabric/README.md) and [Guard permission model](../../guard/README.md).

## Verification

Run the native smoke test in a disposable Wayland session with a fresh `XDG_RUNTIME_DIR`. It starts the supplied `neinosd`, drives the actual Qt Quick window and checks the daemon's catalog, invocation and denial responses. Add `--captures` with an output directory to collect compositor screenshots with `grim`.

```sh
PYTHONPATH=components/fabric/python QT_QUICK_CONTROLS_STYLE=Basic \
  python3 components/liquid/plugins/tests/native_smoke.py \
  --daemon integration/target/release/neinosd
```
