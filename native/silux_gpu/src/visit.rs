//! What whoever walks the museum can do besides walking: look closer, as with a camera's
//! zoom; crouch, or go on tiptoe and lean over a case; put the torch out; and read a card
//! as if it were in the hand. Nothing of this is there in a test (`asked.rs`).
//!
//! Everything goes from one thing to another little by little, and takes as long whatever
//! the pictures a second.

use glam::{Vec2, Vec3};

use crate::scene::Shot;

/// The lens one walks with and the longest there is, in millimetres; and how open each is.
/// The second is no wider than this for what is a hand's breadth deep to be sharp whole.
const LENS: (f32, f32) = (26.0, 85.0);
const STOP: (f32, f32) = (8.0, 5.6);
/// How much of the way a step of the wheel goes, and how far the right button does.
const NOTCH: f32 = 0.16;
const AIMS: f32 = 0.62;
/// How high the eyes are: standing, crouched and on tiptoe, over what one stands; and how
/// far one leans over what is in front.
const CROUCHED: f32 = -0.66;
const TIPTOE: f32 = 0.17;
const LEANS: f32 = 0.30;
/// In a second, how much of what is left each thing goes: see `eased`.
const ZOOMS: f32 = 7.0;
const MOVES: f32 = 6.0;
const LIGHTS: f32 = 26.0;
const FOCUSES: f32 = 6.0;
/// Seconds it takes to get to a card, and as many to come back.
const READS: f32 = 0.55;
/// From how far a card can be read, and how much aside it can be, as a cosine.
const REACH: f32 = 3.4;
const ASIDE: f32 = 0.80;
/// The lens a card is read with, and how much of the picture it takes up.
const READING: f32 = 45.0;
const FILLS: (f32, f32) = (0.84, 0.70);
/// What the eyes do with the torch out: they open, in stops, and slowly.
pub const OPENS: f32 = 0.9;

/// Something to be read: its middle, which way it looks, and half of how wide and high.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Card {
    pub at: Vec3,
    pub out: Vec3,
    pub half: Vec2,
}

impl Card {
    /// Out of the corners of its triangles, three by three; nothing, if they aren't of
    /// something flat. A card has a back too, so which side is read is the one that looks
    /// up or, standing on a wall, the one its letters are nearest to.
    pub fn of(corners: &[Vec3], letters: &[Vec3]) -> Option<Self> {
        let mut out = Vec3::ZERO;
        for three in corners.as_chunks::<3>().0 {
            let across = (three[1] - three[0]).cross(three[2] - three[0]);
            // Those that look the other way count the same.
            out += if across.dot(out) < 0.0 {
                -across
            } else {
                across
            };
        }
        let mut out = out.try_normalize()?;
        let many = corners.len() as f32;
        let at = corners.iter().sum::<Vec3>() / many;
        let ahead = letters.iter().map(|letter| (*letter - at).dot(out));
        let ahead = ahead.sum::<f32>();
        if ahead < 0.0 || (ahead == 0.0 && out.z < 0.0) {
            out = -out;
        }
        let right = Vec3::Z.cross(out).normalize_or(Vec3::X);
        let up = out.cross(right);
        let far = |way: Vec3| {
            let along = corners.iter().map(|corner| (*corner - at).dot(way).abs());
            along.fold(0.0, f32::max)
        };
        let half = Vec2::new(far(right), far(up));
        (half.min_element() > 0.02).then_some(Self { at, out, half })
    }

    /// From where it is read, with a picture `aspect` times as wide as high, and what is
    /// looked at.
    fn read_from(&self, aspect: f32) -> (Vec3, Vec3) {
        // How much of the picture a metre away is seen, each way.
        let wide = 36.0 / READING;
        let far = (2.0 * self.half.x / (wide * FILLS.0))
            .max(2.0 * self.half.y / (wide / aspect * FILLS.1));
        (self.at + self.out * far, self.at)
    }
}

