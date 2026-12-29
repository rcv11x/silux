//! What changes by itself in the rooms that go apart. In the one of the servers, that sleeps
//! in the dark, somebody comes in and it wakes up: the pilots of each cabinet after those of
//! the one before, from the door to the end, and its lamps little by little. From then on each
//! pilot blinks as what it is of reads, writes or sends (`pilots.glsl`). In the lavatories, a tube
//! that never quite comes on.
//!
//! But for the pilots, that are as small as a grain of rice, nothing changes three times in a
//! second.

use glam::Vec4;

use crate::lamps::failing;

/// Which room it is, as `apart.py` numbers them.
pub const SERVERS: u32 = 1;
/// The marks of a shape's `switch` for the light of the servers' lamps, and for the one of
/// the tube that fails, that comes next: they are the first two of what is told to the
/// shaders. `traced.glsl` and `room_to_engine.py` have it too.
const LAMPS: u32 = 40;
/// Between when and when its lamps come on, in seconds from when somebody comes in; how much
/// of them there is with nobody, for the aisle to be guessed from the door; and how much they
/// give at most, or they would leave the pilots, and the torch, with nothing to say.
const COME_ON: [f32; 2] = [0.8, 6.0];
const SLEEPS: f32 = 0.06;
const AWAKE: f32 = 0.22;
/// By then all of it is awake, and how much sooner it goes to sleep again than it woke up.
const WOKEN: f32 = 8.0;
const SOONER: f32 = 2.0;

fn eased([from, to]: [f32; 2], now: f32) -> f32 {
    let share = ((now - from) / (to - from)).clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// For how long somebody has been among the servers. Outside, they go back to sleep.
#[derive(Clone, Copy, Debug, Default)]
pub struct Inside(f32);

impl Inside {
    pub fn go_on(&mut self, seconds: f32, room: u32) {
        self.0 = if room == SERVERS {
            self.0 + seconds
        } else {
            (self.0.min(WOKEN) - SOONER * seconds).max(0.0)
        };
    }

    /// As it is some time after coming in, for a picture of it.
    pub fn settled(room: u32) -> Self {
        Self(if room == SERVERS { 30.0 } else { 0.0 })
    }

    /// How much each light with a switch of its own is on and, last, for how long somebody has
    /// been in there.
    pub fn told(&self, moment: f32) -> Vec4 {
        Vec4::new(
            SLEEPS + (AWAKE - SLEEPS) * eased(COME_ON, self.0),
            failing(moment),
            0.0,
            self.0,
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
    fn it_wakes_up_for_whoever_comes_in_and_goes_back_to_sleep() {
        let mut inside = Inside::default();
        assert_eq!((inside.told(0.0).x, inside.told(0.0).w), (SLEEPS, 0.0));
        for _ in 0..200 {
            inside.go_on(0.1, SERVERS);
        }
        let (told, settled) = (inside.told(0.0), Inside::settled(SERVERS).told(0.0));
        assert!((told.x - AWAKE).abs() < 1e-6 && told.x == settled.x);
        // However long one was in, out of there it takes as long.
        for _ in 0..45 {
            inside.go_on(0.1, 0);
        }
        assert_eq!((inside.told(0.0).x, inside.told(0.0).w), (SLEEPS, 0.0));
    }

    /// Its lamps come on once and little by little: it isn't a flash.
    #[test]
    fn its_lamps_come_on_once_and_slowly() {
        let mut inside = Inside::default();
        let mut last = SLEEPS;
        for _ in 0..1000 {
            inside.go_on(0.01, SERVERS);
            let now = inside.told(0.0).x;
            assert!(now >= last && now - last < 0.002);
            last = now;
        }
        assert!((last - AWAKE).abs() < 1e-6);
    }

    #[test]
    fn only_these_rooms_have_these_switches() {
        let told = Vec4::new(0.3, 0.7, 1.0, 1.0);
        let level = |switch| level(told, switch);
        assert_eq!((level(LAMPS), level(LAMPS + 1)), (Some(0.3), Some(0.7)));
        assert_eq!([0, 3, 18, 39, 42].map(level), [None; 5]);
    }
}
