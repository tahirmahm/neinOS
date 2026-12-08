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
- Call `refresh` on a blocking worker, with serialized access to the connection.
  Read `IndexReport` for files skipped, limits reached, and rows changed.
- Supported files end in `.txt`, `.md`, `.markdown`, `.rst`, `.org`, or
  `.text`. The scanner skips hidden paths, symlinks, mount crossings, hard-linked
  files and special files. It caps a refresh at 4,000 directory entries, 64 MiB
  of eligible document content and 256 KiB per document.
- Linux `openat2` and procfs are required. If filesystem containment is unavailable,
  document lookup returns no hits and the refresh report shows skipped roots.
- Search uses literal word matching with AND and returns up to 100 ranked hits.
  Embedding search is unavailable in this version.

Run `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, and
`cargo test --locked` from this directory.
