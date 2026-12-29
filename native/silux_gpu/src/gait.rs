//! How the guard stands and walks: which way his body turns after his eyes, where each of his
//! feet is and where his hand holds the torch. A foot that is on the ground stays where it is
//! until it is its turn to go on. All of it comes out of where he looks from and of nothing
//! else, in steps of the same length whatever the pictures a second, so every round is alike.
//! What the rest of him does with it is in `guard.rs`.

use std::f32::consts::{PI, TAU};

use glam::{Vec2, Vec3};

use crate::museum::EYES;

/// How far ahead of where he stands his eyes are: as `guard_body.py` makes him.
const EYES_AHEAD: f32 = 0.182;
/// Metres to a step, as the head goes in `camera.rs`.
const STEP: f32 = 0.72;
/// How long each of the little steps it is worked out in lasts.
const EACH: f32 = 1.0 / 60.0;
/// How soon his body goes after his eyes.
const PULL: f32 = 5.5;
/// How far his head turns on his shoulders, in radians.
const NECK: f32 = 1.20;
/// How far under his eyes the torch is when he stands, and the least that can be.
const HANGS: f32 = 0.58;
const UNDER_HIS_EYES: f32 = 0.10;
/// How far over what he bends to look into he holds it, in metres, for its edge not to be in
/// the way of the light.
const OVER_IT: f32 = 0.24;
/// How long he has to have been on both feet to rest on one of them, in seconds.
const RESTS: f32 = 0.9;
/// Nobody walks this fast, in metres a second: he has been taken somewhere else.
const JUMPS: f32 = 8.0;
/// How soon his free arm goes after his step, first down to its elbow and then the rest, that
/// hangs from it; and how much of what it has left it loses, under one, for it to go past.
const ARM_GOES: [(f32, f32); 2] = [(12.0, 0.45), (14.0, 0.60)];
/// How fast his hips go down when he lands on a foot at a good pace, in metres a second, and how
/// soon his knees push them up again.
const LANDS_AT: f32 = 0.13;
const KNEES: (f32, f32) = (11.0, 0.55);
/// How soon his weight goes over from a foot to the other: walking, while both are down; when he
/// has just stopped; and at rest, when one of his legs is tired. None of them starts nor ends at
/// once, or his hips would jump.
const GOES_OVER: [(f32, f32); 3] = [(13.0, 1.0), (5.0, 1.0), (2.2, 1.0)];
/// How much of it he has on one foot at rest, and for how long, in seconds.
const RESTS_ON: f32 = 0.5;
const TIRES: f32 = 11.0;
/// How long before he sets off he is already on the foot that stays, in seconds.
const KNOWS: f32 = 0.30;
/// How soon he goes from standing at ease to walking, and back.
const EASES: [(f32, f32); 2] = [(5.0, 1.0), (3.0, 1.0)];
/// Where the glass of his torch is from his eyes, to his left and ahead: far enough from his
/// shoulder for his elbow to hang under it. Any nearer, there is no room for his arm, and his
/// elbow goes out like a wing.
const HAND: (f32, f32) = (0.235, 0.275);
/// The same when he bends to look at something, and how far under his eyes it is then.
const HAND_BENT: (f32, f32) = (0.250, 0.200);
const HANGS_BENT: f32 = 0.54;
/// How far that hand goes with his step, for each metre of it, and how far at most.
const HAND_GOES: (f32, f32) = (0.065, 0.040);

/// One of his feet, by where he would be if he stood on it as he does at rest: which way it
/// looks and how much its heel is up, in radians; under nought, its toes.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Foot {
    pub at: Vec3,
    pub yaw: f32,
    pub tip: f32,
}

/// How he stands at a moment. Angles go to the left, and at nought he looks along Y.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Stands {
    pub yaw: f32,
    /// The left one and the right one.
    pub feet: [Foot; 2],
    /// Which of them has his weight: from -1, all of it on the left one, to 1.
    pub over: f32,
    /// How far his free arm has gone after his step, down to its elbow and from there on: in
    /// metres of a step, forwards if his left foot goes before.
    pub swings: [f32; 2],
    /// How far his hips have gone down under his weight since he landed on a foot, in metres.
    pub sinks: f32,
    /// How much at ease he stands: from nought, on his way, to one.
    pub ease: f32,
}

