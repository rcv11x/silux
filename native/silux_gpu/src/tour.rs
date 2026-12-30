//! A way through the museum out of a file, that isn't the guard's round: where one is every so
//! many seconds, and what is between, as somebody walks it. With `--views` and `--round`
//! together, to film it, or with `--views` and `--test`, to time it; the round there is
//! knows nothing of it.
//!
//! A line to each place: the second, the eye, what it looks at, the lens, the moment of the
//! museum it is and how much of the torch is on. And, if the hand doesn't point at what one
//! looks at, how many metres under it. That moment may go back where nothing of the museum is
//! seen, on some stairs: two lines a hair apart say so. And if its last line is `the end`,
//! from its last place one sees how the last case bursts: see `ending.rs`.

use std::f32::consts::{PI, TAU};
use std::path::Path;

use glam::{Vec2, Vec3, Vec4};

use crate::ending;
use crate::gait::{Paces, Stands};
use crate::gpu::Error;
use crate::museum::{Museum, Stretches, END};
use crate::pilots::Inside;
use crate::scene::Shot;

/// How much a second the eye gets used to another light, as walking free.
const GETS_USED: f32 = 1.5;
/// How many times a second what depends on what came before is worked out.
const WORKED: f32 = 60.0;
/// Two places nearer than this, in seconds, aren't a way: from one to the other it jumps.
const JUMPS: f32 = 0.05;
/// Metres to a step, as in `gait.rs`; how much the head goes up with each, that is only told if
/// one looks for it, or it would make whoever watches dizzy; and how fast one walks for it to be
/// all of that.
const STEP: f32 = 0.72;
const RISES: f32 = 0.0022;
const WALKS: f32 = 1.0;
/// How hard the hand with the torch goes after the eyes, and how soon it calms down: it gets
/// there a little late and goes past by next to nothing. And how much its pulse moves it, in
/// radians.
const PULL: f32 = 8.0;
const CALM: f32 = 0.85;
const PULSE: f32 = 0.0035;
/// A room one is in for less than this, in seconds, is only a door one goes by.
const GOES_BY: f32 = 1.2;
/// How long what is seen takes to be the end's own, that begins where the way stops.
const JOINS: f32 = 0.8;
const THE_END: &str = "the end";

#[derive(Clone, Copy, Debug, PartialEq)]
struct Place {
    second: f32,
    /// The eye, what it looks at, the lens, the moment, the torch and how far under what one
    /// looks at it points, one after another.
    is: [f32; TOLD],
}

const TOLD: usize = 10;

/// What a moment owes to the ones before it. Worked out before it begins, for a picture to be
/// the same however fast the card goes.
#[derive(Clone, Copy, Debug, Default)]
struct Worked {
    /// How bright it is seen, by then, and for how long one has been among the servers.
    exposure: f32,
    inside: Inside,
    /// How many metres one has walked and how much of a walk it is, from nought to one.
    gone: f32,
    walking: f32,
    /// Where the hand points: round, and up.
    hand: Vec2,
}

pub struct Tour {
    places: Vec<Place>,
    /// Whether the last case bursts before one's eyes once it is over.
    ends: bool,
    worked: Vec<Worked>,
    /// How the guard walks it: see `gait.rs`.
    paces: Option<Paces>,
    stretches: Stretches,
}

/// The shortest way round from an angle to another.
fn turned(angle: f32) -> f32 {
    (angle + PI).rem_euclid(TAU) - PI
}

/// Which way that is: round, and up.
fn angles_of(way: Vec3) -> Vec2 {
    Vec2::new(way.y.atan2(way.x), way.z.atan2(way.truncate().length()))
}

