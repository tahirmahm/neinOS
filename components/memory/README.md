# neinOS Memory

`neinos-memory` indexes UTF-8 text documents in explicitly configured directories.
It persists an SQLite FTS5 index and ranks matching documents. Repeated refreshes
reuse unchanged documents and remove entries absent from the scan. A search
rechecks that the file is a readable, unchanged regular file in its configured
root before returning a stored snippet.

- Use a private per-user data directory for the database, since it contains the
  contents of indexed documents.
- Pass absolute roots chosen by the local user to `Memory::open`. Start with an
  empty root list by default. Opening with fewer roots removes the revoked
  documents from the index.
- Call `refresh_if_dirty` on a blocking worker before searches. It drains a
  nonblocking inotify queue, coalesces events into one reconciliation, reuses
  unchanged documents, and performs no directory scans on idle calls. Use
  `refresh` for explicit reconciliation. `watch_healthy` reports the status
  of coverage at the last scan. If Linux cannot install a watch, a configured
  root is missing, or the 512-watch budget is exhausted, manual refresh
  recovers unobserved directories after the underlying condition clears.
- Serialize access to the connection. `replace_roots` changes the scope and
  purges revoked database rows in one transaction on the live index. The old
  watch queue is discarded. Use one Memory instance per index database.
  Read `IndexReport` for files skipped, limits reached, and rows changed.
- Supported files end in `.txt`, `.md`, `.markdown`, `.rst`, `.org`, or
  `.text`. The scanner skips hidden paths, symlinks, mount crossings, hard-linked
  files and special files. It caps a refresh at 4,000 directory entries, 64 MiB
  of eligible document content and 256 KiB per document.
- Linux `openat2` and procfs are required. If filesystem containment is unavailable,
  document lookup returns no hits and the refresh report shows skipped roots.
- Full-text search uses literal word matching with AND and returns up to 100
  ranked hits. Each hit is revalidated against live file identity and permissions.

## Optional local semantic retrieval

Build a `SemanticProvider` with an operator-selected model and a numeric
loopback server address on a blocking worker. `semantic_search` calls the
OpenAI-compatible `/v1/embeddings` route. Connections use no proxy and follow
no redirects. Configure only a trusted, locally running embedding server.
That server receives the query and up to 1 KiB of text from each of sixteen
current authorized candidate documents, selected in root and path order.
Ranking uses cosine similarity. Each hit includes a content SHA-256 from the
whole document. Files are revalidated before the call and after the response.
Embeddings are generated on demand and are held in memory only. FTS5 remains
available without a provider. Candidate and document prefix bounds intentionally
limit semantic recall.

The real-provider test was run with llama.cpp b13077 and the
[MIT-licensed BGE small English v1.5 Q4 model](https://huggingface.co/CompendiumLabs/bge-small-en-v1.5-gguf/tree/d32f8c040ea3b516330eeb75b72bcc2d3a780ab7).
The model file `bge-small-en-v1.5-q4_k_m.gguf` has SHA-256
`363a0a4855dff6c653e06efe3209157debcf7f74e52d0d7c71e2747cd523043e`.

```sh
llama-server -m bge-small-en-v1.5-q4_k_m.gguf --host 127.0.0.1 --port 11435 \
  --embedding --alias bge-small --ctx-size 1024 --threads 2 --n-gpu-layers 0
```

With the local server running, execute the live test from this directory.

```sh
NEINOS_EMBEDDING_TEST_ADDRESS=127.0.0.1:11435 NEINOS_EMBEDDING_TEST_MODEL=bge-small \
  cargo test --locked --test index real_local_embedding_rank_and_revocation -- --ignored --nocapture
```

Run `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, and
`cargo test --locked` from this directory.
