# Local synthesis

The image installs these modules at `/usr/share/neinos-kern`. Complete adds one exact GGUF from the catalog to the neighboring `models/` directory. Searchlight uses it on first request. Core starts with synthesis disabled. In KERN Models, choose Download or Import, wait for byte-count and SHA-256 verification, then choose Use model. Disable stops an active generation and persists across logins. Saved programs execute independently of this process. A system image model can be disabled. User-installed models can also be removed.

The command-line equivalents are `python3 models.py status`, `install MODEL [--file FILE]`, `select MODEL`, `disable` and `remove MODEL`. Installation never changes the active model implicitly. Transfers use HTTPS, a pinned repository revision, a bounded download, atomic replacement and the published LFS SHA-256. The manager rechecks every byte before inference, hands the same open regular file to the child, and discards interrupted installations. The catalog records exact filenames, lengths, upstream and quantization revisions. The Apache-2.0 license from the Qwen authors accompanies it. The optional 4B entry requires an explicit installation, explicit selection and at least 6 GiB total RAM.

## Optional remote synthesis

KERN Models can save an HTTPS chat completions endpoint, its model name and an optional bearer token. Use a llama.cpp-compatible server that supports the GBNF `grammar` request parameter. Saving the profile is separate from selecting **Use remote provider**. When selected, generation sends the worksheet request and compiler instructions. Extensions also send the IDs, display labels and types of the existing fields and results. The stored input values, results, original request, Objective identity, project files and Sprint III credentials stay in the guest. The selected server receives the token as an Authorization header over certificate-verified TLS.

The endpoint must be the full HTTPS URL. Enter any credential in the token field. The transport connects directly, declines redirects and does not inherit system proxy settings. One remote generation has a 90-second total deadline, a 65,536-byte response limit, the same token cap and at most one repair after an invalid candidate. Network errors end the operation. KERN validates every returned program locally before preview. Cancel or Disable stops the local transport. A service that has already received a request controls its own processing and retention.

The user-owned profile at `~/.config/neinos-kern/remote-provider.json` is written atomically with mode 0600. The profile reader refuses directory and file symlinks, shared-writable paths and hard-linked credentials. Editing a selected profile disables it until the new destination is selected. **Forget provider** removes the saved endpoint and token. For the CLI use `python3 models.py configure-remote HTTPS_URL MODEL --with-token` for private token entry, then `select remote`. Omit `--with-token` for a server that requires no authorization header. `forget-remote` removes the profile. Status exposes only the endpoint and model name.

The remote transport tests use synthetic requests, mocked HTTPS responses and a loopback listener that stops during the TLS handshake. They verify selection, constrained requests, typed validation, credential handling, cancellation, deadline enforcement and response bounds. They make no claim about model accuracy or compatibility with a specific hosted provider.

## Execution

KERN launches the packaged Sprint III llama.cpp b13077 binary in its installed library directory. Each interactive synthesis holds a user-level lock, checks available memory, and uses one server slot on a fresh mode-0700 directory's Unix socket. It gives the CPU backend three threads, a 2048-token context and at most 768 generated tokens per attempt. It disables inference networking through offline mode and Unix-only listening. No tool or credential configuration is inherited. The backend runs at a lower scheduling priority. The Linux exec trampoline requests no new privileges and kills the model on parent death. The connection, startup, one repair attempt, and process lifetime are bounded. The server exits after the request so an idle Objective retains no model memory. The packaged Sprint III service remains separately managed.

The GBNF sampler permits a closed worksheet source format. Its formulas support arithmetic, equality, selection, text joining, minimum and maximum. The compiler parses expressions into syntax trees, walks only supported nodes, and emits canonical SIS v1 operations. Nested expressions create named intermediate outputs. A numeric literal becomes an inspectable numeric field. The model cannot define an executable function or name a host operation. The engine checks the complete graph, types and bounds. An extension emits only new field/output declarations, reuses named existing ports, and is checked against the saved program. The store revalidates the combined program before applying it to the specified revision. The application must preview model proposals. A well-typed formula may still fail the user's intended calculation.

## Reproducible evaluation

Run `PYTHONPATH=components/kern python3 -m unittest discover -s components/kern/tests` in the integrated tree. Run the independent behavioral trial in `components/verification/kern` on a writable guest. The model developer's supplementary corpus runs through the actual synthesis entry point. For example, from the repository root:

