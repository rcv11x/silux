//! Whether the card already has work to do before a test: a figure taken while
//! something else uses it isn't the card's.

use std::path::Path;
use std::time::Duration;

/// Over this, somebody else is using it. A desktop at rest stays well under.
pub const TOO_BUSY: u32 = 12;

/// How busy the card at `bus` is, in percent, over a second and a half, or
/// nothing where its driver doesn't say (only AMD's does, in sysfs). Without
/// it nothing is claimed.
pub fn before(bus: &str) -> Option<u32> {
    let path = Path::new("/sys/bus/pci/devices")
        .join(bus)
        .join("gpu_busy_percent");
    let mut seen = Vec::new();
    for _ in 0..15 {
        seen.push(
            std::fs::read_to_string(&path)
                .ok()?
                .trim()
                .parse::<u32>()
                .ok()?,
        );
        std::thread::sleep(Duration::from_millis(100));
    }
    // The middle one: a single peak is the desktop drawing something.
    seen.sort_unstable();
    seen.get(seen.len() / 2).copied()
}
