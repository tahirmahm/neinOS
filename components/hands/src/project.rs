//! Descriptor-bound, bounded text access within a private Linux project root.

use rustix::fs::{
    fstat, fsync, linkat, open, openat2, AtFlags, Dir, FileType, Mode, OFlags, ResolveFlags, Stat,
    CWD,
};
use rustix::io::Errno;
use rustix::process::geteuid;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::fmt;
use std::fs::File;
use std::io::{self, Read, Write};
use std::os::fd::{AsRawFd, OwnedFd};
use std::path::Path;

pub const MAX_TEXT_BYTES: usize = 256 * 1024;
const MAX_LISTED_BYTES: usize = 4 * 1024 * 1024;
const MAX_ENTRIES: usize = 4096;
const MAX_DOCUMENTS: usize = 256;
const MAX_DEPTH: usize = 8;
const MAX_PATH_BYTES: usize = 1024;

#[derive(Debug)]
pub enum ProjectError {
    InvalidPath,
    Denied,
    Missing,
    Unsupported,
    Limit,
    Conflict,
    Changed,
    Io(io::Error),
    /// The new path was published, but durability could not be confirmed.
    CommitUncertain(io::Error),
}

impl fmt::Display for ProjectError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::InvalidPath => "invalid relative project path",
            Self::Denied => "project access denied",
            Self::Missing => "project path not found",
            Self::Unsupported => "unsupported project file or filesystem",
            Self::Limit => "project operation exceeds limits",
            Self::Conflict => "output already exists",
            Self::Changed => "project path or content changed",
            Self::Io(_) => "project I/O failed",
            Self::CommitUncertain(_) => "output published but durability could not be confirmed",
        })
    }
}

impl std::error::Error for ProjectError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Io(error) | Self::CommitUncertain(error) => Some(error),
            _ => None,
        }
    }
}

impl From<io::Error> for ProjectError {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}

impl From<Errno> for ProjectError {
    fn from(error: Errno) -> Self {
        match error {
            Errno::NOENT => Self::Missing,
            Errno::LOOP | Errno::XDEV | Errno::PERM | Errno::ACCESS => Self::Denied,
            Errno::NOSYS | Errno::OPNOTSUPP | Errno::NODEV | Errno::ISDIR => Self::Unsupported,
            Errno::NOTDIR | Errno::NAMETOOLONG | Errno::INVAL => Self::InvalidPath,
            Errno::EXIST => Self::Conflict,
            Errno::AGAIN | Errno::STALE => Self::Changed,
            _ => Self::Io(error.into()),
        }
    }
}

#[derive(Debug)]
pub struct Snapshot {
    pub text: String,
    /// Lowercase hex SHA-256 of the UTF-8 bytes.
    pub version: String,
}

#[derive(Debug, Serialize)]
pub struct Receipt {
    pub path: String,
    pub version: String,
    pub bytes: usize,
}

pub struct ProjectRoot {
    root: OwnedFd,
    uid: u32,
}

impl ProjectRoot {
    /// Open an operator-configured absolute directory with no symlink component.
    /// The directory must be owned by this process and private to that user.
    pub fn open(path: &Path) -> Result<Self, ProjectError> {
        if !path.is_absolute() {
            return Err(ProjectError::InvalidPath);
        }
        let root = openat2(
            CWD,
            path,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::CLOEXEC,
            Mode::empty(),
            ResolveFlags::NO_SYMLINKS | ResolveFlags::NO_MAGICLINKS,
        )?;
        let uid = geteuid().as_raw();
        let stat = fstat(&root)?;
        if stat.st_uid != uid || stat.st_mode & 0o077 != 0 {
            return Err(ProjectError::Denied);
        }
        Ok(Self { root, uid })
    }

    /// List validated UTF-8 documents with common text filename extensions.
    /// The walk is bounded and fails if a budget is exhausted.
    pub fn list_text(&self) -> Result<Vec<String>, ProjectError> {
        let mut budget = ListBudget::default();
        self.visit(".", 0, &mut budget)?;
        budget.documents.sort_unstable();
        Ok(budget.documents)
    }

