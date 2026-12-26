//! A game controller, as a Steam Deck has. In a test, only for the button that does what F3
//! does; to see the museum, all of it: its sticks walk and look round, and a trigger gets
//! nearer. No keyboard is ever opened: which devices are controllers, sysfs says.

use std::ffi::{c_int, c_ulong};
use std::fs::{File, OpenOptions};
use std::io::{ErrorKind, Read};
use std::os::fd::AsRawFd;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use std::time::{Duration, Instant};

use crate::asked::Button;

/// What the kernel calls them (`input-event-codes.h`).
const BTN_GAMEPAD: usize = 0x130;
const BUTTONS: [(u16, Button); 12] = [
    (0x130, Button::South),
    (0x131, Button::East),
    (0x133, Button::North),
    (0x134, Button::West),
    (0x136, Button::LeftBumper),
    (0x137, Button::RightBumper),
    (0x13a, Button::Select),
    (0x13b, Button::Start),
    (0x13d, Button::LeftStick),
    (0x13e, Button::RightStick),
    (0x220, Button::Up),
    (0x221, Button::Down),
];
const EV_KEY: u16 = 1;
const EV_ABS: u16 = 3;
/// The left stick, the right one and the two triggers; and the cross, that some have as
/// one more stick.
const AXES: [u16; 6] = [0, 1, 3, 4, 2, 5];
const ABS_HAT0Y: u16 = 0x11;
const O_NONBLOCK: i32 = 0o4000;
/// How big what it says each time is: the time, the kind, which one and how much.
const EVENT: usize = 24;
/// How much of a stick's way is nothing: none comes back to its very middle.
const DEAD: f32 = 0.14;
/// How often one that has just been plugged in is looked for.
const LOOKS: Duration = Duration::from_secs(3);

/// `struct input_absinfo`: where it is, from where to where it goes, and what it forgives.
#[repr(C)]
#[derive(Default)]
struct Reach {
    value: i32,
    least: i32,
    most: i32,
    others: [i32; 3],
}

extern "C" {
    fn ioctl(which: c_int, what: c_ulong, into: *mut Reach) -> c_int;
}

/// Whether what sysfs says of a device's keys has that one: words of 64 bits in
/// hexadecimal, the highest first.
fn has(keys: &str, which: usize) -> bool {
    let words: Vec<_> = keys.split_whitespace().rev().collect();
    let word = words.get(which / 64);
    let word = word.and_then(|word| u64::from_str_radix(word, 16).ok());
    word.is_some_and(|word| word >> (which % 64) & 1 == 1)
}

/// The names of the controllers there are.
fn names() -> Vec<String> {
    let all = std::fs::read_dir("/sys/class/input").into_iter().flatten();
    let events = all.flatten().filter_map(|entry| {
        let name = entry.file_name().into_string().ok()?;
        let keys = entry.path().join("device/capabilities/key");
        let keys = std::fs::read_to_string(keys).ok()?;
        (name.starts_with("event") && has(&keys, BTN_GAMEPAD)).then_some(name)
    });
    events.collect()
}

/// One of them, open to be read without waiting.
struct Open {
    name: String,
    file: File,
    /// From where to where each of its axes goes.
    reaches: [(i32, i32); AXES.len()],
}

impl Open {
    fn new(name: String) -> Option<Self> {
        let mut how = OpenOptions::new();
        how.read(true).custom_flags(O_NONBLOCK);
        let file = how.open(Path::new("/dev/input").join(&name)).ok()?;
        let reaches = AXES.map(|axis| {
            let mut found = Reach::default();
            // EVIOCGABS: to read, the size of the answer, and the axis.
            let size = std::mem::size_of::<Reach>() as c_ulong;
            let what = 2 << 30 | size << 16 | 0x45 << 8 | (0x40 + c_ulong::from(axis));
            // SAFETY: the file is open, and the answer is as big as what is asked for says.
            let done = unsafe { ioctl(file.as_raw_fd(), what, &raw mut found) };
            match done {
                0.. => (found.least, found.most),
                _ => (0, 0),
            }
        });
        Some(Self {
            name,
            file,
            reaches,
        })
    }
}

/// What it says now, and what has been pressed or let go since it was last asked.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Told {
    /// From -1 to 1, to the right and down, as the kernel has them.
    pub walks: [f32; 2],
    pub looks: [f32; 2],
    /// From nought to one: the left trigger.
    pub pulls: f32,
    pub buttons: Vec<(Button, bool)>,
    /// Whether there is one at all.
    pub there: bool,
}

