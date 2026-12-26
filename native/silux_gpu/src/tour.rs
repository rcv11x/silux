//! A way through the museum out of a file, to see a round before it is one: where one is
//! every so many seconds, and what is between, as somebody walks it. With `--views` and
//! `--round` together; the round there is, and what a test measures, know nothing of it.
//!
//! A line to each place: the second, the eye, what it looks at, the lens, the moment of the
//! museum it is and how much of the torch is on. That moment may go back where nothing of
//! the museum is seen, on some stairs: two lines a hair apart say so.

use std::path::Path;

use glam::Vec3;

use crate::gpu::Error;
use crate::museum::Museum;
use crate::scene::Shot;

/// How much a second the eye gets used to another light, as walking free.
const GETS_USED: f32 = 1.5;
/// Two places nearer than this, in seconds, aren't a way: from one to the other it jumps.
const JUMPS: f32 = 0.05;

#[derive(Clone, Copy, Debug, PartialEq)]
struct Place {
    second: f32,
    /// The eye, what it looks at, the lens, the moment and the torch, one after another.
    is: [f32; 9],
}

pub struct Tour {
    places: Vec<Place>,
    exposure: Option<f32>,
}

impl Tour {
    pub fn read(path: &Path) -> Result<Self, Error> {
        Self::told(&std::fs::read_to_string(path)?)
    }

    fn told(text: &str) -> Result<Self, Error> {
        let mut places: Vec<Place> = Vec::new();
        for line in text.lines() {
            let line = line.split('#').next().unwrap_or_default();
            let numbers = line.split_whitespace().map(str::parse);
            let numbers = numbers.collect::<Result<Vec<f32>, _>>()?;
            let Some((second, is)) = numbers.split_first() else {
                continue;
            };
            let is = is.try_into().map_err(|_| {
                format!("{line}: a second, the eye, what it looks at, the lens, the moment and the torch")
            })?;
            if places.last().is_some_and(|last| last.second >= *second) {
                return Err(format!("{second}: it comes before the one over it").into());
            }
            let second = *second;
            places.push(Place { second, is });
        }
        if places.len() < 2 {
            return Err("a way has two places at least".into());
        }
        Ok(Self {
            places,
            exposure: None,
        })
    }

    /// Where one is at that second. It goes by each place as fast as from the one before it
    /// to the one after, so that nobody is seen to stop and start.
    fn at(&self, second: f32) -> [f32; 9] {
        let next = self.places.iter().position(|place| second < place.second);
        let next = next.unwrap_or(self.places.len() - 1).max(1);
        let (one, other) = (&self.places[next - 1], &self.places[next]);
        let long = other.second - one.second;
        let share = ((second - one.second) / long).clamp(0.0, 1.0);
        let pace = |n: usize, k: usize| {
            // At an end, or where it jumps, only what there is on this side.
            let near = |n: usize| (self.places[n].second - self.places[n - 1].second) < JUMPS;
            let before = if n > 0 && !near(n) { n - 1 } else { n };
            let after = if n + 1 < self.places.len() && !near(n + 1) {
                n + 1
            } else {
                n
            };
            let (a, b) = (&self.places[before], &self.places[after]);
            if before == after {
                0.0
            } else {
                (b.is[k] - a.is[k]) / (b.second - a.second)
            }
        };
        let (two, three) = (share * share, share * share * share);
        std::array::from_fn(|k| {
            // The museum's own time only goes on evenly, and so do the lens and the torch.
            if k >= 6 {
                return one.is[k] + (other.is[k] - one.is[k]) * share;
            }
            one.is[k] * (2.0 * three - 3.0 * two + 1.0)
                + pace(next - 1, k) * long * (three - 2.0 * two + share)
                + other.is[k] * (3.0 * two - 2.0 * three)
                + pace(next, k) * long * (three - two)
        })
    }

    /// What is seen then, `since` seconds after what was asked for before.
    pub fn seen(&mut self, museum: &Museum, second: f32, since: f32, like: &Shot) -> Shot {
        let is = self.at(second);
        let vec3 = |k: usize| Vec3::new(is[k], is[k + 1], is[k + 2]);
        let mut view = *like;
        (view.at, view.target, view.lens, view.time) = (vec3(0), vec3(3), is[6], is[7]);
        // Somebody who walks: the head goes up and down with each step, a hair.
        view.at.z += 0.006 * (second * 1.9 * std::f32::consts::TAU).sin();
        let torch = is[8].clamp(0.0, 1.0);
        let (lit, unlit) = (museum.stood(&view, true), museum.stood(&view, false));
        let mut seen = lit;
        seen.watts *= torch;
        let to = unlit.exposure + (lit.exposure - unlit.exposure) * torch;
        let from = self.exposure.unwrap_or(to);
        seen.exposure = from + (to - from) * (1.0 - (-since * GETS_USED).exp());
        self.exposure = Some(seen.exposure);
        seen
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const WAY: &str = "0 0 0 1.6 1 0 1.6 26 10 1   # it begins
        2 2 0 1.6 3 0 1.6 26 12 1
        4 4 0 1.6 5 0 1.6 26 14 1
        4.01 4 0 1.6 5 0 1.6 26 80 0
        6 4 2 1.6 4 3 1.6 35 82 0";

    #[test]
    fn it_goes_by_every_place_and_at_an_even_pace() {
        let tour = Tour::told(WAY).unwrap();
        for place in &tour.places {
            let there = tour.at(place.second);
            assert!(there
                .iter()
                .zip(place.is)
                .all(|(a, b)| (a - b).abs() < 1e-3));
        }
        // On a straight line, a metre a second all along it.
        let along: Vec<f32> = (0..=30).map(|k| tour.at(0.5 + k as f32 * 0.1)[0]).collect();
        for two in along.windows(2) {
            assert!((0.06..0.14).contains(&(two[1] - two[0])), "{two:?}");
        }
        // Before it begins and once it is over, one is still there.
        assert_eq!(tour.at(-1.0), tour.at(0.0));
        assert_eq!(tour.at(9.0), tour.at(6.0));
    }

    #[test]
    fn the_museum_may_go_back_and_nobody_moves() {
        let tour = Tour::told(WAY).unwrap();
        let (before, after) = (tour.at(3.999), tour.at(4.011));
        assert!((before[7] - 14.0).abs() < 0.01 && (after[7] - 80.0).abs() < 0.01);
        assert!((before[0] - after[0]).abs() < 0.02 && before[8] > 0.99 && after[8] < 0.01);
    }

    #[test]
    fn what_makes_no_sense_is_said() {
        assert!(Tour::told("0 1 2 3").is_err());
        assert!(Tour::told("1 0 0 0 0 0 0 0 0 0\n1 0 0 0 0 0 0 0 0 0").is_err());
        assert!(Tour::told("# nothing").is_err());
    }
}
