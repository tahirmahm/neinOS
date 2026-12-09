# Sprint IV visual asset manifest

These ten original PNGs are the founder-approved reference set. The contents are unchanged; files have been renamed for clarity. They are conceptual design images, not proof of a working desktop. Full-screen compositions are near 16:10 (1586×992); the implementation target is exact 16:10 at 2560×1600 physical and 1280×800 logical pixels. The standalone monochrome wallpaper is authoritative over differing landscape colors in mockups. A separate canonical logo SVG was not available in this set. Use the supplied n/9 branding faithfully; generated artwork is not a vector master.

| File | Dimensions | Purpose | Original name |
|---|---:|---|---|
| `01-optical-monochrome-design-system.png` | 1448×1086 | Identity, palette, typography, geometry and materials | `neinos_kern_optical_monochrome_design_system.png` |
| `02-floating-dock-system.png` | 1448×1086 | Dock styling, sizing and interaction | `neinos_kern_floating_dock_system.png` |
| `03-control-centre-system.png` | 1448×1086 | Control Centre modules and customization | `neinos_control_centre_design_system.png` |
| `04-searchlight-kern-command.png` | 1448×1086 | Searchlight and generative Workspace flow | `optical_monochrome_kern_command_board.png` |
| `05-settings-and-files.png` | 1448×1086 | Native applications and component states | `neinos_kern_optical_monochrome_ui_system.png` |
| `06-default-wallpaper.png` | 1586×992 | Original monochrome alpine wallpaper; authoritative default | `monochrome_alpine_vastness.png` |
| `07-desktop-idle.png` | 1586×992 | Clean desktop with dock; composition reference | `a_high_fidelity_minimalist_macos_like_desktop_scr.png` |
| `08-desktop-searchlight.png` | 1586×992 | Searchlight open; reference labels may say KERN Command | `a_highly_polished_photorealistic_ui_concept_scree.png` |
| `09-desktop-control-centre.png` | 1586×992 | Floating Control Centre open | `a_highly_polished_photorealistic_cg_ui_concept_of.png` |
| `10-desktop-files-and-controls.png` | 1586×992 | Working desktop with Files and Control Centre (not a generated Workspace) | `a_polished_ultra_detailed_product_ui_concept_scre.png` |

## SHA-256 (relative to bundle root)

```text
ab361aa4ddad6ab4fbd52bed3e7e69a0940b9f8f94a2d4c48a837818eed954f9  assets/01-optical-monochrome-design-system.png
a2886a08a42a7b8d800277431c59ae733bea5b54f4b9c389da51bbbbdb998929  assets/02-floating-dock-system.png
7a115a3715b1269242609807f4991725946f0ba88370ab2d3b33ad21c7bc18eb  assets/03-control-centre-system.png
5f0b53b1529684887092748206fd5e563eefcd9b6b28e28823b0de9e88f863e6  assets/04-searchlight-kern-command.png
3f910f66251d3370ec0ebc9c4f417f1967da72e6aeaa84dcb881daa36e098274  assets/05-settings-and-files.png
1da66b9b6763cde3fabae72209efed745a1d7a99088669782e09732ebe5b4e45  assets/06-default-wallpaper.png
ddc5f8c206d246eeb34b8d146fe81eba8a86285b683759ade27dae40bb6b6346  assets/07-desktop-idle.png
2149ee86e82058f0accf3be289b9c07deb16c3dd0ab1bb4cb9653673427ec584  assets/08-desktop-searchlight.png
f25b779308bcfc1bd12e23859fd31369f5d7873b90bdee254f0301e818c96d33  assets/09-desktop-control-centre.png
f5bb52afb594558df3491cddf87d1114e910071adc4eb2061af49b8ff4740409  assets/10-desktop-files-and-controls.png
```

Check with `sha256sum -c SHA256SUMS` (Linux) or `shasum -a 256 -c SHA256SUMS` (macOS).

## Provenance and access

The founder supplied `neinOS_KERN_Codex_Handoff (1).zip`, SHA-256 `e8f0dc9a307b85542dc9a2920198120d30afa604afbcf6956e739cce30f7310a`. The unmodified consolidated `SPRINT_IV.md` is 50,207 bytes and hashes to `4b0d51d32faa276fe72ffd6d4c0ed1f4440f80cde15f5754a68ad013aaea209e`. Use the canonical filenames above in reviews. The presentation order of the chat images differs.

The full bundle is extracted under `docs/kern/neinOS-KERN-handoff/` in each campaign worktree. The ten individual checksums passed in every worktree. Each PNG was decoded at the listed native dimensions. The complete review bundle stays in the shared workspace. The shipping wallpaper is an identical copy at `components/liquid/design/kern-alpine.png`. On a fresh checkout, extract the founder's archive under `docs/kern/` to restore the complete original review set.
