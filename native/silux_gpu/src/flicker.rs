//! What flickers, measured. Taking a picture from the next one doesn't tell:
//! whatever moves changes too. So each picture is put beside its truth, the same
//! moment drawn many times and evened out with no hurry. What moves is in both
//! and goes away; what is left is what the picture has wrong, and what flickers
//! is what is wrong in another way in each picture.

use crate::scene::Shot;

/// Under this, out of 255, nobody sees a point tremble.
pub const TREMBLES: f32 = 6.0;
/// Nor, under this, one that isn't like the ones round it. It is only looked for
/// where these are no further from each other than that: on an edge, it would tell
/// how sharp it is.
const GRAINY: f32 = 4.0;
const EVEN: u8 = 8;
/// Pictures in a row that are put beside theirs: the least that tells what goes
/// and comes back from what only goes.
pub const ROW: usize = 3;
/// A side of the squares the picture is looked at by, in points.
const CELL: usize = 40;
/// And how many of them, the worst, are told.
const WORST: usize = 3;

/// Pictures that come before the ones that are looked at, for the edges to
/// settle, and how many a second they are.
pub const COMING: usize = 40;
pub const RATE: f32 = 60.0;

/// How somebody moves: metres and degrees a second.
pub fn pace(before: &Shot, now: &Shot) -> (f32, f32) {
    let way = |shot: &Shot| (shot.target - shot.at).normalize_or_zero();
    let turned = way(before).dot(way(now)).clamp(-1.0, 1.0).acos();
    let gone = before.at.distance(now.at);
    (gone * RATE, turned.to_degrees() * RATE)
}

/// What some pictures in a row have wrong.
pub struct Wrong {
    /// Of every million points, how many tremble so much that it is seen.
    pub trembling: f32,
    /// And how many stand out by themselves where all should be even.
    pub grainy: f32,
    /// How far from its truth a point is, on average, out of 255.
    pub off: f32,
    /// The squares with the most of each: where, and how much on average.
    pub worst: Vec<([usize; 2], f32)>,
    pub grainiest: Vec<([usize; 2], f32)>,
    each: Vec<[f32; 2]>,
    grain: Vec<f32>,
}

/// How far a point has gone, in points across and down, out of what `show.frag`
/// leaves of it.
fn gone(told: &[u8]) -> [f32; 2] {
    let of = |high: u8, low: u8| (u16::from_be_bytes([high, low]) as f32 - 32768.0) / 64.0;
    [of(told[0], told[1]), of(told[2], told[3])]
}

/// How far from its truth each point of a picture is, by colours. First together
/// with a little of the ones round it: between four of them it would be blurred
/// anyway, and the three pictures have to be read alike. And then by itself.
fn off(live: &[u8], truth: &[u8], wide: usize) -> [Vec<[f32; 3]>; 2] {
    let each = live.as_chunks::<4>().0.iter().zip(truth.as_chunks::<4>().0);
    let plain: Vec<[f32; 3]> = each
        .map(|(a, b)| std::array::from_fn(|c| a[c] as f32 - b[c] as f32))
        .collect();
    let blurred = |from: &[[f32; 3]], step: usize, inside: &dyn Fn(usize) -> bool| {
        let one = |n: usize| -> [f32; 3] {
            if !inside(n) {
                return from[n];
            }
            let (a, b, c) = (from[n - step], from[n], from[n + step]);
            std::array::from_fn(|k| (a[k] + 2.0 * b[k] + c[k]) / 4.0)
        };
        (0..from.len()).map(one).collect::<Vec<_>>()
    };
    let last = plain.len();
    let across = blurred(&plain, 1, &|n| n % wide > 0 && n % wide + 1 < wide);
    let both = blurred(&across, wide, &|n| n >= wide && n + wide < last);
    [both, plain]
}

/// How much a point of a truth differs from the ones that touch it.
fn uneven(truth: &[u8], wide: usize, point: usize) -> u8 {
    let last = truth.len() / 4;
    let beside = [
        point.checked_sub(1),
        Some(point + 1).filter(|n| *n < last),
        point.checked_sub(wide),
        Some(point + wide).filter(|n| *n < last),
    ];
    let most = |other: usize| {
        let of = |c: usize| truth[point * 4 + c].abs_diff(truth[other * 4 + c]);
        of(0).max(of(1)).max(of(2))
    };
    beside.into_iter().flatten().map(most).max().unwrap_or(0)
}

