//! The little curve in the corner: how long each picture of the last ten seconds took.
//! It moves with every picture, so the card draws it, out of these numbers:
//! `show.frag`.

use bytemuck::{Pod, Zeroable};

/// How many places it has across, and how many seconds they are.
pub const PLACES: usize = 208;
pub const LONG: f32 = 10.0;
const EACH: f32 = LONG / PLACES as f32;
/// How many milliseconds its height can be. Only from one of these to another, and not
/// often: with a scale that jumps there is nothing to read.
const HEIGHTS: [f32; 8] = [5.0, 10.0, 20.0, 40.0, 80.0, 160.0, 320.0, 1000.0];
/// How much taller than the usual picture it is, and for how long a smaller one has to
/// do before it is taken.
const ROOM: f32 = 1.7;
const PATIENCE: f32 = 6.0;

/// As `show.frag` has it.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct Told {
    /// How much of the newest place is full.
    pub phase: f32,
    /// Milliseconds: the height of it all, on its way to the one it says, and the mean.
    pub height: f32,
    pub mean: f32,
    unused: f32,
    /// From the oldest: what its pictures took, and the longest if it was a jolt.
    pub each: [[f32; 2]; PLACES],
}

/// Some of the pictures: how many, how long they took and the jolt, if there was one.
#[derive(Clone, Copy, Default)]
struct Place {
    pictures: f32,
    /// Milliseconds by how long they lasted, for one that takes up several places to
    /// be in all of them.
    sum: f32,
    seconds: f32,
    jolt: f32,
}

pub struct Trace {
    /// Round and round; `next`, the one being filled.
    places: [Place; PLACES],
    next: usize,
    /// Which of the heights it has, the one that is seen, and for how long a smaller
    /// one would have done.
    height: usize,
    seen: f32,
    small: f32,
}

impl Default for Trace {
    fn default() -> Self {
        Self {
            places: [Place::default(); PLACES],
            next: 0,
            height: 2,
            seen: HEIGHTS[2],
            small: 0.0,
        }
    }
}

impl Trace {
    /// The usual picture of all there is, in milliseconds.
    pub fn mean(&self) -> Option<f32> {
        let all = self.places.iter();
        let (pictures, seconds) = all.fold((0.0, 0.0), |(pictures, seconds), place| {
            (pictures + place.pictures, seconds + place.seconds)
        });
        (pictures > 0.0).then(|| seconds * 1000.0 / pictures)
    }

    /// The height it says it has.
    pub fn height(&self) -> f32 {
        HEIGHTS[self.height]
    }

    /// Whether a picture that long is a jolt, and not just a slow one.
    fn is_jolt(&self, took: f32) -> bool {
        self.mean()
            .is_some_and(|mean| took > mean * 2.0 && took > mean + 4.0)
    }

    pub fn add(&mut self, seconds: f32) {
        let took = seconds * 1000.0;
        let jolt = if self.is_jolt(took) { took } else { 0.0 };
        // More than all of it would only be written over itself.
        let mut left = seconds.min(LONG);
        while left > 0.0 {
            let place = &mut self.places[self.next];
            let part = left.min(EACH - place.seconds);
            place.pictures += part / seconds;
            place.sum += took * part;
            place.seconds += part;
            place.jolt = place.jolt.max(jolt);
            left -= part;
            if place.seconds >= EACH - 1e-6 {
                self.next = (self.next + 1) % PLACES;
                self.places[self.next] = Place::default();
            } else if part <= 0.0 {
                break;
            }
        }
        self.settle(seconds);
    }

    fn settle(&mut self, seconds: f32) {
        let wanted = self.mean().unwrap_or_default() * ROOM;
        let fits = HEIGHTS.iter().position(|height| *height >= wanted);
        let fits = fits.unwrap_or(HEIGHTS.len() - 1);
        self.small = if fits < self.height {
            self.small + seconds
        } else {
            0.0
        };
        if fits > self.height || self.small > PATIENCE {
            (self.height, self.small) = (fits, 0.0);
        }
        self.seen += (self.height() - self.seen) * (1.0 - (-seconds * 7.0).exp());
    }

    pub fn told(&self) -> Told {
        let mean = self.mean().unwrap_or_default();
        Told {
            phase: (self.places[self.next].seconds / EACH).clamp(0.0, 1.0),
            height: self.seen,
            mean,
            unused: 0.0,
            each: std::array::from_fn(|n| {
                let place = self.places[(self.next + 1 + n) % PLACES];
                let took = if place.seconds > 0.0 {
                    place.sum / place.seconds
                } else {
                    0.0
                };
                [took, place.jolt]
            }),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(trace: &mut Trace, took: f32, seconds: f32) {
        (0..(seconds / took) as usize).for_each(|_| trace.add(took));
    }

    #[test]
    fn it_has_the_last_ten_seconds_and_no_more() {
        let mut trace = Trace::default();
        run(&mut trace, 0.02, 30.0);
        assert!(trace.mean().is_some_and(|mean| (mean - 20.0).abs() < 0.01));
        run(&mut trace, 0.01, 10.2);
        assert!(trace.mean().is_some_and(|mean| (mean - 10.0).abs() < 0.2));
        // A picture as long as several places is in all of them.
        let mut slow = Trace::default();
        run(&mut slow, 0.25, 20.0);
        let told = slow.told();
        assert!(told.each[..PLACES - 1]
            .iter()
            .all(|[took, _]| (took - 250.0).abs() < 0.5));
        slow.add(60.0);
        assert!((0.0..=1.0).contains(&slow.told().phase));
    }

    #[test]
    fn a_jolt_is_told_apart_and_leaves_with_its_place() {
        let mut trace = Trace::default();
        run(&mut trace, 0.01, 5.0);
        trace.add(0.045);
        run(&mut trace, 0.01, 1.0);
        let jolts = |trace: &Trace| {
            trace
                .told()
                .each
                .iter()
                .filter(|[_, jolt]| *jolt > 0.0)
                .count()
        };
        assert!((1..=2).contains(&jolts(&trace)));
        run(&mut trace, 0.01, 10.0);
        assert_eq!(jolts(&trace), 0);
        // Half as fast from here on is slower, but it isn't a jolt.
        run(&mut trace, 0.0185, 3.0);
        assert_eq!(jolts(&trace), 0);
    }

    /// It grows at once and shrinks with patience, and what comes and goes doesn't
    /// move it.
    #[test]
    fn its_height_does_not_jump() {
        let mut trace = Trace::default();
        run(&mut trace, 0.01, 12.0);
        assert_eq!(trace.height(), 20.0);
        run(&mut trace, 0.02, 12.0);
        assert_eq!(trace.height(), 40.0);
        let mut changes = 0;
        let mut last = trace.height();
        for _ in 0..10 {
            for took in [0.0105, 0.013] {
                run(&mut trace, took, 2.0);
                changes += usize::from(trace.height() != last);
                last = trace.height();
            }
        }
        assert!(changes <= 1, "{changes} changes");
        // And what is seen gets there little by little.
        let before = trace.told().height;
        run(&mut trace, 0.06, 0.1);
        assert!(trace.told().height <= before.max(40.0) * 2.6);
    }
}
