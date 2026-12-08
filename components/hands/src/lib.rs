//! Native, interactive app launches with an explicit allowlist.

pub mod project;

use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::fmt;
use std::fs;
use std::io;
use std::os::unix::fs::{FileTypeExt, MetadataExt};
use std::path::Path;
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc;

const MAX_CHILDREN: usize = 16;
static CHILDREN: AtomicUsize = AtomicUsize::new(0);

const SESSION_ENV: &[&str] = &[
    "DBUS_SESSION_BUS_ADDRESS",
    "DESKTOP_SESSION",
    "DISPLAY",
    "HOME",
    "LANG",
    "LC_ALL",
    "LOGNAME",
    "QT_QPA_PLATFORM",
    "SHELL",
    "TERM",
    "USER",
    "WAYLAND_DISPLAY",
    "XAUTHORITY",
    "XDG_CURRENT_DESKTOP",
    "XDG_RUNTIME_DIR",
    "XDG_SESSION_TYPE",
];

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum AppId {
    Files,
    Browser,
    Terminal,
    Editor,
}

impl AppId {
    fn executable(self, human_browser: bool) -> Result<&'static str, LaunchError> {
        match self {
            Self::Files => Ok(prefer_app("/usr/bin/thunar", "/usr/bin/dolphin")),
            Self::Terminal => Ok(prefer_app("/usr/bin/foot", "/usr/bin/konsole")),
            Self::Editor => Ok("/usr/bin/mousepad"),
            Self::Browser if human_browser && Path::new("/usr/bin/firefox-esr").is_file() => {
                Ok("/usr/bin/firefox-esr")
            }
            Self::Browser => Err(LaunchError::Disabled),
        }
    }
}

fn prefer_app(preferred: &'static str, fallback: &'static str) -> &'static str {
    if Path::new(preferred).is_file() {
        preferred
    } else {
        fallback
    }
}

#[derive(Debug)]
pub enum LaunchError {
    Disabled,
    GraphicalSessionUnavailable,
    Busy,
    Io(io::Error),
}

impl fmt::Display for LaunchError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Disabled => formatter.write_str("browser launch is unavailable"),
            Self::GraphicalSessionUnavailable => {
                formatter.write_str("no graphical session is available")
            }
            Self::Busy => formatter.write_str("desktop application launch limit reached"),
            Self::Io(error) => write!(formatter, "desktop launch: {error}"),
        }
    }
}

impl std::error::Error for LaunchError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            _ => None,
        }
    }
}

struct LaunchSlot;

impl LaunchSlot {
    fn acquire() -> Result<Self, LaunchError> {
        let mut current = CHILDREN.load(Ordering::Acquire);
        while current < MAX_CHILDREN {
            match CHILDREN.compare_exchange_weak(
                current,
                current + 1,
                Ordering::AcqRel,
                Ordering::Acquire,
            ) {
                Ok(_) => return Ok(Self),
                Err(actual) => current = actual,
            }
        }
        Err(LaunchError::Busy)
    }
}

impl Drop for LaunchSlot {
    fn drop(&mut self) {
        CHILDREN.fetch_sub(1, Ordering::AcqRel);
    }
}

fn wayland_socket(runtime: &Path, uid: u32) -> Option<OsString> {
    if !runtime.is_absolute() {
        return None;
    }
    let directory = fs::symlink_metadata(runtime).ok()?;
    if !directory.is_dir() || directory.uid() != uid || directory.mode() & 0o077 != 0 {
        return None;
    }

    let mut display = None;
    for entry in fs::read_dir(runtime).ok()? {
        let entry = entry.ok()?;
        let name = entry.file_name();
        let Some(number) = name.to_str().and_then(|name| name.strip_prefix("wayland-")) else {
            continue;
        };
        if number.is_empty() || !number.bytes().all(|byte| byte.is_ascii_digit()) {
            continue;
        }
        let socket = fs::symlink_metadata(entry.path()).ok()?;
        if !socket.file_type().is_socket() || socket.uid() != uid || display.is_some() {
            return None;
        }
        display = Some(name);
    }
    display
}

fn app_command(executable: &'static str, wayland_fallback: Option<OsString>) -> Command {
    let mut command = Command::new(executable);
    command
        .env_clear()
        .env("PATH", "/usr/bin:/bin")
        .current_dir("/")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    for name in SESSION_ENV {
        if let Some(value) = std::env::var_os(name) {
            command.env(name, value);
        }
    }
    if let Some(display) = wayland_fallback {
        command
            .env("WAYLAND_DISPLAY", display)
            .env("QT_QPA_PLATFORM", "wayland");
        if executable == "/usr/bin/firefox-esr" {
            command.env("MOZ_ENABLE_WAYLAND", "1");
        }
    }
    command
}

/// Start a fixed app in the caller's graphical session.
///
/// Call only after authorizing a direct interactive user request. A successful
/// result confirms the executable was spawned. It does not confirm UI readiness.
pub fn launch(app: AppId) -> Result<(), LaunchError> {
    launch_fixed(app, false)
}

/// Start a fixed app including the ordinary Firefox ESR user browser.
/// Use only for a trusted, direct local desktop action. This browser has no
/// agent API and uses Firefox's normal user profile.
pub fn launch_human(app: AppId) -> Result<(), LaunchError> {
    launch_fixed(app, true)
}