/// That at a place between four of its points; nothing, out of the picture.
fn off_at(all: &[[f32; 3]], wide: usize, at: [f32; 2]) -> Option<[f32; 3]> {
    let high = all.len() / wide;
    let (x, y) = (at[0].floor(), at[1].floor());
    if x < 0.0 || y < 0.0 || x as usize + 1 >= wide || y as usize + 1 >= high {
        return None;
    }
    let (right, down) = (at[0] - x, at[1] - y);
    let first = y as usize * wide + x as usize;
    let four = [
        (0, (1.0 - right) * (1.0 - down)),
        (1, right * (1.0 - down)),
        (wide, (1.0 - right) * down),
        (wide + 1, right * down),
    ];
    Some(std::array::from_fn(|c| {
        let each = four
            .iter()
            .map(|(step, share)| all[first + step][c] * share);
        each.sum()
    }))
}

/// `live`, as they are seen; `truths`, as they should; and `ways`, from where to
/// where each point of the middle one goes in the one before and the one after:
/// what is wrong with a thing is looked for on that thing, wherever it is. They are
/// told twice, of the surface and of what is reflected in it, and what is wrong goes
/// with one or the other: it only trembles if it does for both. And only as much as what is
/// seen does: a truth has some grain left too, where little lights are reflected in what is
/// dull, and that isn't the picture's fault. Four bytes to a point.
pub fn wrong(
    live: &[Vec<u8>; ROW],
    truths: &[Vec<u8>; ROW],
    ways: &[[Vec<u8>; 2]; 2],
    wide: usize,
) -> Wrong {
    let points = live[0].len() / 4;
    let here = |point: usize| [(point % wide) as f32, (point / wide) as f32];
    let all: [[Vec<[f32; 3]>; 2]; ROW] = std::array::from_fn(|k| off(&live[k], &truths[k], wide));
    let off = |k: usize, at: [f32; 2]| off_at(&all[k][0], wide, at);
    let black = vec![0; live[0].len()];
    let bare: [Vec<[f32; 3]>; ROW] = std::array::from_fn(|k| {
        let [seen, _] = self::off(&live[k], &black, wide);
        seen
    });
    let grain = |point: usize| {
        if uneven(&truths[1], wide, point) > EVEN {
            return 0.0;
        }
        let both = all[1][0][point].iter().zip(all[1][1][point]);
        both.fold(0f32, |most, (a, b)| most.max((a - b).abs()))
    };
    let grain: Vec<f32> = (0..points).map(grain).collect();
    let each: Vec<[f32; 2]> = (0..points)
        .map(|point| {
            let at = here(point);
            let Some(middle) = off(1, at) else {
                return [0.0; 2];
            };
            let away = middle.iter().fold(0f32, |most, off| most.max(off.abs()));
            let followed = |moves: &[Vec<u8>; 2]| {
                let there = |which: usize| {
                    let [x, y] = gone(&moves[which][point * 4..point * 4 + 4]);
                    [at[0] + x, at[1] + y]
                };
                let (Some(before), Some(after)) = (off(0, there(0)), off(2, there(1))) else {
                    return 0.0;
                };
                let seen = |k: usize, at| off_at(&bare[k], wide, at).unwrap_or_default();
                let is = [seen(0, there(0)), seen(1, at), seen(2, there(1))];
                let back = |a: f32, b: f32, c: f32| (a - 2.0 * b + c).abs() / 2.0;
                let trembles = (0..3).map(|k| {
                    let wrong = back(before[k], middle[k], after[k]);
                    wrong.min(back(is[0][k], is[1][k], is[2][k]))
                });
                trembles.fold(0f32, f32::max)
            };
            [followed(&ways[0]).min(followed(&ways[1])), away]
        })
        .collect();
    let share = |many: usize| many as f32 / points.max(1) as f32 * 1e6;
    let trembles = || each.iter().map(|point| point[0]);
    Wrong {
        trembling: share(trembles().filter(|much| *much >= TREMBLES).count()),
        grainy: share(grain.iter().filter(|much| **much >= GRAINY).count()),
        off: each.iter().map(|point| point[1]).sum::<f32>() / points.max(1) as f32,
        worst: squares(trembles(), points, wide),
        grainiest: squares(grain.iter().copied(), points, wide),
        each,
        grain,
    }
}

/// The squares of the picture with the most of something, and how much.
fn squares(each: impl Iterator<Item = f32>, points: usize, wide: usize) -> Vec<([usize; 2], f32)> {
    let (across, down) = (wide.div_ceil(CELL), (points / wide).div_ceil(CELL));
    let mut sums = vec![(0f32, 0u32); across * down];
    for (n, much) in each.enumerate() {
        let (x, y) = (n % wide / CELL, n / wide / CELL);
        let (sum, many) = &mut sums[y * across + x];
        *sum += much;
        *many += 1;
    }
    let place = |n: usize| [n % across * CELL, n / across * CELL];
    let told = sums.iter().enumerate();
    let told = told.map(|(n, (sum, many))| (place(n), sum / (*many).max(1) as f32));
    let mut told: Vec<_> = told.collect();
    told.sort_by(|a, b| b.1.total_cmp(&a.1));
    told.truncate(WORST);
    told
}