/// How far a stick is, with nothing near its middle and all of it from there on. Along any
/// way, not each axis by itself: or going slantwise would stick to one of them.
fn pushed([x, y]: [f32; 2]) -> [f32; 2] {
    let far = x.hypot(y);
    if far <= DEAD {
        return [0.0; 2];
    }
    let much = ((far - DEAD) / (1.0 - DEAD)).min(1.0);
    [x / far * much, y / far * much]
}

/// Where the axes are, from nought to one between their two ends.
#[derive(Clone, Copy)]
struct Axes([f32; AXES.len()]);

impl Default for Axes {
    /// The sticks in their middle and the triggers up.
    fn default() -> Self {
        Self([0.5, 0.5, 0.5, 0.5, 0.0, 0.0])
    }
}

impl Told {
    /// Puts in it what was read from one of them.
    fn read(&mut self, told: &[u8], reaches: &[(i32, i32); AXES.len()], axes: &mut Axes) {
        for event in told.as_chunks::<EVENT>().0 {
            let (kind, which) = (
                u16::from_ne_bytes([event[16], event[17]]),
                u16::from_ne_bytes([event[18], event[19]]),
            );
            let value = i32::from_ne_bytes([event[20], event[21], event[22], event[23]]);
            match kind {
                // Two is that it is still down: nothing new.
                EV_KEY if value < 2 => {
                    let one = BUTTONS.iter().find(|(code, _)| *code == which);
                    self.buttons
                        .extend(one.map(|(_, button)| (*button, value == 1)));
                }
                EV_ABS if which == ABS_HAT0Y => match value {
                    0 => {}
                    ..0 => self.buttons.push((Button::Up, true)),
                    _ => self.buttons.push((Button::Down, true)),
                },
                EV_ABS => {
                    let Some(n) = AXES.iter().position(|axis| *axis == which) else {
                        continue;
                    };
                    let (least, most) = reaches[n];
                    if most > least {
                        let far = (value - least) as f32 / (most - least) as f32;
                        axes.0[n] = far.clamp(0.0, 1.0);
                    }
                }
                _ => {}
            }
        }
        let both = |n: usize| [axes.0[n], axes.0[n + 1]].map(|far| far * 2.0 - 1.0);
        (self.walks, self.looks) = (pushed(both(0)), pushed(both(2)));
        self.pulls = axes.0[4];
    }
}

