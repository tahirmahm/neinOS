# EC2 closeout records

These files were collected before the 9 December 2026 closeout. The distributed Complete and Core images use source `957a189f2b1e60f70b5fa90a8569c97f2322ec46`. All remaining acceptance decisions refer to a specific image and environment. [Handover](../../../docs/kern/continuation.md) · [Gate ledger](../gates.md)

- `source-regressions/` contains the retained host test output for the KERN backend, native Qt UI, shell and Settings. Each log names its own coverage. The retrieval of these existing logs at closeout involved no test rerun.
- `settings-host/` contains native labwc observations for the proposed transaction-first Settings change, source `54f3386e89a9467911ba4677127f32f2bc85f7fe`. The host reached 1.5 and reverted to 1.0. The distributed EC2 floating window failed both attempts. The separate guest carrying the proposed QML was powered off before trying a scale change. [Sealed guest failure](../../../components/verification/kern/evidence/arm64-internal/ec2-settings/)
- `ferry/` contains two unmodified diagnostic artifacts from the independent ferry holdout. The first reached EFI and opened a terminal. The subsequent attempt encountered an error in the host screenshot harness. No prompt reached Searchlight in either attempt. The primary offline full-guest seed test passed separately. [First run](https://github.com/tahirmahm/neinOS/actions/runs/48278967603) · [Second run](https://github.com/tahirmahm/neinOS/actions/runs/48280538745) · [Primary proof](../../../components/verification/kern/evidence/arm64-ec2/)

See the [native EC2 optical evidence](../../../components/liquid/shell/tests/evidence/arm64-ec2-optical/) for the full-size lossless screenshots and their original SHA-256 values.
