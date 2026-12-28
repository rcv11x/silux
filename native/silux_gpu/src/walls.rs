//! What the walls of the museum hide: the things of another room, but for what is seen of
//! them through a door or a window. They would be drawn for nothing, once from the eye,
//! once from the torch and once more upside down in the floor.

use glam::Vec3;

use crate::bounds::Bounds;

/// A hole in one: from where to where along it, its sill and its head.
type Hole = [f32; 4];

/// A wall as `plan.WALLS` has it, in the metres of the scene: along which axis it runs,
/// where it stands on the other one, from where to where, how high, and its holes.
pub struct Wall {
    along: usize,
    across: f32,
    span: [f32; 2],
    high: f32,
    holes: Vec<Hole>,
}

/// How much further than it is each edge is taken to be: a wall is thicker than a line,
/// and the frame of a window is not the hole.
const SPARE: f32 = 0.16;

impl Wall {
    pub fn new(along: usize, across: f32, span: [f32; 2], high: f32, holes: Vec<Hole>) -> Self {
        Self {
            along,
            across,
            span,
            high,
            holes,
        }
    }

    /// With one more hole, where a box goes through it: nothing, if it doesn't.
    pub fn opened(&mut self, low: Vec3, high: Vec3) {
        let other = 1 - self.along;
        let through = low[other] < self.across && high[other] > self.across;
        let (from, to) = (
            low[self.along].max(self.span[0]),
            high[self.along].min(self.span[1]),
        );
        if through && from < to {
            self.holes.push([from, to, low.z, high.z]);
        }
    }

    /// What there is of it before a mirror that stands at `level` on that axis and faces its
    /// end or, with `faces` under nought, its beginning: who looks from behind the mirror sees
    /// through the rest.
    pub fn before(&self, axis: usize, level: f32, faces: f32) -> Option<Self> {
        let [mut start, mut end] = self.span;
        if self.along != axis {
            if (self.across - level) * faces <= SPARE {
                return None;
            }
        } else if faces > 0.0 {
            start = start.max(level);
        } else {
            end = end.min(level);
        }
        let holes = self.holes.clone();
        (start < end).then(|| Self::new(self.along, self.across, [start, end], self.high, holes))
    }

    /// Whether nothing of what is in that box is seen from there because of it. In what a
    /// floor or some water reflects one looks from under it, and `over` says how high it is:
    /// there everything is twice, as it is and upside down.
    pub fn hides(&self, from: Vec3, over: Option<f32>, thing: &Bounds) -> bool {
        let (along, other) = (self.along, 1 - self.along);
        let here = from[other] - self.across;
        let (low, high) = (
            thing.low[other] - self.across,
            thing.high[other] - self.across,
        );
        // Each on its own side, and none of them in the wall.
        let apart = (here < -SPARE && low > SPARE) || (here > SPARE && high < -SPARE);
        if !apart {
            return false;
        }
        // Where on the wall the lines to its corners go through: all of it is between them.
        let (mut least, mut most) = ([f32::INFINITY; 2], [f32::NEG_INFINITY; 2]);
        for n in 0..8 {
            let pick = |bit: usize, axis: usize| {
                if n >> bit & 1 == 1 {
                    thing.high[axis]
                } else {
                    thing.low[axis]
                }
            };
            let share = here / (here - (pick(0, other) - self.across));
            for (k, axis) in [along, 2].into_iter().enumerate() {
                let at = from[axis] + (pick(k + 1, axis) - from[axis]) * share;
                (least[k], most[k]) = (least[k].min(at), most[k].max(at));
            }
        }
        let [start, end] = self.span;
        let inside = least[0] > start && most[0] < end && most[1] < self.high;
        if !inside || over.is_some_and(|level| least[1] < 2.0 * level - self.high) {
            return false;
        }
        let through = |[a, b, sill, head]: &Hole| {
            let beside = most[0] < a - SPARE || least[0] > b + SPARE;
            let missed = |sill: f32, head: f32| most[1] < sill - SPARE || least[1] > head + SPARE;
            let below = |level: f32| missed(2.0 * level - head, 2.0 * level - sill);
            !(beside || (missed(*sill, *head) && over.is_none_or(below)))
        };
        !self.holes.iter().any(through)
    }
}

