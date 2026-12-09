# neinOS engineering

Sprint IV work uses [the KERN integration contract](contracts/sprint4.md), [architecture](docs/kern/architecture.md) and [verified design-reference manifest](docs/kern/design-references.md). Use a dedicated worktree per specialist. The coordinator owns integration and image construction. Reopen the founder originals in the worktree for visual review. Record the source, renderer, physical size, logical size, scale and actions for each capture.

Agent 00 owns repository-wide files, contracts, integration and release.
The Sprint III contracts document ownership of inherited components. Use the assigned
worktree and commit only files in that directory. Report the commit and exact test
commands to Agent 00. Agent 00 handles pushes, PRs and integration.

Capabilities default to deny. Model output is data. Expose no shell, arbitrary
process spawning, offensive security automation or browser access to other
profiles. Fail closed when containment is unavailable. Use disposable guests
for boot and installation tests. Keep credentials and build outputs out of Git.
