//! How the computer is set up while it is tested: the card's power limit and what has
//! been changed of its clocks and voltage, which processor there is and whether other
//! programs use the card. Without it two results can't be told apart, that is what one
//! wants when trying an undervolt. Only what anybody can read; the rest isn't known.

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

/// What the card's driver says of how it is set.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Tuning {
    /// Watts: the limit there is, and the one it came with.
    pub limit: Option<f32>,
    pub usual: Option<f32>,
    /// `auto`, or what else somebody chose.
    pub level: Option<String>,
    /// Each of the tables that can be changed, as the kernel calls it and with its
    /// lines as they are: offsets, clocks and voltages. Only AMD's driver has them, and
    /// only where changing them is allowed.
    pub changed: Option<BTreeMap<String, Vec<String>>>,
}

/// `OD_VDDGFX_OFFSET:` and its lines, one table after another. How far each can go isn't
/// a setting.
fn tables(told: &str) -> BTreeMap<String, Vec<String>> {
    let mut found: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut now = None;
    for line in told.lines().map(str::trim).filter(|line| !line.is_empty()) {
        match line
            .strip_suffix(':')
            .filter(|name| name.starts_with("OD_"))
        {
            Some("OD_RANGE") => now = None,
            Some(name) => now = Some(found.entry(name.to_owned()).or_default()),
            None => {
                if let Some(lines) = &mut now {
                    // As many spaces as the kernel puts to line them up say nothing.
                    lines.push(line.split_whitespace().collect::<Vec<_>>().join(" "));
                }
            }
        }
    }
    found
}

fn text(path: PathBuf) -> Option<String> {
    let found = std::fs::read_to_string(path).ok()?.trim().to_owned();
    (!found.is_empty()).then_some(found)
}

impl Tuning {
    /// Of the card at that place of the bus.
    pub fn of(bus: Option<&str>) -> Self {
        let card = bus.map(|bus| Path::new("/sys/bus/pci/devices").join(bus));
        card.map(|card| Self::read(&card)).unwrap_or_default()
    }

    fn read(card: &Path) -> Self {
        let folders = std::fs::read_dir(card.join("hwmon")).into_iter().flatten();
        let folders: Vec<_> = folders.flatten().map(|entry| entry.path()).collect();
        let watts = |name: &str| {
            let each = folders.iter().find_map(|folder| text(folder.join(name)));
            each?.parse::<f32>().ok().map(|micro| micro / 1e6)
        };
        let changed = text(card.join("pp_od_clk_voltage")).map(|told| tables(&told));
        Self {
            limit: watts("power1_cap"),
            usual: watts("power1_cap_default"),
            level: text(card.join("power_dpm_force_performance_level")),
            changed: changed.filter(|tables| !tables.is_empty()),
        }
    }
}

/// The processor's name, as it says it.
pub fn processor() -> Option<String> {
    named(&std::fs::read_to_string("/proc/cpuinfo").ok()?)
}

fn named(told: &str) -> Option<String> {
    let line = told.lines().find(|line| line.starts_with("model name"))?;
    let name = line.split_once(':')?.1.split_whitespace();
    let name = name.collect::<Vec<_>>().join(" ");
    (!name.is_empty()).then_some(name)
}

/// How long the card has worked for everybody else, in seconds since each began: of the
/// programs whose accounts can be read, that are those of whoever runs the test. Which
/// ones they are isn't kept, nor told.
#[derive(Clone, Debug, Default)]
pub struct Others(BTreeMap<u64, f64>);

impl Others {
    pub fn now(bus: Option<&str>) -> Option<Self> {
        let bus = bus?;
        let own = std::process::id().to_string();
        let mut found = BTreeMap::new();
        for entry in std::fs::read_dir("/proc").ok()?.flatten() {
            let name = entry.file_name();
            let is_program = name.to_str().is_some_and(|name| {
                name != own && name.bytes().all(|letter| letter.is_ascii_digit())
            });
            if !is_program {
                continue;
            }
            let files = std::fs::read_dir(entry.path().join("fdinfo"));
            for file in files.into_iter().flatten().flatten() {
                let told = std::fs::read_to_string(file.path()).unwrap_or_default();
                if let Some((client, seconds)) = worked(&told, bus) {
                    found.insert(client, seconds);
                }
            }
        }
        Some(Self(found))
    }

