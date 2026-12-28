//! The rooms the guard doesn't go into: each in a file of its own beside the museum's, that
//! only whoever walks free loads, or a way of its own that goes by it (`tour.rs`). The test of
//! his round never opens one, and nothing of it can weigh on what it measures.
//!
//! `pack_museum.py --apart` writes them. A room says where the museum has a hole for one to
//! get in, that is a door that is shut the rest of the time. Every triangle that gets near
//! it is left out, and the room brings what is left of each round the hole: see `cut.py`.

use std::path::{Path, PathBuf};

use glam::Vec3;

use crate::floors::{Floor, FLOOR};

pub const MAGIC: &[u8; 16] = b"SILUX APART 1\0\0\0";
/// How the name of its file ends.
const ENDS: &str = "room";

/// Left, bottom, right and top of something on the floor, in the metres of the scene.
pub type Flat = [f32; 4];

/// A hole in the museum: all there is between those two corners goes.
#[derive(Clone, Copy, Debug)]
pub struct Way {
    pub low: Vec3,
    pub high: Vec3,
}

impl Way {
    fn read(v: &[f32; 6]) -> Self {
        Self {
            low: Vec3::new(v[0], v[1], v[2]),
            high: Vec3::new(v[3], v[4], v[5]),
        }
    }

    /// Whether the box a triangle is in gets into it. `cut.touched` has to say the same.
    pub fn touches(&self, three: &[Vec3; 3]) -> bool {
        let [a, b, c] = *three;
        let (low, high) = (a.min(b).min(c), a.max(b).max(c));
        low.cmplt(self.high).all() && high.cmpgt(self.low).all()
    }

    /// What it takes of what one bumps into: only from the floor up to one's head.
    pub fn flat(&self) -> Option<Flat> {
        (self.low.z < 0.5).then_some([self.low.x, self.low.y, self.high.x, self.high.y])
    }
}

/// How many of each thing a room has, as its file says after its name.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Many {
    pub corners: usize,
    pub used: usize,
    pub shapes: usize,
    solid: usize,
    floors: usize,
    ways: usize,
}

impl Many {
    pub fn read(v: [u32; 8]) -> Self {
        let [corners, used, shapes, solid, floors, ways, ..] = v.map(|n| n as usize);
        Self {
            corners,
            used,
            shapes,
            solid,
            floors,
            ways,
        }
    }
}

/// Where one walks in it.
pub struct Ground {
    pub within: Flat,
    /// How bright it is seen, as an eye gets used to it.
    pub bright: f32,
    /// Which one it is, for what changes by itself in it: see `pilots.rs`.
    pub which: u32,
    pub solid: Vec<Flat>,
    pub floors: Vec<Floor>,
    pub ways: Vec<Way>,
}

impl Ground {
    /// Out of the numbers of the file, one after another: `next` gives as many as it is
    /// asked for.
    pub fn read(mut next: impl FnMut(usize) -> Option<Vec<f32>>, many: Many) -> Option<Self> {
        let head = next(8)?;
        let within = *head.first_chunk()?;
        let solid = next(many.solid * 4)?.as_chunks().0.to_vec();
        let floors = next(many.floors * FLOOR)?;
        let floors = floors.as_chunks().0.iter().map(Floor::read);
        let ways = next(many.ways * 6)?;
        Some(Self {
            within,
            bright: head[4],
            which: head[5] as u32,
            solid,
            floors: floors.collect::<Option<_>>()?,
            ways: ways.as_chunks().0.iter().map(Way::read).collect(),
        })
    }
}

/// Which of these rooms are wanted.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Apart {
    /// None: the guard's round doesn't go into any.
    #[default]
    None,
    /// All there are, for whoever walks free and for the other way through the museum.
    All,
}

/// Those the other way through the museum goes by (`tour.rs`).
pub const ON_THE_WAY: [&str; 5] = ["baths", "gallery", "hall", "servers", "stairs"];

/// The rooms there are beside a museum, if they are wanted, always in the same order.
pub fn beside(museum: &Path, which: Apart) -> Vec<PathBuf> {
    let folder = museum.parent().and_then(|folder| folder.read_dir().ok());
    let folder = folder.filter(|_| which == Apart::All);
    let all = folder.into_iter().flatten().flatten().map(|one| one.path());
    let mut found: Vec<_> = all
        .filter(|path| path.extension().is_some_and(|ends| ends == ENDS))
        .collect();
    found.sort();
    found
}

/// Those that aren't beside it, of the ones the other way goes by. Timed without them it would
/// go through nothing, very fast, and be given a mark for it.
pub fn missing(museum: &Path) -> Vec<String> {
    let there = beside(museum, Apart::All);
    let named = ON_THE_WAY.map(|name| format!("{name}.{ENDS}"));
    let gone = named.into_iter().filter(|name| {
        let mut names = there.iter().filter_map(|path| path.file_name()?.to_str());
        names.all(|one| one != name)
    });
    gone.collect()
}

