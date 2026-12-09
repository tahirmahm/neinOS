# Formula compiler and linked reuse on the host

The independent team reran both pinned candidates with the bounded formula compiler at a7c7d2a. A fresh seed (7509243) generated new default values and edits after the model source was frozen. Each model saw the same user prompts. All three families were scored using the expected numeric value and requested input labels at two input states. The QA script independently computed both answers. The repository's earlier host results used a different prompt representation and seed.

| Prompt family | 0.8B outcome | 2B outcome, before and after edit |
| --- | --- | --- |
| Printing | Requested “Sheets” became “Shells”; proposed formula also added an extra factor of two | Correct, 443 → 883 |
| Reservoir | 0 instead of −7 | Correct, −7 → −14 |
| Diversion | Two invalid candidates | Correct, 31 → 23 |
| Total on this seed | 0 / 3 | 3 / 3 |
| Observed total latency range | 29.720–107.589 s | 45.529–73.668 s |
| Maximum child RSS observed | 723,616 KiB | 1,449,724 KiB |

The host was x86-64 Debian 13. Each trial used an empty private database, bundled catalog GGUF, the real x86 b13077 runtime at its installed path, a separate process and a loopback-only network namespace. The source path, invocation and grading logic are documented in the [verification guide](../../README.md). The snapshot's synthesis.py SHA-256 was `e7ddccb9475da5e3de79ba0044a8dbd6dc8a8aa2521067368393c1e5b8712351`; engine.py was `63c10d8ebac4e95cd37b378e55ae463a2a8f793cd1cc216427190a42c899dca4`, and store.py was `e9117d6f061f8ef741effb066ae1b2fe9459d25e2325220619ec803f10401ddd`. ARM emulation and concurrent work competed for the host's four-CPU quota. The timing ranges reflect this load. The RSS column is the highest resident memory of an individual reaped child in any trial. Results concern this finite sample and machine. [0.8B raw results](qwen-0.8b/) · [2B raw results](qwen-2b/)

## New task using saved capabilities

The 2B model separately synthesized a thesis reading planner and an exhibition print estimator. The first correctly produced 140 weekly pages from five days × 28 pages/day. The second generated the correct multiplication but initialized the requested price of 7 as 0. **Automatic acquisition failed.** The verification process saved the exact two candidate programs and failure before any intervention. [Original requests and proposals](transfer/acquired.json)

For an operator-assisted trial the tester disabled the real model manager, then corrected only the already-editable price field to the specified 7. A new task linked the reading plan's weekly page output directly into the exhibition budget's sheets input. The deterministic calculation produced 980. Changing only Days to 8 produced 1,568 in the composite without changing either source Objective's revision. The source capability IDs/versions, port dependency, computation traces and correction are included. These were Store API interactions. [Explicit correction](transfer/operator-inputs.json) · [Linked result and provenance](transfer/reused.json)

## Desktop review

A reviewer outside the implementation teams opened all ten founder PNGs and verified every SHA-256 in the original manifest. The four live labwc/Pixman scenes on Debian x86-64 measured 1440×900. The private comparison sheet pairs the complete original frames with complete native frames, preserving each image's aspect ratio. The paired source/capture names, sizes and digest values are retained separately. The comparison generator accepts the private reference directory and the actual native captures. [Frame manifest](desktop-pairs.json) · [Comparison tool](../../compare_frames.py)

- The idle desktop uses the supplied monochrome landscape and seven centered dock items. The native tray spans about 43% of screen width against 47% in original 07. The larger black central glyph and consistent folder glyphs now read clearly. The permanently opaque top strip remains visibly flatter than the reference.
- The Searchlight panel in native scene 08 is about 53.5% of screen width, matching the original. Its top sits at about 21.4% of screen height versus 15.8% in the reference. All three row captions remain visible. Background detail still passes sharply through the lighter surfaces.
- The Control Centre stays in the upper-right while Files is active. It exposes four quick controls and a working guest-style virtual audio slider in this host trial. The native Files view retains Thunar's conventional menu/toolbar, sparse sidebar and square lower frame corners. Original 10 has a large frosted navigation sidebar, preview-style content and rounded chrome at all corners.
- A per-pixel check of independent-background captures at (1140,99) yielded RGB (245,245,247) on white and (207,207,209) on black in the alpha mode. Both Solid captures yielded (244,244,246). This confirms background response in alpha mode. It provides no measurement of spatial displacement or blur. 
- Native x86 host Settings preview at 150% showed reachable Keep/Revert, with the Revert interaction captured in the test log. A separate 2560×1600 2× frame exists. A physical M1, a packaged ARM64 Settings rollback and founder visual approval each require their own observation.

The reviewer also loaded the native Searchlight entry under Debian Qt 6.8.2, PySide6 6.8.2.1 and qt6-svg-plugins 6.8.2-3, tested the Create route at 100%, 150% and 200% in a 1280×800 offscreen framebuffer, and confirmed SVG decoding. The independently invoked draft-review fixture showed an expected-result mismatch, left an unapproved trial unsaved, then verified explicit save, reviewed patch, retained values and rollback. This particular regression uses a declared synthesis fixture. The real model measurements above are separate.

## Model redistribution and integrity

The tester independently retrieved the four pinned publisher and quantizer repository records. All declare Apache-2.0. Both original model LICENSE files matched the shipped Qwen license byte for byte. Neither candidate repository nor either base repository listed a NOTICE file. The two local GGUF byte counts and SHA-256 values matched the corresponding pinned LFS objects. The ARM64 llama.cpp b13077 archive matched GitHub's published release digest. Its included MIT license was byte-identical to the pinned source license. Redistribution preserves the applicable licenses and notices. [Publisher and quantizer revisions, measurements and source URLs](supply-chain.json)