impl Wrong {
    /// A map of it: in red what trembles, in green how far each point is off and in
    /// blue its grain.
    pub fn map(&self) -> Vec<u8> {
        let byte = |value: f32| value.min(255.0) as u8;
        let each = self.each.iter().zip(&self.grain);
        each.flat_map(|([trembles, away], grain)| {
            [trembles * 12.0, away * 8.0, grain * 24.0, 255.0].map(byte)
        })
        .collect()
    }
}

/// Follows each point of the picture from one to the next, and sees how much each
/// square changes besides moving. What comes, goes or becomes another thing at once
/// leaves a step there: more in one picture than in the ones round it.
pub struct Steps {
    wide: usize,
    /// How light the last picture was, and how much each square changed in the
    /// last three.
    before: Vec<f32>,
    changes: Vec<Vec<f32>>,
    /// Which picture, where, how much of all the light there can be it changed by
    /// and how much of the picture did it at once.
    pub found: Vec<(usize, [usize; 2], f32, f32)>,
    seen: usize,
}

/// A square that changes this much more than just before and just after has jumped.
const JUMP: f32 = 0.025;

impl Steps {
    pub fn new(wide: usize) -> Self {
        Self {
            wide,
            before: Vec::new(),
            changes: Vec::new(),
            found: Vec::new(),
            seen: 0,
        }
    }