    /// Capture one stable UTF-8 document and its content version.
    pub fn read_text(&self, path: &str) -> Result<Snapshot, ProjectError> {
        validate_text_path(path)?;
        self.parent(path)?;
        let object = self.resolve(path, OFlags::PATH)?;
        let before = fstat(&object)?;
        self.require_text_file(&before)?;

        // This kernel-controlled link refers to the verified held descriptor,
        // never to project data chosen by the caller.
        let mut file = File::from(open(
            proc_fd(&object),
            OFlags::RDONLY | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )?);
        if !same_version(&before, &fstat(&file)?) {
            return Err(ProjectError::Changed);
        }
        let mut bytes = Vec::new();
        (&mut file)
            .take((MAX_TEXT_BYTES + 1) as u64)
            .read_to_end(&mut bytes)?;
        if bytes.len() > MAX_TEXT_BYTES {
            return Err(ProjectError::Limit);
        }
        self.parent(path)?;
        let current = self.resolve(path, OFlags::PATH)?;
        if !same_version(&before, &fstat(&file)?) || !same_version(&before, &fstat(&current)?) {
            return Err(ProjectError::Changed);
        }
        let text = String::from_utf8(bytes).map_err(|_| ProjectError::Unsupported)?;
        if !is_text(&text) {
            return Err(ProjectError::Unsupported);
        }
        Ok(Snapshot {
            version: version(text.as_bytes()),
            text,
        })
    }

    /// Publish an artifact without overwriting an existing destination.
    /// The target's directory must already exist and support Linux O_TMPFILE.
    pub fn create_text(&self, path: &str, text: &str) -> Result<Receipt, ProjectError> {
        self.create_text_checked(path, text, || Ok(()))
    }

    /// Check caller-owned publication conditions after syncing the anonymous
    /// output and revalidating its parent, immediately before linking the file.
    /// A rejected check leaves no output name. Source validation and directory
    /// ancestry are not atomic with the link against uncoordinated writers.
    pub fn create_text_checked(
        &self,
        path: &str,
        text: &str,
        before_publish: impl FnOnce() -> Result<(), ProjectError>,
    ) -> Result<Receipt, ProjectError> {
        validate_text_path(path)?;
        if text.len() > MAX_TEXT_BYTES {
            return Err(ProjectError::Limit);
        }
        if !is_text(text) {
            return Err(ProjectError::Unsupported);
        }
        let (parent, name) = self.parent(path)?;
        let mut file = File::from(openat2(
            &parent,
            ".",
            OFlags::TMPFILE | OFlags::WRONLY | OFlags::CLOEXEC,
            Mode::RUSR | Mode::WUSR,
            resolve_flags(),
        )?);
        file.write_all(text.as_bytes())?;
        file.sync_all()?;

        let (current_parent, _) = self.parent(path)?;
        if !same_object(&fstat(&parent)?, &fstat(&current_parent)?) {
            return Err(ProjectError::Changed);
        }

        before_publish()?;

        // linkat on an O_TMPFILE is the atomic create-new operation. The
        // procfs descriptor form works for an ordinary unprivileged user.
        linkat(CWD, proc_fd(&file), &parent, name, AtFlags::SYMLINK_FOLLOW)?;
        fsync(&parent).map_err(|error| ProjectError::CommitUncertain(error.into()))?;
        Ok(Receipt {
            path: path.to_owned(),
            version: version(text.as_bytes()),
            bytes: text.len(),
        })
    }

    fn require_text_file(&self, stat: &Stat) -> Result<(), ProjectError> {
        if FileType::from_raw_mode(stat.st_mode) != FileType::RegularFile {
            return Err(ProjectError::Unsupported);
        }
        if stat.st_uid != self.uid || stat.st_nlink != 1 || stat.st_mode & 0o022 != 0 {
            return Err(ProjectError::Denied);
        }
        if stat.st_size < 0 || stat.st_size as u64 > MAX_TEXT_BYTES as u64 {
            return Err(ProjectError::Limit);
        }
        Ok(())
    }

    fn resolve(&self, path: &str, flags: OFlags) -> Result<OwnedFd, ProjectError> {
        Ok(openat2(
            &self.root,
            path,
            flags | OFlags::CLOEXEC,
            Mode::empty(),
            resolve_flags(),
        )?)
    }

