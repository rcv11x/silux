//! Whoever makes the round, as mirrors and glass show him: the mesh `tools/museum/guard.py`
//! makes, that stands with the torch in his hand, and where each of his bones is in every
//! picture. His eyes are always where one looks from and the glass of his torch where its light
//! comes from; his feet are where `gait.rs` says, and the rest of him follows. The card bends
//! the mesh (`skin.comp`), rays meet it as anything else, but only those that come off
//! something that shines, and where there are no rays it is drawn as its mirror would see it.

use std::io::Read;
use std::path::Path;

use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Mat3, Mat4, Vec3, Vec4};
use gpu_allocator::MemoryLocation;

use crate::draw::{
    view_all, BOTH, DEEP, DEPTH, DRAWN, LIGHT, NEW, ON_COLOUR, ON_DEPTH, READ, SEEN,
};
use crate::gait::Stands;
use crate::gpu::{Error, Gpu};
use crate::memory::{change, copy_in, Buffer, Image, Like, Memory};
use crate::mirrors::Look;
use crate::scene::{Shape, Shot};
use crate::screen::AHEAD;
use crate::whole;

const MAGIC: &[u8; 16] = b"SILUX GUARD 1\0\0\0";
/// How it is called, beside the museum.
pub const FILE: &str = "silux-guard.bin";
/// Bytes to each corner of him: as he is made, and as he is bent.
const CORNER: usize = 32;
pub const BENT: u64 = 16;
/// As many corners as `skin.comp` takes at once.
const AT_ONCE: u32 = 64;
/// How many groups look for the light round him: as in `round_him.comp`.
const GROUPS: u32 = 14;
/// His skin: his head and each hand, by its colour, how it leans and four numbers more.
pub const MAPS: usize = 9;
/// As `OF_MIRROR` in `grain.glsl`.
const OF_MIRROR: f32 = 28.0;
/// How many mirrors he is drawn in where there are no rays: the bathroom's.
const DRAWN_IN: usize = 2;

/// His bones, as `guard.BONES` has them. Of those there are two of, the left one is first.
pub const BONES: usize = 25;
const HIPS: usize = 0;
const WAIST: usize = 1;
const CHEST: usize = 2;
const NECK: usize = 3;
const HEAD: usize = 4;
const EYES: [usize; 2] = [5, 6];
const LIDS: [usize; 2] = [7, 8];
/// Shoulder, arm, forearm, where it twists and hand.
const ARMS: [[usize; 5]; 2] = [[9, 10, 11, 12, 13], [14, 15, 16, 17, 18]];
/// Thigh, shin and foot.
const LEGS: [[usize; 3]; 2] = [[19, 20, 21], [22, 23, 24]];

/// How he is made, standing: where each of his bones begins, where the glass of the torch is
/// and where his eyes are.
#[derive(Clone, Debug)]
pub struct Made {
    heads: [Vec3; BONES],
    lens: Vec3,
    eyes: Vec3,
}

/// Where each of them is and how it has turned: from how he is made to the scene.
#[derive(Clone, Copy)]
struct Bones {
    turns: [Mat3; BONES],
    at: [Vec3; BONES],
}

/// What his free arm turns to hang by his side, from how he is made: towards him, forwards and
/// what its elbow opens, in radians.
const AT_EASE: [f32; 3] = [0.10, 0.30, -0.70];
/// Where the middle of that hand is from its wrist, as he is made: bent inwards, as if it held
/// something. How much of that it loses when it hangs, and how much it turns its back outwards.
const HAND_SO: Vec3 = Vec3::new(-0.38, 0.03, -0.92);
const HAND_HANGS: (f32, f32) = (0.80, 0.0);

/// How far his shoulders are turned from what he looks at while he stands, to his right, in
/// radians.
const AWRY: f32 = -0.24;

/// Something that looks along `ahead`, with what `aside` it has as near as can be.
fn frame_of(ahead: Vec3, aside: Vec3) -> Mat3 {
    let ahead = ahead.normalize_or(Vec3::Y);
    let aside = (aside - ahead * aside.dot(ahead)).normalize_or(ahead.any_orthonormal_vector());
    Mat3::from_cols(ahead, aside, ahead.cross(aside))
}

/// As whoever looks that way: to the right, ahead and up.
fn looking(way: Vec3) -> Mat3 {
    let way = way.normalize_or(Vec3::Y);
    let right = way.cross(Vec3::Z).normalize_or(Vec3::X);
    Mat3::from_cols(right, way, right.cross(way))
}

/// Part of the way from one turn to another.
fn part_way(one: Mat3, other: Mat3, share: f32) -> Mat3 {
    let (one, other) = (glam::Quat::from_mat3(&one), glam::Quat::from_mat3(&other));
    Mat3::from_quat(one.slerp(other, share))
}

/// How much of what takes one turn to the other is about that way, in radians.
fn twist(along: Vec3, one: &Mat3, other: &Mat3) -> f32 {
    let flat = along
        .cross(Vec3::new(0.13, 0.31, 0.94))
        .normalize_or(Vec3::X);
    let seen = *other * one.transpose() * flat;
    let seen = (seen - along * seen.dot(along)).normalize_or(flat);
    along.dot(flat.cross(seen)).atan2(flat.dot(seen))
}

/// Where what bends is, between two ends, for its parts to be that long; and where its end
/// gets, if that was too far.
fn bent(from: Vec3, to: Vec3, (upper, lower): (f32, f32), towards: Vec3) -> (Vec3, Vec3) {
    let way = to - from;
    let far = way
        .length()
        .clamp((upper - lower).abs() + 0.01, (upper + lower) * 0.9995);
    let way = way.normalize_or(Vec3::NEG_Z);
    let along = (upper * upper - lower * lower + far * far) / (2.0 * far);
    let out = (towards - way * towards.dot(way)).normalize_or(way.any_orthonormal_vector());
    let aside = (upper * upper - along * along).max(0.0).sqrt();
    (from + way * along + out * aside, from + way * far)
}

