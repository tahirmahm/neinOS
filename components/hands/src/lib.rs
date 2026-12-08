//! Native, interactive app launches with an explicit allowlist.

use serde::{Deserialize, Serialize};
use std::fmt;
use std::io;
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
}

impl AppId {
    fn executable(self) -> Result<&'static str, LaunchError> {
        match self {
            Self::Files => Ok("/usr/bin/dolphin"),
            Self::Browser => Err(LaunchError::Disabled),
            Self::Terminal => Ok("/usr/bin/konsole"),
        }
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
            Self::Disabled => formatter.write_str("isolated browser launch is disabled"),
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

fn app_command(executable: &'static str) -> Command {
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
    command
}

/// Start a fixed app in the caller's graphical session.
///
/// Call only after authorizing a direct interactive user request. A successful
/// result confirms the executable was spawned. It does not confirm UI readiness.
pub fn launch(app: AppId) -> Result<(), LaunchError> {
    let executable = app.executable()?;
    if !["WAYLAND_DISPLAY", "DISPLAY"]
        .iter()
        .any(|name| std::env::var_os(name).is_some_and(|value| !value.is_empty()))
    {
        return Err(LaunchError::GraphicalSessionUnavailable);
    }

    let slot = LaunchSlot::acquire()?;
    let (started, result) = mpsc::sync_channel(1);
    std::thread::Builder::new()
        .name(String::from("neinos-app-reaper"))
        .spawn(move || {
            let _slot = slot;
            match app_command(executable).spawn() {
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
            (AppId::Files, "/usr/bin/dolphin"),
            (AppId::Terminal, "/usr/bin/konsole"),
        ] {
            let command = app_command(app.executable().unwrap());
            assert_eq!(command.get_program(), OsStr::new(program));
            assert_eq!(command.get_args().count(), 0);
            assert!(command.get_envs().all(|(name, _)| {
                name == "PATH" || SESSION_ENV.iter().any(|allowed| name == *allowed)
            }));
        }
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
