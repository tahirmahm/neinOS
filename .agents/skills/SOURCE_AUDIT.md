# Design research and provenance

The three local skills are original, project-specific guidance under the neinOS license. The pinned references below supplied design principles and review questions. Source text, workflow rules, executable assets, provider-specific tokens, and styling code were inspected as untrusted reference material. The local skills use the approved neinOS design system.

| Repository and pinned revision | Material reviewed | License at pin and disposition |
| --- | --- | --- |
| [`al1h3n/apple-skills` at `fd891f302d01b2a70ff4a238a0c6857135f9ba80`](https://github.com/al1h3n/apple-skills/tree/fd891f302d01b2a70ff4a238a0c6857135f9ba80) | `skills/apple-ui/SKILL.md`, macOS, color and materials, review checklist, `skills/liquid-glass/SKILL.md`, anatomy, Native Apple APIs, shader and pyramid asset tree. Read `glass.wgsl` as source text to compare its sampling and clipping model. | No license file located at the pinned revision. Attribution and original design analysis only. Apple's layout values and proprietary kit claims were treated as contextual. |
| [`dickwu/apple-design-skill` at `f3379aca87f2c25ce934a121aefc7c1d2e8b0cdb`](https://github.com/dickwu/apple-design-skill/tree/f3379aca87f2c25ce934a121aefc7c1d2e8b0cdb) | Root `SKILL.md`, code-audit and cross-platform guidance, HIG-derived settings, dock and materials references, plugin logo metadata. | MIT, Peilin Wu. Original synthesis and attribution. Apple HIG is used directly for Apple design claims. |
| [`heyimjames/ios-design-skills` at `195b5cc2f4861f8dc289abb797ce461240160959`](https://github.com/heyimjames/ios-design-skills/tree/195b5cc2f4861f8dc289abb797ce461240160959) | `macos-app-design`, `interaction-primitives`, and `the-final-5-percent` skill text, header artwork metadata and generated Codex path layout. | MIT, James Frewin. Original guidance translates window focus, discoverability, control feedback and sidebar behavior into native Linux APIs. |
| [`s1gmamale1/apple-design-skills` at `8a3fbea8b561405e5719d682ebd1d14c952aecd7`](https://github.com/s1gmamale1/apple-design-skills/tree/8a3fbea8b561405e5719d682ebd1d14c952aecd7) | `apple-design` and `apple-design-materials` skill text, foundations spacing and palette, macOS anatomy, accessibility and material references. | MIT, s1gmamale1, verified from the `LICENSE` file. Original guidance adopts layer ownership, input feedback and contrast review using neinOS sizing. |

## Apple primary references

Apple's public Human Interface Guidelines overview, Materials and Designing for macOS were consulted on 2026-12-09. The design decision to reserve optical effects for the functional layer follows the current Materials guidance. The spacing, colors, curves, icons, app controls and renderer selection are neinOS decisions. The fetched Apple article JSON files were identified by the following SHA-256 values:

| Reference | Fetched document SHA-256 |
| --- | --- |
| [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/) | `de6a53d6efc377425f26af1f5e8d1cac00cc4133e4df1e9c1faba03a737a1bd9` |
| [Materials](https://developer.apple.com/design/human-interface-guidelines/materials) | `597da170985715de4bd8446df12e3604595e634a790b5da0ce6673d2b2327ed5` |
| [Designing for macOS](https://developer.apple.com/design/human-interface-guidelines/designing-for-macos) | `a50b34aa3f6d0bb37d0f30870bae96c9832d7c654b126fabe17a4cd9830617e4` |

Research used Git objects at the pinned revisions and public article text. Installing these local skills consists of the three reviewed Markdown guides and their sources and review protocol. Only native neinOS code is used for application design and verification. [Native review protocol](NATIVE_REVIEW.md)
