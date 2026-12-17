//! What can go wrong, with a stable key the interface translates.

use std::fmt;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Error {
    /// A block size that can't be measured: smaller than two lines, or not a
    /// whole number of lines.
    BadSize(usize),
    /// Nothing to measure.
    NoSizes,
    /// A setting out of its range, by name.
    BadSetting(&'static str),
    /// The kernel refused the memory. Each `errno` is the system's, or None
    /// when the error carried none (an error of Rust's own).
    NoMemory { bytes: usize, errno: Option<i32> },
    /// The CPU doesn't exist, or this process may not run on it.
    BadCpu { cpu: usize, errno: Option<i32> },
    /// The system refused another thread.
    NoThread { errno: Option<i32> },
    /// The clock can't time a measurement.
    Clock(&'static str),
    /// The folder can't be opened as one.
    NoFolder { errno: Option<i32> },
    /// The folder is kept in memory (tmpfs, ramfs): there is no disk under it.
    InMemory,
    /// The folder is on another machine (NFS, SMB).
    Network,
    /// No file can be created in the folder: read-only, or not ours to write.
    NoWrite { errno: Option<i32> },
    /// The file doesn't fit: what it needs, margin included, and what is free.
    NoSpace { needed: u64, free: u64 },
    /// The file system takes no file this large (FAT32 stops below 4 GiB).
    TooBig { bytes: u64 },
    /// The file system won't read or write past the page cache here: a
    /// request was refused.
    NoDirect { errno: Option<i32> },
    /// The same, said before asking: statx gave this file no alignment for
    /// direct requests. No call failed, so there is no errno.
    NoDirectDeclared,
    /// A call on the file failed.
    Io {
        call: &'static str,
        errno: Option<i32>,
    },
    /// A read or a write on the file moved fewer bytes than asked.
    Short { call: &'static str },
    /// The kernel won't give an io_uring ring: it has none, or they are
    /// forbidden on this system or in this container.
    NoUring { errno: Option<i32> },
    /// Stopped from outside.
    Cancelled,
    /// A bug of ours: a panic caught before it reached Python.
    Internal(String),
}

impl Error {
    /// The key Python matches on; the message is only for the report.
    pub fn key(&self) -> &'static str {
        match self {
            Error::BadSize(_) => "bad_size",
            Error::NoSizes => "no_sizes",
            Error::BadSetting(_) => "bad_setting",
            Error::NoMemory { .. } => "no_memory",
            Error::BadCpu { .. } => "bad_cpu",
            Error::NoThread { .. } => "no_thread",
            Error::Clock(_) => "clock",
            Error::NoFolder { .. } => "no_folder",
            Error::InMemory => "in_memory",
            Error::Network => "network",
            Error::NoWrite { .. } => "no_write",
            Error::NoSpace { .. } => "no_space",
            Error::TooBig { .. } => "too_big",
            Error::NoDirect { .. } | Error::NoDirectDeclared => "no_direct",
            // The same key: to the interface both are the file failing.
            Error::Io { .. } | Error::Short { .. } => "io",
            Error::NoUring { .. } => "no_uring",
            Error::Cancelled => "cancelled",
            Error::Internal(_) => "internal",
        }
    }
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::BadSize(bytes) => write!(f, "a block of {bytes} bytes can't be measured"),
            Error::NoSizes => write!(f, "no block sizes to measure"),
            Error::BadSetting(name) => write!(f, "{name} is out of range"),
            Error::NoMemory { bytes, errno } => {
                write!(f, "could not map {bytes} bytes ({})", Errno(*errno))
            }
            Error::BadCpu { cpu, errno } => {
                write!(f, "can't run on CPU {cpu} ({})", Errno(*errno))
            }
            Error::NoThread { errno } => {
                write!(f, "could not start a thread ({})", Errno(*errno))
            }
            Error::Clock(why) => write!(f, "the clock can't time this: {why}"),
            Error::NoFolder { errno } => write!(f, "that isn't a folder ({})", Errno(*errno)),
            Error::InMemory => write!(f, "that folder is kept in memory, not on a disk"),
            Error::Network => write!(f, "that folder is on another machine"),
            Error::NoWrite { errno } => {
                write!(
                    f,
                    "no file can be created in that folder ({})",
                    Errno(*errno)
                )
            }
            Error::NoSpace { needed, free } => {
                write!(f, "the file needs {needed} bytes and {free} are free")
            }
            Error::TooBig { bytes } => {
                write!(f, "the file system takes no file of {bytes} bytes")
            }
            Error::NoDirect { errno } => {
                write!(
                    f,
                    "no reading or writing past the page cache here ({})",
                    Errno(*errno)
                )
            }
            Error::NoDirectDeclared => write!(
                f,
                "the file system says this file can't be read or written past the page cache"
            ),
            Error::Io { call, errno } => write!(f, "{call} failed ({})", Errno(*errno)),
            Error::Short { call } => write!(f, "{call} moved fewer bytes than asked"),
            Error::NoUring { errno } => write!(f, "no io_uring ring here ({})", Errno(*errno)),
            Error::Cancelled => write!(f, "cancelled"),
            Error::Internal(why) => write!(f, "internal error: {why}"),
        }
    }
}

