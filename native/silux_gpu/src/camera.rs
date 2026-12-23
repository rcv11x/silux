//! Where one looks from: along the way from the first picture to the second and
//! back, or wherever the mouse takes it.

use glam::Vec3;

use crate::scene::Shot;

/// Seconds from one picture to the other, and standing still in each.
const WAY: f32 = 10.0;
const REST: f32 = 2.0;
/// There and back.
pub const LAP: f32 = 2.0 * (WAY + REST);

pub struct Camera {
    first: Shot,
    last: Shot,
    seconds: f32,
    walking: bool,
    /// Where it is when the mouse has it: round `target`, `far` from it.
    view: Shot,
    heading: f32,
    tilt: f32,
    far: f32,
}

fn eased(share: f32) -> f32 {
    share.powi(3) * (share * (share * 6.0 - 15.0) + 10.0)
}

impl Camera {
    pub fn new(first: Shot, last: Shot) -> Self {
        Self {
            first,
            last,
            seconds: 0.0,
            walking: true,
            view: first,
            heading: 0.0,
            tilt: 0.0,
            far: 1.0,
        }
    }

    pub fn view(&self) -> Shot {
        self.view
    }

    pub fn go_on(&mut self, seconds: f32) {
        if !self.walking {
            return;
        }
        self.seconds = (self.seconds + seconds) % LAP;
        let now = self.seconds;
        let share = if now < WAY + REST {
            (now - REST).max(0.0) / WAY
        } else {
            1.0 - (now - WAY - 2.0 * REST).max(0.0) / WAY
        };
        self.view = self.first.between(&self.last, eased(share.clamp(0.0, 1.0)));
    }

    /// Goes to one of the pictures and stays there.
    pub fn stand(&mut self, last: bool) {
        self.walking = false;
        self.view = if last { self.last } else { self.first };
        self.held();
    }

    /// Back to the way, from its start.
    pub fn walk(&mut self) {
        (self.walking, self.seconds) = (true, 0.0);
    }

    /// The mouse takes over from wherever it was.
    fn held(&mut self) {
        let way = self.view.at - self.view.target;
        self.far = way.length().max(0.05);
        self.heading = way.y.atan2(way.x);
        self.tilt = (way.z / self.far).clamp(-1.0, 1.0).asin();
    }

    pub fn turn(&mut self, x: f32, y: f32) {
        if self.walking {
            self.walking = false;
            self.held();
        }
        self.heading -= x * 0.004;
        self.tilt = (self.tilt + y * 0.004).clamp(-0.35, 1.45);
        self.place();
    }

    pub fn nearer(&mut self, steps: f32) {
        if self.walking {
            self.walking = false;
            self.held();
        }
        self.far = (self.far * 0.9f32.powf(steps)).clamp(0.12, 4.5);
        // Against a wall there is no going on, to have to come back later.
        self.far = self.far.min(room_for(self.view.target, self.way()));
        self.place();
    }

    /// From what is looked at to the eye.
    fn way(&self) -> Vec3 {
        let flat = self.tilt.cos();
        Vec3::new(
            self.heading.cos() * flat,
            self.heading.sin() * flat,
            self.tilt.sin(),
        )
    }

    fn place(&mut self) {
        let (from, way) = (self.view.target, self.way());
        self.view.at = from + way * self.far.min(room_for(from, way));
        in_hand(&mut self.view);
    }
}

/// Where the eye can be: half a metre from the walls `room.py` has, for the
/// torch to be inside too, and lower than the ceiling by as much as it is held
/// over the eye.
const LOW: Vec3 = Vec3::new(-4.1, -3.5, 0.05);
const HIGH: Vec3 = Vec3::new(4.5, 7.5, 3.2);

/// How far one can go from a place that way without leaving the room.
fn room_for(from: Vec3, way: Vec3) -> f32 {
    let walls = Vec3::select(way.cmpgt(Vec3::ZERO), HIGH, LOW);
    let one = |wall: f32, from: f32, way: f32| {
        if way.abs() < 1e-6 {
            f32::INFINITY
        } else {
            ((wall - from) / way).max(0.0)
        }
    };
    one(walls.x, from.x, way.x)
        .min(one(walls.y, from.y, way.y))
        .min(one(walls.z, from.z, way.z))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nobody_leaves_the_room() {
        let from = Vec3::new(0.0, 0.0, 1.0);
        for heading in 0..36 {
            for tilt in -3..15 {
                let (heading, tilt) = (heading as f32 * 0.1745, tilt as f32 * 0.1);
                let way = Vec3::new(
                    heading.cos() * tilt.cos(),
                    heading.sin() * tilt.cos(),
                    tilt.sin(),
                );
                let eye = from + way * room_for(from, way).min(50.0);
                assert!(eye.cmpge(LOW - 1e-3).all() && eye.cmple(HIGH + 1e-3).all());
            }
        }
    }
}

/// The torch, in the left hand and over the shoulder, points where one looks,
/// and the eye is on it.
pub fn in_hand(view: &mut Shot) {
    let ahead = (view.target - view.at).normalize_or(Vec3::Y);
    let left = Vec3::Z.cross(ahead).normalize_or(Vec3::X);
    view.torch_at = view.at + left * 0.45 + Vec3::Z * 0.28;
    view.torch_to = view.target;
    (view.focus, view.stop) = (view.target, 8.0);
}
