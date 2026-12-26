//! A game controller, only for the button that walking doesn't use: Select, or View on
//! a Steam Deck, that does what F3 does. Nothing else of it is listened to, and no
//! keyboard is ever opened: which devices are controllers, sysfs says.

use std::fs::{File, OpenOptions};
use std::io::Read;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::Arc;
use std::thread::JoinHandle;
use std::time::Duration;

/// What the kernel calls them (`input-event-codes.h`).
const BTN_GAMEPAD: usize = 0x130;
const BTN_SELECT: u16 = 0x13a;
const EV_KEY: u16 = 1;
const O_NONBLOCK: i32 = 0o4000;
/// How big what it says each time is: the time, the kind, which one and how much.
const EVENT: usize = 24;

/// Whether what sysfs says of a device's keys has that one: words of 64 bits in
/// hexadecimal, the highest first.
fn has(keys: &str, which: usize) -> bool {
    let words: Vec<_> = keys.split_whitespace().rev().collect();
    let word = words.get(which / 64);
    let word = word.and_then(|word| u64::from_str_radix(word, 16).ok());
    word.is_some_and(|word| word >> (which % 64) & 1 == 1)
}

/// The controllers there are, open to be read without waiting.
fn controllers() -> Vec<File> {
    let all = std::fs::read_dir("/sys/class/input").into_iter().flatten();
    let events = all.flatten().filter_map(|entry| {
        let name = entry.file_name().into_string().ok()?;
        let keys = entry.path().join("device/capabilities/key");
        let keys = std::fs::read_to_string(keys).ok()?;
        (name.starts_with("event") && has(&keys, BTN_GAMEPAD)).then_some(name)
    });
    events
        .filter_map(|name| {
            let path = Path::new("/dev/input").join(name);
            let mut how = OpenOptions::new();
            how.read(true).custom_flags(O_NONBLOCK);
            how.open(path).ok()
        })
        .collect()
}

/// How many times the button has gone down in what was read.
fn pressed(told: &[u8]) -> u32 {
    let events = told.as_chunks::<EVENT>().0.iter();
    let downs = events.filter(|event| {
        let (kind, which) = (
            u16::from_ne_bytes([event[16], event[17]]),
            u16::from_ne_bytes([event[18], event[19]]),
        );
        let value = i32::from_ne_bytes([event[20], event[21], event[22], event[23]]);
        (kind, which, value) == (EV_KEY, BTN_SELECT, 1)
    });
    downs.count() as u32
}

pub struct Pad {
    times: Arc<AtomicU32>,
    over: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl Default for Pad {
    fn default() -> Self {
        let (times, over) = (
            Arc::new(AtomicU32::new(0)),
            Arc::new(AtomicBool::new(false)),
        );
        let mut all = controllers();
        // With none there is nobody to listen to.
        let thread = (!all.is_empty()).then(|| {
            let (times, over) = (times.clone(), over.clone());
            std::thread::spawn(move || {
                let mut told = [0u8; EVENT * 64];
                while !over.load(Ordering::Relaxed) {
                    for pad in &mut all {
                        // Nothing to read is an error too, here.
                        while let Ok(some @ 1..) = pad.read(&mut told) {
                            times.fetch_add(pressed(&told[..some]), Ordering::Relaxed);
                        }
                    }
                    std::thread::sleep(Duration::from_millis(25));
                }
            })
        });
        Self {
            times,
            over,
            thread,
        }
    }
}

impl Pad {
    /// How many times it has been pressed since the last time this was asked.
    pub fn taken(&self) -> u32 {
        self.times.swap(0, Ordering::Relaxed)
    }
}

impl Drop for Pad {
    fn drop(&mut self) {
        self.over.store(true, Ordering::Relaxed);
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// As the kernel has them for a controller, and for a keyboard.
    #[test]
    fn a_keyboard_is_not_a_controller() {
        let pad = "7cdb000000000000 0 0 0 0";
        let keyboard = "10000 7 ff9f207ac14057ff febeffdfffefffff fffffffffffffffe";
        assert!(has(pad, BTN_GAMEPAD) && has(pad, BTN_SELECT as usize));
        assert!(!has(keyboard, BTN_GAMEPAD) && !has("", BTN_GAMEPAD));
    }

    #[test]
    fn only_that_button_going_down_counts() {
        let event = |kind: u16, which: u16, value: i32| {
            let mut made = vec![0u8; 16];
            made.extend(kind.to_ne_bytes());
            made.extend(which.to_ne_bytes());
            made.extend(value.to_ne_bytes());
            made
        };
        let all = [
            event(EV_KEY, BTN_SELECT, 1),
            event(EV_KEY, BTN_SELECT, 0),
            event(EV_KEY, 0x130, 1),
            event(3, BTN_SELECT, 1),
            event(EV_KEY, BTN_SELECT, 1),
        ];
        assert_eq!(pressed(&all.concat()), 2);
    }
}