/// What is left of something once a door is made in it: up to four pieces round it.
pub fn without(thing: Flat, hole: Flat) -> Vec<Flat> {
    let [left, bottom, right, top] = thing;
    let (a, b) = (hole[0].max(left), hole[1].max(bottom));
    let (c, d) = (hole[2].min(right), hole[3].min(top));
    if a >= c || b >= d {
        return vec![thing];
    }
    let pieces = [
        [left, bottom, a, top],
        [c, bottom, right, top],
        [a, bottom, c, b],
        [a, d, c, top],
    ];
    let is_there = |[a, b, c, d]: &Flat| c - a > 1e-3 && d - b > 1e-3;
    pieces.into_iter().filter(is_there).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn numbers(all: Vec<f32>) -> impl FnMut(usize) -> Option<Vec<f32>> {
        let mut left = all.into_iter();
        move |many| {
            let some: Vec<_> = left.by_ref().take(many).collect();
            (some.len() == many).then_some(some)
        }
    }

    #[test]
    fn a_room_is_read_as_it_is_written() {
        let many = Many::read([9, 8, 7, 2, 1, 1, 0, 0]);
        assert_eq!((many.corners, many.used, many.shapes), (9, 8, 7));
        let mut told = vec![1.0, 2.0, 5.0, 6.0, 2.4, 3.0, 0.0, 0.0];
        told.extend([1.0, 2.0, 1.2, 6.0, 4.8, 2.0, 5.0, 6.0]);
        told.extend([0.0, 1.0, 2.0, 5.0, 6.0, 4.3, 0.0, 0.0]);
        told.extend([0.9, 3.0, 0.0, 1.3, 4.0, 2.2]);
        let ground = Ground::read(numbers(told.clone()), many).unwrap();
        assert_eq!((ground.within, ground.bright), ([1.0, 2.0, 5.0, 6.0], 2.4));
        assert_eq!(ground.which, 3);
        assert_eq!(ground.solid[1], [4.8, 2.0, 5.0, 6.0]);
        assert_eq!((ground.floors.len(), ground.ways.len()), (1, 1));
        // A triangle as big as the wall goes too, and one that only shares an edge doesn't.
        let three = |x: f32, y: f32| [[x, 0.0, 0.0], [x, y, 0.0], [x, y, 4.0]].map(Vec3::from);
        let touches = |x, y| ground.ways[0].touches(&three(x, y));
        assert!(touches(1.0, 9.0) && !touches(1.0, 3.0) && !touches(1.4, 9.0));
        // One that ends too soon isn't a room.
        told.pop();
        assert!(Ground::read(numbers(told), many).is_none());
    }

    #[test]
    fn a_door_leaves_the_wall_on_both_sides_of_it() {
        let wall = [0.0, 0.0, 10.0, 0.2];
        let left = without(wall, [4.0, -0.5, 5.0, 0.5]);
        assert_eq!(left, [[0.0, 0.0, 4.0, 0.2], [5.0, 0.0, 10.0, 0.2]]);
        // One in the middle of something leaves all that is round it, and one that is
        // somewhere else, all of it.
        assert_eq!(without([0.0, 0.0, 3.0, 3.0], [1.0, 1.0, 2.0, 2.0]).len(), 4);
        assert_eq!(without(wall, [4.0, 2.0, 5.0, 3.0]), [wall]);
        // All of a door that is in the way goes.
        assert!(without([4.2, 0.0, 4.8, 0.1], [4.0, -0.5, 5.0, 0.5]).is_empty());
    }

    /// Only the rooms of that folder, whatever else there is in it.
    #[test]
    fn the_rooms_are_the_ones_beside_the_museum() {
        let folder = std::env::temp_dir().join(format!("silux-apart-{}", std::process::id()));
        std::fs::create_dir_all(&folder).unwrap();
        let names = ["stairs.room", "baths.room", "museum.bin", "room"];
        for name in names {
            std::fs::write(folder.join(name), b"").unwrap();
        }
        let named = |which| {
            let found = beside(&folder.join("museum.bin"), which);
            let names = found.iter().filter_map(|path| path.file_name()?.to_str());
            names.map(str::to_owned).collect::<Vec<_>>()
        };
        assert_eq!(named(Apart::All), ["baths.room", "stairs.room"]);
        assert!(named(Apart::None).is_empty());
        // The other way begins in the lavatories and goes by the hall: it isn't timed without.
        let gone = missing(&folder.join("museum.bin"));
        assert_eq!(gone, ["gallery.room", "hall.room", "servers.room"]);
        for name in names {
            std::fs::remove_file(folder.join(name)).unwrap();
        }
        std::fs::remove_dir(&folder).unwrap();
        assert!(named(Apart::All).is_empty());
    }
}
