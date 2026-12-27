//! What changes by itself in the rooms that go apart. In the one of the servers, somebody
//! comes in and the lamps go out: there is only the light of the pilots, each at its own
//! pace, until little by little all of them beat as one, as the S does. In the lavatories, a
//! tube that never quite comes on.
//!
//! None of it is in the round, and nothing changes three times in a second.

use glam::Vec4;

use crate::lamps::failing;

/// Which room it is, as `apart.py` numbers them.
pub const SERVERS: u32 = 1;
/// The marks of a shape's `switch` for the light of the servers' lamps, and for the one of
/// the tube that fails, that comes next: they are the first two of what is told to the
/// shaders. `traced.glsl` and `room_to_engine.py` have it too.
const LAMPS: u32 = 40;
/// Seconds in the dark room: when its lamps go, and between when and when the pilots find
/// each other.
const GOES_DARK: [f32; 2] = [0.9, 1.7];
const TOGETHER: [f32; 2] = [8.0, 15.0];
/// How much of its lamps stays on: a night light, for the aisle to be seen from end to end and
/// the pilots to be still what there is to see.
const LEFT: f32 = 0.085;

fn eased([from, to]: [f32; 2], now: f32) -> f32 {
    let share = ((now - from) / (to - from)).clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// For how long somebody has been among the servers. Outside, they come back on.
#[derive(Clone, Copy, Debug, Default)]
pub struct Inside(f32);

impl Inside {
    pub fn go_on(&mut self, seconds: f32, room: u32) {
        self.0 = if room == SERVERS {
            self.0 + seconds
        } else {
            // It doesn't take as long to undo as it did to do.
            (self.0.min(GOES_DARK[1] + 0.5) - seconds).max(0.0)
        };
    }

    /// As it is some time after coming in, for a picture of it.
    pub fn settled(room: u32) -> Self {
        Self(if room == SERVERS { 30.0 } else { 0.0 })
    }

    /// How much each light with a switch of its own is on, and how much the pilots beat
    /// together.
    pub fn told(&self, moment: f32) -> Vec4 {
        Vec4::new(
            1.0 - (1.0 - LEFT) * eased(GOES_DARK, self.0),
            failing(moment),
            eased(TOGETHER, self.0),
            0.0,
        )
    }
}

/// How much of the light of that `switch` there is, if it is of one of these rooms.
pub fn level(told: Vec4, switch: u32) -> Option<f32> {
    let n = switch.checked_sub(LAMPS)? as usize;
    (n < 2).then(|| told[n])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_lamps_go_out_for_whoever_comes_in_and_come_back_after() {
        let mut inside = Inside::default();
        assert_eq!(inside.told(0.0).x, 1.0);
        for _ in 0..200 {
            inside.go_on(0.1, SERVERS);
        }
        let told = inside.told(0.0);
        assert!((told.x - LEFT).abs() < 1e-6 && told.z == 1.0);
        assert_eq!(told, Inside::settled(SERVERS).told(0.0));
        // However long one was in, out of there it takes as long.
        for _ in 0..25 {
            inside.go_on(0.1, 0);
        }
        assert_eq!((inside.told(0.0).x, inside.told(0.0).z), (1.0, 0.0));
    }

    /// They go all at once and once: it isn't a lamp that flickers.
    #[test]
    fn it_goes_dark_once() {
        let mut inside = Inside::default();
        let mut last = 1.0;
        for _ in 0..400 {
            inside.go_on(0.01, SERVERS);
            let now = inside.told(0.0).x;
            assert!(now <= last && last - now < 0.05);
            last = now;
        }
        assert!((last - LEFT).abs() < 1e-6);
    }

    #[test]
    fn only_these_rooms_have_these_switches() {
        let told = Vec4::new(0.3, 0.7, 1.0, 1.0);
        let level = |switch| level(told, switch);
        assert_eq!((level(LAMPS), level(LAMPS + 1)), (Some(0.3), Some(0.7)));
        assert_eq!([0, 3, 18, 39, 42].map(level), [None; 5]);
    }
}
