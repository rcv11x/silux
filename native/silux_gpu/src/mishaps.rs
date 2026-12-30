//! What goes wrong along the round, a little more each time: valves of the great machine
//! that blow one after another until their shelf goes out, the old switchboard that bursts as
//! the television comes on and leaves half of the room in the dark, a lamp that explodes over
//! the way to the courtyard, and the smoke each of them leaves. Every round, at the same
//! moments.
//!
//! The light of the sparks is that of `SPARKS` in `moves.py`, that has the same times.

use std::f32::consts::TAU;

use glam::{Vec2, Vec3, Vec4};

use crate::debris::{chip, spark, under, Heap};
use crate::ending::{on_the_cable, Chance, Flight, How, Pile, BREAKS, G};
use crate::lamps::Told as Lamp;
use crate::scene::Shape;

/// The valves that blow: a row of the fifth rack, at the height of the eyes
/// (`great_machine.POPS`), as the guard comes to see what it is. When, and where the first
/// is and the way to the next.
pub const POPS: [f32; 6] = [28.8, 29.25, 29.65, 30.0, 30.35, 30.7];
const VALVE: Vec3 = Vec3::new(-6.76, 6.629, 1.555);
const NEXT: Vec3 = Vec3::new(0.0, 0.104, 0.0);
/// The shelf under theirs, where what hardly flies falls: how far out it is as high as that, how
/// much it goes down for each metre further, and where it ends (`great_machine.rack`).
const UNDER_IT: Slope = Slope {
    at: -6.57,
    high: 1.190,
    down: 0.445,
    ends: -6.43,
};
/// When the rest of their shelf goes out with them, and two corners of what it lights.
const SHELF_OUT: f32 = 30.85;
const SHELF: [Vec3; 2] = [Vec3::new(-7.10, 6.40, 1.41), Vec3::new(-6.42, 7.35, 1.70)];
/// The switchboard, with its loose cable by the black fuse (`traces.fuse_box`).
pub const BOARD: f32 = 62.3;
const FUSE: Vec3 = Vec3::new(20.37, 25.07, 1.60);
/// The lamp over the way to the courtyard (`details.over_the_way`).
pub const LAMP: f32 = 66.9;
pub const BULB: Vec3 = Vec3::new(12.8, 16.9, 2.48);
/// Where along the cable that goes to the last case it is worn, as `grey_museum.py` has its
/// tape, and when it throws sparks there.
const WORN: f32 = 8.0 / 15.0;
const ON_THE_WAY: [f32; 3] = [74.4, 83.4, 89.4];
/// And by the S, closer and closer together.
const LAST: [f32; 5] = [95.6, 98.0, 99.8, 101.3, 102.6];
const BY_THE_S: f32 = 13.0 / 15.0;
/// A pipe of the radiators that has never shut well.
const PIPE: Vec3 = Vec3::new(-7.12, 12.60, 0.24);