/// How shut his eyes are, from nought to one: a blink every few seconds, never two alike, and
/// always at the same moments.
fn blink(now: f32) -> f32 {
    const EVERY: f32 = 3.7;
    let turn = (now / EVERY).floor();
    let chance = |salt: f32| ((turn * 12.9898 + salt).sin() * 43758.547).rem_euclid(1.0);
    let starts = (turn + 0.1 + 0.7 * chance(0.0)) * EVERY;
    // Down in a moment, and up a little slower.
    let once = |since: f32| {
        let share = if since < 0.075 {
            since / 0.075
        } else {
            1.0 - (since - 0.105).max(0.0) / 0.130
        };
        if since < 0.0 {
            0.0
        } else {
            share.clamp(0.0, 1.0)
        }
    };
    let again = if chance(4.0) > 0.78 {
        once(now - starts - 0.31)
    } else {
        0.0
    };
    once(now - starts).max(again)
}

/// How full of air he is, from nought to about one: he takes it in sooner than he lets it go,
/// rests a moment before the next, and none is as deep as the one before. Always the same.
fn breath(now: f32) -> f32 {
    const EVERY: f32 = 3.9;
    let turn = (now / EVERY).floor();
    let share = now / EVERY - turn;
    let deep = 0.80 + 0.35 * ((turn * 37.719 + 2.3).sin() * 43758.547).rem_euclid(1.0);
    let smooth = |share: f32| {
        let share = share.clamp(0.0, 1.0);
        share * share * (3.0 - 2.0 * share)
    };
    deep * smooth(share / 0.38) * (1.0 - smooth((share - 0.40) / 0.46))
}

/// How much his chest grows when he is full of air: to its sides, forwards and up. His shirt is
/// all of it on that bone and his coat isn't: any more, and it would come out through the coat.
const FILLS: Vec3 = Vec3::new(0.005, 0.005, 0.0);

/// How far his eyes are from what he looks at: nobody's stay still, they go from one point of
/// it to another in a moment and rest there for a second or so. Always at the same moments.
fn glance(now: f32) -> Mat3 {
    const EVERY: f32 = 1.15;
    const TAKES: f32 = 0.035;
    let chance = |n: f32, salt: f32| ((n * 78.233 + salt).sin() * 43758.547).rem_euclid(1.0);
    let rests = |n: f32| {
        let aside = 0.052 * (chance(n, 1.7) - 0.5);
        glam::Vec2::new(aside, 0.030 * (chance(n, 5.3) - 0.5))
    };
    let turn = (now / EVERY).floor();
    let starts = (turn + 0.75 * chance(turn, 9.1)) * EVERY;
    let share = ((now - starts) / TAKES).clamp(0.0, 1.0);
    let at = rests(turn - 1.0).lerp(rests(turn), share);
    Mat3::from_rotation_z(at.x) * Mat3::from_rotation_x(at.y)
}

impl Made {
    fn long(&self, one: usize, other: usize) -> f32 {
        self.heads[one].distance(self.heads[other])
    }

    /// Where a bone begins, if the one it hangs from is there.
    fn hangs(&self, bones: &Bones, from: usize, which: usize) -> Vec3 {
        bones.at[from] + bones.turns[from] * (self.heads[which] - self.heads[from])
    }

    /// Where each of his bones is when he stands so and sees that.
    fn posed(&self, stands: &Stands, seen: &Shot) -> Bones {
        let mut bones = Bones {
            turns: [Mat3::IDENTITY; BONES],
            at: [Vec3::ZERO; BONES],
        };
        let whole = Mat3::from_rotation_z(stands.yaw);
        let way = (seen.target - seen.at).normalize_or(Vec3::Y);
        let eyes = looking(way);
        // His head goes most of the way down or up, and his eyes the rest.
        let tilt = way.z.clamp(-1.0, 1.0).asin();
        let flat = way.truncate().normalize_or(stands.ahead());
        let (up, along) = (0.82 * tilt).sin_cos();
        let head = looking((flat * along).extend(up));
        let aside = {
            let ahead = stands.ahead();
            ahead.perp_dot(flat).atan2(ahead.dot(flat))
        };
        // Which of his feet goes first, and by how much: his hips go with it, his shoulders
        // against it and his free arm with the other one.
        let [left, right] = stands.feet;
        let strides = (left.at - right.at).truncate().dot(stands.ahead());
        let hips = (-0.17 * strides).clamp(-0.10, 0.10);
        let breath = breath(seen.time);
        // Whoever goes somewhere leans a little that way, all the way.
        let leans = 0.26 * (-tilt).clamp(0.0, 0.9) + 0.030 * (1.0 - stands.ease);
        // The hip of the leg that has no weight on it falls a little, and his shoulders make up
        // for it the other way.
        let over = stands.over;
        let turn = |yaw: f32, back: f32, falls: f32| {
            whole
                * Mat3::from_rotation_z(yaw)
                * Mat3::from_rotation_x(back)
                * Mat3::from_rotation_y(falls * over)
        };
        // Nobody stands square before anything: the side with the torch goes before the other.
        let stands_so = AWRY * stands.ease;
        bones.turns[HIPS] = turn(hips + 0.6 * stands_so, 0.0, -0.030);
        bones.turns[WAIST] = turn(
            0.1 * hips + 0.05 * aside + 0.8 * stands_so,
            -0.5 * leans,
            -0.010,
        );
        bones.turns[CHEST] = turn(
            -0.75 * hips + 0.12 * aside + stands_so,
            0.020 * breath - leans,
            0.015,
        );
        bones.turns[HEAD] = head;
        bones.turns[NECK] = part_way(bones.turns[CHEST], head, 0.5);
        for pair in [[HIPS, WAIST], [WAIST, CHEST], [CHEST, NECK], [NECK, HEAD]] {
            bones.at[pair[1]] = self.hangs(&bones, pair[0], pair[1]);
        }
        // All of him goes where his eyes are the ones that see this.
        let off = seen.at - (bones.at[HEAD] + head * (self.eyes - self.heads[HEAD]));
        // His hips go down as his feet go apart, and his back gives a little at each joint.
        // And when he lands on one, his knee gives.
        let gave = stands.sinks.max(0.0);
        let sinks = 0.024 * (strides / 0.6).powi(2).min(1.0) + gave;
        // And they go over the foot that has his weight, by less than a finger: it is his feet
        // that come under him, one almost before the other.
        let gives = [1.0, 0.75, 0.50, 0.25, 0.0];
        let goes = whole * Vec3::X * 0.008 * over - Vec3::Z * sinks;
        for (bone, gives) in [HIPS, WAIST, CHEST, NECK, HEAD].into_iter().zip(gives) {
            bones.at[bone] += off + goes * gives;
        }
        // The lid goes down with what he looks at, and shuts. He is made with heavy ones, and
        // at work he has them further up.
        let shut = blink(seen.time);
        let lid = 0.15 * (1.0 - shut) - 0.10 * tilt.min(0.0).abs() - 0.74 * shut;
        for side in [0, 1] {
            for bone in [EYES[side], LIDS[side]] {
                bones.at[bone] = self.hangs(&bones, HEAD, bone);
            }
            bones.turns[EYES[side]] = eyes * glance(seen.time);
            bones.turns[LIDS[side]] = head * Mat3::from_rotation_x(lid);
            let [shoulder, arm, ..] = ARMS[side];
            bones.at[shoulder] = self.hangs(&bones, CHEST, shoulder);
            bones.turns[shoulder] = bones.turns[CHEST];
            bones.at[arm] = self.hangs(&bones, shoulder, arm);
            // His shoulders come up with his breath, and with the weight of his coat they are
            // the last to stop when he lands.
            bones.at[arm].z += 0.0042 * breath - 0.35 * gave;
        }
        self.free_arm(
            &mut bones,
            stands
                .swings
                .map(|swings| (0.62 * swings).clamp(-0.42, 0.46)),
        );
        self.torch_arm(&mut bones, whole, seen);
        for (side, foot) in stands.feet.iter().enumerate() {
            self.leg(&mut bones, side, foot);
        }
        bones
    }