    /// What share of the `seconds` since `before` the card worked for them. Who has come
    /// since counts from nothing.
    pub fn share_since(&self, before: &Self, seconds: f64) -> Option<f32> {
        let each = self.0.iter().map(|(client, now)| {
            let then = before.0.get(client).copied().unwrap_or_default();
            (now - then).max(0.0)
        });
        (seconds > 0.0).then(|| (each.sum::<f64>() / seconds) as f32)
    }
}

/// Out of what the kernel tells of an open device: which client of that card it is, and
/// for how many seconds it has made it draw and compute.
fn worked(told: &str, bus: &str) -> Option<(u64, f64)> {
    let of = |name: &str| {
        let line = told.lines().find_map(|line| line.strip_prefix(name))?;
        Some(line.trim_start_matches(':').trim())
    };
    if of("drm-pdev")? != bus {
        return None;
    }
    let client = of("drm-client-id")?.parse().ok()?;
    let nanoseconds = |name| -> Option<f64> { of(name)?.strip_suffix(" ns")?.parse().ok() };
    let names = ["drm-engine-gfx", "drm-engine-render", "drm-engine-compute"];
    let all: Vec<f64> = names.into_iter().filter_map(nanoseconds).collect();
    (!all.is_empty()).then(|| (client, all.iter().sum::<f64>() / 1e9))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// As an RX 9070 XT says it with an undervolt, and with what each can go to, that is
    /// left out.
    #[test]
    fn an_undervolt_is_told_as_the_kernel_does() {
        let told = "OD_SCLK_OFFSET:\n0Mhz\nOD_MCLK:\n0:      97Mhz\n1:     1350MHz\n\
                    OD_VDDGFX_OFFSET:\n-75mV\nOD_RANGE:\nSCLK_OFFSET:    -500Mhz       1000Mhz\n";
        let found = tables(told);
        assert_eq!(found["OD_VDDGFX_OFFSET"], ["-75mV"]);
        assert_eq!(found["OD_MCLK"], ["0: 97Mhz", "1: 1350MHz"]);
        assert_eq!(found.len(), 3);
        assert!(tables("").is_empty());
    }

    #[test]
    fn what_cannot_be_read_is_not_known() {
        assert_eq!(Tuning::read(Path::new("/nowhere")), Tuning::default());
        assert_eq!(Tuning::of(None), Tuning::default());
        assert!(Others::now(None).is_none());
    }

    #[test]
    fn the_processor_is_named_once() {
        let told =
            "processor\t: 0\nmodel name\t: A  Processor 8-Core\nprocessor\t: 1\nmodel name\t: B\n";
        assert_eq!(named(told).as_deref(), Some("A Processor 8-Core"));
        assert_eq!(named("processor\t: 0\n"), None);
    }

    #[test]
    fn only_what_is_done_meanwhile_and_on_that_card_counts() {
        let told = |bus: &str, client: u64, gfx: u64| {
            format!("drm-driver:\tamdgpu\ndrm-client-id:\t{client}\ndrm-pdev:\t{bus}\ndrm-engine-gfx:\t{gfx} ns\ndrm-engine-compute:\t0 ns\n")
        };
        let here = "0000:0c:00.0";
        assert_eq!(worked(&told(here, 7, 2_000_000_000), here), Some((7, 2.0)));
        assert_eq!(worked(&told("0000:01:00.0", 7, 5), here), None);
        assert_eq!(worked("pos:\t0\n", here), None);
        let (before, now) = (
            Others(BTreeMap::from([(7, 10.0), (8, 1.0)])),
            Others(BTreeMap::from([(7, 12.0), (9, 1.0)])),
        );
        assert_eq!(now.share_since(&before, 100.0), Some(0.03));
        assert_eq!(now.share_since(&before, 0.0), None);
    }
}