pub struct Pad {
    told: Arc<Mutex<Told>>,
    over: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl Pad {
    /// `visits`, whether it is to walk about: then one that is plugged in later is found
    /// too. In a test nobody goes looking for anything while it is timed.
    pub fn new(visits: bool) -> Self {
        let (told, over) = (
            Arc::new(Mutex::new(Told::default())),
            Arc::new(AtomicBool::new(false)),
        );
        let mut all: Vec<_> = names().into_iter().filter_map(Open::new).collect();
        // With none there is nobody to listen to.
        let thread = (visits || !all.is_empty()).then(|| {
            let (told, over) = (told.clone(), over.clone());
            let every = Duration::from_millis(if visits { 4 } else { 25 });
            std::thread::spawn(move || {
                let mut raw = [0u8; EVENT * 64];
                let mut axes = Axes::default();
                let mut looked = Instant::now();
                while !over.load(Ordering::Relaxed) {
                    if visits && looked.elapsed() > LOOKS {
                        looked = Instant::now();
                        let new = names().into_iter();
                        let new: Vec<_> = new
                            .filter(|name| all.iter().all(|pad| pad.name != *name))
                            .collect();
                        all.extend(new.into_iter().filter_map(Open::new));
                    }
                    let many = all.len();
                    all.retain_mut(|pad| loop {
                        match pad.file.read(&mut raw) {
                            Ok(some @ 1..) => {
                                if let Ok(mut told) = told.lock() {
                                    told.read(&raw[..some], &pad.reaches, &mut axes);
                                }
                            }
                            // Nothing to read is an error too, here. Any other is that
                            // it has been unplugged.
                            Err(wrong) => break wrong.kind() == ErrorKind::WouldBlock,
                            Ok(_) => break false,
                        }
                    });
                    if let Ok(mut told) = told.lock() {
                        told.there = !all.is_empty();
                        if all.len() < many {
                            // Whoever was walking with it stops.
                            axes = Axes::default();
                            (told.walks, told.looks, told.pulls) = Default::default();
                        }
                    }
                    std::thread::sleep(every);
                }
            })
        });
        Self { told, over, thread }
    }

    /// What it says, and what has been pressed since the last time this was asked.
    pub fn taken(&self) -> Told {
        let Ok(mut told) = self.told.lock() else {
            return Told::default();
        };
        let buttons = std::mem::take(&mut told.buttons);
        Told {
            buttons,
            ..told.clone()
        }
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

    /// Those of an Xbox controller, as `xpad` says.
    const XBOX: [(i32, i32); 6] = [
        (-32768, 32767),
        (-32768, 32767),
        (-32768, 32767),
        (-32768, 32767),
        (0, 255),
        (0, 255),
    ];

    fn event(kind: u16, which: u16, value: i32) -> Vec<u8> {
        let mut made = vec![0u8; 16];
        made.extend(kind.to_ne_bytes());
        made.extend(which.to_ne_bytes());
        made.extend(value.to_ne_bytes());
        made
    }

    fn read(all: &[Vec<u8>]) -> Told {
        let (mut told, mut axes) = (Told::default(), Axes::default());
        told.read(&all.concat(), &XBOX, &mut axes);
        told
    }

    /// As the kernel has them for a controller, and for a keyboard.
    #[test]
    fn a_keyboard_is_not_a_controller() {
        let pad = "7cdb000000000000 0 0 0 0";
        let keyboard = "10000 7 ff9f207ac14057ff febeffdfffefffff fffffffffffffffe";
        assert!(has(pad, BTN_GAMEPAD) && has(pad, 0x13a));
        assert!(!has(keyboard, BTN_GAMEPAD) && !has("", BTN_GAMEPAD));
    }

    #[test]
    fn each_button_is_known_as_it_goes_down_and_up() {
        let told = read(&[
            event(EV_KEY, 0x13a, 1),
            event(EV_KEY, 0x13a, 2),
            event(EV_KEY, 0x13a, 0),
            event(EV_KEY, 0x136, 1),
            // One that does nothing here, and one of a mouse.
            event(EV_KEY, 0x13c, 1),
            event(EV_KEY, 0x110, 1),
            event(EV_ABS, ABS_HAT0Y, -1),
            event(EV_ABS, ABS_HAT0Y, 0),
        ]);
        let wanted = [
            (Button::Select, true),
            (Button::Select, false),
            (Button::LeftBumper, true),
            (Button::Up, true),
        ];
        assert_eq!(told.buttons, wanted);
    }

    /// Let go it is still, however badly it comes back; all the way, it is all of it, in any
    /// direction and no more than that.
    #[test]
    fn the_sticks_walk_and_look() {
        let still = read(&[event(EV_ABS, 0, 2900), event(EV_ABS, 1, -2100)]);
        let nothing = ([0.0; 2], [0.0; 2], 0.0);
        assert_eq!((still.walks, still.looks, still.pulls), nothing);
        let ahead = read(&[event(EV_ABS, 1, -32768)]);
        assert!(ahead.walks[0].abs() < 0.01 && (ahead.walks[1] + 1.0).abs() < 1e-3);
        let slant = read(&[event(EV_ABS, 3, 32767), event(EV_ABS, 4, 32767)]);
        let far = slant.looks[0].hypot(slant.looks[1]);
        assert!((far - 1.0).abs() < 1e-3 && (slant.looks[0] - slant.looks[1]).abs() < 1e-3);
        // Little by little, from the middle on.
        let barely = read(&[event(EV_ABS, 0, 5400)]).walks[0];
        assert!(barely > 0.0 && barely < 0.05, "{barely}");
        assert!((read(&[event(EV_ABS, 2, 128)]).pulls - 0.5).abs() < 0.01);
    }

    /// One whose axes don't say how far they go doesn't walk by itself.
    #[test]
    fn what_has_no_ends_does_not_move() {
        let (mut told, mut axes) = (Told::default(), Axes::default());
        let raw = [event(EV_ABS, 0, 32767), event(EV_ABS, 2, 255)].concat();
        told.read(&raw, &[(0, 0); 6], &mut axes);
        assert_eq!((told.walks, told.pulls), ([0.0; 2], 0.0));
    }
}