/// Something that hangs or gives goes on for a moment after what takes it: one little step of
/// where it is and how fast it goes.
fn follows(at: &mut f32, goes: &mut f32, to: f32, (soon, loses): (f32, f32)) {
    *goes += ((to - *at) * soon - 2.0 * loses * *goes) * soon * EACH;
    *at += *goes * EACH;
}

/// Which way that is.
fn yaw_of(way: Vec2) -> f32 {
    (-way.x).atan2(way.y)
}

/// The same angle, the short way round.
fn turned(angle: f32) -> f32 {
    (angle + PI).rem_euclid(TAU) - PI
}

fn smooth(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

fn part(one: f32, other: f32, share: f32) -> f32 {
    one + (other - one) * share
}

fn ahead_of(yaw: f32) -> Vec2 {
    Vec2::new(-yaw.sin(), yaw.cos())
}

/// To the right of whoever looks that way.
fn right_of(ahead: Vec2) -> Vec2 {
    Vec2::new(ahead.y, -ahead.x)
}

impl Stands {
    /// Without having walked.
    pub fn at_rest(eye: Vec3, way: Vec3) -> Self {
        let yaw = yaw_of(way.truncate());
        let at = eye.truncate() - ahead_of(yaw) * EYES_AHEAD;
        let foot = Foot {
            at: at.extend(ground_under(eye)),
            yaw,
            tip: 0.0,
        };
        Self {
            yaw,
            feet: [foot; 2],
            ease: 1.0,
            ..Self::default()
        }
    }

    pub fn between(&self, other: &Self, share: f32) -> Self {
        let angle = |one: f32, two: f32| one + turned(two - one) * share;
        let part = |one: f32, two: f32| part(one, two, share);
        let mut feet = self.feet;
        for (foot, other) in feet.iter_mut().zip(&other.feet) {
            foot.at = foot.at.lerp(other.at, share);
            foot.yaw = angle(foot.yaw, other.yaw);
            foot.tip += (other.tip - foot.tip) * share;
        }
        Self {
            yaw: angle(self.yaw, other.yaw),
            feet,
            over: part(self.over, other.over),
            swings: [0, 1].map(|n| part(self.swings[n], other.swings[n])),
            sinks: part(self.sinks, other.sinks),
            ease: part(self.ease, other.ease),
        }
    }

    pub fn ahead(&self) -> Vec2 {
        ahead_of(self.yaw)
    }

    /// Where the glass of the torch is in his hand, by his hip, for it to point `to` there with
    /// his wrist at ease: a little higher the higher it points, and out to the side it does.
    /// Not much lower the lower it points: going down some stairs it would only light the first.
    /// And it stays that high when he bends to look at something from near: if it went down with
    /// his eyes, the table would hide from it what there is on it.
    pub fn holds(&self, eye: Vec3, to: Vec3) -> Vec3 {
        let (ahead, right) = (self.ahead(), right_of(self.ahead()));
        // On some stairs, from the lower foot: there he only seems taller.
        let ground = self.feet[0].at.z.min(self.feet[1].at.z);
        let bends = (EYES - (eye.z - ground)).max(0.0);
        // Bent over something, he has it nearer to him: before a pane or a card, any further and
        // it would be against it.
        let bent = smooth(bends / 0.24);
        let (out, before) = (
            part(HAND.0, HAND_BENT.0, bent),
            part(HAND.1, HAND_BENT.1, bent),
        );
        let hangs = part(HANGS, HANGS_BENT, bent);
        let hangs = hangs - bends.min(hangs - UNDER_HIS_EYES);
        // What he bends to look into may be as high as that hand, that would lie on it.
        let reach = (to - eye).truncate().length();
        let into = smooth((bends - 0.05) / 0.20) * (1.0 - smooth((reach - 0.70) / 0.50));
        let clear = (eye.z - to.z - OVER_IT).max(UNDER_HIS_EYES).min(hangs);
        let hangs = hangs + (clear - hangs) * into;
        // It goes with his step too, as the arm of that side does, but less, for it has something
        // to hold still: ahead with the other foot, a little up as it goes, and down as he lands.
        // Not while he looks at something from near.
        let goes = (-HAND_GOES.0 * self.swings[0]).clamp(-HAND_GOES.1, HAND_GOES.1) * (1.0 - bent);
        let by = |aside: f32, up: f32| {
            let flat = right * (-out - 0.08 * aside) + ahead * (before + goes);
            let high = 0.36 * up.max(0.0) + 0.06 * up.min(0.0) + 0.30 * goes - 0.4 * self.sinks;
            eye + flat.extend(high - hangs)
        };
        let points = (to - by(0.0, 0.0)).normalize_or(ahead.extend(0.0));
        let aside = turned(yaw_of(points.truncate()) - self.yaw).clamp(-0.7, 0.7);
        by(aside.sin(), points.z.clamp(-0.64, 0.64))
    }
}

/// How high the ground is under whoever looks from there, as far as that tells: who crouches
/// or nods is still on it.
fn ground_under(eye: Vec3) -> f32 {
    (eye.z - EYES - 0.08).max(0.0)
}

/// A foot in the air.
#[derive(Clone, Copy, Debug)]
struct Swing {
    which: usize,
    from: Foot,
    to: Foot,
    gone: f32,
    lasts: f32,
}

impl Swing {
    /// Where it is, `share` of the way: its heel first up and then down before its toes.
    fn at(&self, share: f32) -> Foot {
        let far = self.from.at.distance(self.to.at);
        let long = (far / 0.5).min(1.0);
        let climbs = (self.to.at.z - self.from.at.z).max(0.0);
        let arch = (PI * share).sin().max(0.0).powf(0.8);
        let mut at = self.from.at.lerp(self.to.at, smooth(share));
        // Hardly off the ground: any higher, and he would be marching.
        at.z += arch * (0.014 + 0.024 * long + 0.5 * climbs);
        let heel = smooth(share / 0.2) * (1.0 - smooth((share - 0.2) / 0.4));
        Foot {
            at,
            yaw: self.from.yaw + turned(self.to.yaw - self.from.yaw) * smooth(share),
            tip: self.from.tip * (1.0 - smooth(share / 0.2))
                + long * (0.55 * heel - 0.26 * smooth((share - 0.55) / 0.45)),
        }
    }
}

/// Where he will look from in so many seconds, and which way his eyes will be turned.
pub type Later<'a> = &'a dyn Fn(f32) -> (Vec3, Vec3);
/// How high the ground is there, for whoever comes from about that high.
pub type Ground<'a> = &'a dyn Fn(Vec2, f32) -> f32;

#[derive(Clone, Copy, Debug, Default)]
pub struct Gait {
    stands: Stands,
    looks: f32,
    turning: f32,
    swing: Option<Swing>,
    /// How long both feet have been down, which was the last to land and which will go next.
    rested: f32,
    last: usize,
    next: usize,
    was: Option<Vec3>,
    speed: Vec2,
    /// How fast his free arm goes, his hips down, his weight over and his ease comes back.
    swinging: [f32; 2],
    sinking: f32,
    shifting: f32,
    easing: f32,
    /// What is left of a picture, less than one of the little steps.
    left: f32,
}

impl Gait {
    pub fn stands(&self) -> Stands {
        self.stands
    }

    /// He is there all of a sudden, on both feet, as if he had been for a while.
    pub fn settle(&mut self, eye: Vec3, way: Vec3) {
        *self = Self {
            stands: Stands {
                over: RESTS_ON,
                ..Stands::at_rest(eye, way)
            },
            looks: yaw_of(way.truncate()),
            was: Some(eye),
            rested: RESTS,
            ..Self::default()
        };
    }

    /// Lets some time go by, whatever a picture takes: `eye` and `way` are how he ends.
    pub fn go_on(&mut self, seconds: f32, (eye, way): (Vec3, Vec3), ground: Ground) {
        let Some(was) = self.was else {
            self.settle(eye, way);
            return;
        };
        if was.distance(eye) > JUMPS * seconds.max(EACH) {
            self.settle(eye, way);
            return;
        }
        self.left += seconds.clamp(0.0, 0.25);
        let parts = (self.left / EACH).floor();
        for n in 1..=parts as usize {
            let now = was.lerp(eye, n as f32 / parts);
            let speed = self.speed;
            // Nobody knows where whoever walks free will go: on, as until now.
            let later = move |ahead: f32| (now + (speed * ahead).extend(0.0), way);
            self.step((now, way), &later, ground);
            self.left -= EACH;
        }
    }

    /// One of the little steps, all of the same length.
    fn step(&mut self, (eye, way): (Vec3, Vec3), later: Later, ground: Ground) {
        let was = self.was.replace(eye).unwrap_or(eye);
        let speed = (eye - was).truncate() / EACH;
        self.speed += (speed - self.speed) * (1.0 - (-EACH / 0.12).exp());
        let pace = self.speed.length();
        if way.truncate().length() > 0.15 {
            self.looks = yaw_of(way.truncate());
        }
        // Walking, his body goes where he goes and his head looks aside; but nobody walks
        // backwards with his head turned round.
        let mut to = self.looks;
        let off = turned(yaw_of(self.speed) - self.looks);
        if pace > 0.25 && off.abs() < 1.75 {
            to += off.clamp(-0.95, 0.95) * smooth((pace - 0.25) / 0.5);
        }
        let stands = &mut self.stands;
        self.turning += (turned(to - stands.yaw) * PULL - 2.0 * self.turning) * PULL * EACH;
        stands.yaw += self.turning * EACH;
        let behind = turned(self.looks - stands.yaw);
        if behind.abs() > NECK {
            stands.yaw = self.looks - NECK * behind.signum();
        }
        stands.yaw = turned(stands.yaw);
        for (n, foot) in stands.feet.iter_mut().enumerate() {
            // It has landed on its heel, and the rest comes down.
            if self.swing.is_none_or(|swing| swing.which != n) {
                foot.tip *= (-EACH * 26.0).exp();
            }
        }
        self.feet(pace, later, ground);
        // His weight goes over to the foot that stays down, and does it before the other one
        // leaves the ground, not after. Standing, nobody has it on both for long: he rests on one
        // leg and, when it is tired, on the other.
        let on_the_other = |which: usize| 1.0 - 2.0 * which as f32;
        let sets_off = pace > 0.35 || Self::pace_in(KNOWS, later) > 0.35;
        let (over, how) = match self.swing {
            Some(swing) => (on_the_other(swing.which), GOES_OVER[0]),
            None if sets_off => (on_the_other(self.next), GOES_OVER[0]),
            None if self.rested < RESTS => (0.0, GOES_OVER[1]),
            None => {
                let turn = ((self.rested - RESTS) / TIRES) as usize + self.last;
                (RESTS_ON * on_the_other(turn % 2), GOES_OVER[2])
            }
        };
        let stands = &mut self.stands;
        follows(&mut stands.over, &mut self.shifting, over, how);
        // At ease he stands a little awry. By how he goes and not by where his feet are: they
        // pass by each other in each step, and all of him turned aside and back each time.
        let walks = self.swing.is_some() || sets_off || self.rested < 0.35;
        let (ease, how) = if walks {
            (0.0, EASES[0])
        } else {
            (1.0, EASES[1])
        };
        follows(&mut stands.ease, &mut self.easing, ease, how);
        // His arm hangs from his shoulder: it goes after his step a little late, what there is
        // from its elbow down later still, and it swings once more when he has stopped.
        let [left, right] = stands.feet;
        let mut to = (left.at - right.at).truncate().dot(stands.ahead());
        for (n, how) in ARM_GOES.into_iter().enumerate() {
            follows(&mut stands.swings[n], &mut self.swinging[n], to, how);
            to = stands.swings[n];
        }
        follows(&mut stands.sinks, &mut self.sinking, 0.0, KNEES);
    }

    /// How long from one step to the next, at that pace.
    fn beat(pace: f32) -> f32 {
        (STEP / pace.max(0.01)).clamp(0.44, 0.80)
    }

    /// How fast he will be going in so many seconds.
    fn pace_in(left: f32, later: Later) -> f32 {
        const MOMENT: f32 = 0.1;
        later(left).0.distance(later(left + MOMENT).0) / MOMENT
    }

    fn feet(&mut self, pace: f32, later: Later, ground: Ground) {
        // Whoever sets off does it at the pace he will have in a moment.
        let beat = Self::beat(pace.max(Self::pace_in(0.35, later)));
        let lasts = 0.80 * beat;
        if let Some(mut swing) = self.swing.take() {
            if lasts < swing.lasts {
                // He goes faster than when he lifted it, and hurries.
                swing.gone *= lasts / swing.lasts;
                swing.lasts = lasts;
            }
            swing.gone += EACH;
            let share = (swing.gone / swing.lasts).min(1.0);
            if share < 0.6 {
                // Until then he can still think better of it.
                swing.to = self.lands(swing.which, swing.lasts - swing.gone, later, ground);
            }
            self.stands.feet[swing.which] = swing.at(share);
            if share < 1.0 {
                self.swing = Some(swing);
            } else {
                (self.rested, self.last) = (0.0, swing.which);
                self.next = 1 - swing.which;
                // All of him comes down on it.
                self.sinking += LANDS_AT * (pace / 1.2).min(1.0);
            }
            return;
        }
        self.rested += EACH;
        if self.rested < 0.20 * beat {
            return;
        }
        // The foot that is further from where it should be is the one that goes. Whoever stands
        // doesn't lift it until he is about to leave: any sooner, his first step falls short.
        let soon = if pace > 0.35 { lasts } else { 0.25 * lasts };
        let off = [0, 1].map(|which| {
            let foot = self.stands.feet[which];
            let to = self.lands(which, soon, later, ground);
            let twist = 0.24 * turned(to.yaw - foot.yaw).abs();
            to.at.truncate().distance(foot.at.truncate()) + twist
        });
        let which = if pace > 0.35 {
            // Walking, one and then the other.
            1 - self.last
        } else {
            usize::from(off[1] > off[0])
        };
        self.next = which;
        let enough = if pace > 0.35 { 0.05 } else { 0.075 };
        if off[which] > enough {
            self.swing = Some(Swing {
                which,
                from: self.stands.feet[which],
                to: self.lands(which, lasts, later, ground),
                gone: 0.0,
                lasts,
            });
        }
    }

    /// Where that foot goes to land in so much time: as far before him as his leg gets, that is
    /// less than how far behind him he lifts it from.
    fn lands(&self, which: usize, left: f32, later: Later, ground: Ground) -> Foot {
        // As he will be going then: his first step is as long as those that come after it, and
        // the last one ends under him.
        let pace = Self::pace_in(left, later);
        let (eye, way) = later(left + 0.45 * Self::beat(pace) * smooth(pace / 0.3));
        // His body will have turned most of the way by then.
        let to = if way.truncate().length() > 0.15 {
            let looks = yaw_of(way.truncate());
            let goes = turned(self.stands.yaw - self.looks);
            looks + goes * smooth(pace / 0.5)
        } else {
            self.stands.yaw
        };
        let yaw = self.stands.yaw + 0.85 * turned(to - self.stands.yaw).clamp(-0.9, 0.9);
        let ahead = ahead_of(yaw);
        // Walking, one foot goes almost before the other.
        let inwards = if which == 0 { 0.095 } else { -0.095 } * smooth(pace / 0.8);
        let at = eye.truncate() - ahead * EYES_AHEAD + right_of(ahead) * inwards;
        Foot {
            at: at.extend(ground(at, ground_under(eye))),
            yaw,
            tip: 0.0,
        }
    }
}

/// How he stands all along a round that lasts so much, known from its start to its end: he
/// steps to where he is going to be.
pub struct Paces(Vec<Stands>);

impl Paces {
    pub fn of(lasts: f32, seen: &dyn Fn(f32) -> (Vec3, Vec3), ground: Ground) -> Self {
        let mut gait = Gait::default();
        let many = (lasts / EACH).ceil() as usize + 1;
        let every = (0..many).map(|n| {
            let now = n as f32 * EACH;
            let (eye, way) = seen(now);
            let jumps = gait
                .was
                .is_none_or(|was| was.distance(eye) > JUMPS * EACH + 0.05);
            if jumps {
                gait.settle(eye, way);
            } else {
                gait.step((eye, way), &|ahead| seen((now + ahead).min(lasts)), ground);
            }
            gait.stands()
        });
        Self(every.collect())
    }

    pub fn at(&self, moment: f32) -> Option<Stands> {
        let place = (moment / EACH).max(0.0);
        let one = self.0.get(place as usize).or_else(|| self.0.last())?;
        let other = self.0.get(place as usize + 1).unwrap_or(one);
        Some(one.between(other, place.fract()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn flat(_: Vec2, _: f32) -> f32 {
        0.0
    }

    /// Up along Y at that pace, after two seconds of standing: he starts and stops as soon as
    /// `camera.rs` lets whoever walks free.
    fn walks(pace: f32) -> impl Fn(f32) -> (Vec3, Vec3) {
        let since = |then: f32| then.max(0.0) - (1.0 - (-9.0 * then.max(0.0)).exp()) / 9.0;
        move |now| {
            let gone = (since(now - 2.0) - since(now - 8.0)) * pace;
            (Vec3::new(3.0, gone, EYES), Vec3::Y)
        }
    }

    /// A foot that is down doesn't slide, and there is always one down.
    #[test]
    fn he_stands_on_one_foot_or_the_other() {
        for pace in [0.4, 0.9, 1.4] {
            let paces = Paces::of(10.0, &walks(pace), &flat);
            for pair in paces.0.windows(2) {
                let still = |n: usize| {
                    pair[0].feet[n]
                        .at
                        .truncate()
                        .distance(pair[1].feet[n].at.truncate())
                };
                assert!(still(0).min(still(1)) < 1e-6, "both slide at {pace}");
                for n in [0, 1] {
                    let down = pair.iter().all(|stands| stands.feet[n].at.z < 1e-6);
                    assert!(!down || still(n) < 0.02, "it slides on the ground");
                }
            }
        }
    }

    /// He gets as far as his eyes do, never leaves a foot behind and ends with them together.
    #[test]
    fn his_feet_go_with_him() {
        let seen = walks(1.1);
        let paces = Paces::of(12.0, &seen, &flat);
        for n in 0..720 {
            let now = n as f32 / 60.0;
            let (eye, _) = seen(now);
            let stands = paces.at(now).unwrap();
            let under = eye.truncate() - Vec2::Y * EYES_AHEAD;
            for foot in stands.feet {
                let far = foot.at.truncate().distance(under);
                assert!(far < 0.62, "{far} at {now}");
            }
        }
        let [left, right] = paces.at(12.0).unwrap().feet;
        assert!(left.at.distance(right.at) < 0.10, "{left:?} {right:?}");
        assert!(left.at.y > 6.2);
    }

    /// About as many steps as there is room for, one with each foot.
    #[test]
    fn he_takes_steps_as_long_as_a_man_does() {
        let paces = Paces::of(8.0, &walks(1.0), &flat);
        let mut steps = Vec::new();
        let mut up = [false; 2];
        for stands in &paces.0 {
            for n in [0, 1] {
                let now = stands.feet[n].at.z > 0.004;
                if now && !up[n] {
                    steps.push(n);
                }
                up[n] = now;
            }
        }
        assert!((7..=11).contains(&steps.len()), "{steps:?}");
        assert!(steps.windows(2).all(|pair| pair[0] != pair[1]), "{steps:?}");
    }

    /// Looking aside, first his eyes and then the rest, that ends up there.
    #[test]
    fn his_body_goes_after_his_eyes() {
        let turns = |now: f32| {
            let angle = smooth((now - 1.0) / 0.8) * 1.4;
            (Vec3::Z * EYES, Vec3::new(-angle.sin(), angle.cos(), 0.0))
        };
        let paces = Paces::of(6.0, &turns, &flat);
        let half = paces.at(1.5).unwrap().yaw;
        assert!(half < yaw_of(turns(1.5).1.truncate()) - 0.2, "{half}");
        let last = paces.at(6.0).unwrap();
        assert!((last.yaw - 1.4).abs() < 0.02);
        for foot in last.feet {
            assert!(turned(foot.yaw - 1.4).abs() < 0.35 && foot.at.z < 1e-6);
        }
    }

    /// His free arm goes as his step does but after it, its hand after its elbow; and once he has
    /// stopped it goes on for a moment, and rests.
    #[test]
    fn his_arm_goes_after_his_step() {
        let paces = Paces::of(12.0, &walks(1.2), &flat);
        let strides = |stands: &Stands| {
            let [left, right] = stands.feet;
            (left.at - right.at).truncate().dot(stands.ahead())
        };
        // When each of them goes through the middle, forwards, while he walks at one pace.
        let crosses = |what: &dyn Fn(&Stands) -> f32| {
            let all = &paces.0[210..470];
            let through = all
                .windows(2)
                .position(|two| what(&two[0]) < 0.0 && what(&two[1]) >= 0.0);
            through.unwrap()
        };
        let step = crosses(&strides);
        let [elbow, hand] = [0, 1].map(|n| crosses(&move |stands: &Stands| stands.swings[n]));
        // Of a stride that lasts seventy-two of the little steps.
        let after = |one: usize, two: usize| (two + 72 - one) % 72;
        assert!((2..14).contains(&after(step, elbow)), "{step} {elbow}");
        assert!((2..14).contains(&after(elbow, hand)), "{elbow} {hand}");
        let most = paces.0.iter().map(|stands| stands.swings[1].abs());
        assert!((0.35..0.95).contains(&most.fold(0.0, f32::max)));
        assert!(paces.at(12.0).unwrap().swings[1].abs() < 0.10);
    }

    /// Each time he lands on a foot his knees give, less than two centimetres, and he comes up
    /// again; standing, they don't.
    #[test]
    fn his_knees_give_under_his_weight() {
        let paces = Paces::of(12.0, &walks(1.2), &flat);
        let sinks = |from: usize, to: usize| {
            let all = paces.0[from..to].iter().map(|stands| stands.sinks);
            all.fold(0.0, f32::max)
        };
        let most = sinks(210, 470);
        assert!((0.005..0.020).contains(&most), "{most}");
        assert!(sinks(0, 100) == 0.0 && sinks(680, 720) < 0.001);
    }

    /// Whatever the pictures a second, walking free leaves him in the same place.
    #[test]
    fn walking_free_is_the_same_at_any_pace_of_pictures() {
        let seen = walks(1.2);
        let ends = [30.0, 60.0, 144.0].map(|rate: f32| {
            let mut gait = Gait::default();
            for n in 0..=(9.0 * rate) as usize {
                gait.go_on(1.0 / rate, seen(n as f32 / rate), &flat);
            }
            gait.stands()
        });
        for end in &ends[1..] {
            assert!(end.feet[0].at.distance(ends[0].feet[0].at) < 0.08);
        }
    }

    /// The torch is by his hip, on his left, and never behind him nor in his face.
    #[test]
    fn he_holds_the_torch_by_his_side() {
        let eye = Vec3::Z * EYES;
        let stands = Stands::at_rest(eye, Vec3::Y);
        for to in [
            Vec3::new(0.0, 3.0, 1.6),
            Vec3::new(1.0, 1.0, 0.0),
            Vec3::new(-2.0, 1.5, 3.0),
            Vec3::new(0.0, 0.6, 1.0),
        ] {
            let lens = stands.holds(eye, to);
            assert!((-0.40..-0.18).contains(&lens.x), "{lens}");
            assert!(lens.y > 0.1 && (0.80..1.40).contains(&lens.z), "{lens}");
        }
    }

    /// Over the server that is out of its cabinet, whose cover is almost as high as the hand
    /// of whoever bends to look into it: his torch lies on it, and lights nothing in it.
    #[test]
    fn the_torch_is_over_what_he_bends_to_look_into() {
        const COVER: f32 = 1.037;
        for (high, ahead) in [(1.442, 0.57), (1.342, 0.46), (1.310, 0.43)] {
            let (eye, to) = (Vec3::Z * high, Vec3::new(0.0, ahead, 1.0));
            let lens = Stands::at_rest(eye, Vec3::Y).holds(eye, to);
            assert!(lens.z > COVER + 0.10, "{lens} from {high}");
            assert!(lens.z < high - 0.05, "{lens} from {high}");
        }
        // Standing, whatever he looks at is no reason to put it up before his face.
        let eye = Vec3::Z * EYES;
        let lens = Stands::at_rest(eye, Vec3::Y).holds(eye, Vec3::new(0.0, 0.5, 1.55));
        assert!(lens.z < EYES - 0.25, "{lens}");
    }

    /// Bent over a table, or before the first case as the round goes by it, the torch lights
    /// what is on it; and before a mirror it is by his hip, not before his face.
    #[test]
    fn the_torch_stays_up_when_he_bends() {
        const TABLE: f32 = 0.78;
        for (high, to) in [
            (1.02, Vec3::new(0.0, 0.30, TABLE)),
            (1.20, Vec3::new(0.0, 0.40, TABLE)),
            (1.205, Vec3::new(0.0, 1.23, 1.068)),
            (1.095, Vec3::new(0.0, 0.62, 1.028)),
        ] {
            let eye = Vec3::Z * high;
            let lens = Stands::at_rest(eye, Vec3::Y).holds(eye, to);
            assert!(lens.z > TABLE + 0.05, "{lens} from {high}");
            assert!(lens.z < high - 0.05, "{lens} from {high}");
        }
        for ground in [0.0, 4.43] {
            let eye = Vec3::Z * (ground + EYES);
            let mut stands = Stands::at_rest(eye, Vec3::Y);
            stands.feet.iter_mut().for_each(|foot| foot.at.z = ground);
            let lens = stands.holds(eye, eye + Vec3::new(0.0, 0.9, -0.02));
            assert!((-HANGS..-0.32).contains(&(lens.z - eye.z)), "{lens}");
        }
    }
}