    fn directory(&self, path: &str) -> Result<OwnedFd, ProjectError> {
        let directory =
            self.resolve(path, OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NONBLOCK)?;
        let stat = fstat(&directory)?;
        let disallowed_mode = if path == "." { 0o077 } else { 0o022 };
        if stat.st_uid != self.uid || stat.st_mode & disallowed_mode != 0 {
            return Err(ProjectError::Denied);
        }
        Ok(directory)
    }

    /// Validate each ancestor and return the current parent descriptor.
    fn parent<'a>(&self, path: &'a str) -> Result<(OwnedFd, &'a str), ProjectError> {
        let root = self.directory(".")?;
        let Some((parent, name)) = path.rsplit_once('/') else {
            return Ok((root, path));
        };
        for (index, _) in parent.match_indices('/') {
            self.directory(&parent[..index])?;
        }
        Ok((self.directory(parent)?, name))
    }

    fn visit(
        &self,
        directory: &str,
        depth: usize,
        budget: &mut ListBudget,
    ) -> Result<(), ProjectError> {
        let opened = self.directory(directory)?;
        for entry in Dir::read_from(&opened)? {
            let entry = entry?;
            budget.entries += 1;
            if budget.entries > MAX_ENTRIES {
                return Err(ProjectError::Limit);
            }
            let Ok(name) = entry.file_name().to_str() else {
                continue;
            };
            if name.starts_with('.') {
                continue;
            }
            let relative = if depth == 0 {
                name.to_owned()
            } else {
                format!("{directory}/{name}")
            };
            if validate_text_path(&relative).is_err() {
                continue;
            }
            let object = match self.resolve(&relative, OFlags::PATH) {
                Ok(object) => object,
                Err(ProjectError::Missing | ProjectError::Denied) => continue,
                Err(error) => return Err(error),
            };
            let stat = fstat(&object)?;
            match FileType::from_raw_mode(stat.st_mode) {
                FileType::Directory
                    if depth + 1 < MAX_DEPTH
                        && stat.st_uid == self.uid
                        && stat.st_mode & 0o022 == 0 =>
                {
                    self.visit(&relative, depth + 1, budget)?;
                }
                FileType::RegularFile
                    if text_extension(&relative) && self.require_text_file(&stat).is_ok() =>
                {
                    budget.bytes += stat.st_size as usize;
                    if budget.bytes > MAX_LISTED_BYTES || budget.documents.len() >= MAX_DOCUMENTS {
                        return Err(ProjectError::Limit);
                    }
                    match self.read_text(&relative) {
                        Ok(snapshot) => {
                            budget.bytes +=
                                snapshot.text.len().saturating_sub(stat.st_size as usize);
                            if budget.bytes > MAX_LISTED_BYTES {
                                return Err(ProjectError::Limit);
                            }
                            budget.documents.push(relative);
                        }
                        Err(
                            ProjectError::Missing
                            | ProjectError::Denied
                            | ProjectError::Unsupported
                            | ProjectError::Limit
                            | ProjectError::Changed,
                        ) => {}
                        Err(error) => return Err(error),
                    }
                }
                _ => {}
            }
        }
        Ok(())
    }
}

#[derive(Default)]
struct ListBudget {
    entries: usize,
    bytes: usize,
    documents: Vec<String>,
}

/// Validate relative path syntax and depth. Filesystem resolution and policy
/// checks still take place during the requested operation.
pub fn validate_text_path(path: &str) -> Result<(), ProjectError> {
    if path.len() > MAX_PATH_BYTES
        || path.contains('\\')
        || path.chars().any(char::is_control)
        || path.split('/').count() > MAX_DEPTH
        || path.split('/').any(|part| matches!(part, "" | "." | ".."))
    {
        return Err(ProjectError::InvalidPath);
    }
    Ok(())
}

fn text_extension(path: &str) -> bool {
    Path::new(path)
        .extension()
        .and_then(|extension| extension.to_str())
        .is_some_and(|extension| {
            matches!(
                extension.to_ascii_lowercase().as_str(),
                "txt"
                    | "md"
                    | "markdown"
                    | "rst"
                    | "csv"
                    | "json"
                    | "toml"
                    | "yaml"
                    | "yml"
                    | "log"
            )
        })
}

