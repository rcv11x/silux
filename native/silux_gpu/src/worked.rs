//! How long the processor has worked for the pictures, as the kernel counts it for the
//! thread that asks for them. The clock on the wall won't do: a window's system can keep a
//! thread waiting inside a call that seems to work, and that isn't the processor's time.

use std::fs::File;
use std::os::unix::fs::FileExt;

/// Of the thread it was made on, that is the one it counts whoever asks.
pub struct Worked {
    file: Option<File>,
    before: Option<u64>,
}

impl Worked {
    pub fn here() -> Self {
        let mut made = Self {
            file: File::open("/proc/thread-self/schedstat").ok(),
            before: None,
        };
        made.before = made.now();
        made
    }

    /// Nanoseconds it has been on the processor since it was born. Not every kernel says it.
    fn now(&self) -> Option<u64> {
        let mut room = [0u8; 80];
        let many = self.file.as_ref()?.read_at(&mut room, 0).ok()?;
        first(room.get(..many)?)
    }

    /// Seconds since the last time it was asked.
    pub fn since(&mut self) -> Option<f32> {
        let now = self.now();
        let before = std::mem::replace(&mut self.before, now);
        Some(now?.checked_sub(before?)? as f32 / 1e9)
    }
}

/// The first of its three numbers.
fn first(told: &[u8]) -> Option<u64> {
    let told = std::str::from_utf8(told).ok()?;
    told.split_whitespace().next()?.parse().ok()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{Duration, Instant};

    #[test]
    fn only_a_number_is_one() {
        assert_eq!(first(b"1234567 89 10\n"), Some(1_234_567));
        assert_eq!(first(b""), None);
        assert_eq!(first(b"none 1 2"), None);
    }

    /// To wait isn't to work, that is what the clock on the wall can't tell.
    #[test]
    fn waiting_is_not_working() {
        let mut worked = Worked::here();
        if worked.before.is_none() {
            // A kernel that doesn't count it: there is nothing to say, and nothing is said.
            assert_eq!(worked.since(), None);
            return;
        }
        std::thread::sleep(Duration::from_millis(60));
        let slept = worked.since().unwrap_or(1.0);
        let (began, mut n) = (Instant::now(), 0u64);
        while began.elapsed() < Duration::from_millis(60) {
            n = std::hint::black_box(n.wrapping_add(1));
        }
        let toiled = worked.since().unwrap_or(0.0);
        assert!(slept < 0.02 && toiled > slept, "{slept} {toiled}");
    }
}