    /// The next picture, and from where to where each of its points was in the
    /// one before.
    pub fn count(&mut self, picture: &[u8], moves: &[u8]) {
        let wide = self.wide;
        let light = |[r, g, b, _]: &[u8; 4]| {
            (*r as f32 * 0.2126 + *g as f32 * 0.7152 + *b as f32 * 0.0722) / 255.0
        };
        let now: Vec<f32> = picture.as_chunks::<4>().0.iter().map(light).collect();
        let (across, high) = (wide.div_ceil(CELL), now.len() / wide);
        let mut sums = vec![(0f32, 0u32); across * high.div_ceil(CELL)];
        for (n, light) in now.iter().enumerate().take(self.before.len()) {
            let (x, y) = (n % wide, n / wide);
            let [right, down] = gone(&moves[n * 4..n * 4 + 4]);
            let (from_x, from_y) = (x as f32 + right, y as f32 + down);
            let inside = from_x >= 0.0 && from_y >= 0.0;
            let (left, top) = (from_x as usize, from_y as usize);
            if !inside || left + 1 >= wide || top + 1 >= high {
                continue;
            }
            let (part_x, part_y) = (from_x.fract(), from_y.fract());
            let at = top * wide + left;
            let row = |at: usize| self.before[at] * (1.0 - part_x) + self.before[at + 1] * part_x;
            let was = row(at) * (1.0 - part_y) + row(at + wide) * part_y;
            let (sum, many) = &mut sums[y / CELL * across + x / CELL];
            *sum += (light - was).abs();
            *many += 1;
        }
        self.before = now;
        let mean = |(sum, many): &(f32, u32)| *sum / (*many).max(1) as f32;
        self.changes.push(sums.iter().map(mean).collect());
        self.seen += 1;
        let [a, b, c] = &self.changes[..] else {
            return;
        };
        let jumps: Vec<f32> = (0..b.len()).map(|n| b[n] - a[n].max(c[n])).collect();
        let many = jumps.iter().filter(|jump| **jump >= JUMP).count();
        let most = jumps.iter().enumerate();
        if let Some((n, most)) = most.max_by(|a, b| a.1.total_cmp(b.1)) {
            // The first one of all changes from nothing.
            if *most >= JUMP && self.seen > 3 {
                let place = [n % across * CELL, n / across * CELL];
                let share = many as f32 / jumps.len() as f32;
                self.found.push((self.seen - 2, place, *most, share));
            }
        }
        self.changes.remove(0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const WIDE: usize = 80;

    fn plain(value: u8) -> Vec<u8> {
        vec![value; WIDE * 40 * 4]
    }

    /// Everything has gone that far, in whole points across.
    fn moved(by: i32) -> Vec<u8> {
        let [high, low] = ((32768 + by * 64) as u16).to_be_bytes();
        [high, low, 128, 0].repeat(WIDE * 40)
    }

    /// It has gone, and what it reflects with it, that far each time.
    fn gone_by(by: i32) -> [[Vec<u8>; 2]; 2] {
        [[moved(-by), moved(by)], [moved(-by), moved(by)]]
    }

    #[test]
    fn what_changes_in_both_does_not_count() {
        let live = [plain(10), plain(90), plain(20)];
        let found = wrong(&live, &live.clone(), &gone_by(0), WIDE);
        assert_eq!((found.trembling, found.off), (0.0, 0.0));
    }

    #[test]
    fn what_is_wrong_with_a_thing_goes_with_it() {
        // A spot that is always as dark, and moves five points in each picture.
        let truths = [plain(90), plain(90), plain(90)];
        let mut live = truths.clone();
        for (k, picture) in live.iter_mut().enumerate() {
            let point = 10 * WIDE + 20 + 5 * k;
            picture[point * 4] = 50;
        }
        let followed = wrong(&live, &truths, &gone_by(5), WIDE);
        assert_eq!(followed.trembling, 0.0);
        let left = wrong(&live, &truths, &gone_by(0), WIDE);
        assert!(left.trembling > 0.0);
        // It is seen in a floor that stays where it was.
        let [floor, reflected] = [[moved(0), moved(0)], [moved(-5), moved(5)]];
        let in_the_floor = wrong(&live, &truths, &[floor, reflected], WIDE);
        assert_eq!(in_the_floor.trembling, 0.0);
    }

    #[test]
    fn what_goes_and_comes_back_does_however_it_is_followed() {
        let truths = [plain(50), plain(50), plain(50)];
        let mut live = truths.clone();
        live[1][(5 * WIDE + 45) * 4] = 90;
        let ways = [[moved(0), moved(0)], [moved(-5), moved(5)]];
        assert!(wrong(&live, &truths, &ways, WIDE).trembling > 0.0);
    }

    #[test]
    fn what_goes_and_comes_back_does_and_says_where() {
        let truths = [plain(50), plain(50), plain(50)];
        let mut live = truths.clone();
        // A point of the second square, in the middle picture: the ones that touch
        // it get too little of it to count.
        let point = (5 * WIDE + 45) * 4;
        live[1][point] = 90;
        let found = wrong(&live, &truths, &gone_by(0), WIDE);
        assert_eq!(found.trembling, 1e6 / (WIDE * 40) as f32);
        assert_eq!(found.worst[0].0, [40, 0]);
        let map = found.map();
        assert!(map[point] > map[point + 4] && map[point + 12] == 0);
    }

    /// A truth that comes out with grain, other in each picture, is no fault of what is seen.
    #[test]
    fn what_trembles_only_in_the_truth_does_not_count() {
        let live = [plain(50), plain(50), plain(50)];
        let mut truths = live.clone();
        truths[1][(5 * WIDE + 45) * 4] = 90;
        assert_eq!(wrong(&live, &truths, &gone_by(0), WIDE).trembling, 0.0);
    }

    #[test]
    fn grain_is_a_point_that_stands_out_where_all_is_even() {
        let truths = [plain(50), plain(50), plain(50)];
        let mut live = truths.clone();
        let point = (5 * WIDE + 45) * 4;
        // Always there: it doesn't tremble, and is seen.
        live.iter_mut().for_each(|picture| picture[point] = 60);
        let still = gone_by(0);
        let found = wrong(&live, &truths, &still, WIDE);
        assert_eq!(found.trembling, 0.0);
        assert_eq!(found.grainy, 1e6 / (WIDE * 40) as f32);
        assert_eq!(found.grainiest[0].0, [40, 0]);
        // On an edge, it isn't told from how sharp it is.
        let mut edge = truths.clone();
        edge.iter_mut().for_each(|truth| truth[point + 4] = 200);
        live.iter_mut().for_each(|picture| picture[point + 4] = 200);
        assert_eq!(wrong(&live, &edge, &still, WIDE).grainy, 0.0);
    }

    #[test]
    fn what_is_always_wrong_the_same_is_off_but_does_not_tremble() {
        let truths = [plain(50), plain(60), plain(70)];
        let live = [plain(54), plain(64), plain(74)];
        let found = wrong(&live, &truths, &gone_by(0), WIDE);
        assert_eq!(found.trembling, 0.0);
        assert!(found.off > 3.8);
    }

    #[test]
    fn a_step_is_told_apart_from_getting_light_slowly() {
        let mut slow = Steps::new(WIDE);
        (0..20).for_each(|n| slow.count(&plain(40 + n * 6), &moved(0)));
        assert!(slow.found.is_empty());
        let mut sudden = Steps::new(WIDE);
        (0..20).for_each(|n| sudden.count(&plain(if n < 10 { 40 } else { 80 }), &moved(0)));
        assert_eq!(sudden.found.len(), 1);
        assert_eq!((sudden.found[0].0, sudden.found[0].3), (10, 1.0));
    }
}