/// The ones the museum's file has, one after another: along which axis, where on the other
/// one, from, to, how high and how many holes, and four numbers of each hole. Nothing, if
/// they end in the middle of one.
pub fn read(mut told: &[f32]) -> Option<Vec<Wall>> {
    let mut found = Vec::new();
    while let Some((head, rest)) = told.split_first_chunk::<6>() {
        let [along, across, start, end, high, many] = *head;
        let (holes, left) = rest.split_at_checked(many as usize * 4)?;
        let holes = holes.as_chunks::<4>().0.to_vec();
        let along = usize::from(along > 0.5);
        found.push(Wall::new(along, across, [start, end], high, holes));
        told = left;
    }
    told.is_empty().then_some(found)
}

/// Whether some wall hides all of what is in that box from there.
pub fn hidden(walls: &[Wall], from: Vec3, over: Option<f32>, thing: &Bounds) -> bool {
    walls.iter().any(|wall| wall.hides(from, over, thing))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Along X, five metres ahead, with a door from 4 to 6 and a high window.
    fn wall() -> Wall {
        let holes = vec![[4.0, 6.0, 0.0, 2.5], [10.0, 12.0, 2.0, 3.0]];
        Wall::new(0, 5.0, [0.0, 20.0], 4.0, holes)
    }

    fn thing(at: Vec3) -> Bounds {
        Bounds::EMPTY.with(at - 0.2).with(at + 0.2)
    }

    #[test]
    fn a_wall_hides_what_is_behind_it() {
        let (eye, wall) = (Vec3::new(5.0, 0.0, 1.6), wall());
        let hides = |x: f32, y: f32, z: f32| wall.hides(eye, None, &thing(Vec3::new(x, y, z)));
        // On this side, through the door and through the window.
        assert!(!hides(8.0, 4.0, 1.0) && !hides(5.0, 9.0, 1.0) && !hides(17.0, 10.0, 3.4));
        // Beside the door, and over it.
        assert!(hides(9.0, 9.0, 1.0) && hides(5.0, 9.0, 4.6));
        // Something as wide as the wall is seen by the door.
        let long = thing(Vec3::new(1.0, 9.0, 1.0)).with(Vec3::new(18.0, 9.0, 1.0));
        assert!(!wall.hides(eye, None, &long));
        // And past its end or over its top there is no wall.
        assert!(!hides(60.0, 9.0, 1.0) && !hides(8.0, 5.6, 9.0));
    }

    /// From behind a mirror, the wall it is on hides nothing; the one across the room, as ever.
    #[test]
    fn a_mirror_is_seen_through_the_wall_it_is_on() {
        let (behind, wall) = (Vec3::new(8.0, 6.5, 1.6), wall());
        let before = thing(Vec3::new(8.0, 2.0, 1.0));
        assert!(wall.hides(behind, None, &before));
        assert!(wall.before(1, 5.0, -1.0).is_none() && wall.before(1, 5.0, 1.0).is_none());
        let other = wall.before(1, 9.0, -1.0).unwrap();
        assert!(other.hides(behind, None, &before));
        // Of one that goes away from it, what is on this side.
        let aside = wall.before(0, 12.0, 1.0).unwrap();
        assert!(aside.hides(
            Vec3::new(16.0, 0.0, 1.6),
            None,
            &thing(Vec3::new(16.0, 9.0, 1.0))
        ));
        assert!(!aside.hides(
            Vec3::new(8.0, 0.0, 1.6),
            None,
            &thing(Vec3::new(8.0, 9.0, 1.0))
        ));
        assert!(wall.before(0, 25.0, 1.0).is_none());
    }

    /// By a door that wasn't there one sees what was hidden, and only by it.
    #[test]
    fn a_wall_that_is_opened_lets_one_see_by_there() {
        let (eye, mut wall) = (Vec3::new(8.0, 0.0, 1.6), wall());
        let behind = thing(Vec3::new(8.0, 9.0, 1.0));
        assert!(wall.hides(eye, None, &behind));
        // One that isn't in it, that ends before it or that is past its end.
        for (x, y) in [(7.0, 0.0), (7.0, 5.2), (30.0, 4.8)] {
            wall.opened(Vec3::new(x, y, 0.0), Vec3::new(x + 2.0, y + 0.4, 2.2));
        }
        assert!(wall.hides(eye, None, &behind));
        wall.opened(Vec3::new(7.0, 4.8, 0.0), Vec3::new(9.0, 5.2, 2.2));
        assert!(!wall.hides(eye, None, &behind));
        let aside = thing(Vec3::new(16.0, 9.0, 1.0));
        assert!(wall.hides(eye, None, &aside));
    }

    /// From under the floor, or under some water that is over it, what is seen by the door
    /// upside down is seen too.
    #[test]
    fn what_the_floor_reflects_goes_through_the_door_too() {
        let wall = wall();
        for level in [0.0, 0.24] {
            let under = Vec3::new(5.0, 0.0, 2.0 * level - 1.6);
            let hides =
                |x: f32, y: f32, z: f32| wall.hides(under, Some(level), &thing(Vec3::new(x, y, z)));
            assert!(!hides(5.0, 9.0, 1.0) && !hides(5.0, 30.0, 0.5));
            assert!(hides(9.0, 9.0, 1.0));
        }
    }

    #[test]
    fn walls_are_read_whole_or_not_at_all() {
        let told = [
            0.0, 5.0, 0.0, 20.0, 4.0, 1.0, 4.0, 6.0, 0.0, 2.5, 1.0, 7.0, 0.0, 9.0, 3.0, 0.0,
        ];
        let made = read(&told).expect("two walls");
        assert_eq!((made.len(), made[0].holes.len(), made[1].along), (2, 1, 1));
        assert!(read(&told[..9]).is_none() && read(&told[..13]).is_none());
        assert!(read(&[]).is_some_and(|none| none.is_empty()));
    }

    /// Whatever is said to be hidden, no line gets to it: tried with many of them.
    #[test]
    fn nothing_that_is_seen_is_said_to_be_hidden() {
        let wall = wall();
        // Up to there it is the floor's reflection what is looked at, half of the times.
        let over = |from: Vec3| (from.z < 0.0).then_some(0.0);
        let open = |from: Vec3, to: Vec3| {
            let at = from.lerp(to, (5.0 - from.y) / (to.y - from.y));
            let high = over(from).map_or(at.z, |_| at.z.abs());
            let within = |[a, b, sill, head]: &Hole| {
                (a..=b).contains(&&at.x) && (sill..=head).contains(&&high)
            };
            !(0.0..=20.0).contains(&at.x) || high > 4.0 || wall.holes.iter().any(within)
        };
        let mut chance = crate::ending::Chance::new(9);
        let (mut hid, mut seen) = (0, 0);
        for _ in 0..20_000 {
            let from = Vec3::new(
                chance.from(0.0, 20.0),
                chance.from(-6.0, 4.0),
                chance.from(-2.0, 3.0),
            );
            let low = Vec3::new(
                chance.from(-4.0, 24.0),
                chance.from(5.2, 15.0),
                chance.from(0.0, 3.6),
            );
            let size = Vec3::new(chance.next(), chance.next(), chance.next());
            let thing = Bounds::EMPTY.with(low).with(low + size * size * 5.0);
            let to =
                low + size * size * 5.0 * Vec3::new(chance.next(), chance.next(), chance.next());
            if wall.hides(from, over(from), &thing) {
                hid += 1;
                assert!(!open(from, to), "{from} to {to}");
            } else {
                seen += 1;
            }
        }
        assert!(hid > 2000 && seen > 2000, "{hid} and {seen}");
    }
}
