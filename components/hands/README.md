# Hands

Hands maps typed app selections to fixed desktop binaries. DELTA uses Thunar,
Foot, and Mousepad. Files and terminal retain Dolphin and Konsole fallbacks.
Call `neinos_hands::launch_human(AppId)` only for a trusted, direct desktop
request. The browser ID opens the ordinary Firefox ESR profile where installed.
The Genesis `launch(AppId)` entry point and agent broker both keep browser
interaction unavailable. Neither browser profile access nor browser automation
is offered to a planner or plugin by this crate.

The launcher copies a fixed set of graphical session environment variables
and passes zero application arguments. Each child is reaped and the outstanding
launch count is bounded. If the service started before the compositor imported
display variables, the launcher can select a unique ordinary same-owner
Wayland socket from the private runtime directory.

## Private project root

Use an operator-selected absolute directory with mode 0700, owned by the daemon
user. The crate pins the opened directory descriptor. Text reads require stable,
same-owner, single-link UTF-8 regular files, cap individual files at 256 KiB,
and return a lowercase SHA-256 content version. File enumeration is bounded,
excludes hidden entries, and admits common text filename extensions. Direct text
reads also support unlisted extensions. Initial and nested directory resolution
reject symlinks. Descendant resolution also rejects mount crossings, including
bind mounts. An unsupported kernel or filesystem fails the operation closed.

The artifact destination's parent directory must already exist and be safe.
Artifact creation uses an unnamed Linux temporary inode and an atomic no-replace
link. It syncs the bytes before publication and syncs the destination directory
afterward. A `Conflict` means the path existed. A `CommitUncertain` means the
path was created and the final directory sync failed. Inspect that path before
retrying. Linux procfs must be available for descriptor identity resolution.
Use `validate_text_path` to apply the same relative path syntax and depth rules
before scheduling an operation. The operation still checks the resolved path.

The integration owns project policy, source-version revalidation, permission
revocation, and exact-content approval. Directory and file metadata are checked
during operations. The trusted project owner can still rename or alter its
directories and files. Isolate other processes from the project root and from
the daemon UID where they are untrusted. In particular, a same-UID process can
rename a nested directory after the last identity check, and Linux provides no
cross-file atomic read-and-publish transaction. Use `create_text_checked` to run a
short, trusted source-version or policy check after the bytes are synced and
the parent is revalidated. A rejected check drops the anonymous inode without
creating a destination entry. An external writer can still alter a source or
parent between the last check and publication. The open root stays tied to the
original directory inode if its configured path is renamed or replaced.

```sh
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
```
