# Hands

Hands maps a typed app selection to Dolphin or Konsole in a trusted, direct
interactive user session. Invoke `neinos_hands::launch(AppId)` only after the
permission broker authorizes the operation. Keep this method outside model
dispatch and the workflow replay registry. Send an empty success status only
after the process starts.

The process receives a small desktop-session environment, zero app arguments
and no inherited standard streams. The launcher limits outstanding child
processes and reaps each on exit. The `browser` identifier is reserved and
returns a disabled error until an isolated profile can be verified.

```sh
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
```

Dolphin and Konsole require a Fedora KDE graphical session for visual
verification.

When the user service starts before the compositor imports its display
environment, the launcher can select a single same-owner Wayland socket from
the private runtime directory. With no unique socket, launch fails closed.