    /// The right one, that goes forward so much: down to its elbow, and from there on.
    fn free_arm(&self, bones: &mut Bones, [swing, lower]: [f32; 2]) {
        let [shoulder, arm, forearm, twists, hand] = ARMS[1];
        // He is made with it out and his elbow bent, for his sleeve to be good at any angle: at
        // ease it hangs by his side, all but straight.
        let from = bones.turns[shoulder] * Mat3::from_rotation_y(AT_EASE[0]);
        let bends = lower.max(0.0);
        let turned = |angle: f32| from * Mat3::from_rotation_x(angle);
        bones.turns[arm] = turned(AT_EASE[1] + swing);
        bones.turns[forearm] = turned(AT_EASE[2] + lower + 0.70 * bends);
        bones.turns[twists] = bones.turns[forearm];
        // His hand hangs from his wrist: its fingers go on where his forearm ends.
        let along = (self.heads[hand] - self.heads[forearm]).normalize_or(Vec3::NEG_Z);
        let hangs = Mat3::from_quat(glam::Quat::from_rotation_arc(HAND_SO.normalize(), along));
        let hangs = Mat3::from_axis_angle(along, HAND_HANGS.1)
            * part_way(Mat3::IDENTITY, hangs, HAND_HANGS.0);
        bones.turns[hand] = turned(AT_EASE[2] + 0.12 + lower + 0.85 * bends) * hangs;
        for pair in [[arm, forearm], [forearm, twists], [twists, hand]] {
            bones.at[pair[1]] = self.hangs(bones, pair[0], pair[1]);
        }
    }

    /// The left one, that puts the glass of the torch where its light comes from and points it
    /// where that goes.
    fn torch_arm(&self, bones: &mut Bones, whole: Mat3, seen: &Shot) {
        let [_, arm, forearm, twists, hand] = ARMS[0];
        let turned = looking(seen.torch_to - seen.torch_at);
        let wrist = seen.torch_at + turned * (self.heads[hand] - self.lens);
        let from = bones.at[arm];
        let (upper, lower) = (self.long(arm, forearm), self.long(forearm, hand));
        // His elbow hangs by his side, and goes a little to where his wrist bends the least.
        let straight = (self.heads[hand] - self.heads[forearm]).normalize_or(Vec3::Y);
        let eased = (wrist - turned * straight * lower - from).normalize_or(Vec3::NEG_Z);
        let side = whole * Vec3::new(-0.16, -0.25, -0.95);
        let (elbow, wrist) = bent(from, wrist, (upper, lower), eased * 0.25 + side * 0.75);
        // As he is made, and as he has it now.
        let rests = [
            self.heads[forearm] - self.heads[arm],
            self.heads[hand] - self.heads[forearm],
        ];
        let now = [elbow - from, wrist - elbow];
        let (across, crosses) = (rests[0].cross(rests[1]), now[0].cross(now[1]));
        let [one, two] =
            [0, 1].map(|n| frame_of(now[n], crosses) * frame_of(rests[n], across).transpose());
        let along = now[1].normalize_or(Vec3::Y);
        let much = twist(along, &two, &turned);
        let spun = |share: f32| Mat3::from_axis_angle(along, much * share) * two;
        bones.turns[arm] = one;
        bones.turns[forearm] = spun(0.12);
        bones.turns[twists] = spun(0.55);
        bones.turns[hand] = turned;
        bones.at[forearm] = elbow;
        bones.at[twists] = elbow.lerp(wrist, self.long(forearm, twists) / lower);
        bones.at[hand] = wrist;
    }