fn launch_fixed(app: AppId, human_browser: bool) -> Result<(), LaunchError> {
    let executable = app.executable(human_browser)?;
    let explicit_display = ["WAYLAND_DISPLAY", "DISPLAY"]
        .iter()
        .any(|name| std::env::var_os(name).is_some_and(|value| !value.is_empty()));
    let wayland_fallback = if explicit_display {
        None
    } else {
        let runtime =
            std::env::var_os("XDG_RUNTIME_DIR").ok_or(LaunchError::GraphicalSessionUnavailable)?;
        let uid = fs::metadata("/proc/self").map_err(LaunchError::Io)?.uid();
        Some(
            wayland_socket(Path::new(&runtime), uid)
                .ok_or(LaunchError::GraphicalSessionUnavailable)?,
        )
    };

    let slot = LaunchSlot::acquire()?;
    let (started, result) = mpsc::sync_channel(1);
    std::thread::Builder::new()
        .name(String::from("neinos-app-reaper"))
        .spawn(move || {
            let _slot = slot;
            match app_command(executable, wayland_fallback).spawn() {
                Ok(mut child) => {
                    let _ = started.send(Ok(()));
                    let _ = child.wait();
                }
                Err(error) => {
                    let _ = started.send(Err(error));
                }
            }
        })
        .map_err(LaunchError::Io)?;
    result
        .recv()
        .map_err(|error| LaunchError::Io(io::Error::other(error)))?
        .map_err(LaunchError::Io)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ffi::OsStr;

    #[test]
    fn only_known_lowercase_ids_parse() {
        assert_eq!(
            serde_json::from_str::<AppId>(r#""terminal""#).unwrap(),
            AppId::Terminal
        );
        assert_eq!(serde_json::to_string(&AppId::Files).unwrap(), r#""files""#);
        for invalid in [
            r#""Browser""#,
            r#""/usr/bin/bash""#,
            r#""terminal -e bash""#,
        ] {
            assert!(serde_json::from_str::<AppId>(invalid).is_err());
        }
    }

    #[test]
    fn launch_program_and_environment_are_fixed() {
        for (app, program) in [
            (
                AppId::Files,
                prefer_app("/usr/bin/thunar", "/usr/bin/dolphin"),
            ),
            (
                AppId::Terminal,
                prefer_app("/usr/bin/foot", "/usr/bin/konsole"),
            ),
            (AppId::Editor, "/usr/bin/mousepad"),
        ] {
            let command = app_command(app.executable(false).unwrap(), None);
            assert_eq!(command.get_program(), OsStr::new(program));
            assert_eq!(command.get_args().count(), 0);
            assert!(command.get_envs().all(|(name, _)| {
                name == "PATH" || SESSION_ENV.iter().any(|allowed| name == *allowed)
            }));
        }
    }

    #[test]
    fn fallback_requires_one_owned_wayland_socket() {
        use std::os::unix::fs::{symlink, DirBuilderExt, PermissionsExt};
        use std::os::unix::net::UnixListener;
        use std::time::{SystemTime, UNIX_EPOCH};

        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let runtime = std::env::temp_dir().join(format!("hands-{}-{nonce}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&runtime).unwrap();
        struct Cleanup(std::path::PathBuf);
        impl Drop for Cleanup {
            fn drop(&mut self) {
                let _ = fs::remove_dir_all(&self.0);
            }
        }
        let _cleanup = Cleanup(runtime.clone());
        let uid = fs::metadata(&runtime).unwrap().uid();
        assert_eq!(wayland_socket(&runtime, uid), None);
        let _invalid_name = UnixListener::bind(runtime.join("wayland-other")).unwrap();
        assert_eq!(wayland_socket(&runtime, uid), None);
        let _socket = UnixListener::bind(runtime.join("wayland-0")).unwrap();
        let display = wayland_socket(&runtime, uid).expect("one private Wayland socket");
        assert_eq!(display, "wayland-0");
        assert_eq!(wayland_socket(&runtime, uid.wrapping_add(1)), None);
        fs::set_permissions(&runtime, fs::Permissions::from_mode(0o750)).unwrap();
        assert_eq!(wayland_socket(&runtime, uid), None);
        fs::set_permissions(&runtime, fs::Permissions::from_mode(0o700)).unwrap();

        symlink("wayland-0", runtime.join("wayland-1")).unwrap();
        assert_eq!(wayland_socket(&runtime, uid), None);
        fs::remove_file(runtime.join("wayland-1")).unwrap();
        let _ambiguous = UnixListener::bind(runtime.join("wayland-1")).unwrap();
        assert_eq!(wayland_socket(&runtime, uid), None);

        let command = app_command("/usr/bin/dolphin", Some(display));
        let environment: std::collections::BTreeMap<_, _> = command.get_envs().collect();
        assert_eq!(
            environment[OsStr::new("WAYLAND_DISPLAY")],
            Some(OsStr::new("wayland-0"))
        );
        assert_eq!(
            environment[OsStr::new("QT_QPA_PLATFORM")],
            Some(OsStr::new("wayland"))
        );
    }

    #[test]
    fn browser_launch_fails_closed() {
        assert!(matches!(launch(AppId::Browser), Err(LaunchError::Disabled)));
    }

    #[test]
    fn app_reapers_are_bounded() {
        let slots = (0..MAX_CHILDREN)
            .map(|_| LaunchSlot::acquire().unwrap())
            .collect::<Vec<_>>();
        assert!(matches!(LaunchSlot::acquire(), Err(LaunchError::Busy)));
        drop(slots);
        assert!(LaunchSlot::acquire().is_ok());
    }
}