impl std::error::Error for Error {}

impl Error {
    /// The system refused a thread: its errno, as `std` got it.
    pub fn no_thread(error: &std::io::Error) -> Error {
        Error::NoThread {
            errno: error.raw_os_error(),
        }
    }
}

pub type Result<T> = std::result::Result<T, Error>;

/// The most characters of an error's message that cross to Python.
pub const MESSAGE_MAX: usize = 300;

/// `text` as one line for a report: control characters (line breaks
/// included) as spaces, and at most `max` characters. Our messages are one
/// line already; a panic's text is whatever it was raised with.
pub fn one_line(text: &str, max: usize) -> String {
    text.chars()
        .map(|c| if c.is_control() { ' ' } else { c })
        .take(max)
        .collect()
}

/// An errno as a message shows it: «errno 12», or «errno unknown».
struct Errno(Option<i32>);

impl fmt::Display for Errno {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self.0 {
            Some(errno) => write!(f, "errno {errno}"),
            None => write!(f, "errno unknown"),
        }
    }
}

/// The calling thread's errno after a failed libc call, to compare: such a
/// call always sets one.
pub fn errno() -> i32 {
    os_error().unwrap_or(0)
}

/// The calling thread's errno after a failed call, for an `Error`.
pub fn os_error() -> Option<i32> {
    std::io::Error::last_os_error().raw_os_error()
}

/// The name a test gives a measuring thread to make it panic as it hands
/// back what it measured, outside any `guarded` (`panic_if_marked`).
#[cfg(test)]
pub const PANIC_AFTER_MEASURING: &str = "silux-test-panic-after-measuring";

/// For tests: panic if this thread was named `PANIC_AFTER_MEASURING`.
#[cfg(test)]
pub fn panic_if_marked() {
    if std::thread::current().name() == Some(PANIC_AFTER_MEASURING) {
        panic!("a test's panic after measuring");
    }
}

/// The text of a caught panic, whatever type it was raised with.
pub fn panic_message(payload: &(dyn std::any::Any + Send)) -> String {
    if let Some(text) = payload.downcast_ref::<&str>() {
        (*text).to_owned()
    } else if let Some(text) = payload.downcast_ref::<String>() {
        text.clone()
    } else {
        "panic without a message".to_owned()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn every_kind() -> Vec<Error> {
        vec![
            Error::BadSize(3),
            Error::NoSizes,
            Error::BadSetting("depth"),
            Error::NoMemory {
                bytes: 4096,
                errno: Some(12),
            },
            Error::BadCpu {
                cpu: 3,
                errno: None,
            },
            Error::NoThread { errno: Some(11) },
            Error::Clock("no TSC"),
            Error::NoFolder { errno: Some(2) },
            Error::InMemory,
            Error::Network,
            Error::NoWrite { errno: Some(30) },
            Error::NoSpace {
                needed: 10,
                free: 5,
            },
            Error::TooBig { bytes: 1 << 32 },
            Error::NoDirect { errno: None },
            Error::NoDirectDeclared,
            Error::Io {
                call: "pread",
                errno: Some(5),
            },
            Error::Short { call: "pwrite" },
            Error::NoUring { errno: Some(1) },
            Error::Cancelled,
            Error::Internal("index out of bounds".to_owned()),
        ]
    }

    #[test]
    fn a_message_is_one_line_with_no_path() {
        // It goes to a report: no line breaks, no control characters, and
        // never a path of this machine.
        for error in every_kind() {
            let text = error.to_string();
            assert!(!text.chars().any(char::is_control), "{text:?}");
            assert!(!text.contains('/'), "{text:?}");
            assert_eq!(one_line(&text, MESSAGE_MAX), text);
        }
    }

    #[test]
    fn a_file_without_direct_requests_says_why_not_an_errno() {
        // statx answered with zeros: no call failed, so «errno unknown»
        // would say something that didn't happen.
        let text = Error::NoDirectDeclared.to_string();
        assert!(!text.contains("errno"), "{text}");
        assert_eq!(
            Error::NoDirectDeclared.key(),
            Error::NoDirect { errno: None }.key()
        );
    }

    #[test]
    fn an_unknown_errno_says_so() {
        assert_eq!(
            Error::NoThread { errno: None }.to_string(),
            "could not start a thread (errno unknown)"
        );
        assert_eq!(
            Error::NoThread { errno: Some(11) }.to_string(),
            "could not start a thread (errno 11)"
        );
    }

    #[test]
    fn a_panics_text_crosses_as_one_short_line() {
        let raised = "thread 'x' panicked\n\x1b[31mat line 3\x1b[0m\t".repeat(40);
        let crossed = one_line(&raised, MESSAGE_MAX);
        assert!(!crossed.chars().any(char::is_control), "{crossed:?}");
        assert_eq!(crossed.chars().count(), MESSAGE_MAX);
    }
}