fn eased(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

impl Tour {
    /// Through that museum, by who sees it as `like`.
    pub fn read(path: &Path, museum: &Museum, like: &Shot) -> Result<Self, Error> {
        let mut tour = Self::told(&std::fs::read_to_string(path)?)?;
        let used = 1.0 - (-GETS_USED / WORKED).exp();
        let (mut now, mut pulls) = (Worked::default(), Vec2::ZERO);
        let mut worked = Vec::new();
        for n in 0..(tour.walks() * WORKED) as usize + 2 {
            let second = n as f32 / WORKED;
            let ([lit, unlit], torch) = tour.stands(museum, second, like);
            let to = unlit.exposure + (lit.exposure - unlit.exposure) * torch;
            let under = Vec3::Z * tour.at(second)[9];
            let points = angles_of(lit.target - under - lit.at);
            if n == 0 {
                (now.exposure, now.hand) = (to, points);
            }
            now.exposure += (to - now.exposure) * used;
            let off = Vec2::new(turned(points.x - now.hand.x), points.y - now.hand.y);
            pulls += (off * PULL * PULL - pulls * 2.0 * CALM * PULL) / WORKED;
            now.hand += pulls / WORKED;
            let speed = tour.speed(second);
            now.gone += speed / WORKED;
            now.walking = eased(speed / WALKS);
            worked.push(now);
            now.inside.go_on(1.0 / WORKED, museum.which(lit.at));
        }
        tour.worked = worked;
        let looks = |second: f32| {
            let is = tour.at(second);
            let eye = Vec3::new(is[0], is[1], is[2]);
            (eye, Vec3::new(is[3], is[4], is[5]) - eye)
        };
        let ground = |at: Vec2, foot: f32| museum.ground_at(at, foot);
        let paces = Paces::of(tour.walks() + 1.0, &looks, &ground);
        let each = 0..=(tour.walks() * 20.0) as usize;
        let rooms = each.map(|n| {
            let second = n as f32 / 20.0;
            (second, museum.part(looks(second).0))
        });
        let mut stretches = stretches(rooms);
        if tour.ends {
            stretches.push((END, tour.walks(), tour.lasts()));
        }
        (tour.paces, tour.stretches) = (Some(paces), stretches);
        Ok(tour)
    }

    /// From where that way looks, all along it, and through which lens: before there is a
    /// museum to walk it in, for what it never gets near to have less detail (`afar.rs`).
    pub fn looks(path: &Path) -> Result<Vec<(Vec3, f32)>, Error> {
        Ok(Self::told(&std::fs::read_to_string(path)?)?.looked_from())
    }

    /// Whether that way ends with the last case.
    pub fn has_an_end(path: &Path) -> Result<bool, Error> {
        Ok(Self::told(&std::fs::read_to_string(path)?)?.ends)
    }

    /// For how many seconds that way lasts, with its end: before there is a museum to walk it in,
    /// for the menu to say it.
    pub fn how_long(path: &Path) -> Result<f32, Error> {
        Ok(Self::told(&std::fs::read_to_string(path)?)?.lasts())
    }

    fn looked_from(&self) -> Vec<(Vec3, f32)> {
        let all = 0..=(self.walks() * WORKED).ceil() as usize;
        let is = all.map(|n| self.at(n as f32 / WORKED));
        let way = is.map(|is| (Vec3::new(is[0], is[1], is[2]), is[6]));
        let end = (0..=(ending::LONG * 10.0) as usize).filter(|_| self.ends);
        way.chain(end.map(|n| (ending::stands(n as f32 / 10.0), ending::LENS)))
            .collect()
    }

    /// For how many seconds one walks, and for how many it lasts.
    fn walks(&self) -> f32 {
        self.places.last().map_or(0.0, |place| place.second)
    }

    pub fn lasts(&self) -> f32 {
        self.walks() + if self.ends { ending::LONG } else { 0.0 }
    }

    /// The parts it goes by, one after another: which one, and from when to when.
    pub fn stretches(&self) -> &Stretches {
        &self.stretches
    }

    /// In which of them one is by then.
    pub fn part(&self, second: f32) -> usize {
        let mut all = self.stretches.iter().rev();
        let here = all.find(|(_, from, _)| second >= *from);
        here.or(self.stretches.first())
            .map_or(0, |(part, ..)| *part)
    }

    fn told(text: &str) -> Result<Self, Error> {
        let mut places: Vec<Place> = Vec::new();
        let mut ends = false;
        for line in text.lines() {
            let line = line.split('#').next().unwrap_or_default().trim();
            if ends && !line.is_empty() {
                return Err(format!("{line}: it comes after the end").into());
            }
            if line == THE_END {
                ends = true;
                continue;
            }
            let numbers = line.split_whitespace().map(str::parse);
            let numbers = numbers.collect::<Result<Vec<f32>, _>>()?;
            let Some((second, is)) = numbers.split_first() else {
                continue;
            };
            let mut is = is.to_vec();
            if is.len() + 1 == TOLD {
                // Nothing said: at what one looks at.
                is.push(0.0);
            }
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
            ends,
            worked: Vec::new(),
            paces: None,
            stretches: Stretches::new(),
        })
    }

    /// Where one is at that second. It goes by each place as fast as from the one before it
    /// to the one after, so that nobody is seen to stop and start.
    fn at(&self, second: f32) -> [f32; TOLD] {
        let next = self.places.partition_point(|place| place.second <= second);
        let next = next.clamp(1, self.places.len() - 1);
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

    /// How fast one goes over the floor by then, in metres a second.
    fn speed(&self, second: f32) -> f32 {
        const NEAR: f32 = 0.10;
        let [one, other] = [second - NEAR, second + NEAR].map(|second| {
            let is = self.at(second);
            Vec2::new(is[0], is[1])
        });
        one.distance(other) / (2.0 * NEAR)
    }

    /// Where one stands then, with the torch on and with it out, and how much of it is on.
    fn stands(&self, museum: &Museum, second: f32, like: &Shot) -> ([Shot; 2], f32) {
        let is = self.at(second);
        let vec3 = |k: usize| Vec3::new(is[k], is[k + 1], is[k + 2]);
        let mut view = *like;
        (view.at, view.target, view.lens, view.time) = (vec3(0), vec3(3), is[6], is[7]);
        let both = [true, false].map(|lit| museum.stood(&view, lit));
        (both, is[8].clamp(0.0, 1.0))
    }

    /// What was worked out by then: the one before it and the one after, and how far between.
    fn worked(&self, second: f32) -> Option<(Worked, Worked, f32)> {
        let last = self.worked.len().checked_sub(1)?;
        let place = (second.max(0.0) * WORKED).min(last as f32);
        let one = *self.worked.get(place as usize)?;
        let other = self.worked.get(place as usize + 1).copied();
        Some((one, other.unwrap_or(one), place.fract()))
    }

    /// What is seen then, and how what changes by itself in the rooms that go apart is.
    pub fn seen(&self, museum: &Museum, second: f32, like: &Shot) -> (Shot, Vec4) {
        let gone = second - self.walks();
        let (seen, told) = self.walked(museum, second.min(self.walks()), like);
        if !self.ends || gone <= 0.0 {
            return (seen, told);
        }
        // From here on it is the end that says it, and it begins where one has stopped.
        let mut last = ending::view(museum, gone.min(ending::LONG - 1e-3), like, true);
        let share = eased(gone / JOINS);
        if share < 1.0 {
            last.at = seen.at.lerp(last.at, share);
            last.target = seen.target.lerp(last.target, share);
            last.torch_to = seen.torch_to.lerp(last.torch_to, share);
            for (one, other) in [
                (&mut last.lens, seen.lens),
                (&mut last.exposure, seen.exposure),
                (&mut last.watts, seen.watts),
            ] {
                *one = other + (*one - other) * share;
            }
            last.focus = last.target;
            last.held(Stands::at_rest(last.at, last.target - last.at));
        }
        (last, told)
    }

    /// The same, while one still walks.
    fn walked(&self, museum: &Museum, second: f32, like: &Shot) -> (Shot, Vec4) {
        let ([mut seen, _], torch) = self.stands(museum, second, like);
        seen.watts *= torch;
        let mut inside = Inside::default();
        if let Some((one, other, share)) = self.worked(second) {
            let between = |a: f32, b: f32| a + (b - a) * share;
            seen.exposure = between(one.exposure, other.exposure);
            inside = one.inside;
            // The head goes up over the foot that carries it, and what one looks at stays.
            let beat = between(one.gone, other.gone) / STEP;
            let walking = between(one.walking, other.walking);
            seen.at.z += RISES * walking * (beat * TAU).sin();
            // The hand comes a little after the eyes, and has its own pulse.
            let hand = one.hand + (other.hand - one.hand) * share;
            let pulse = Vec2::new((second * 2.1).sin(), (second * 1.3 + 0.7).sin()) * PULSE;
            let (round, up) = (hand + pulse).into();
            let way = (Vec2::from_angle(round) * up.cos()).extend(up.sin());
            seen.torch_to = seen.at + way * seen.at.distance(seen.target);
        }
        if let Some(stands) = self.paces.as_ref().and_then(|paces| paces.at(second)) {
            seen.held(stands);
        }
        (seen, inside.told(seen.time))
    }
}

/// The parts one goes by, out of which one it is at each moment: without those that are only
/// gone by.
fn stretches(rooms: impl Iterator<Item = (f32, usize)>) -> Stretches {
    let mut found = Stretches::new();
    for (now, room) in rooms {
        match found.last_mut() {
            Some((last, _, to)) if *last == room => *to = now,
            _ => found.push((room, now, now)),
        }
    }
    let mut kept = Stretches::new();
    for (room, from, to) in found {
        match kept.last_mut() {
            Some((last, _, till)) if *last == room || to - from < GOES_BY => *till = to,
            Some((_, _, till)) => {
                // One ends where the next begins.
                *till = from;
                kept.push((room, from, to));
            }
            None => kept.push((room, from, to)),
        }
    }
    kept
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
        assert!((tour.speed(1.5) - 1.0).abs() < 0.1, "{}", tour.speed(1.5));
        // Before it begins and once it is over, one is still there.
        assert_eq!(tour.at(-1.0), tour.at(0.0));
        assert_eq!(tour.at(9.0), tour.at(6.0));
    }

    /// What is near any place of it keeps its detail: no step of it is left out, nor its
    /// longest lens; and what one sees burst is seen from near.
    #[test]
    fn it_looks_from_all_along_it() {
        let tour = Tour::told(WAY).unwrap();
        let looks = tour.looked_from();
        for place in &tour.places {
            let eye = Vec3::new(place.is[0], place.is[1], place.is[2]);
            let near = looks.iter().map(|(at, _)| at.distance(eye));
            assert!(near.fold(f32::MAX, f32::min) < 0.02, "{eye}");
        }
        assert!(looks
            .windows(2)
            .all(|two| two[0].0.distance(two[1].0) < 0.05));
        assert_eq!(
            looks.iter().map(|(_, lens)| *lens).fold(0.0, f32::max),
            35.0
        );
        let ends = Tour::told(&format!("{WAY}\nthe end\n")).unwrap();
        let near = ending::stands(ending::TURNS);
        let near = (ends.looked_from().iter()).any(|(at, _)| at.distance(near) < 0.05);
        assert!(near && ends.lasts() == tour.lasts() + ending::LONG);
    }

    #[test]
    fn the_museum_may_go_back_and_nobody_moves() {
        let tour = Tour::told(WAY).unwrap();
        let (before, after) = (tour.at(3.999), tour.at(4.011));
        assert!((before[7] - 14.0).abs() < 0.01 && (after[7] - 80.0).abs() < 0.01);
        assert!((before[0] - after[0]).abs() < 0.02 && before[8] > 0.99 && after[8] < 0.01);
    }

    /// One after another, as they are gone by: twice, if one comes back; and a door that is
    /// only gone by isn't one of them.
    #[test]
    fn every_part_it_goes_by_is_told_in_its_order() {
        let rooms = [
            (4, 8.0),
            (5, 6.0),
            (1, 0.6),
            (0, 9.0),
            (3, 7.0),
            (8, 5.0),
            (3, 4.0),
        ];
        let mut now = 0.0;
        let each = rooms.into_iter().flat_map(|(room, long)| {
            let from = now;
            now += long;
            (0..(long * 20.0) as usize).map(move |n| (from + n as f32 / 20.0, room))
        });
        let found = stretches(each);
        let order: Vec<_> = found.iter().map(|(room, ..)| *room).collect();
        assert_eq!(order, [4, 5, 0, 3, 8, 3]);
        for two in found.windows(2) {
            assert!((two[0].2 - two[1].1).abs() < 0.06, "{two:?}");
        }
        assert!((found[1].2 - 14.6).abs() < 0.06, "{found:?}");
    }

    /// The torch may point under what one looks at, as whoever is before a mirror does.
    #[test]
    fn the_hand_may_point_lower() {
        let under = |text: &str| Tour::told(text).unwrap().at(0.5)[9];
        assert_eq!(
            under("0 0 0 1.6 0 1 1.6 35 0 1\n1 0 0 1.6 0 1 1.6 35 1 1"),
            0.0
        );
        let lower = under("0 0 0 1.6 0 1 1.6 35 0 1 0.4\n1 0 0 1.6 0 1 1.6 35 1 1 0.2");
        assert!((lower - 0.3).abs() < 1e-5, "{lower}");
    }

    #[test]
    fn what_makes_no_sense_is_said() {
        assert!(Tour::told("0 1 2 3").is_err());
        assert!(Tour::told("1 0 0 0 0 0 0 0 0 0\n1 0 0 0 0 0 0 0 0 0").is_err());
        assert!(Tour::told("# nothing").is_err());
        assert!(Tour::told(&format!("{WAY}\nthe end\n7 4 2 1.6 4 3 1.6 35 83 0")).is_err());
    }
}
