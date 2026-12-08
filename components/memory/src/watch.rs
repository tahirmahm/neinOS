use crate::proc_path;
use std::ffi::CString;
use std::fs::File;
use std::io::{self, Read};
use std::os::fd::{AsRawFd, FromRawFd};
use std::os::unix::ffi::OsStrExt;

const MAX_WATCHES: usize = 512;
const MAX_READS: usize = 16;

pub(crate) struct WatchSet {
    fd: File,
    count: usize,
    healthy: bool,
}

impl WatchSet {
    pub(crate) fn new() -> io::Result<Self> {
        // SAFETY: inotify_init1 takes only flags and returns a fresh descriptor.
        let fd = unsafe { libc::inotify_init1(libc::IN_NONBLOCK | libc::IN_CLOEXEC) };
        if fd < 0 {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: the successful call created a file descriptor owned by us.
        let fd = unsafe { File::from_raw_fd(fd) };
        Ok(Self {
            fd,
            count: 0,
            healthy: true,
        })
    }

    pub(crate) fn incomplete(&mut self) {
        self.healthy = false;
    }

    pub(crate) fn healthy(&self) -> bool {
        self.healthy
    }

    pub(crate) fn add(&mut self, directory: &File) {
        if self.count >= MAX_WATCHES {
            self.incomplete();
            return;
        }
        let path = CString::new(proc_path(directory).as_os_str().as_bytes())
            .expect("kernel descriptor path has no NUL");
        let mask = libc::IN_CREATE
            | libc::IN_DELETE
            | libc::IN_DELETE_SELF
            | libc::IN_MOVE_SELF
            | libc::IN_MOVED_FROM
            | libc::IN_MOVED_TO
            | libc::IN_ATTRIB
            | libc::IN_MODIFY
            | libc::IN_CLOSE_WRITE
            | libc::IN_ONLYDIR;
        // SAFETY: path is a NUL-terminated kernel alias to the checked directory
        // descriptor, which remains open through the call.
        let watch = unsafe { libc::inotify_add_watch(self.fd.as_raw_fd(), path.as_ptr(), mask) };
        if watch < 0 {
            self.incomplete();
        } else {
            self.count += 1;
        }
    }

    pub(crate) fn drain(&mut self) -> io::Result<bool> {
        let mut buffer = [0; 8 * 1024];
        let mut dirty = false;
        for _ in 0..MAX_READS {
            match self.fd.read(&mut buffer) {
                Ok(0) => break,
                // Every subscribed event and an overflow call for reconciliation.
                Ok(_) => dirty = true,
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => break,
                Err(error) => return Err(error),
            }
        }
        Ok(dirty)
    }
}
