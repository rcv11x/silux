//! Where one looks from: the guard's round of the museum, or wherever one walks
//! to. With only the first case, along the way from its first picture to the
//! second and back, or round it, with the mouse.

use glam::{Vec2, Vec3};

use crate::museum::{Museum, EYES};
use crate::scene::Shot;

/// Seconds from one picture to the other, and standing still in each.
const WAY: f32 = 10.0;
const REST: f32 = 2.0;
/// There and back.
pub const LAP: f32 = 2.0 * (WAY + REST);
/// Metres a second, walking and in a hurry.
const WALKS: f32 = 1.5;
const RUNS: f32 = 3.4;
/// By then everything in the museum is switched on, and nothing has ended yet.
const ALL_ON: f32 = 80.0;

enum Mode {
    /// Between the two pictures.
    Between,
    /// Round something, with the mouse.
    Round,
    Guard,
    Free,
}

/// What the keyboard asks for, from -1 to 1 each way.
#[derive(Clone, Copy, Default)]
pub struct Steps {
    pub ahead: f32,
    pub aside: f32,
    pub hurry: bool,
}

pub struct Camera {
    first: Shot,
    last: Shot,
    seconds: f32,
    mode: Mode,
    view: Shot,
    /// Going round something: which way from `target` the eye is, and how far.
    /// Walking free: which way one looks.
    heading: f32,
    tilt: f32,
    far: f32,
    speed: Vec2,
}

fn eased(share: f32) -> f32 {
    share.powi(3) * (share * (share * 6.0 - 15.0) + 10.0)
}

impl Camera {
    pub fn new(first: Shot, last: Shot, museum: bool) -> Self {
        Self {
            first,
            last,
            seconds: 0.0,
            mode: if museum { Mode::Guard } else { Mode::Between },
            view: first,
            heading: 0.0,
            tilt: 0.0,
            far: 1.0,
            speed: Vec2::ZERO,
        }
    }

    pub fn view(&self) -> Shot {
        self.view
    }

    pub fn is_free(&self) -> bool {
        matches!(self.mode, Mode::Free)
    }

    /// Whether it has jumped somewhere else, for nothing of the pictures before
    /// to be left in the next.
    pub fn go_on(&mut self, seconds: f32, museum: Option<&Museum>, steps: Steps) -> bool {
        self.seconds += seconds;
        match (&self.mode, museum) {
            (Mode::Between, _) => {
                self.seconds %= LAP;
                let now = self.seconds;
                let share = if now < WAY + REST {
                    (now - REST).max(0.0) / WAY
                } else {
                    1.0 - (now - WAY - 2.0 * REST).max(0.0) / WAY
                };
                let share = eased(share.clamp(0.0, 1.0));
                self.view = self.first.between(&self.last, share);
            }
            (Mode::Guard, Some(museum)) => {
                let over = self.seconds > museum.lasts() + REST;
                if over {
                    self.seconds = 0.0;
                }
                self.view = museum.at(self.seconds, &self.first).0;
                return over;
            }
            (Mode::Free, Some(museum)) => {
                let ahead = Vec2::from_angle(self.heading);
                let wanted = ahead * steps.ahead - ahead.perp() * steps.aside;
                let wanted = wanted.normalize_or_zero() * if steps.hurry { RUNS } else { WALKS };
                self.speed += (wanted - self.speed) * (1.0 - (-seconds * 9.0).exp());
                let mut at = museum.walked(self.view.at, self.speed * seconds);
                at.z += (EYES - at.z) * (1.0 - (-seconds * 3.0).exp());
                let before = (self.far, self.view.exposure);
                self.view = museum.seen_from(at, self.way(), &self.first, before, seconds);
                self.view.time = self.seconds;
                self.far = self.view.target.distance(at);
            }
            _ => self.view.time = self.seconds,
        }
        false
    }

    /// Goes to one of the pictures and stays there.
    pub fn stand(&mut self, last: bool) {
        self.mode = Mode::Round;
        self.view = if last { self.last } else { self.first };
        self.seconds = self.view.time;
        self.held();
    }

    /// Back to the way, from its start.
    pub fn walk(&mut self, museum: bool) {
        self.mode = if museum { Mode::Guard } else { Mode::Between };
        self.seconds = 0.0;
    }

    /// Leaves the guard and goes wherever one wants, from where it was.
    pub fn leave(&mut self) {
        let way = (self.view.target - self.view.at).normalize_or(Vec3::Y);
        self.mode = Mode::Free;
        self.heading = way.y.atan2(way.x);
        self.tilt = way.z.clamp(-1.0, 1.0).asin();
        self.far = self.view.target.distance(self.view.at);
        self.speed = Vec2::ZERO;
        self.seconds = self.seconds.max(ALL_ON);
    }

    /// Looks somewhere else, walking free.
    pub fn look(&mut self, x: f32, y: f32) {
        self.heading = (self.heading - x * 0.0022) % std::f32::consts::TAU;
        self.tilt = (self.tilt - y * 0.0022).clamp(-1.35, 1.35);
    }

    /// The mouse takes over from wherever it was.
    fn held(&mut self) {
        let way = self.view.at - self.view.target;
        self.mode = Mode::Round;
        self.far = way.length().max(0.05);
        self.heading = way.y.atan2(way.x);
        self.tilt = (way.z / self.far).clamp(-1.0, 1.0).asin();
    }

    pub fn turn(&mut self, x: f32, y: f32) {
        if !matches!(self.mode, Mode::Round) {
            self.held();
        }
        self.heading -= x * 0.004;
        self.tilt = (self.tilt + y * 0.004).clamp(-0.35, 1.45);
        self.place();
    }

    pub fn nearer(&mut self, steps: f32) {
        if !matches!(self.mode, Mode::Round) {
            self.held();
        }
        self.far = (self.far * 0.9f32.powf(steps)).clamp(0.12, 4.5);
        // Against a wall there is no going on, to have to come back later.
        self.far = self.far.min(room_for(self.view.target, self.way()));
        self.place();
    }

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

/// The torch, in the left hand and over the shoulder, points where one looks,
/// and the eye is on it.
pub fn in_hand(view: &mut Shot) {
    let ahead = (view.target - view.at).normalize_or(Vec3::Y);
    let left = Vec3::Z.cross(ahead).normalize_or(Vec3::X);
    view.torch_at = view.at + left * 0.45 + Vec3::Z * 0.28;
    view.torch_to = view.target;
    (view.focus, view.stop) = (view.target, 8.0);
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
