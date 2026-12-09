# Independent staged host trial

A reviewer outside the Searchlight, synthesis and runtime implementation teams issued the same three new worksheet requests to both catalog candidates. Seed 4305811 was chosen after freezing the inference prompt. Each JSON file contains the prompt, program when returned, outcome, timing and maximum resident memory of a child process. The oracle checks labels requested by the user, editable defaults, a calculated value, then changed inputs. Both two-step calculation failures below yielded numerically wrong results even before the edits.

| Family | Qwen3.5 0.8B Q4_K_M | Qwen3.5 2B Q4_K_M |
| --- | --- | --- |
| Printing | 200 instead of 176; 6.031 s | 200 instead of 176; 10.112 s |
| Reservoir | Missing requested inputs; 8.950 s | 8 instead of −16; 9.666 s |
| Diversion | Correct for both branches, 8 → 33; 11.683 s | Two invalid candidates; 26.805 s |
| Correct across both states | 1 of 3 | 0 of 3 |
| Maximum child RSS observed in the three runs | 717,556 KiB | 1,449,596 KiB |

These runs used Debian 13 x86-64 on a four-CPU-quota Cloud host. The separately launched processes used one freshly opened database per trial, the same b13077 x86 CPU runtime, prompt, context, retry budgets and seed. The two GGUFs were individually verified by the production model manager. Bubblewrap mounted the staged files at their installed paths, exposed only loopback in a new network namespace and gave each model a separate private HOME. Other cloud builds were running concurrently, and the 0.8B diversion trial overlapped an independent GUI trial. Latencies describe observed elapsed time on this host. The sample is too small to establish broader synthesis accuracy or to select a 4 GiB ARM64 default.

The two models used their manifest filenames, byte lengths and SHA-256 digests. The exact x64 llama.cpp archive had SHA-256 `51ed6dd1371e96aaa678a8ed68cb182c30ff3ad26484110b75b21b1defe40033`, revision `9b2d8001a3c9a1451e5de7cc480833801b8f4b82`. The common frozen synthesis.py SHA-256 was `9efc38e2794201023bbdfa8c43065192dc3f968912bc6e7d56de7f3ea137da7b`. UI was 8eaa58e, execution 38b86d3 and worker 2e3f4a7. Later component revisions require separate tests.

## Actual native interaction

The 0.8B diversion request also ran through the Qt 6.10.2 offscreen Searchlight entry. The reviewer used Qt mouse and keyboard events on the real controls, with a new HOME, a bundled verified GGUF and no model configuration. Searchlight rendered 8 in 6.116 s on this trial. The first process ended, the real model manager persisted `disabled` and a new GUI process opened the saved Objective. The switch and two number fields were edited, and Apply rendered 33 at revision 2 on the same ID. [Generation](generate.json) · [Generated native window](generated.png) · [Persisted edit](edit.json) · [Edited native window](updated.png)

A separate native printing request produced the wrong result. The application displayed executable fields and a visible value of 200. The independent arithmetic oracle expected 176. This is a semantic failure even though the graph passed syntax and type validation. [Native failure capture](printing-wrong.png)

These commands run in the staged x86 installation with the preparation above. Each evidence directory and API trial database must be new.

```sh
python3 acceptance.py api --runtime /usr/share/neinos-kern --seed 4305811 \
    --family printing --state printing.db --evidence printing.json
python3 native_trial.py generate --evidence gui-initial --seed 4305811 --family diversion
python3 /usr/share/neinos-kern/models.py disable
python3 native_trial.py edit --evidence gui-reopened --generated gui-initial/generate.json
```

The host desktop process restart does not exercise cold UEFI boot, packaged ARM64 input handling or Apple Silicon. The guest protocol records those observations separately.

## Searchlight review

I verified the founder archive in my own verification worktree using `sha256sum -c SHA256SUMS`, opened all ten PNGs at the manifest dimensions, and read the complete master directive. The search reference was `08-desktop-searchlight.png`, SHA-256 `2149ee86e82058f0accf3be289b9c07deb16c3dd0ab1bb4cb9653673427ec584`. At an equivalent panel width of 680 px its input begins approximately 70 px below the panel top.

The first offscreen native capture placed the input at y137 and overlaid lower row descriptions with dividers. After correction the input began at y70, three evenly spaced rows kept their descriptions visible and the Create route opened using a real pointer event. The self-contained window captures establish layout. Live optical blur requires a compositor-backed moving scene, and full-screen fit requires a native 16:10 desktop capture. [First frame](searchlight-before.png) · [Corrected frame](searchlight.png)
