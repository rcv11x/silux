//! What the card says of itself while it is tested: its temperature, its watts, its
//! clock and its memory, out of its own folder in sysfs. It only reads, and from a
//! thread of its own: some of them take their time to answer, and a picture can't
//! wait for that.
//!
//! What a driver doesn't publish stays unsaid. AMD's gives all of it; Intel's, part;
//! NVIDIA's keeps it in a library of its own, which this doesn't open.

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use std::time::Duration;

/// How often it is asked.
pub const EVERY: Duration = Duration::from_millis(500);

/// All of it as it was the last time. Nothing is guessed: what isn't there is `None`.
#[derive(Clone, Copy, Default, Debug, PartialEq)]
pub struct Seen {
    /// How much of the time it is at work, in percent.
    pub busy: Option<f32>,
    /// Degrees: the card's own, and its hottest place.
    pub degrees: Option<f32>,
    pub hottest: Option<f32>,
    pub watts: Option<f32>,
    pub megahertz: Option<f32>,
    /// Bytes of its memory in use, by all there is on the computer, and how many it has.
    pub used: Option<u64>,
    pub memory: Option<u64>,
}

/// Where each thing is read, worked out once.
struct Places {
    busy: Option<PathBuf>,
    degrees: Option<PathBuf>,
    hottest: Option<PathBuf>,
    watts: Option<PathBuf>,
    clock: Option<PathBuf>,
    used: Option<PathBuf>,
    memory: Option<PathBuf>,
}

fn number(path: &Path) -> Option<u64> {
    std::fs::read_to_string(path).ok()?.trim().parse().ok()
}

impl Places {
    /// `card`, its folder on the bus.
    fn of(card: &Path) -> Self {
        let there = |path: PathBuf| number(&path).is_some().then_some(path);
        let folders = std::fs::read_dir(card.join("hwmon")).into_iter().flatten();
        let mut folders: Vec<_> = folders.flatten().map(|entry| entry.path()).collect();
        folders.sort();
        let first = |names: &[&str]| {
            let each = |name: &&str| folders.iter().find_map(|folder| there(folder.join(name)));
            names.iter().find_map(each)
        };
        // Which of its temperatures is which, its label says.
        let labelled = |wanted: &str| {
            (1..=8).find_map(|n| {
                folders.iter().find_map(|folder| {
                    let label = std::fs::read_to_string(folder.join(format!("temp{n}_label")));
                    (label.ok()?.trim() == wanted)
                        .then(|| there(folder.join(format!("temp{n}_input"))))?
                })
            })
        };
        Self {
            busy: there(card.join("gpu_busy_percent")),
            degrees: labelled("edge")
                .or_else(|| labelled("pkg"))
                .or_else(|| first(&["temp1_input"])),
            hottest: labelled("junction"),
            watts: first(&["power1_average", "power1_input"]),
            clock: first(&["freq1_input"]),
            used: there(card.join("mem_info_vram_used")),
            memory: there(card.join("mem_info_vram_total")),
        }
    }

    fn read(&self) -> Seen {
        let of = |path: &Option<PathBuf>| number(path.as_deref()?);
        let scaled = |path, by: f64| of(path).map(|value| (value as f64 / by) as f32);
        Seen {
            busy: scaled(&self.busy, 1.0),
            degrees: scaled(&self.degrees, 1e3),
            hottest: scaled(&self.hottest, 1e3),
            watts: scaled(&self.watts, 1e6),
            megahertz: scaled(&self.clock, 1e6),
            used: of(&self.used),
            memory: of(&self.memory),
        }
    }
}

pub struct Sensors {
    last: Arc<Mutex<Seen>>,
    over: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl Sensors {
    /// Of the card at that place of the bus; of one that isn't on it, nothing.
    pub fn of(bus: Option<&str>) -> Self {
        let card = bus.map(|bus| Path::new("/sys/bus/pci/devices").join(bus));
        let (last, over) = (
            Arc::new(Mutex::new(Seen::default())),
            Arc::new(AtomicBool::new(false)),
        );
        let thread = card.map(|card| {
            let (last, over) = (last.clone(), over.clone());
            std::thread::spawn(move || {
                let places = Places::of(&card);
                while !over.load(Ordering::Relaxed) {
                    let seen = places.read();
                    if let Ok(mut last) = last.lock() {
                        *last = seen;
                    }
                    std::thread::sleep(EVERY);
                }
            })
        });
        Self { last, over, thread }
    }

    pub fn last(&self) -> Seen {
        self.last.lock().map(|seen| *seen).unwrap_or_default()
    }

    pub fn close(mut self) {
        self.over.store(true, Ordering::Relaxed);
        if let Some(thread) = self.thread.take() {
            // It has nothing to say if it ended badly: what it read is all there is.
            let _ = thread.join();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn card(name: &str, files: &[(&str, &str)]) -> PathBuf {
        let folder = std::env::temp_dir().join(format!("silux-gpu-{name}-{}", std::process::id()));
        for (file, says) in files {
            let path = folder.join(file);
            std::fs::create_dir_all(path.parent().expect("it has one")).expect("it can be made");
            std::fs::write(path, says).expect("it can be written");
        }
        folder
    }

    #[test]
    fn amd_says_all_of_it() {
        let folder = card(
            "amd",
            &[
                ("hwmon/hwmon3/temp1_label", "edge\n"),
                ("hwmon/hwmon3/temp1_input", "52000\n"),
                ("hwmon/hwmon3/temp2_label", "junction\n"),
                ("hwmon/hwmon3/temp2_input", "71000\n"),
                ("hwmon/hwmon3/power1_average", "301000000\n"),
                ("hwmon/hwmon3/freq1_input", "2950000000\n"),
                ("gpu_busy_percent", "97\n"),
                ("mem_info_vram_used", "4000000000\n"),
                ("mem_info_vram_total", "17095983104\n"),
            ],
        );
        let seen = Places::of(&folder).read();
        assert_eq!((seen.degrees, seen.hottest), (Some(52.0), Some(71.0)));
        assert_eq!((seen.watts, seen.megahertz), (Some(301.0), Some(2950.0)));
        assert_eq!(seen.busy, Some(97.0));
        assert_eq!(
            (seen.used, seen.memory),
            (Some(4_000_000_000), Some(17_095_983_104))
        );
        std::fs::remove_dir_all(folder).expect("it was made here");
    }

    /// Without its folder, or with one that says nothing, there is nothing: neither a
    /// nought nor an error.
    #[test]
    fn what_is_not_said_is_not_made_up() {
        assert_eq!(Places::of(Path::new("/nowhere")).read(), Seen::default());
        let folder = card("dumb", &[("hwmon/hwmon1/power1_average", "\n")]);
        assert_eq!(Places::of(&folder).read(), Seen::default());
        std::fs::remove_dir_all(folder).expect("it was made here");
        assert_eq!(Sensors::of(None).last(), Seen::default());
    }
}
