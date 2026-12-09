# neinOS 0.3 — The Experience Release

Sprint III starts at `d9f7fc826f72dc718e68a090ceb28d305988fac8`, the verified Delta head in draft PR #11. The founder booted that disk in UTM on the target M1 MacBook Air and confirmed that Firefox worked. The founder rejected the visual composition, dock, Control Centre and Settings, and could not use agents or workflows. These are product failures. The old visual and private inference demonstrations do not close them.

## Product decisions

- Deliver the native desktop, real controls and independent model configuration as one installed experience. Prioritize a small number of useful workflows with clear outcomes.
- Keep the persistent Debian 13 ARM64 base and normal Firefox profile. Keep the bounded Rust brokers as implementation foundations.
- Use one design system across neinOS components. Use native Qt Quick with compositor adapters for the functional navigation layer. Compare actual implementations before choosing the compositor.
- Select appearance based on actual rendering capability. Test high-contrast backgrounds and record where each material is rendered.
- Keep everyday functions available with the daemon offline and without a model. Configure local models and project scope through graphical controls. Document provider failures at the point of use.

[Design system](DESIGN_SYSTEM.md) · [Integration contracts](contracts/sprint3.md) · [Release gates](RELEASE_GATES.md) · [Build status](BUILD_STATUS.md)

## Founder visual review

The founder rejected the appearance of the latest development desktop and closed further Sprint III visual work. The native trials remain archived and complete image packaging stopped at staging. Sprint IV owns the separately approved design system and KERN / VEKTOR architecture. [Engineering handover](docs/sprint3-handover.md) · [Archived native visual contract](contracts/sprint3-visual.md)