```sh
prlimit --as=4294967296 python3 components/kern/bench_models.py \
    --models /path/to/verified-models \
    --runtime /usr/lib/neinos/llama/llama-server \
    --candidate qwen3.5-2b --output /tmp/2b.json
```

The output includes prompt, validated SIS, initial and edited values, latency, call count, token count, runtime-reported buffer sizes and child VmHWM. The process address-space limit on an x86 host applies to each process separately. Only an actual 4 GiB ARM64 guest run captures OS competition and installed-image behavior. Keep the uploaded input disk and its child image identifiers with those results. The 4B catalog entry is a larger-machine option and has no acceptance benchmark here.

[Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc) · [Unsloth 2B quantization](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/tree/f6d5376be1edb4d416d56da11e5397a961aca8ae) · [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17) · [Unsloth 0.8B quantization](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/tree/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13077)

## Packaged compiler profiles

Image staging may set `synthesis_profile` in the root-owned `/usr/share/neinos-kern/release.json`. The loader accepts a regular file with safe permissions and a known profile. Older images without this field use `standard`. The choice applies to local synthesis and needs no first-boot settings change. All profiles use the same validated deterministic instruction set and saved Objective format.

| Profile | New worksheet source | Hard deadline | Stalled inference |
| --- | --- | ---: | --- |
| `adaptive` (current image default) | Named fields and formula objects, 64-token prefill batches | 1200 s | 300 s with no initial progress, then 150 s without further progress |
| `standard` | Named fields and formula objects | 360 s | Hard deadline |
| `compact` | Title, labeled primitive inputs and labeled formulas using positional variables | 360 s | Hard deadline |
| `tcg-evaluation` | Same compact source | 1200 s | 300 s with no initial progress, then 150 s without further progress |

The longer profile is for explicitly labeled internal emulation diagnostics. A success after the normal deadline measures functional behavior only. The first 360 seconds still bound GGUF verification and model startup has its own 90-second limit. The compiled extension format retains explicit identifiers for existing ports. Remote inference has its own 90-second deadline and its existing source format.

Both compact profiles request b13077 prompt-progress and token timing events. The client records increased prompt-token counts, predicted-token counts and content-chunk counts without recording streamed text. An unchanged counter or heartbeat does not extend the diagnostic inactivity budget. Numerical progress and final allocation/peak-memory summaries go to the launcher's stderr with the profile name. The program proceeds to preview only after completion, lowering and validation.

The pinned vocabulary tokenizer measured 93 compact system-instruction tokens versus 223 with the standard prompt. Five equivalent minified source programs fell from 76–106 to 27–49 tokens, with identical verified initial and edited results. Those are encoding lengths of known programs. Accuracy and time-to-preview require a fresh real-model run in the stated profile and guest. [Token counts](evidence/tcg-token-counts.json)


A separate internal `tcg-standard-evaluation` profile uses the original source grammar with the same 1,200-second diagnostic ceiling and inactivity checks. This allows experiments to distinguish encoding and validation failures from compute-time limits on emulated CPUs. The 360-second interactive profiles retain their original bounds.

The EC2 image selects `adaptive`. It uses the standard typed worksheet compiler, a 64-token prompt batch, a hard limit of 1200 seconds for the entire call and at most one validation repair. The initial local weight verification still uses the 360-second bound. Startup, time to first productive event (300 seconds) and subsequent idle intervals (150 seconds) remain bounded independently. Repeated server heartbeats do not count as progress. Searchlight exposes the actual attempt and measured progress and can cancel the local process. EC1's fixed 360-second trial reached its first 128-token prefill update after 282 seconds and emitted no result. The standard compiler with 2B passed 11/14 held-out x86 tasks including edits and exact labels. A targeted routing repair recovered one further task. Compact 2B passed 2/8 numerical checks in its matched cohort, and a named-call diagnostic passed 4/14 exact. The sealed EC2 four-core ARM64 userspace comparison subsequently measured all 14 cases from scratch. The 2B model produced 12 correct workspaces with exact labels and rejected the remaining two. The smaller model was faster but five of its validated programs gave wrong results. Its exact-label score was 6/14. Peak model RSS was 1,457,848 KiB for 2B and 724,520 KiB for 0.8B. [EC2 ARM64 evidence](../verification/kern/evidence/arm64-ec2-paired/) [Comparative evidence](evidence/compact-followup/README.md)