    /// From his hip to a foot that is there. If it is left behind, its heel comes up.
    fn leg(&self, bones: &mut Bones, side: usize, foot: &crate::gait::Foot) {
        let [thigh, shin, ankle] = LEGS[side];
        let from = self.hangs(bones, HIPS, thigh);
        let turned = Mat3::from_rotation_z(foot.yaw);
        let (upper, lower) = (self.long(thigh, shin), self.long(shin, ankle));
        let made = self.heads[ankle];
        let mut tip = foot.tip;
        let (mut there, mut stands) = (Vec3::ZERO, turned);
        for _ in 0..40 {
            // About the ball of his foot, or about his heel.
            let about = if tip >= 0.0 { 0.125 } else { -0.060 };
            let ball = made.with_z(0.0) + Vec3::new(0.0, about, 0.012);
            stands = turned * Mat3::from_rotation_x(-tip);
            there = foot.at + turned * ball + stands * (made - ball);
            let before = (there - from).dot(turned * Vec3::Y) > 0.10;
            if there.distance(from) < (upper + lower) * 0.998 || tip > 1.1 || before {
                break;
            }
            tip = tip.max(0.0) + 0.03;
        }
        let ahead = (bones.turns[HIPS] * Vec3::Y + turned * Vec3::Y).normalize_or(Vec3::Y);
        let (knee, there) = bent(from, there, (upper, lower), ahead);
        let right = ahead.cross(Vec3::Z).normalize_or(Vec3::X);
        let parts = [(thigh, shin, knee - from), (shin, ankle, there - knee)];
        for (bone, next, way) in parts {
            let rests = frame_of(self.heads[next] - self.heads[bone], Vec3::X);
            bones.turns[bone] = frame_of(way, right) * rests.transpose();
        }
        bones.turns[ankle] = stands;
        (bones.at[thigh], bones.at[shin], bones.at[ankle]) = (from, knee, there);
    }

    /// From each corner as he is made to where it goes with each bone.
    fn moved(&self, stands: &Stands, seen: &Shot) -> [Mat4; BONES] {
        let bones = self.posed(stands, seen);
        let fills = Mat3::from_diagonal(Vec3::ONE + FILLS * breath(seen.time));
        std::array::from_fn(|n| {
            // His chest grows, and what hangs from it stays where it was, or his arms would part
            // from his shoulders.
            let turn = bones.turns[n] * if n == CHEST { fills } else { Mat3::IDENTITY };
            let goes = bones.at[n] - turn * self.heads[n];
            Mat4::from_mat3(turn).with_translation(goes)
        })
    }
}

/// `Mat4` has nothing for this.
trait Goes {
    fn with_translation(self, to: Vec3) -> Self;
}

impl Goes for Mat4 {
    fn with_translation(mut self, to: Vec3) -> Self {
        self.w_axis = to.extend(1.0);
        self
    }
}

/// What `skin.comp` and `guard.glsl` are told of him in each picture.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Told {
    bones: [[[f32; 4]; 4]; BONES],
    /// Where his eyes are, as he is made, and how many corners he has.
    eyes: [Vec4; 2],
    /// Where he is, to look round from there: about his chest and about his knees.
    from: [Vec4; 2],
}

/// A mirror he may be drawn in: what `guard.vert` is told of it, and two of its corners.
struct Wall {
    told: Look,
    low: Vec3,
    high: Vec3,
}

/// One that is on a wall: the plane it is on, and where it ends.
fn on_a_wall(shape: &Shape) -> Option<Wall> {
    if shape.told.kind != 1 || shape.told.turn[2][0] != OF_MIRROR {
        return None;
    }
    let (low, high) = (shape.bounds.low, shape.bounds.high);
    let size = high - low;
    let thin = if size.x < size.y { Vec3::X } else { Vec3::Y };
    let plane = thin.extend(thin.dot(0.5 * (low + high)));
    let through = [plane, low.extend(0.0), high.extend(0.0), Vec4::ZERO];
    Some(Wall {
        told: Look {
            told: shape.told,
            through: through.map(|column| column.to_array()),
        },
        low,
        high,
    })
}

pub struct Guard {
    made: Made,
    /// How many corners he has, and how many of them his triangles go by.
    pub many: u32,
    pub count: u32,
    pub corners: Buffer,
    pub order: Buffer,
    /// In each turn: where his bones are, how he is once bent, and the light there is round
    /// him, that `round_him.comp` finds with rays.
    pub told: Vec<Buffer>,
    pub bent: Vec<Buffer>,
    pub light: Vec<Buffer>,
    pub maps: Vec<Image>,
    walls: Vec<Wall>,
}

/// What an image is, in the file.
fn format_of(coloured: bool) -> vk::Format {
    if coloured {
        vk::Format::BC7_SRGB_BLOCK
    } else {
        vk::Format::BC7_UNORM_BLOCK
    }
}

fn some<const N: usize>(from: &mut impl Read) -> Result<[u32; N], Error> {
    let mut raw = [0u32; N];
    from.read_exact(bytemuck::cast_slice_mut(&mut raw))?;
    Ok(raw)
}

fn bytes(from: &mut impl Read, many: usize) -> Result<Vec<u8>, Error> {
    let mut raw = Vec::new();
    from.take(many as u64).read_to_end(&mut raw)?;
    if raw.len() < many {
        return Err(format!("{FILE} isn't whole: download it again").into());
    }
    Ok(raw)
}