fn is_text(text: &str) -> bool {
    text.chars()
        .all(|character| !character.is_control() || matches!(character, '\r' | '\n' | '\t'))
}

fn version(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn resolve_flags() -> ResolveFlags {
    ResolveFlags::BENEATH
        | ResolveFlags::NO_SYMLINKS
        | ResolveFlags::NO_MAGICLINKS
        | ResolveFlags::NO_XDEV
}

fn proc_fd(fd: &impl AsRawFd) -> String {
    format!("/proc/self/fd/{}", fd.as_raw_fd())
}

fn same_object(left: &Stat, right: &Stat) -> bool {
    left.st_dev == right.st_dev && left.st_ino == right.st_ino
}

fn same_version(left: &Stat, right: &Stat) -> bool {
    same_object(left, right)
        && left.st_size == right.st_size
        && left.st_nlink == right.st_nlink
        && left.st_uid == right.st_uid
        && left.st_mode == right.st_mode
        && left.st_mtime == right.st_mtime
        && left.st_mtime_nsec == right.st_mtime_nsec
        && left.st_ctime == right.st_ctime
        && left.st_ctime_nsec == right.st_ctime_nsec
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::os::unix::fs::{symlink, DirBuilderExt, PermissionsExt};
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::time::{SystemTime, UNIX_EPOCH};

    struct Fixture(PathBuf);

    impl Fixture {
        fn new() -> Self {
            static SEQUENCE: AtomicU64 = AtomicU64::new(0);
            let name = format!(
                "neinos-project-{}-{}-{}",
                std::process::id(),
                SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap()
                    .as_nanos(),
                SEQUENCE.fetch_add(1, Ordering::Relaxed),
            );
            let path = std::env::temp_dir().join(name);
            fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
            Self(path)
        }

        fn root(&self) -> ProjectRoot {
            ProjectRoot::open(&self.0).unwrap()
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn read_list_and_create_have_consistent_content_versions() {
        let fixture = Fixture::new();
        let root = fixture.root();
        fs::create_dir(fixture.0.join("reports")).unwrap();
        fs::write(fixture.0.join("source.txt"), "hello").unwrap();
        let source = root.read_text("source.txt").unwrap();
        assert_eq!(source.text, "hello");
        assert_eq!(
            source.version,
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
        );
        let receipt = root.create_text("reports/result.md", "tęxt\n").unwrap();
        assert_eq!(receipt.bytes, 6);
        assert_eq!(
            receipt.version,
            root.read_text(&receipt.path).unwrap().version
        );
        assert_eq!(
            root.list_text().unwrap(),
            ["reports/result.md", "source.txt"]
        );
        assert!(matches!(
            root.create_text("reports/result.md", "replace"),
            Err(ProjectError::Conflict)
        ));
        assert_eq!(root.read_text("reports/result.md").unwrap().text, "tęxt\n");
    }

    #[test]
    fn prepublication_rejection_leaves_no_directory_entry() {
        let fixture = Fixture::new();
        let root = fixture.root();
        validate_text_path("result.txt").unwrap();
        let result = root.create_text_checked("result.txt", "draft", || {
            assert!(fs::read_dir(&fixture.0).unwrap().next().is_none());
            Err(ProjectError::Changed)
        });
        assert!(matches!(result, Err(ProjectError::Changed)));
        assert!(fs::read_dir(&fixture.0).unwrap().next().is_none());

        let receipt = root
            .create_text_checked("result.txt", "approved", || Ok(()))
            .unwrap();
        assert_eq!(receipt.path, "result.txt");
        assert_eq!(root.read_text("result.txt").unwrap().text, "approved");
    }

    #[test]
    fn symlinks_traversal_hardlinks_and_unsafe_ancestors_are_denied() {
        let fixture = Fixture::new();
        let other = Fixture::new();
        let root = fixture.root();
        fs::write(other.0.join("secret.txt"), "secret").unwrap();
        symlink(&other.0, fixture.0.join("outside")).unwrap();
        symlink(other.0.join("secret.txt"), fixture.0.join("link.txt")).unwrap();
        let hardlink = fixture.0.join("hard.txt");
        fs::hard_link(other.0.join("secret.txt"), &hardlink).unwrap();
        for path in ["outside/secret.txt", "link.txt", "hard.txt"] {
            assert!(matches!(root.read_text(path), Err(ProjectError::Denied)));
        }
        for path in [
            "../secret.txt",
            "/etc/passwd",
            "outside/../secret.txt",
            "./secret.txt",
            "bad//path",
            "bad\\name",
        ] {
            assert!(matches!(
                root.read_text(path),
                Err(ProjectError::InvalidPath)
            ));
        }
        assert!(matches!(
            root.create_text("outside/new.txt", "new"),
            Err(ProjectError::Denied)
        ));
        assert!(matches!(
            root.create_text("link.txt", "replacement"),
            Err(ProjectError::Conflict)
        ));
        assert!(!other.0.join("new.txt").exists());
        fs::create_dir(fixture.0.join("shared")).unwrap();
        fs::set_permissions(fixture.0.join("shared"), fs::Permissions::from_mode(0o777)).unwrap();
        fs::write(fixture.0.join("shared/content.txt"), "shared").unwrap();
        assert!(matches!(
            root.read_text("shared/content.txt"),
            Err(ProjectError::Denied)
        ));
        assert!(matches!(
            ProjectRoot::open(&fixture.0.join("outside")),
            Err(ProjectError::Denied | ProjectError::InvalidPath)
        ));
        assert!(root.list_text().unwrap().is_empty());
    }

    #[test]
    fn binary_fifo_and_oversized_inputs_do_not_get_read() {
        let fixture = Fixture::new();
        let root = fixture.root();
        fs::write(fixture.0.join("binary.txt"), b"bin\0ary").unwrap();
        fs::write(fixture.0.join("invalid.txt"), [0xff]).unwrap();
        fs::write(fixture.0.join("huge.txt"), vec![b'x'; MAX_TEXT_BYTES + 1]).unwrap();
        rustix::fs::mknodat(&root.root, "pipe.txt", FileType::Fifo, Mode::RUSR, 0).unwrap();
        for path in ["binary.txt", "invalid.txt", "pipe.txt"] {
            assert!(matches!(
                root.read_text(path),
                Err(ProjectError::Unsupported)
            ));
        }
        assert!(matches!(
            root.read_text("huge.txt"),
            Err(ProjectError::Limit)
        ));
        assert!(root.list_text().unwrap().is_empty());
    }

    #[test]
    fn a_replaced_root_path_does_not_change_the_open_scope() {
        let fixture = Fixture::new();
        let original = fixture.0.join("root");
        let moved = fixture.0.join("moved");
        fs::DirBuilder::new().mode(0o700).create(&original).unwrap();
        fs::write(original.join("source.txt"), "initial").unwrap();
        let root = ProjectRoot::open(&original).unwrap();
        fs::rename(&original, &moved).unwrap();
        fs::DirBuilder::new().mode(0o700).create(&original).unwrap();
        fs::write(original.join("source.txt"), "other").unwrap();
        assert_eq!(root.read_text("source.txt").unwrap().text, "initial");
        root.create_text("new.txt", "scoped").unwrap();
        assert!(moved.join("new.txt").is_file());
        assert!(!original.join("new.txt").exists());
    }

    #[test]
    fn concurrent_writers_cannot_overwrite() {
        let fixture = Fixture::new();
        let root = fixture.root();
        let (first, second) = std::thread::scope(|scope| {
            let first = scope.spawn(|| root.create_text("result.txt", "first"));
            let second = scope.spawn(|| root.create_text("result.txt", "second"));
            (first.join().unwrap(), second.join().unwrap())
        });
        let result = root.read_text("result.txt").unwrap();
        match (first, second) {
            (Ok(receipt), Err(ProjectError::Conflict)) => {
                assert_eq!(receipt.version, result.version);
                assert_eq!(result.text, "first");
            }
            (Err(ProjectError::Conflict), Ok(receipt)) => {
                assert_eq!(receipt.version, result.version);
                assert_eq!(result.text, "second");
            }
            other => panic!("unexpected results: {other:?}"),
        }
    }
}
