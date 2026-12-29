//! Where one looks from: the guard's round of the museum, or wherever one walks
//! to. With only the first case, along the way from its first picture to the
//! second and back, or round it, with the mouse.

use glam::{Vec2, Vec3};

use crate::gait::Gait;
use crate::museum::{Museum, EYES};
use crate::pilots::Inside;
use crate::scene::{Shot, SHARP};
use crate::visit::{in_front, Card, Hands};

/// Seconds from one picture to the other, and standing still in each.
const WAY: f32 = 10.0;
const REST: f32 = 2.0;
/// There and back.
pub const LAP: f32 = 2.0 * (WAY + REST);
/// Metres a second, walking and in a hurry.
const WALKS: f32 = 1.5;
const RUNS: f32 = 3.4;
const CREEPS: f32 = 0.9;
/// How soon the eyes are where the feet have gone up to: a share of the way, a second.
const CLIMBS: f32 = 9.0;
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
    /// Walking free: where one stands, without what the steps move the head;
    /// how far one has walked, and which way the hand points and how fast it
    /// turns, that gets there a little later than the eyes.
    stands: Vec3,
    /// How high the floor under one's feet is, and how much of it the eyes have gone up.
    foot: f32,
    raised: f32,
    gone: f32,
    hand: Vec2,
    turning: Vec2,
    /// Where each foot is, for whoever sees himself in a mirror.
    gait: Gait,
    /// Whether the steps are felt.
    pub sways: bool,
    /// Walking free, all one does besides: see `visit.rs`. How bright one sees with the
    /// torch on, how many times as wide as high the picture is, and how far what is in the
    /// middle of it was when it was last measured.
    pub hands: Hands,
    /// And for how long one has been among the servers: see `pilots.rs`.
    pub inside: Inside,
    bright: f32,
    pub aspect: f32,
    pub measured: Option<f32>,
}

fn eased(share: f32) -> f32 {
    share.powi(3) * (share * (share * 6.0 - 15.0) + 10.0)
}

fn heading_to(heading: f32, tilt: f32) -> Vec3 {
    let flat = tilt.cos();
    Vec3::new(heading.cos() * flat, heading.sin() * flat, tilt.sin())
}

/// Metres to a step, as in `walk.py`.
const STEP: f32 = 0.72;