impl Guard {
    /// The one in that folder, if there is one: without him the mirrors show who there was
    /// before, that no triangles were needed for. `drop`, how many of the biggest sizes of his
    /// skin to do without.
    pub fn load(
        gpu: &Gpu,
        memory: &mut Memory,
        path: &Path,
        (drop, shapes): (u32, &[Shape]),
    ) -> Result<Option<Self>, Error> {
        if !path.is_file() {
            return Ok(None);
        }
        let mut from = std::io::BufReader::with_capacity(1 << 20, std::fs::File::open(path)?);
        if bytes(&mut from, 16)? != MAGIC {
            return Err(format!("{} isn't a guard this version knows", path.display()).into());
        }
        let [many, count, bones, maps] = some::<4>(&mut from)?;
        if bones as usize != BONES || maps as usize != MAPS {
            return Err(format!("{} has other bones", path.display()).into());
        }
        let vec3 = |v: &[u32]| Vec3::from_array([0, 1, 2].map(|k| f32::from_bits(v[k])));
        let told = some::<9>(&mut from)?;
        let eyes = [vec3(&told[3..]), vec3(&told[6..])];
        let mut heads = [Vec3::ZERO; BONES];
        for head in &mut heads {
            *head = vec3(&some::<4>(&mut from)?[1..]);
        }
        let made = Made {
            heads,
            lens: vec3(&told),
            eyes: 0.5 * (eyes[0] + eyes[1]),
        };
        let corners = bytes(&mut from, many as usize * CORNER)?;
        let order = bytes(&mut from, count as usize * 4)?;
        let last = order.as_chunks::<4>().0.iter();
        if last.map(|four| u32::from_le_bytes(*four)).max() >= Some(many) {
            return Err("the guard has triangles without corners".into());
        }
        let kept = vk::BufferUsageFlags::STORAGE_BUFFER;
        let corners = memory.filled(gpu, "the guard", &corners, kept)?;
        let indices = kept | vk::BufferUsageFlags::INDEX_BUFFER;
        let order = memory.filled(gpu, "the guard's triangles", &order, indices)?;
        let mut painted = Vec::new();
        for _ in 0..MAPS {
            let [wide, high, levels, coloured] = some::<4>(&mut from)?;
            let size = |level: u32| {
                let blocks = |side: u32| (side >> level).max(1).div_ceil(4) as usize;
                blocks(wide) * blocks(high) * 16
            };
            // The biggest first: those one does without are read and let go.
            let skipped = drop.min(levels.saturating_sub(1));
            bytes(&mut from, (0..skipped).map(size).sum())?;
            let data = bytes(&mut from, (skipped..levels).map(size).sum())?;
            let (format, usage) = (format_of(coloured == 1), vk::ImageUsageFlags::empty());
            let mut like = Like::flat(format, wide >> skipped, high >> skipped, usage);
            like.levels = levels - skipped;
            painted.push(memory.laid(gpu, "the guard's skin", like, &data)?);
        }
        let mut each = |name: &str, size: u64, usage, location| {
            (0..AHEAD)
                .map(|_| memory.buffer(gpu, name, size, usage, location))
                .collect::<Result<Vec<_>, _>>()
        };
        let mut read = kept;
        if gpu.rays.is_some() {
            read |= vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS
                | vk::BufferUsageFlags::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        }
        let told_size = std::mem::size_of::<Told>() as u64;
        Ok(Some(Self {
            told: each(
                "the guard's bones",
                told_size,
                kept,
                MemoryLocation::CpuToGpu,
            )?,
            bent: each(
                "the guard, as he is",
                many as u64 * BENT,
                read,
                MemoryLocation::GpuOnly,
            )?,
            light: each(
                "the light round the guard",
                u64::from(12 * 16 * (GROUPS + 1)),
                kept,
                MemoryLocation::GpuOnly,
            )?,
            made,
            many,
            count,
            corners,
            order,
            maps: painted,
            walls: shapes.iter().filter_map(on_a_wall).take(DRAWN_IN).collect(),
        }))
    }

    /// How he is in the picture of this turn, that has been waited for.
    pub fn tell(&mut self, now: usize, seen: &Shot) -> Result<(), Error> {
        let bones = self.made.moved(&seen.stands, seen);
        let ahead = seen.stands.ahead().extend(0.0) * 0.12;
        let chest = seen.at - Vec3::Z * 0.32 + ahead;
        let knees = seen.at - Vec3::Z * 1.05 + ahead;
        let told = Told {
            bones: bones.map(|bone| bone.to_cols_array_2d()),
            eyes: EYES.map(|eye| self.made.heads[eye].extend(self.many as f32)),
            from: [chest.extend(0.0), knees.extend(0.0)],
        };
        let into = self.told.get_mut(now).ok_or("no such turn")?;
        copy_in(into, bytemuck::bytes_of(&told))
    }

    /// The same, standing as he was made.
    pub fn tell_as_made(&mut self, now: usize) -> Result<(), Error> {
        let told = Told {
            bones: [Mat4::IDENTITY.to_cols_array_2d(); BONES],
            eyes: EYES.map(|eye| self.made.heads[eye].extend(self.many as f32)),
            from: [Vec4::ZERO; 2],
        };
        let into = self.told.get_mut(now).ok_or("no such turn")?;
        copy_in(into, bytemuck::bytes_of(&told))
    }

