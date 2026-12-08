# neinOS Mind

Mind handles explicit text inference. Core dispatches deterministic capabilities
directly and sends an `inference.ask` request to Mind only when a caller
explicitly selects inference. Responses are plain text. Mind has no tool
registry, conversation store or fallback route.

## Configuration

`NEINOS_INFERENCE_MODE` selects `disabled` (default), `local` or `cloud`.
Apply settings to the daemon process or to the standalone inference example.

- **Local** uses the OpenAI-compatible chat-completions API on IPv4 loopback at
  port 11434. Set `NEINOS_MODEL` to an installed model or server alias. An
  independently installed Ollama or llama.cpp server can serve this endpoint.
  The example below binds llama.cpp to loopback and uses CPU inference.
- **Cloud** sends each explicit inference prompt to the configured endpoint.
  Set `NEINOS_MODEL`, `NEINOS_MODEL_ENDPOINT` (the full HTTPS chat-completions
  URL) and `NEINOS_MODEL_TOKEN` (the bearer credential). Supply credentials
  through the daemon environment without writing them to source or shell
  history. Endpoint credentials, query strings, proxies and redirects are
  rejected or disabled. Cloud providers may retain submitted prompts.

Both modes limit prompts to 16 KiB, generated tokens to 512, response bodies
to 128 KiB and returned text to 8 KiB. Connection timeout is five seconds and
the provider request has a 90-second overall timeout.

## Verification

Run the following from this component directory.

```sh
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
```

For a real local smoke test, obtain llama.cpp and a compatible instruct model.
The x86-64 host verification used llama.cpp build b13077 and the
SmolLM2-135M-Instruct Q4_K_M GGUF at revision
`09816acd5d99df7be770d85ea30822623dab342c`. Both downloads were verified
against their published SHA-256 values before use. They are test dependencies
and are external to this crate.

- [llama.cpp b13077](https://github.com/ggml-org/llama.cpp/releases/tag/b13077)
- [Pinned GGUF revision](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/tree/09816acd5d99df7be770d85ea30822623dab342c)

```sh
llama-server --host 127.0.0.1 --port 11434 --model smollm2.gguf \
  --alias smollm2 --ctx-size 1024 --threads 2 --n-gpu-layers 0
```

From a separate terminal:

```sh
NEINOS_INFERENCE_MODE=local NEINOS_MODEL=smollm2 cargo run --locked \
  --example ask -- 'Answer with only one word. What is the capital of France?'
```

## Structured local requests

An embedded broker can call `Router::ask_local_json` for JSON-object mode
or `Router::ask_local_schema` for an OpenAI-compatible response schema. Use
`is_local()` to check availability before collecting private context. The
structured APIs send inputs only to the configured IPv4 loopback endpoint,
even if the ordinary text router is configured for cloud. Structured calls use
bounded non-streaming generation, temperature zero, and no provider tools.

llama.cpp and Ollama can each be configured to expose their OpenAI-compatible
chat API on this endpoint. Format support varies by provider. An incompatible,
unavailable, malformed or oversized response produces an error. Models are
installed separately. The user must control the loopback server and its
configuration. Cancelling by dropping the request future stops the client
request. The server controls whether it promptly stops generation.

The schema describes proposals. The caller must parse and authorize every
action independently. Mind has no document broker, tool credentials or write
access.