/// What walking does to the head, `gone` metres on: how much it goes aside and
/// up, looks down and leans. The same as `walk.stepped`, which has its reasons.
fn stepped(gone: f32, walking: f32, now: f32) -> (f32, f32, f32, f32) {
    let (beat, side) = (gone / STEP, (std::f32::consts::PI * gone / STEP).sin());
    let since = beat.rem_euclid(1.0);
    let arch = (std::f32::consts::PI * since).sin().powf(0.85) - 0.60;
    let knock = (-since * 9.0).exp() * (since * 24.0).sin();
    let breath = (now * 1.65).sin() * (1.0 - 0.75 * walking);
    (
        0.013 * walking * side + 0.0035 * (now * 0.83).sin() * (1.0 - walking),
        walking * (0.020 * arch - 0.0028 * knock) + 0.0036 * breath,
        walking * (0.0026 * arch - 0.0022 * knock) + 0.0013 * (now * 1.65 + 0.6).sin(),
        0.0055 * walking * side,
    )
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
            stands: first.at,
            foot: 0.0,
            raised: 0.0,
            gone: 0.0,
            hand: Vec2::ZERO,
            turning: Vec2::ZERO,
            gait: Gait::default(),
            sways: true,
            hands: Hands::default(),
            inside: Inside::default(),
            bright: first.exposure,
            aspect: 16.0 / 9.0,
            measured: None,
        }
    }

    /// The round, from that second of it.
    pub fn begin(&mut self, moment: f32) {
        self.seconds = moment.max(0.0);
    }

    pub fn view(&self) -> Shot {
        self.view
    }

    /// Seen from there and nowhere else: a test says it for each picture.
    pub fn put(&mut self, view: Shot) {
        (self.view, self.seconds) = (view, view.time);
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
                let over = self.seconds > museum.lasts() + museum.rests();
                if over {
                    self.seconds = 0.0;
                }
                self.view = museum.at(self.seconds, &self.first).0;
                return over && museum.rests() > 0.0;
            }
            (Mode::Free, Some(museum)) => {
                let ahead = Vec2::from_angle(self.heading);
                let steps = if self.hands.is_reading() {
                    Steps::default()
                } else {
                    steps
                };
                let wanted = ahead * steps.ahead - ahead.perp() * steps.aside;
                // A stick can ask for less than all of it.
                let pace = match (steps.hurry, self.hands.low) {
                    (_, true) => CREEPS,
                    (true, _) => RUNS,
                    _ => WALKS,
                };
                let wanted = wanted.clamp_length_max(1.0) * pace;
                self.speed += (wanted - self.speed) * (1.0 - (-seconds * 9.0).exp());
                let before = self.stands.truncate();
                let (there, foot) = museum.walked(before, self.foot, self.speed * seconds);
                self.gone += there.distance(before);
                self.foot = foot;
                // The eyes go up a flight of stairs as one line, and not step by step.
                self.raised += (foot - self.raised) * (1.0 - (-seconds * CLIMBS).exp());
                let high = self.stands.z;
                let high = high + (EYES - high) * (1.0 - (-seconds * 3.0).exp());
                self.stands = there.extend(high);
                let at = there.extend(high + self.raised);
                self.inside.go_on(seconds, museum.which(at));
                self.follow(seconds);
                let walking = (self.speed.length() / WALKS).min(1.0);
                let (aside, up, down, roll) = if self.sways {
                    stepped(self.gone, walking, self.seconds)
                } else {
                    (0.0, 0.0, 0.0, 0.0)
                };
                let free = museum.leans_to(at.truncate() + ahead * 0.42);
                self.hands.go_on(seconds, free);
                let (high, leant) = self.hands.eyes();
                let at = at + (ahead.perp() * -aside + ahead * leant).extend(up + high);
                let way = heading_to(self.heading, self.tilt + down);
                let hand = heading_to(self.hand.x + 0.6 * aside, self.hand.y + 1.6 * down);
                let before = ((self.far, self.bright), self.measured);
                let mut view = museum.seen_from(at, (way, hand), &self.first, before, seconds);
                (view.time, view.roll) = (self.seconds, roll);
                // His feet go under his eyes, and his body after them.
                let ground = |at: Vec2, foot: f32| museum.ground_at(at, foot);
                self.gait.go_on(seconds, (at, way), &ground);
                view.held(self.gait.stands());
                (self.far, self.bright) = (view.target.distance(at), view.exposure);
                view.exposure -= self.hands.dimmed();
                self.view = self.hands.seen(&view, self.aspect);
            }
            _ => self.view.time = self.seconds,
        }
        false
    }

    /// The hand goes after the eyes, passes them a little and settles: a weight
    /// on a spring, in steps short enough for it to be the same at any pace.
    fn follow(&mut self, seconds: f32) {
        const PULL: f32 = 9.5;
        const CALM: f32 = 0.62;
        let parts = (seconds / 0.004).ceil().max(1.0);
        let step = seconds / parts;
        for _ in 0..parts as usize {
            let mut off = Vec2::new(self.heading, self.tilt) - self.hand;
            off.x = (off.x + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU)
                - std::f32::consts::PI;
            self.turning += (off * PULL * PULL - self.turning * 2.0 * CALM * PULL) * step;
            self.hand += self.turning * step;
        }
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

    /// Free from the beginning, where the timed round begins too: before the mirror, for whoever
    /// comes to see who they are.
    pub fn set_off(&mut self) {
        const FROM: Vec3 = Vec3::new(17.391, -8.351, EYES);
        const MIRROR: Vec3 = Vec3::new(17.530, -9.684, 1.420);
        (self.view.at, self.view.target) = (FROM, MIRROR);
        self.leave();
    }

    /// Leaves the guard and goes wherever one wants, from where it was.
    pub fn leave(&mut self) {
        let way = (self.view.target - self.view.at).normalize_or(Vec3::Y);
        self.mode = Mode::Free;
        self.heading = way.y.atan2(way.x);
        self.tilt = way.z.clamp(-1.0, 1.0).asin();
        self.far = self.view.target.distance(self.view.at);
        (self.speed, self.turning) = (Vec2::ZERO, Vec2::ZERO);
        (self.stands, self.gone) = (self.view.at, 0.0);
        (self.foot, self.raised, self.inside) = (0.0, 0.0, Inside::default());
        self.hand = Vec2::new(self.heading, self.tilt);
        self.gait.settle(self.view.at, way);
        self.seconds = self.seconds.max(ALL_ON);
        (self.hands, self.bright) = (Hands::default(), self.view.exposure);
        self.measured = None;
    }

    /// Looks somewhere else, walking free: so many radians to the right and down, with the
    /// lens one walks with.
    pub fn look(&mut self, right: f32, down: f32) {
        if self.hands.is_reading() {
            return;
        }
        let fine = self.hands.fine();
        self.heading = (self.heading - right * fine) % std::f32::consts::TAU;
        self.tilt = (self.tilt - down * fine).clamp(-1.35, 1.35);
    }

    /// The card that would be read from here, if there is one in front.
    pub fn card(&self, museum: &Museum) -> Option<Card> {
        let way = heading_to(self.heading, self.tilt);
        let free = self.is_free() && !self.hands.is_reading();
        let eyes = self.stands + Vec3::Z * self.raised;
        free.then(|| in_front(&museum.cards, eyes, way))?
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
        heading_to(self.heading, self.tilt)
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
    (view.focus, view.stop) = (view.target, SHARP);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_steps_barely_move_the_head_and_a_still_one_only_breathes() {
        for n in 0..2000 {
            let (gone, now) = (n as f32 * 0.011, n as f32 * 0.017);
            let (aside, up, down, roll) = stepped(gone, 1.0, now);
            assert!(aside.abs() < 0.016 && up.abs() < 0.022);
            assert!(down.abs() < 0.007 && roll.abs() < 0.006);
            let (aside, up, down, roll) = stepped(gone, 0.0, now);
            assert!(aside.abs() < 0.004 && up.abs() < 0.004);
            assert!(down.abs() < 0.002 && roll == 0.0);
        }
    }

    #[test]
    fn the_hand_gets_there_late_goes_past_a_little_and_settles() {
        let shot = Shot::nowhere();
        // The same however many pictures a second there are.
        let ends = [30.0, 144.0].map(|rate: f32| {
            let mut camera = Camera::new(shot, shot, true);
            camera.heading = 1.0;
            let (mut most, mut at_first) = (0f32, 0.0);
            for n in 0..(2.0 * rate) as usize {
                camera.follow(1.0 / rate);
                if n == (0.1 * rate) as usize {
                    at_first = camera.hand.x;
                }
                most = most.max(camera.hand.x);
            }
            assert!(at_first < 0.6 && most > 1.03 && most < 1.15);
            assert!((camera.hand.x - 1.0).abs() < 0.002);
            most
        });
        assert!((ends[0] - ends[1]).abs() < 0.01);
    }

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