    /// Bends him, before anything looks at him.
    pub fn bend(&self, gpu: &Gpu, commands: vk::CommandBuffer, with: vk::Pipeline) {
        let device = &gpu.device;
        let worked = vk::MemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::COMPUTE_SHADER)
            .src_access_mask(vk::AccessFlags2::SHADER_STORAGE_WRITE);
        let mut after = vk::PipelineStageFlags2::VERTEX_SHADER
            | vk::PipelineStageFlags2::FRAGMENT_SHADER
            | vk::PipelineStageFlags2::COMPUTE_SHADER;
        let read = vk::AccessFlags2::SHADER_STORAGE_READ;
        if gpu.rays.is_some() {
            after |= vk::PipelineStageFlags2::ACCELERATION_STRUCTURE_BUILD_KHR;
        }
        let wait = [worked.dst_stage_mask(after).dst_access_mask(read)];
        let wait = vk::DependencyInfo::default().memory_barriers(&wait);
        // SAFETY: the caller is recording these commands, with what they read bound.
        unsafe {
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::COMPUTE, with);
            device.cmd_dispatch(commands, self.many.div_ceil(AT_ONCE), 1, 1);
            device.cmd_pipeline_barrier2(commands, &wait);
        }
    }

    /// Looks round him, with rays, for the light he is in: many at once, and then one that adds
    /// up what they have found.
    pub fn look_round(&self, gpu: &Gpu, commands: vk::CommandBuffer, with: vk::Pipeline) {
        let device = &gpu.device;
        let wait = [vk::MemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::COMPUTE_SHADER)
            .src_access_mask(vk::AccessFlags2::SHADER_STORAGE_WRITE)
            .dst_stage_mask(READ.0)
            .dst_access_mask(vk::AccessFlags2::SHADER_STORAGE_READ)];
        let wait = vk::DependencyInfo::default().memory_barriers(&wait);
        // SAFETY: as above.
        unsafe {
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::COMPUTE, with);
            for groups in [GROUPS, 1] {
                device.cmd_dispatch(commands, groups, 1, 1);
                device.cmd_pipeline_barrier2(commands, &wait);
            }
        }
    }

    /// The mirrors he may be seen in, each by two of its corners.
    pub fn mirrors(&self) -> impl Iterator<Item = (Vec3, Vec3)> + '_ {
        self.walls.iter().map(|wall| (wall.low, wall.high))
    }

    /// Draws what a mirror shows, for `case.frag` to put it there: the `room` before it, that
    /// the caller draws, and him in it. `glass` says which one it is and the part of the picture
    /// it takes up; where none is seen, there is only nothing to put.
    pub fn draw(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        (with, layout): (vk::Pipeline, vk::PipelineLayout),
        (reflected, glass): (&Reflected, Option<(usize, vk::Rect2D)>),
        room: impl FnOnce(),
    ) {
        let (flat, deep) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        let turn = |image: &Image, part, layouts, before, after| {
            change(gpu, commands, image.handle, part, layouts, before, after);
        };
        let used = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        // The picture before this one still looks at how far it was.
        let sunk = (
            READ.0 | DEEP.0,
            vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_WRITE,
        );
        let glass = glass.and_then(|(n, part)| Some((self.walls.get(n)?, part)));
        let Some((wall, part)) = glass else {
            // Nobody will look at it, but it has to be there to be looked at.
            turn(&reflected.light, flat, (NEW, SEEN), used, READ);
            turn(&reflected.depth, deep, (NEW, SEEN), sunk, READ);
            return;
        };
        turn(&reflected.light, flat, (NEW, ON_COLOUR), used, DRAWN);
        turn(&reflected.depth, deep, (NEW, ON_DEPTH), sunk, DEEP);
        let on = |view, layout, end| {
            vk::RenderingAttachmentInfo::default()
                .image_view(view)
                .image_layout(layout)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(end)
        };
        let keep = vk::AttachmentStoreOp::STORE;
        let colours = [on(reflected.light.view, ON_COLOUR, keep)];
        let depth = on(reflected.depth.view, ON_DEPTH, keep);
        let pass = vk::RenderingInfo::default()
            .render_area(reflected.size.into())
            .layer_count(1)
            .color_attachments(&colours)
            .depth_attachment(&depth);
        let device = &gpu.device;
        // SAFETY: the caller is recording these commands, with what they read bound.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, reflected.size);
            device.cmd_set_scissor(commands, 0, &[part]);
            room();
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, with);
            device.cmd_bind_index_buffer(commands, self.order.handle, 0, vk::IndexType::UINT32);
            let told = bytemuck::bytes_of(&wall.told);
            device.cmd_push_constants(commands, layout, BOTH, 0, told);
            device.cmd_draw_indexed(commands, self.count, 1, 0, 0, 0);
            device.cmd_end_rendering(commands);
        }
        turn(&reflected.light, flat, (ON_COLOUR, SEEN), DRAWN, READ);
        turn(&reflected.depth, deep, (ON_DEPTH, SEEN), DEEP, READ);
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        let buffers = [self.corners, self.order].into_iter();
        for buffer in buffers.chain(self.told).chain(self.bent).chain(self.light) {
            memory.forget_buffer(gpu, buffer)?;
        }
        for map in self.maps {
            memory.forget_image(gpu, map)?;
        }
        Ok(())
    }
}

/// What the mirrors show of him, as big as the picture.
pub struct Reflected {
    pub light: Image,
    pub depth: Image,
    size: vk::Extent2D,
}