fn eased(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// How much light is left in the half of the tapes' room the switchboard feeds. It goes
/// at once and comes back in two goes, slowly: nothing there flashes.
pub fn fed(moment: f32) -> f32 {
    let gone = moment - BOARD;
    let falls = 1.0 - 0.90 * eased(gone / 0.12);
    let half = 0.34 * eased((gone - 1.7) / 0.5) - 0.18 * eased((gone - 2.6) / 0.5);
    let whole = 0.74 * eased((gone - 3.6) / 1.1);
    if gone < 0.0 {
        1.0
    } else {
        (falls + half + whole).min(1.0)
    }
}

/// How much the lamp over the way gives, before it bursts: too much, at the end.
pub fn burning(moment: f32) -> f32 {
    let gone = moment - LAMP;
    if gone >= 0.0 {
        // What flies off is still white hot for a moment.
        return if gone < 0.6 {
            1.32 * (-gone / 0.09).exp()
        } else {
            0.0
        };
    }
    0.55 + 0.05 * (moment * 2.1).sin() + 0.75 * eased((gone + 1.1) / 1.0)
}

/// Whether the first of the lamps that change is that one, and not the one that swings
/// over the valves: while nobody can see both.
pub fn is_over_the_way(moment: f32) -> bool {
    (BOARD - 3.0..LAMP + 1.2).contains(&moment)
}

/// The part of the museum that goes dark: from which `x` to which, past which `y`, and how
/// much is left of its light.
pub fn dark(moment: f32) -> Vec4 {
    Vec4::new(3.6, 7.6, 18.0, fed(moment))
}

/// The shelf that goes out: two corners of what it lights and, with the first, how much is
/// left of its light.
pub fn shelf(moment: f32) -> [Vec4; 2] {
    let left = 1.0 - 0.96 * eased((moment - SHELF_OUT) / 0.45);
    [SHELF[0].extend(left), SHELF[1].extend(0.0)]
}

/// The lamp over the way, in the place of the one that swings, while it burns. What
/// throws sparks has its own light (`lamps.rs`).
pub fn lamps(moment: f32, lamps: &mut [Lamp], strong: &mut Vec4) {
    if let (Some(lamp), true) = (lamps.first_mut(), is_over_the_way(moment)) {
        let light = Vec3::new(1.0, 0.72, 0.42) * 2.6 * burning(moment);
        let at = BULB + Vec3::Z * 0.02;
        let to = at - Vec3::Z + Vec3::X * 0.01;
        *lamp = Lamp::made((at, to), light, (128.0, 0.6, 6.5));
        strong.x = 0.0;
    }
    if let (Some(lamp), Some((at, ahead, much))) = (lamps.get_mut(2), glow(moment)) {
        // The switchboard's is nearly white; the valves', of coals.
        let tone = if moment < BOARD {
            Vec3::new(2.6, 1.05, 0.30)
        } else {
            Vec3::new(2.3, 1.45, 0.72)
        };
        let light = tone * much;
        *lamp = Lamp::made((at, at + ahead), light, (158.0, 0.9, 5.5));
    }
}

/// What the sparks of the valves and of the switchboard give while they fly: from where,
/// which way and how much. The first blow goes at once, and what rains after it, slowly.
fn glow(moment: f32) -> Option<(Vec3, Vec3, f32)> {
    let gone = moment - BOARD;
    if (0.0..4.0).contains(&gone) {
        let much = (-gone / 0.16).exp() + 0.42 * (-gone / 0.75).exp();
        // It goes with them: ahead and down, until they roll on the floor. What it lights
        // comes from lower and lower, and the shadows go up the walls.
        let ahead = Vec3::NEG_X * (0.12 + 0.62 * eased(gone / 1.1));
        let falls = (2.2 * gone * gone).clamp(0.0, FUSE.z - 0.30);
        let at = FUSE + ahead - Vec3::Z * falls;
        return Some((at, Vec3::NEG_X, eased(gone / 0.03) * much));
    }
    let last = (0..).zip(POPS).filter(|(_, when)| moment >= *when).last();
    let (n, when) = last.filter(|(_, when)| moment < when + 0.9)?;
    let gone = moment - when;
    // It goes down with them, and what it lights with it: first the valves beside it, then the
    // shelf where they jump.
    let falls = (1.6 * gone * gone).min(0.42);
    let at =
        VALVE + NEXT * n as f32 + Vec3::X * (0.20 + 0.10 * eased(gone / 0.6)) - Vec3::Z * falls;
    let much = 0.80 * (-gone / 0.15).exp() + 0.16 * (-gone / 0.45).exp();
    Some((at, Vec3::X, eased(gone / 0.04) * much))
}

/// The guard's coffee, that he has just poured: over the lid of his flask, where `pieces/desk.py`
/// has it, and how near one has to be for its steam to be there.
const CUP: Vec3 = Vec3::new(-3.968, -6.745, 0.790);
const BY_THE_CUP: f32 = 7.0;

/// Where there is smoke: its foot and how thick it is, and how long it has been rising,
/// how high it gets, how wide it opens and how much warm light there is round it. As
/// `air.frag` reads them. `eye`, who looks at it.
pub fn smoke(moment: f32, eye: Vec3) -> [[Vec4; 4]; 2] {
    let plume = |foot: Vec3, since: f32, much: f32, (high, wide): (f32, f32), lasts: f32| {
        let gone = moment - since;
        let left = eased(gone / 0.8) * (1.0 - eased((gone - lasts * 0.4) / (lasts * 0.6)));
        let told = Vec4::new(gone.max(0.0), high, wide, 0.0);
        (foot.extend(much * left), told)
    };
    // What burns there is rubber and cloth: dark smoke.
    let from = FUSE + Vec3::new(-0.16, 0.0, 0.10);
    let (foot, told) = plume(from, BOARD, 9.0, (2.9, 0.55), 20.0);
    // Dark, but not so much that a light behind it isn't seen in it.
    let boarded = (foot, told.with_w(-0.62));
    let burst = plume(BULB, LAMP, 1.8, (1.3, 0.20), 9.0);
    // The machine's: from the middle of the ones that have blown, before the racks and in
    // the light of all the others.
    let (foot, told) = plume(
        // Out of the shelf they are on: the one over it would be in its way.
        VALVE + NEXT * 2.5 + Vec3::new(0.35, 0.0, 0.03),
        POPS[0],
        4.6,
        (2.1, 0.30),
        16.0,
    );
    let blown = (foot, told.with_w(0.22));
    // And what is always there: by the pipe, until one is far; then, by the worn cable.
    let pipe = plume(PIPE, -20.0, 0.42, (1.5, 0.17), 1e4);
    let last = ON_THE_WAY.iter().rfind(|when| moment > **when);
    let worn = last.map(|when| plume(on_the_cable(WORN), *when, 0.7, (1.1, 0.16), 8.0));
    let always = if moment < 60.0 {
        pipe
    } else {
        worn.unwrap_or((Vec4::ZERO, Vec4::ZERO))
    };
    // One comes when the other is over: no two of them are seen from the same place.
    let first = if moment < BOARD { blown } else { boarded };
    // And by the S, from the second time its cable throws sparks.
    // It has gone by the time one is on the other side, or it would veil the S.
    let heats = plume(on_the_cable(BY_THE_S), LAST[1], 0.7, (1.2, 0.13), 9.0);
    // The coffee's is only seen by the desk, and none of the others is from there. It thins as one
    // goes away: at the end of its reach nobody sees it come or go.
    let far = eye.distance(CUP);
    let last = if far < BY_THE_CUP {
        let (foot, told) = plume(CUP, -100.0, 0.25, (0.34, 0.12), 1e5);
        let near = 1.0 - eased((far - 4.0) / (BY_THE_CUP - 4.0));
        (foot.truncate().extend(foot.w * near), told.with_w(0.13))
    } else {
        heats
    };
    let all = [first, burst, always, last];
    [all.map(|one| one.0), all.map(|one| one.1)]
}

/// What all of it adds to the scene: sparks, and the glass of the lamp. `slots`, how many
/// ways there are already; `swings`, where the lamp that has its moth hangs and what moves
/// it; and `open`, whether the cabinet a tape gets out of is open.
pub fn made(
    pile: &mut Pile,
    slots: usize,
    swings: Option<(Vec3, Option<usize>)>,
    open: bool,
) -> (Vec<Shape>, Vec<Flight>) {
    let (mut shapes, mut flights) = (Vec::new(), Vec::new());
    let mut chance = Chance::new(28_1210);
    let mut heap = Heap {
        pile,
        shapes: &mut shapes,
        flights: &mut flights,
        slots,
        chance: &mut chance,
        falls: Vec::new(),
    };
    let sparks = heap.open();
    for (n, when) in (0..).zip(POPS) {
        // Out of its cap, that is where it is joined to what feeds it: most fly over the rope
        // and down to the floor.
        let blows = Thrown {
            from: VALVE + NEXT * n as f32 + Vec3::new(0.02, 0.0, -0.05),
            when,
            long: 0.14,
            lasts: 1.7,
            many: 190,
            ahead: Vec3::new(0.90, 0.0, 0.55),
            fast: 2.3,
            far: 8.0,
            onto: None,
        };
        blows.on(&mut heap);
        // And what has hardly any strength falls on the shelf under it, jumps there two or
        // three times and goes out.
        let falls = Thrown {
            many: 120,
            far: 6.5,
            long: 0.24,
            lasts: 1.9,
            ahead: Vec3::new(0.42, 0.0, 0.40),
            fast: 0.85,
            onto: Some(UNDER_IT),
            ..blows
        };
        falls.on(&mut heap);
    }
    // And what drips from the shelf as it goes out.
    let drips = Thrown {
        from: VALVE + NEXT * 2.5 + Vec3::X * 0.10,
        when: SHELF_OUT,
        long: 1.3,
        lasts: 1.9,
        many: 170,
        ahead: Vec3::new(0.30, 0.0, 0.05),
        fast: 0.7,
        far: 7.0,
        onto: Some(UNDER_IT),
    };
    drips.on(&mut heap);
    // First all at once and then as a rain, for more than a second.
    let board = Thrown {
        from: FUSE,
        when: BOARD,
        long: 0.14,
        lasts: 1.9,
        many: 540,
        ahead: Vec3::new(-0.93, -0.10, 0.30),
        fast: 3.9,
        far: 10.0,
        onto: None,
    };
    board.on(&mut heap);
    let rains = Thrown {
        long: 2.0,
        lasts: 1.5,
        many: 460,
        fast: 1.4,
        ..board
    };
    rains.on(&mut heap);
    let lamp = Thrown {
        from: BULB,
        when: LAMP,
        long: 0.06,
        lasts: 1.1,
        many: 110,
        ahead: Vec3::NEG_Z * 0.6,
        fast: 1.5,
        far: 3.0,
        onto: None,
    };
    lamp.on(&mut heap);
    for when in ON_THE_WAY {
        // Up there, over one's head: they rain.
        let first = Thrown {
            from: on_the_cable(WORN),
            when,
            long: 0.12,
            lasts: 1.4,
            many: 160,
            ahead: Vec3::new(0.10, -0.10, 0.35),
            fast: 1.9,
            far: 7.0,
            onto: None,
        };
        first.on(&mut heap);
        let then = Thrown {
            when: when + 0.35,
            long: 0.40,
            many: 30,
            fast: 1.2,
            ..first
        };
        then.on(&mut heap);
    }
    for (n, when) in (0..).zip(LAST) {
        // More each time, until it bursts.
        let at_last = Thrown {
            from: on_the_cable(BY_THE_S),
            when,
            long: 0.14,
            lasts: 1.2,
            many: 80 + 45 * n,
            ahead: Vec3::new(0.25, -0.30, 0.80),
            fast: 1.6 + 0.4 * n as f32,
            far: 4.4,
            onto: None,
        };
        at_last.on(&mut heap);
    }
    heap.close_sparks(sparks);
    let glass = heap.open();
    for _ in 0..240 {
        // The bulb's, as thin as a nail; it falls, rings and stays there.
        let chance = &mut *heap.chance;
        let round = Vec2::from_angle(chance.from(0.0, TAU));
        let way = round * chance.from(0.1, 1.7);
        let how = How::Dropped {
            born: LAMP - BREAKS + chance.from(0.0, 0.03),
            way: way.extend(chance.from(-1.2, 1.1)),
            axis: chance.way(),
            spin: chance.from(5.0, 24.0),
            floor: 0.0025,
        };
        let size = 0.0025 + 0.013 * chance.next().powi(2);
        let from = BULB + chance.way() * 0.028;
        chip(&mut heap, from, size, how, Vec3::splat(0.004));
    }
    heap.close_glass(glass);
    if let Some((bulb, rides)) = swings {
        crate::moth::made(&mut heap, bulb, rides);
    }
    if open {
        crate::spill::made(&mut heap);
    }
    (shapes, flights)
}

/// Sparks thrown from a place, at a moment and for a while, towards one side.
struct Thrown {
    from: Vec3,
    when: f32,
    /// How long it goes on throwing them, and how long each lasts, more or less.
    long: f32,
    lasts: f32,
    many: usize,
    ahead: Vec3,
    fast: f32,
    /// From how far the guard sees them: see `spark`.
    far: f32,
    /// What they fall on before the floor, if there is something.
    onto: Option<Slope>,
}

/// Something that goes down along `x`.
#[derive(Clone, Copy)]
struct Slope {
    at: f32,
    high: f32,
    down: f32,
    ends: f32,
}

impl Slope {
    /// How high it is where what is thrown that way lands on it; nothing, if it flies over it.
    fn under(&self, from: Vec3, way: Vec3) -> Option<f32> {
        let drop = (from.z - self.high).max(0.0);
        let lands = (way.z + (way.z * way.z + 2.0 * G * drop).sqrt()) / G;
        let there = from.x + way.x * lands;
        // With room for its first jump: past the edge it would jump on nothing.
        let ends = there + way.x.max(0.0) * 0.25;
        (ends < self.ends).then(|| self.high - self.down * (there - self.at))
    }
}

impl Thrown {
    fn on(&self, heap: &mut Heap) {
        for _ in 0..self.many {
            let chance = &mut *heap.chance;
            let heavy = chance.next().powi(4);
            let aside = chance.way() * chance.from(0.15, 0.95);
            let way = (self.ahead + aside) * self.fast * chance.from(0.35, 1.25);
            let how = How::Spark {
                // Most at the beginning of it.
                born: self.when - BREAKS + self.long * chance.next().powf(1.7),
                way,
                floor: (self.onto.and_then(|slope| slope.under(self.from, way)))
                    .unwrap_or_else(|| under(self.from)),
                life: (chance.from(0.25, 0.85) + 0.9 * heavy) * self.lasts,
            };
            let place = self.from + chance.way() * 0.012;
            spark(heap, place, how, (way.length(), heavy), self.far);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn each() -> impl Iterator<Item = f32> {
        (0..112 * 60).map(|k| k as f32 / 60.0)
    }

    /// Half of the room goes dark once and comes back; it never does so three times in a
    /// second, nor jumps up.
    #[test]
    fn the_dark_is_no_flash() {
        let all: Vec<f32> = each().map(fed).collect();
        assert!(all.iter().all(|now| (0.0..=1.0).contains(now)));
        assert!(all.iter().fold(1.0_f32, |a, b| a.min(*b)) < 0.15);
        assert!((all[0] - 1.0).abs() < 1e-3 && all[all.len() - 1] > 0.99);
        assert!(all.windows(2).all(|two| two[1] - two[0] < 0.05));
        let turns = all.windows(3).filter(|three| {
            let (a, b) = (three[1] - three[0], three[2] - three[1]);
            (a > 1e-4 && b < -1e-4) || (a < -1e-4 && b > 1e-4)
        });
        assert!(turns.count() <= 4);
    }

    /// What it burns goes up to the end, and then there is nothing.
    #[test]
    fn the_lamp_burns_and_goes() {
        assert!(burning(LAMP - 0.05) > 1.1 * burning(LAMP - 2.0));
        assert!(burning(LAMP + 0.3) < 0.06 && burning(LAMP + 0.7) == 0.0);
        assert!(!is_over_the_way(30.0) && is_over_the_way(LAMP) && !is_over_the_way(80.0));
        // Its glass is told by the shader, that has the moment by itself: the same one.
        let shader = include_str!("../shaders/case.vert");
        assert!(shader.contains(&format!("frame.moon_light.w < {LAMP:.1} ?")));
    }

    /// No light of all of these gets brighter more than three times in a second, nor does
    /// one that isn't there give any.
    #[test]
    fn what_the_sparks_light_flickers_slowly() {
        let much = |now: f32| glow(now).map_or(0.0, |(_, _, much)| much);
        for all in [
            each().map(much).collect::<Vec<_>>(),
            each().map(burning).collect(),
        ] {
            let rises: Vec<usize> = (1..all.len() - 1)
                .filter(|k| all[*k] > all[k - 1] && all[*k] > all[k + 1] && all[*k] > 0.05)
                .collect();
            assert!(rises.windows(4).all(|four| four[3] - four[0] > 60));
        }
        assert_eq!((much(20.0), much(BOARD - 0.1), much(90.0)), (0.0, 0.0, 0.0));
    }

    /// The shelf goes out after the last of its valves, not at once, and stays like that;
    /// and all of them are in it.
    #[test]
    fn the_shelf_goes_out_after_its_valves() {
        let left = |now: f32| shelf(now)[0].w;
        assert!(left(POPS[5]) == 1.0 && left(SHELF_OUT + 0.2) > 0.1 && left(40.0) < 0.05);
        let [low, high] = SHELF;
        for n in 0..6 {
            let at = VALVE + NEXT * n as f32;
            assert!(at.cmpgt(low).all() && at.cmplt(high).all(), "{at}");
        }
    }

    /// What hardly flies lands on the shelf under its valve, lower the further out; and what
    /// would get past its edge goes on to the floor.
    #[test]
    fn sparks_fall_on_the_shelf_or_past_it() {
        let lands = |out: f32| UNDER_IT.under(VALVE, Vec3::new(out, 0.0, 0.3));
        let (near, far) = (lands(0.10).unwrap(), lands(0.45).unwrap());
        assert!(
            near > far + 0.03 && far > 1.10 && near < 1.27,
            "{near} {far}"
        );
        assert_eq!(lands(1.5), None);
    }

    #[test]
    fn smoke_rises_from_what_burns_and_goes_away() {
        // From by the S, where all of it can be.
        let there = Vec3::new(12.6, 6.0, 1.6);
        let much = |moment: f32, n: usize| smoke(moment, there)[0][n].w;
        assert!(much(BOARD + 3.0, 0) > 0.8 && much(BOARD + 20.0, 0) == 0.0);
        assert!(much(LAMP - 1.0, 1) == 0.0 && much(LAMP + 2.0, 1) > 0.4);
        assert!(much(LAST[0], 3) == 0.0 && much(LAST[4], 3) > 0.4);
        // Nothing of it appears at once, for how thick each gets.
        for n in 0..4 {
            let all: Vec<f32> = each().map(|now| much(now, n)).collect();
            let most = all.iter().copied().fold(0.0, f32::max);
            let jumps = all.windows(2).filter(|two| two[1] - two[0] > 0.06 * most);
            assert_eq!(jumps.count(), 0, "the {n}th");
        }
    }

    /// The coffee is hot whenever one comes, and its steam doesn't appear at once on the way.
    #[test]
    fn the_coffee_steams_by_the_desk() {
        let from = |far: f32, moment: f32| smoke(moment, CUP + Vec3::X * far)[0][3];
        for moment in [0.0, 30.0, 99.0, 900.0] {
            let near = from(1.0, moment);
            assert!(near.truncate() == CUP && near.w > 0.15, "{near} at {moment}");
            assert!(from(BY_THE_CUP - 0.05, moment).w < 0.005);
        }
        assert!(from(BY_THE_CUP + 0.1, 30.0).truncate() != CUP);
    }
}
