//! Linux scoped file indexing and SQLite full-text retrieval.

mod semantic;
mod watch;

pub use semantic::{SemanticHit, SemanticProvider};

use watch::WatchSet;

use rusqlite::{params, Connection};
use serde::Serialize;
use std::collections::{BTreeMap, VecDeque};
use std::ffi::CString;
use std::fs::{self, File, Metadata};
use std::io::{self, Read};
use std::os::fd::{AsRawFd, FromRawFd, RawFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::{Component, Path, PathBuf};

const MAX_ROOTS: usize = 32;
const MAX_ENTRIES: usize = 4_000;
const MAX_DEPTH: usize = 32;
const MAX_FILE_BYTES: usize = 256 * 1024;
const MAX_INDEX_BYTES: usize = 64 * 1024 * 1024;
const MAX_QUERY_BYTES: usize = 512;
const MAX_QUERY_TERMS: usize = 32;
const MAX_RESULTS: usize = 100;

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("invalid index configuration or search query: {0}")]
    Invalid(&'static str),
    #[error("filesystem error: {0}")]
    Io(#[from] io::Error),
    #[error("index database error: {0}")]
    Database(#[from] rusqlite::Error),
    #[error("local embedding request failed: {0}")]
    Embedding(&'static str),
}

#[derive(Debug, Serialize)]
pub struct Hit {
    pub path: String,
    pub snippet: String,
}

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
pub struct IndexReport {
    pub indexed: usize,
    pub unchanged: usize,
    pub removed: usize,
    pub skipped: usize,
    pub truncated: bool,
}

pub struct Memory {
    database: Connection,
    roots: Vec<PathBuf>,
    watches: Option<WatchSet>,
    needs_refresh: bool,
}

impl Memory {
    /// Open an index database in the application's private state directory.
    /// Each configured root must be an absolute UTF-8 path without symlinks.
    pub fn open(database: impl AsRef<Path>, roots: &[PathBuf]) -> Result<Self, Error> {
        let normalized = normalize_roots(roots)?;

        let database = Connection::open(database)?;
        database.execute_batch(
            "PRAGMA secure_delete = ON;
             CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(
                 root UNINDEXED, path UNINDEXED, stamp UNINDEXED, body
             );
             INSERT INTO docs(docs, rank) VALUES ('secure-delete', 1);
             CREATE TEMP TABLE scope(root TEXT PRIMARY KEY) WITHOUT ROWID;
             CREATE TEMP TABLE seen(id INTEGER PRIMARY KEY);",
        )?;
        for root in &normalized {
            database.execute("INSERT INTO scope(root) VALUES (?1)", [root.to_str()])?;
        }
        database.execute(
            "DELETE FROM docs WHERE root NOT IN (SELECT root FROM scope)",
            [],
        )?;

        Ok(Self {
            database,
            roots: normalized,
            watches: None,
            needs_refresh: true,
        })
    }

    /// Atomically replace the authorized roots and purge content outside them.
    /// Drop any pending events for the previous scope. This instance stays in
    /// control of all queries before and after the change.
    pub fn replace_roots(&mut self, roots: &[PathBuf]) -> Result<(), Error> {
        let normalized = normalize_roots(roots)?;
        let transaction = self.database.transaction()?;
        transaction.execute("DELETE FROM scope", [])?;
        for root in &normalized {
            transaction.execute("INSERT INTO scope(root) VALUES (?1)", [root.to_str()])?;
        }
        transaction.execute(
            "DELETE FROM docs WHERE root NOT IN (SELECT root FROM scope)",
            [],
        )?;
        transaction.commit()?;
        self.roots = normalized;
        self.watches = None;
        self.needs_refresh = true;
        Ok(())
    }

    /// Reconcile after filesystem events. An idle call does one nonblocking
    /// queue check and does not walk the filesystem. Call from a blocking worker
    /// before queries. Explicitly call [Self::refresh] for manual reconciliation
    /// when a configured root was missing or watches cannot cover the scope.
    pub fn refresh_if_dirty(&mut self) -> Result<Option<IndexReport>, Error> {
        let dirty = self.needs_refresh
            || self
                .watches
                .as_mut()
                .is_some_and(|watches| match watches.drain() {
                    Ok(dirty) => dirty,
                    Err(_) => {
                        watches.incomplete();
                        true
                    }
                });
        if dirty {
            return self.refresh().map(Some);
        }
        Ok(None)
    }

    /// Whether all discovered directories have active watch coverage.
    pub fn watch_healthy(&self) -> bool {
        !self.needs_refresh
            && (self.roots.is_empty() || self.watches.as_ref().is_some_and(WatchSet::healthy))
    }

    /// Update the index transactionally and discard entries absent from the scan.
    pub fn refresh(&mut self) -> Result<IndexReport, Error> {
        self.needs_refresh = true;
        let mut watches = WatchSet::new().ok();
        let transaction = self.database.transaction()?;
        transaction.execute("DELETE FROM seen", [])?;
        let mut report = IndexReport::default();
        let mut entries = 0;
        let mut bytes = 0;
        let previous = {
            let mut statement = transaction.prepare("SELECT rowid, root, path, stamp FROM docs")?;
            let rows = statement.query_map([], |row| {
                Ok((
                    row.get::<_, i64>(0)?,
                    row.get::<_, String>(1)?,
                    row.get::<_, String>(2)?,
                    row.get::<_, String>(3)?,
                ))
            })?;
            let mut previous = BTreeMap::<String, BTreeMap<String, (i64, String)>>::new();
            for row in rows {
                let (id, root, path, stamp) = row?;
                previous.entry(root).or_default().insert(path, (id, stamp));
            }
            previous
        };

        'roots: for root in &self.roots {
            let root_name = root.to_str().expect("validated index root");
            let Ok(root) = open_root(root) else {
                if let Some(watches) = &mut watches {
                    watches.incomplete();
                }
                report.skipped += 1;
                continue;
            };
            let mut directories = VecDeque::from([(PathBuf::new(), 0)]);
            while let Some((directory, depth)) = directories.pop_front() {
                let Ok(directory_fd) = open_beneath(&root, &directory) else {
                    if let Some(watches) = &mut watches {
                        watches.incomplete();
                    }
                    report.skipped += 1;
                    continue;
                };
                if let Some(watches) = &mut watches {
                    watches.add(&directory_fd);
                }
                let Ok(children) = fs::read_dir(proc_path(&directory_fd)) else {
                    if let Some(watches) = &mut watches {
                        watches.incomplete();
                    }
                    report.skipped += 1;
                    continue;
                };
                for child in children {
                    if entries == MAX_ENTRIES {
                        report.truncated = true;
                        break 'roots;
                    }
                    entries += 1;
                    let Ok(child) = child else {
                        report.skipped += 1;
                        continue;
                    };
                    let name = child.file_name();
                    if name.as_bytes().starts_with(b".") {
                        continue;
                    }
                    let relative = directory.join(name);
                    let Some(relative_name) = relative.to_str() else {
                        report.skipped += 1;
                        continue;
                    };
                    let Ok(fd) = open_beneath(&root, &relative) else {
                        report.skipped += 1;
                        continue;
                    };
                    let Ok(metadata) = fd.metadata() else {
                        report.skipped += 1;
                        continue;
                    };

                    if metadata.is_dir() {
                        if depth < MAX_DEPTH {
                            directories.push_back((relative, depth + 1));
                        } else {
                            report.truncated = true;
                        }
                        continue;
                    }
                    if !indexable(&relative, &metadata) {
                        continue;
                    }
                    let file_bytes = metadata.len() as usize;
                    if bytes + file_bytes > MAX_INDEX_BYTES {
                        report.truncated = true;
                        break 'roots;
                    }
                    bytes += file_bytes;
                    let stamp = fingerprint(&metadata);
                    let cached = previous
                        .get(root_name)
                        .and_then(|files| files.get(relative_name));
                    let id = match cached {
                        Some((id, cached_stamp)) if *cached_stamp == stamp => {
                            // Reopen for reading to check current permissions even when unchanged.
                            if File::open(proc_path(&fd)).is_err() {
                                report.skipped += 1;
                                continue;
                            }
                            report.unchanged += 1;
                            *id
                        }
                        _ => {
                            let Ok(body) = read_document(&fd, &stamp) else {
                                report.skipped += 1;
                                continue;
                            };
                            // The old row is removed at the end if this path changed.
                            transaction.execute(
                                "INSERT INTO docs(root, path, stamp, body) VALUES (?1, ?2, ?3, ?4)",
                                params![root_name, relative_name, stamp, body],
                            )?;
                            report.indexed += 1;
                            transaction.last_insert_rowid()
                        }
                    };
                    transaction.execute("INSERT INTO seen(id) VALUES (?1)", [id])?;
                }
            }
        }

        report.removed = transaction.execute(
            "DELETE FROM docs WHERE rowid NOT IN (SELECT id FROM seen)",
            [],
        )?;
        transaction.commit()?;
        if report.truncated {
            if let Some(watches) = &mut watches {
                watches.incomplete();
            }
        }
        self.watches = watches;
        self.needs_refresh = false;
        Ok(report)
    }

    /// Search terms are interpreted as words joined with AND. Check current file
    /// identity and permissions before returning any persisted snippet.
    pub fn search(&self, query: &str, limit: usize) -> Result<Vec<Hit>, Error> {
        if query.len() > MAX_QUERY_BYTES || !(1..=MAX_RESULTS).contains(&limit) {
            return Err(Error::Invalid("query or limit is out of bounds"));
        }
        let terms: Vec<_> = query
            .split(|c: char| !c.is_alphanumeric())
            .filter(|term| !term.is_empty())
            .collect();
        if terms.is_empty() || terms.len() > MAX_QUERY_TERMS {
            return Err(Error::Invalid("expected between 1 and 32 search terms"));
        }
        let expression = terms
            .into_iter()
            .map(|term| format!("\"{term}\""))
            .collect::<Vec<_>>()
            .join(" AND ");

        let roots: BTreeMap<_, _> = self
            .roots
            .iter()
            .filter_map(|path| Some((path.to_str()?, open_root(path).ok()?)))
            .collect();

        let mut statement = self.database.prepare(
            "SELECT root, path, stamp, snippet(docs, 3, '', '', '…', 20)
             FROM docs WHERE docs MATCH ?1 AND root IN (SELECT root FROM scope)
             ORDER BY rank, path",
        )?;
        let mut rows = statement.query([expression])?;
        let mut hits = Vec::with_capacity(limit);
        while let Some(row) = rows.next()? {
            let root: String = row.get(0)?;
            let relative: String = row.get(1)?;
            let stamp: String = row.get(2)?;
            let Some(root_fd) = roots.get(root.as_str()) else {
                continue;
            };
            let Ok(fd) = open_beneath(root_fd, Path::new(&relative)) else {
                continue;
            };
            let Ok(metadata) = fd.metadata() else {
                continue;
            };
            if !metadata.is_file()
                || fingerprint(&metadata) != stamp
                || File::open(proc_path(&fd)).is_err()
            {
                continue;
            }
            let snippet: String = row.get(3)?;
            hits.push(Hit {
                path: Path::new(&root).join(relative).display().to_string(),
                snippet: snippet.chars().take(240).collect(),
            });
            if hits.len() == limit {
                break;
            }
        }
        Ok(hits)
    }
}

fn normalize_roots(roots: &[PathBuf]) -> Result<Vec<PathBuf>, Error> {
    if roots.len() > MAX_ROOTS {
        return Err(Error::Invalid("too many index roots"));
    }

    let mut normalized = Vec::new();
    for path in roots {
        let path: PathBuf = path.components().collect();
        if !path.is_absolute()
            || path.to_str().is_none()
            || path.components().any(|part| part == Component::ParentDir)
        {
            return Err(Error::Invalid("expected an absolute UTF-8 index root"));
        }
        if !normalized.contains(&path) {
            normalized.push(path);
        }
    }
    Ok(normalized)
}

fn indexable(path: &Path, metadata: &Metadata) -> bool {
    metadata.is_file()
        && metadata.nlink() == 1
        && metadata.len() <= MAX_FILE_BYTES as u64
        && matches!(
            path.extension().and_then(|extension| extension.to_str()),
            Some("txt" | "md" | "markdown" | "rst" | "org" | "text")
        )
}

fn fingerprint(metadata: &Metadata) -> String {
    format!(
        "{}:{}:{}:{}:{}:{}:{}:{}",
        metadata.dev(),
        metadata.ino(),
        metadata.len(),
        metadata.nlink(),
        metadata.mtime(),
        metadata.mtime_nsec(),
        metadata.ctime(),
        metadata.ctime_nsec()
    )
}

fn read_document(fd: &File, stamp: &str) -> io::Result<String> {
    let file = File::open(proc_path(fd))?;
    let mut body = String::new();
    (&file)
        .take((MAX_FILE_BYTES + 1) as u64)
        .read_to_string(&mut body)?;
    if body.len() > MAX_FILE_BYTES || fingerprint(&file.metadata()?) != stamp {
        return Err(io::Error::other("document changed during scan"));
    }
    Ok(body)
}

fn proc_path(fd: &File) -> PathBuf {
    PathBuf::from(format!("/proc/self/fd/{}", fd.as_raw_fd()))
}

// openat2 guarantees the kernel resolves every path component under the chosen
// root, without symlink, magic-link or mount escapes. Failure is fail closed.
const NO_XDEV: u64 = 0x01;
const NO_MAGICLINKS: u64 = 0x02;
const NO_SYMLINKS: u64 = 0x04;
const BENEATH: u64 = 0x08;

fn open_root(path: &Path) -> io::Result<File> {
    open_path(
        libc::AT_FDCWD,
        path,
        libc::O_DIRECTORY,
        NO_SYMLINKS | NO_MAGICLINKS,
    )
}

fn open_beneath(root: &File, path: &Path) -> io::Result<File> {
    let relative = if path.as_os_str().is_empty() {
        Path::new(".")
    } else {
        path
    };
    open_path(
        root.as_raw_fd(),
        relative,
        0,
        NO_XDEV | NO_MAGICLINKS | NO_SYMLINKS | BENEATH,
    )
}

fn open_path(dir: RawFd, path: &Path, flags: i32, resolve: u64) -> io::Result<File> {
    #[repr(C)]
    struct OpenHow {
        flags: u64,
        mode: u64,
        resolve: u64,
    }

    let path = CString::new(path.as_os_str().as_bytes())
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidInput, error))?;
    let how = OpenHow {
        flags: (flags | libc::O_PATH | libc::O_CLOEXEC) as u64,
        mode: 0,
        resolve,
    };
    // SAFETY: path is a NUL-terminated C string and how matches the Linux ABI.
    let fd = unsafe {
        libc::syscall(
            libc::SYS_openat2,
            dir,
            path.as_ptr(),
            &how,
            std::mem::size_of::<OpenHow>(),
        )
    };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: a successful openat2 returns a new owned file descriptor.
    Ok(unsafe { File::from_raw_fd(fd as RawFd) })
}