impl Reflected {
    pub fn new(gpu: &Gpu, memory: &mut Memory, size: vk::Extent2D) -> Result<Self, Error> {
        let read = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let sunk = vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let light = Like::flat(LIGHT, size.width, size.height, read);
        let mut depth = Like::flat(DEPTH, size.width, size.height, sunk);
        depth.aspect = vk::ImageAspectFlags::DEPTH;
        Ok(Self {
            light: memory.image(gpu, "the guard in a mirror", light)?,
            depth: memory.image(gpu, "how far the guard is", depth)?,
            size,
        })
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_image(gpu, self.light)?;
        memory.forget_image(gpu, self.depth)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::gait::{Foot, Paces};
    use crate::museum;

    /// As `guard.py` makes him, to the centimetre.
    fn made() -> Made {
        let v = Vec3::new;
        let side = |x: f32| {
            [
                v(0.024 * x, 0.083, 1.422),
                v(0.196 * x, 0.072, 1.394),
                v(0.300 * x, -0.040, 1.160),
                v(0.290 * x, 0.060, 1.110),
                v(0.280 * x, 0.170, 1.040),
            ]
        };
        let leg = |x: f32| {
            [
                v(0.111 * x, 0.053, 0.933),
                v(0.125 * x, 0.071, 0.535),
                v(0.185 * x, 0.066, 0.095),
            ]
        };
        let mut heads = vec![
            v(0.0, 0.063, 0.949),
            v(0.0, 0.031, 1.035),
            v(0.0, 0.020, 1.159),
            v(0.0, 0.068, 1.495),
            v(0.0, 0.100, 1.581),
        ];
        heads.extend([-0.029, 0.029, -0.029, 0.029].map(|x| v(x, 0.182, 1.620)));
        heads.extend(side(-1.0));
        heads.extend(side(1.0));
        heads.extend(leg(-1.0));
        heads.extend(leg(1.0));
        Made {
            heads: heads.try_into().unwrap(),
            lens: v(-0.265, 0.322, 0.960),
            eyes: v(0.0, 0.182, 1.620),
        }
    }

    fn seen(at: Vec3, target: Vec3, stands: Stands) -> Shot {
        let mut shot = Shot::nowhere();
        (shot.at, shot.target, shot.torch_to) = (at, target, target);
        shot.time = 3.0;
        shot.stands = stands;
        shot.torch_at = stands.holds(at, target);
        shot
    }

    fn goes(moved: &[Mat4; BONES], bone: usize, at: Vec3) -> Vec3 {
        moved[bone].transform_point3(at)
    }

    /// Whichever way he looks, he sees from his eyes and the light comes out of his torch and
    /// goes where it points.
    #[test]
    fn his_eyes_and_his_torch_are_where_they_say() {
        let made = made();
        for (high, to) in [
            (museum::EYES, Vec3::new(1.0, 2.0, 0.1)),
            (museum::EYES, Vec3::new(-2.0, 0.4, -0.8)),
            (museum::EYES, Vec3::new(0.2, -3.0, 0.6)),
            // Bent before the first case, and over the desk.
            (1.205, Vec3::new(-0.16, 1.22, -0.137)),
            (1.095, Vec3::new(0.32, 0.53, -0.067)),
            (1.180, Vec3::new(-0.40, 0.34, -0.37)),
        ] {
            let eye = Vec3::new(4.0, -3.0, high);
            let stands = Stands::at_rest(eye, to);
            let shot = seen(eye, eye + to, stands);
            let moved = made.moved(&stands, &shot);
            assert!(goes(&moved, HEAD, made.eyes).distance(eye) < 1e-4);
            let hand = ARMS[0][4];
            let lens = goes(&moved, hand, made.lens);
            assert!(
                lens.distance(shot.torch_at) < 2e-3,
                "{lens} {}",
                shot.torch_at
            );
            let ahead = goes(&moved, hand, made.lens + Vec3::Y) - lens;
            let wanted = (shot.torch_to - shot.torch_at).normalize();
            assert!(ahead.dot(wanted) > 0.9999);
        }
    }

    /// Nothing comes apart: the end of each bone is where the next one begins, however he
    /// walks, and his feet are where they were put.
    #[test]
    fn he_holds_together_all_the_way() {
        let made = made();
        // As soon as `camera.rs` lets whoever walks free.
        let since = |then: f32| then.max(0.0) - (1.0 - (-9.0 * then.max(0.0)).exp()) / 9.0;
        let way = |now: f32| {
            let gone = 1.2 * (since(now - 1.0) - since(now - 6.0));
            let looks = Vec3::new((now * 0.9).sin() * 0.7, 1.0, -0.2);
            (Vec3::new(0.0, gone, museum::EYES), looks)
        };
        let paces = Paces::of(8.0, &way, &|_, _| 0.0);
        let chains = [
            vec![HIPS, WAIST, CHEST, NECK, HEAD],
            ARMS[0].to_vec(),
            ARMS[1].to_vec(),
            LEGS[0].to_vec(),
            LEGS[1].to_vec(),
        ];
        for n in 0..240 {
            let now = n as f32 / 30.0;
            let (at, looks) = way(now);
            let stands = paces.at(now).unwrap();
            let mut shot = seen(at, at + looks, stands);
            shot.time = now;
            let moved = made.moved(&stands, &shot);
            for chain in &chains {
                for pair in chain.windows(2) {
                    let joint = made.heads[pair[1]];
                    let apart = goes(&moved, pair[0], joint).distance(goes(&moved, pair[1], joint));
                    // A forearm is one bone in two, that twist.
                    assert!(apart < 0.012, "{pair:?} at {now}: {apart}");
                }
            }
            for (side, foot) in stands.feet.iter().enumerate() {
                let ankle = LEGS[side][2];
                let sole = made.heads[ankle].with_z(0.012) + Vec3::Y * 0.125;
                let low = goes(&moved, ankle, sole).z;
                assert!(low > -0.02 && low < 0.16, "at {now}: {low} {foot:?}");
                // The one that is down is down, and not in the air for want of leg: only on the
                // tip of its toes when it is about to go.
                let down = foot.at.z < 1e-6 && foot.tip.abs() < 0.01;
                assert!(!down || low < 0.040, "at {now}: {low} {foot:?}");
            }
        }
    }

    /// From standing before a mirror to walking off and back to rest, nothing of him goes from one
    /// side to the other: neither his hips nor his shoulders turn with each step more than a man's
    /// do, and none of it starts nor ends at once. And the foot he is on doesn't slide.
    #[test]
    fn his_hips_go_with_him_and_nowhere_else() {
        let made = made();
        let since = |then: f32| then.max(0.0) - (1.0 - (-4.0 * then.max(0.0)).exp()) / 4.0;
        let way = |now: f32| {
            let gone = 1.2 * (since(now - 1.5) - since(now - 7.0));
            (Vec3::new(0.0, gone, museum::EYES), Vec3::Y)
        };
        let paces = Paces::of(10.0, &way, &|_, _| 0.0);
        let mut all = Vec::new();
        for n in 0..600 {
            let now = n as f32 / 60.0;
            let (at, looks) = way(now);
            let stands = paces.at(now).unwrap();
            let mut shot = seen(at, at + looks, stands);
            shot.time = now;
            let bones = made.posed(&stands, &shot);
            let [left, right] = LEGS.map(|leg| bones.at[leg[0]]);
            let middle = 0.5 * (left + right) - at;
            let turned = |bone: usize| {
                let way = bones.turns[bone] * Vec3::Y;
                (-way.x).atan2(way.y)
            };
            let elbow = bones.at[ARMS[0][2]] - bones.at[ARMS[0][1]];
            all.push((middle, turned(HIPS), turned(CHEST), elbow, stands));
        }
        let span = |of: &dyn Fn(usize) -> f32, from: usize, to: usize| {
            let (low, high) = (from..to)
                .map(of)
                .fold((f32::MAX, f32::MIN), |(a, b), v| (a.min(v), b.max(v)));
            high - low
        };
        // While he walks at one pace, from two seconds after he sets off.
        let (from, to) = (210, 400);
        let aside = span(&|n| all[n].0.x, from, to);
        let hips = span(&|n| all[n].1, from, to);
        let chest = span(&|n| all[n].2, from, to);
        assert!(aside < 0.030, "his hips go {aside} aside");
        assert!((0.08..0.24).contains(&hips), "his hips turn {hips}");
        assert!((0.05..0.24).contains(&chest), "his shoulders turn {chest}");
        for n in 1..all.len() - 1 {
            let bends = |of: &dyn Fn(usize) -> f32| of(n - 1) - 2.0 * of(n) + of(n + 1);
            let jump = bends(&|n| all[n].0.x).abs();
            assert!(jump < 0.0012, "his hips jump {jump} at {n}");
            // His elbow is by his side and under his shoulder, not behind him.
            let elbow = all[n].3.normalize();
            assert!(elbow.z < -0.80 && elbow.y > -0.45, "{elbow} at {n}");
        }
    }

    /// His knees bend forwards.
    #[test]
    fn his_knees_go_before_him() {
        let made = made();
        let eye = Vec3::new(0.0, 0.0, museum::EYES - 0.25);
        let mut stands = Stands::at_rest(eye, Vec3::Y);
        stands.feet = stands.feet.map(|foot| Foot {
            at: foot.at.with_z(0.0),
            ..foot
        });
        let shot = seen(eye, eye + Vec3::Y, stands);
        let bones = made.posed(&stands, &shot);
        for [thigh, shin, ankle] in LEGS {
            let half = 0.5 * (bones.at[thigh] + bones.at[ankle]);
            assert!(bones.at[shin].y > half.y + 0.05);
        }
    }

    /// He breathes some fifteen times a minute, never all at once, and in sooner than out; and
    /// what is before his chest comes forwards by some millimetres.
    #[test]
    fn he_breathes() {
        let all: Vec<f32> = (0..3600).map(|n| breath(n as f32 / 60.0)).collect();
        assert!(all.iter().all(|full| (0.0..1.2).contains(full)));
        assert!(all.windows(2).all(|two| (two[1] - two[0]).abs() < 0.03));
        let starts = all.windows(2).filter(|two| two[0] < 0.4 && two[1] >= 0.4);
        assert!((14..=17).contains(&starts.count()));
        let into = all.windows(2).filter(|two| two[1] > two[0]).count();
        let out = all.windows(2).filter(|two| two[1] < two[0]).count();
        assert!(into < out, "{into} {out}");
        let made = made();
        let eye = Vec3::new(0.0, 0.0, museum::EYES);
        let stands = Stands::at_rest(eye, Vec3::Y);
        let before = |time: f32| {
            let mut shot = seen(eye, eye + Vec3::Y, stands);
            shot.time = time;
            goes(
                &made.moved(&stands, &shot),
                CHEST,
                Vec3::new(0.0, 0.25, 1.34),
            )
            .y
        };
        let comes = before(3.9 * 0.39) - before(0.0);
        assert!((0.003..0.015).contains(&comes), "{comes}");
    }

    /// At ease his free arm hangs: he is made with it bent, and walked with it so.
    #[test]
    fn his_free_arm_hangs_by_his_side() {
        let made = made();
        let eye = Vec3::new(0.0, 0.0, museum::EYES);
        let stands = Stands::at_rest(eye, Vec3::Y);
        let bones = made.posed(&stands, &seen(eye, eye + Vec3::Y, stands));
        let [_, arm, forearm, _, hand] = ARMS[1].map(|bone| bones.at[bone]);
        let bends = (forearm - arm).angle_between(hand - forearm);
        assert!((0.3..0.7).contains(&bends), "{bends}");
        assert!((hand - arm).normalize().z < -0.95);
    }

    /// His hip comes up on the side of the foot he stands on, and goes over it, and his eyes
    /// stay where they were.
    #[test]
    fn his_weight_goes_over_one_foot() {
        let made = made();
        let eye = Vec3::new(0.0, 0.0, museum::EYES);
        let stands = Stands::at_rest(eye, Vec3::Y);
        let hips = |over: f32| {
            let stands = Stands { over, ..stands };
            let bones = made.posed(&stands, &seen(eye, eye + Vec3::Y, stands));
            let [left, right] = LEGS.map(|leg| bones.at[leg[0]]);
            (right.z - left.z, 0.5 * (left.x + right.x), bones.at[HEAD])
        };
        let (none, right, left) = (hips(0.0), hips(1.0), hips(-1.0));
        assert!(none.0.abs() < 1e-4 && right.0 > 0.004 && left.0 < -0.004);
        assert!(right.1 > none.1 + 0.005 && left.1 < none.1 - 0.005);
        assert!((right.1 - left.1).abs() < 0.024 && right.0 < 0.012);
        assert!(right.2.distance(left.2) < 1e-4);
    }

    /// His eyes go from one point to another and rest there: most of the time they are still,
    /// and never far from what he looks at.
    #[test]
    fn his_eyes_move_a_little_and_rest() {
        let at = |n: usize| glance(n as f32 / 60.0) * Vec3::Y;
        let moves = (1..3600).filter(|n| at(*n).distance(at(n - 1)) > 1e-4);
        assert!((40..260).contains(&moves.count()));
        assert!((0..3600).all(|n| at(n).angle_between(Vec3::Y) < 0.035));
    }

    #[test]
    fn he_blinks_now_and_then_and_always_the_same() {
        let all: Vec<f32> = (0..6000).map(|n| blink(n as f32 / 60.0)).collect();
        let shut = all.iter().filter(|share| **share > 0.5).count();
        assert!((200..900).contains(&shut), "{shut}");
        assert!(all.iter().all(|share| (0.0..=1.0).contains(share)));
        let starts = all.windows(2).filter(|two| two[0] < 0.5 && two[1] >= 0.5);
        assert!((25..45).contains(&starts.count()));
    }

    #[test]
    fn what_he_is_told_is_as_the_programs_have_it() {
        assert_eq!(std::mem::size_of::<Told>(), BONES * 64 + 64);
        // No card has to have more room than this for what is told to each shape.
        assert!(std::mem::size_of::<Look>() <= 128);
    }
}