/// The one somebody at `at` who looks that way means: the nearest to the middle of what is
/// seen, of those near enough that look back at them.
pub fn in_front(cards: &[Card], at: Vec3, way: Vec3) -> Option<Card> {
    let straight = |card: &&Card| {
        let there = card.at - at;
        let far = there.length();
        let looks = (at - card.at).dot(card.out) > 0.15 * far;
        let much = there.dot(way) / far.max(1e-3);
        (far < REACH && looks && much > ASIDE).then_some(much - 0.06 * far)
    };
    let all = cards
        .iter()
        .filter_map(|card| Some((straight(&card)?, card)));
    all.max_by(|one, other| one.0.total_cmp(&other.0))
        .map(|(_, card)| *card)
}

/// How much of the way something goes in that time, if it always goes the same share of
/// what is left.
fn eased(rate: f32, seconds: f32) -> f32 {
    1.0 - (-rate * seconds).exp()
}

fn smooth(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

#[derive(Clone, Debug)]
pub struct Hands {
    /// How near the lens gets: what the wheel asks for, whether the button is held, how
    /// much a trigger is pressed, and where it is.
    wheel: f32,
    aims: bool,
    pulled: f32,
    zoom: f32,
    pub low: bool,
    pub tall: bool,
    /// How much higher than standing the eyes are, and how far ahead of the feet.
    high: f32,
    leant: f32,
    /// Whether the torch is on, and how much of its light there is.
    pub torch: bool,
    lit: f32,
    /// How far what is in the middle is, once it has been measured.
    sharp: Option<f32>,
    /// What is being read, and how much of the way there it is; `leaves`, back from it.
    card: Option<Card>,
    gone: f32,
    leaves: bool,
}

impl Default for Hands {
    fn default() -> Self {
        Self {
            wheel: 0.0,
            aims: false,
            pulled: 0.0,
            zoom: 0.0,
            low: false,
            tall: false,
            high: 0.0,
            leant: 0.0,
            torch: true,
            lit: 1.0,
            sharp: None,
            card: None,
            gone: 0.0,
            leaves: false,
        }
    }
}

impl Hands {
    pub fn wheel(&mut self, steps: f32) {
        self.wheel = (self.wheel + steps * NOTCH).clamp(0.0, 1.0);
    }

    pub fn aim(&mut self, held: bool) {
        self.aims = held;
    }

    /// How much of the trigger is pressed, from nought to one.
    pub fn pull(&mut self, much: f32) {
        self.pulled = much.clamp(0.0, 1.0);
    }

    /// Crouches or stands up; with `tall`, whoever was crouched stands up first.
    pub fn crouch(&mut self) {
        self.low = !self.low;
    }

    pub fn stretch(&mut self, held: bool) {
        self.tall = held;
        self.low &= !held;
    }

    /// Goes to that card or, if one was being read, back from it.
    pub fn read(&mut self, card: Option<Card>) {
        if self.is_reading() {
            self.leaves = true;
        } else if card.is_some() {
            (self.card, self.gone, self.leaves) = (card, 0.0, false);
        }
    }

    /// Whether what one is doing is reading: neither walking nor looking round.
    pub fn is_reading(&self) -> bool {
        self.card.is_some() && !self.leaves
    }

    /// `far`, how far what is in the middle of the picture is; `free`, whether there is
    /// nothing tall where one would lean.
    pub fn go_on(&mut self, seconds: f32, far: Option<f32>, free: bool) {
        let aims = if self.aims { AIMS } else { 0.0 };
        let wanted = self.wheel.max(aims).max(self.pulled);
        self.zoom += (wanted - self.zoom) * eased(ZOOMS, seconds);
        let (high, leant) = match (self.tall, self.low) {
            (true, _) => (TIPTOE, if free { LEANS } else { 0.0 }),
            (_, true) => (CROUCHED, 0.0),
            _ => (0.0, 0.0),
        };
        self.high += (high - self.high) * eased(MOVES, seconds);
        self.leant += (leant - self.leant) * eased(MOVES, seconds);
        let lit = f32::from(u8::from(self.torch));
        self.lit += (lit - self.lit) * eased(LIGHTS, seconds);
        if let Some(far) = far.filter(|far| far.is_finite() && *far > 0.0) {
            let sharp = self.sharp.unwrap_or(far);
            // As much for what is near as for what is far: by how many times.
            self.sharp = Some(sharp * (far / sharp).powf(eased(FOCUSES, seconds)));
        }
        let way = if self.leaves { -1.0 } else { 1.0 };
        self.gone = (self.gone + way * seconds / READS).clamp(0.0, 1.0);
        if self.leaves && self.gone <= 0.0 {
            (self.card, self.leaves) = (None, false);
        }
    }

    /// How much higher and further ahead the eyes are than those of somebody who stands.
    pub fn eyes(&self) -> (f32, f32) {
        (self.high, self.leant)
    }

    /// How much less the same movement of the hand turns the head: the nearer one looks,
    /// the finer.
    pub fn fine(&self) -> f32 {
        LENS.0 / self.lens()
    }

    fn lens(&self) -> f32 {
        // By how many times, for each step of the wheel to look like the one before.
        LENS.0 * (LENS.1 / LENS.0).powf(self.zoom)
    }

    /// How much the eyes have opened for want of the torch.
    pub fn opened(&self) -> f32 {
        OPENS * (1.0 - self.lit)
    }

    /// What is seen, out of what whoever only walks would see. `shot` looks along its way
    /// with the lens one walks with.
    pub fn seen(&self, shot: &Shot, aspect: f32) -> Shot {
        let mut seen = *shot;
        let way = (shot.target - shot.at).normalize_or(Vec3::Y);
        (seen.lens, seen.watts) = (self.lens(), shot.watts * self.lit);
        if let (true, Some(sharp)) = (self.zoom > 0.01, self.sharp) {
            let zoom = self.zoom.min(1.0);
            seen.stop = STOP.0 + (STOP.1 - STOP.0) * zoom;
            // From where everything was sharp enough to where it matters.
            let usual = shot.target.distance(shot.at);
            let share = smooth(zoom / 0.25);
            seen.focus = shot.at + way * (usual + (sharp - usual) * share);
        }
        let Some(card) = self.card else {
            return seen;
        };
        let (at, target) = card.read_from(aspect);
        let mut read = seen;
        (read.at, read.target, read.focus) = (at, target, target);
        (read.lens, read.stop, read.roll) = (READING, STOP.0, 0.0);
        // Its light comes from over the left shoulder, for it not to shine back at one.
        let left = Vec3::Z.cross(target - at).normalize_or(Vec3::X);
        read.torch_at = at + left * 0.50 + Vec3::Z * 0.38;
        read.torch_to = target;
        read.watts = 34.0 * self.lit;
        let mut between = seen.between(&read, smooth(self.gone));
        // What is looked at goes from one to the other at the same distance, for the head
        // to turn evenly.
        let ahead = target.distance(at);
        let share = smooth(self.gone);
        let from = shot.at + way * ahead;
        between.target = from.lerp(target, share);
        between
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// One as they are in the museum: its middle, half a metre wide, leaning back.
    fn leaning() -> (Vec<Vec3>, Vec<Vec3>) {
        let (at, lean) = (Vec3::new(1.0, 2.0, 0.93), 36f32.to_radians());
        // It looks down x and up.
        let out = Vec3::new(-lean.sin(), 0.0, lean.cos());
        let (right, up) = (Vec3::NEG_Y, Vec3::new(lean.cos(), 0.0, lean.sin()));
        let corner = |x: f32, y: f32, z: f32| at + right * x * 0.28 + up * y * 0.088 + out * z;
        let mut corners = Vec::new();
        for (z, turned) in [(0.0, false), (-0.0012, true)] {
            let four = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
            let four = four.map(|(x, y)| corner(x, y, z));
            let order = if turned {
                [0, 2, 1, 0, 3, 2]
            } else {
                [0, 1, 2, 0, 2, 3]
            };
            corners.extend(order.map(|k| four[k]));
        }
        let letters = (0..9).map(|k| corner(k as f32 / 9.0 - 0.5, 0.2, 0.0003));
        (corners, letters.collect())
    }

    fn card() -> Card {
        let (corners, letters) = leaning();
        Card::of(&corners, &letters).expect("it is a card")
    }

    fn walking() -> Shot {
        let mut shot = Shot::nowhere();
        (shot.at, shot.target) = (Vec3::new(0.0, 2.0, 1.62), Vec3::new(1.2, 2.0, 0.9));
        (shot.lens, shot.stop, shot.watts, shot.roll) = (26.0, 8.0, 150.0, 0.004);
        shot.focus = shot.target;
        shot
    }

    fn after(hands: &mut Hands, seconds: f32, rate: f32) {
        for _ in 0..(seconds * rate).round() as usize {
            hands.go_on(1.0 / rate, Some(1.1), true);
        }
    }

    #[test]
    fn a_card_is_known_by_its_corners() {
        let found = card();
        assert!((found.half - Vec2::new(0.28, 0.088)).abs().max_element() < 0.002);
        assert!(found.out.z > 0.8 && found.out.x < -0.5, "{}", found.out);
        // Its back is no other side to read it from, whichever comes first.
        let (mut corners, letters) = leaning();
        corners.rotate_left(6);
        let other = Card::of(&corners, &letters).expect("it is a card");
        assert!(other.out.distance(found.out) < 1e-3);
        assert_eq!(Card::of(&[Vec3::ZERO; 3], &[]), None);
        assert_eq!(Card::of(&[], &[]), None);
    }

    /// Only from the front, near and looking at it; and of two, the one that is meant.
    #[test]
    fn the_one_in_front_is_the_one_that_is_read() {
        let cards = [
            card(),
            Card {
                at: Vec3::new(1.0, 3.2, 0.93),
                ..card()
            },
        ];
        let eyes = Vec3::new(0.0, 2.0, 1.62);
        let to = |at: Vec3| (at - eyes).normalize();
        assert_eq!(in_front(&cards, eyes, to(cards[0].at)), Some(cards[0]));
        assert_eq!(in_front(&cards, eyes, to(cards[1].at)), Some(cards[1]));
        // Looking away, from too far, and from behind.
        assert_eq!(in_front(&cards, eyes, Vec3::NEG_X), None);
        let far = Vec3::new(-2.5, 2.0, 1.62);
        assert_eq!(in_front(&cards, far, (cards[0].at - far).normalize()), None);
        let behind = Vec3::new(2.4, 2.0, 1.0);
        let way = (cards[0].at - behind).normalize();
        assert_eq!(in_front(&cards, behind, way), None);
        assert_eq!(in_front(&[], eyes, Vec3::X), None);
    }

    /// All of it is in the picture, whatever its shape, and it is seen from its front.
    #[test]
    fn a_card_fits_in_the_picture_and_is_read_from_its_front() {
        for aspect in [16.0 / 9.0, 16.0 / 10.0, 21.0 / 9.0, 4.0 / 3.0] {
            let mut hands = Hands::default();
            hands.read(Some(card()));
            assert!(hands.is_reading());
            after(&mut hands, 1.0, 60.0);
            let seen = hands.seen(&walking(), aspect);
            let there = card().at - seen.at;
            assert!(there.normalize().dot(-card().out) > 0.999);
            let wide = 36.0 / seen.lens * there.length();
            let (across, down) = (0.56 / wide, 0.176 / (wide / aspect));
            assert!(across < 0.85 && down < 0.71, "{aspect}: {across} by {down}");
            assert!(across > 0.8 || down > 0.65, "{aspect}: {across} by {down}");
            // Far enough for its own light not to be seen in it: the torch, its middle and
            // the eye don't make a mirror.
            let light = (seen.torch_at - card().at).normalize();
            let mirrored = 2.0 * light.dot(card().out) * card().out - light;
            assert!(mirrored.dot((seen.at - card().at).normalize()) < 0.93);
        }
    }

    /// The same key goes and comes back, to where one was and as one was.
    #[test]
    fn reading_ends_where_it_began() {
        let mut hands = Hands::default();
        after(&mut hands, 0.5, 60.0);
        let before = hands.seen(&walking(), 1.78);
        hands.read(None);
        assert!(!hands.is_reading());
        hands.read(Some(card()));
        after(&mut hands, 2.0, 60.0);
        assert!(hands.seen(&walking(), 1.78).at.distance(before.at) > 0.3);
        hands.read(Some(card()));
        assert!(!hands.is_reading());
        after(&mut hands, 2.0, 60.0);
        let back = hands.seen(&walking(), 1.78);
        assert_eq!(
            (back.at, back.target, back.lens),
            (before.at, before.target, before.lens)
        );
        assert!(hands.card.is_none());
    }

    /// Nothing jumps from one picture to the next, and it takes as long at any pace.
    #[test]
    fn everything_goes_little_by_little() {
        let ends = [30.0, 60.0, 240.0].map(|rate: f32| {
            let mut hands = Hands::default();
            hands.wheel(3.0);
            hands.stretch(true);
            let mut before = hands.seen(&walking(), 1.78);
            for _ in 0..(0.4 * rate) as usize {
                hands.go_on(1.0 / rate, Some(1.1), true);
                let now = hands.seen(&walking(), 1.78);
                assert!((now.lens / before.lens - 1.0).abs() < 4.5 / rate, "{rate}");
                before = now;
            }
            (before.lens, hands.eyes())
        });
        for pair in ends.windows(2) {
            assert!((pair[0].0 / pair[1].0 - 1.0).abs() < 0.02, "{ends:?}");
            assert!((pair[0].1 .0 - pair[1].1 .0).abs() < 0.01, "{ends:?}");
        }
    }

    #[test]
    fn the_lens_gets_nearer_and_no_further_than_it_can() {
        let mut hands = Hands::default();
        assert_eq!(
            (hands.seen(&walking(), 1.78).lens, hands.fine()),
            (LENS.0, 1.0)
        );
        hands.wheel(40.0);
        after(&mut hands, 3.0, 60.0);
        let near = hands.seen(&walking(), 1.78);
        assert!((near.lens - LENS.1).abs() < 0.1 && (near.stop - STOP.1).abs() < 0.01);
        // What is in the middle is what is sharp, and not what was reckoned from the plan.
        assert!((near.focus.distance(near.at) - 1.1).abs() < 0.01);
        assert!((hands.fine() - LENS.0 / LENS.1).abs() < 0.01);
        hands.wheel(-90.0);
        after(&mut hands, 3.0, 60.0);
        assert!((hands.seen(&walking(), 1.78).lens - LENS.0).abs() < 0.1);
        // The button and the trigger, while they are held.
        let both: [fn(&mut Hands, bool); 2] = [Hands::aim, |hands, on| {
            hands.pull(f32::from(u8::from(on)));
        }];
        for hold in both {
            hold(&mut hands, true);
            after(&mut hands, 1.5, 60.0);
            assert!(hands.seen(&walking(), 1.78).lens > 50.0);
            hold(&mut hands, false);
            after(&mut hands, 1.5, 60.0);
            assert!(hands.seen(&walking(), 1.78).lens < 26.5);
        }
    }

    #[test]
    fn one_crouches_stands_up_and_leans_only_where_there_is_room() {
        let mut hands = Hands::default();
        hands.crouch();
        after(&mut hands, 2.0, 60.0);
        assert!((hands.eyes().0 - CROUCHED).abs() < 0.01);
        // On tiptoe one is no longer crouched, not even after.
        hands.stretch(true);
        after(&mut hands, 2.0, 60.0);
        assert!((hands.eyes().0 - TIPTOE).abs() < 0.01 && hands.eyes().1 > 0.29);
        for _ in 0..200 {
            hands.go_on(0.02, None, false);
        }
        assert!(hands.eyes().1 < 0.01);
        hands.stretch(false);
        after(&mut hands, 2.0, 60.0);
        assert!(hands.eyes().0.abs() < 0.01);
    }

    #[test]
    fn without_the_torch_there_is_none_of_its_light_and_the_eyes_open() {
        let mut hands = Hands::default();
        assert_eq!(
            (hands.seen(&walking(), 1.78).watts, hands.opened()),
            (150.0, 0.0)
        );
        hands.torch = false;
        after(&mut hands, 1.0, 60.0);
        assert!(hands.seen(&walking(), 1.78).watts < 0.001 && hands.opened() > 0.89);
        hands.torch = true;
        after(&mut hands, 1.0, 60.0);
        assert!(hands.seen(&walking(), 1.78).watts > 149.9);
    }
}
