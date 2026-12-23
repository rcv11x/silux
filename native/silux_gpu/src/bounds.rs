//! Where things end, and which part of a picture they can take up: what can't
//! be seen isn't drawn.

use ash::vk;
use glam::{Mat4, Vec3, Vec4};

use crate::draw::NEAREST;

/// The box something is in.
#[derive(Clone, Copy, Debug)]
pub struct Bounds {
    pub low: Vec3,
    pub high: Vec3,
}

impl Bounds {
    /// Of nothing yet.
    pub const EMPTY: Self = Self {
        low: Vec3::INFINITY,
        high: Vec3::NEG_INFINITY,
    };

    pub fn with(self, point: Vec3) -> Self {
        Self {
            low: self.low.min(point),
            high: self.high.max(point),
        }
    }

    /// The box that has it however it turns round that point.
    pub fn round(&self, pivot: Vec3) -> Self {
        let reach = (self.high - pivot).abs().max((pivot - self.low).abs());
        Self {
            low: pivot - reach.length(),
            high: pivot + reach.length(),
        }
    }

    fn seen(&self, through: &Mat4) -> [Vec4; 8] {
        std::array::from_fn(|n| {
            let pick = |bit: usize, low: f32, high: f32| if n >> bit & 1 == 1 { high } else { low };
            let corner = Vec3::new(
                pick(0, self.low.x, self.high.x),
                pick(1, self.low.y, self.high.y),
                pick(2, self.low.z, self.high.z),
            );
            *through * corner.extend(1.0)
        })
    }

    /// Whether any of it can be seen through that.
    pub fn is_seen(&self, through: &Mat4) -> bool {
        !all_out(&self.seen(through))
    }

    /// The part of a picture it can take up.
    pub fn part(&self, through: &Mat4, size: vk::Extent2D) -> Option<vk::Rect2D> {
        part_of(&self.seen(through), size)
    }

    /// From how near to how far it goes, along the way one looks.
    pub fn away(&self, through: &Mat4) -> (f32, f32) {
        let corners = self.seen(through).map(|corner| corner.w);
        let near = corners.iter().copied().fold(f32::INFINITY, f32::min);
        let far = corners.iter().copied().fold(f32::NEG_INFINITY, f32::max);
        (near.max(0.0), far)
    }
}

/// Whether all of them are out of the picture by the same side, with a little
/// to spare: it is moved by less than a point every time.
fn all_out(corners: &[Vec4]) -> bool {
    let sides: [fn(&Vec4) -> f32; 4] = [|c| c.x, |c| -c.x, |c| c.y, |c| -c.y];
    sides
        .iter()
        .any(|side| corners.iter().all(|corner| side(corner) > corner.w * 1.01))
        || corners.iter().all(|corner| corner.w < NEAREST)
}

/// What there is before the eye of something flat, by its corners in order: what
/// one stands on goes on behind.
pub fn before(corners: &[Vec4]) -> Vec<Vec4> {
    // A hair more than is asked for later, or what is cut would be out again.
    let least = NEAREST * 1.01;
    let mut found = Vec::new();
    let next = corners.iter().cycle().skip(1);
    for (one, other) in corners.iter().zip(next) {
        if one.w >= least {
            found.push(*one);
        }
        if (one.w >= least) != (other.w >= least) {
            found.push(one.lerp(*other, (least - one.w) / (other.w - one.w)));
        }
    }
    found
}

/// The part of a picture some corners, already seen, are in; nothing if they are
/// all out of it by the same side.
pub fn part_of(corners: &[Vec4], size: vk::Extent2D) -> Option<vk::Rect2D> {
    if all_out(corners) {
        return None;
    }
    if corners.iter().any(|corner| corner.w < NEAREST) {
        return Some(size.into());
    }
    let side = |of: fn(&Vec4) -> f32, long: u32| {
        let places = corners
            .iter()
            .map(|corner| (of(corner) / corner.w * 0.5 + 0.5) * long as f32);
        let low = places.clone().fold(f32::INFINITY, f32::min) - 2.0;
        let high = places.fold(f32::NEG_INFINITY, f32::max) + 2.0;
        let low = low.floor().clamp(0.0, long as f32);
        let high = high.ceil().clamp(0.0, long as f32);
        (low as i32, (high - low) as u32)
    };
    let (x, width) = side(|corner| corner.x, size.width);
    let (y, height) = side(|corner| corner.y, size.height);
    (width > 0 && height > 0).then_some(vk::Rect2D {
        offset: vk::Offset2D { x, y },
        extent: vk::Extent2D { width, height },
    })
}

/// The part that has both.
pub fn joined(one: vk::Rect2D, other: vk::Rect2D) -> vk::Rect2D {
    let end = |part: &vk::Rect2D| {
        (
            part.offset.x + part.extent.width as i32,
            part.offset.y + part.extent.height as i32,
        )
    };
    let (x, y) = (
        one.offset.x.min(other.offset.x),
        one.offset.y.min(other.offset.y),
    );
    let (a, b) = (end(&one), end(&other));
    vk::Rect2D {
        offset: vk::Offset2D { x, y },
        extent: vk::Extent2D {
            width: (a.0.max(b.0) - x) as u32,
            height: (a.1.max(b.1) - y) as u32,
        },
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Looking along -Z with a right angle across, as `draw.rs` has it.
    fn view() -> Mat4 {
        Mat4::from_cols(
            Vec4::new(1.0, 0.0, 0.0, 0.0),
            Vec4::new(0.0, -1.0, 0.0, 0.0),
            Vec4::new(0.0, 0.0, 0.0, -1.0),
            Vec4::new(0.0, 0.0, NEAREST, 0.0),
        )
    }

    fn round(at: Vec3) -> Bounds {
        Bounds::EMPTY.with(at - 0.1).with(at + 0.1)
    }

    #[test]
    fn what_is_beside_or_behind_is_not_seen() {
        assert!(round(Vec3::new(0.0, 0.0, -1.0)).is_seen(&view()));
        assert!(round(Vec3::new(1.05, 0.0, -1.0)).is_seen(&view()));
        assert!(!round(Vec3::new(2.0, 0.0, -1.0)).is_seen(&view()));
        assert!(!round(Vec3::new(0.0, 0.0, 1.0)).is_seen(&view()));
        // Round the eye itself, it is everywhere.
        let size = vk::Extent2D {
            width: 100,
            height: 100,
        };
        let all = round(Vec3::ZERO).part(&view(), size);
        assert_eq!(all.map(|part| part.extent.width), Some(100));
    }

    #[test]
    fn a_floor_under_ones_feet_is_only_below_the_horizon() {
        let size = vk::Extent2D {
            width: 100,
            height: 100,
        };
        let corner = |x: f32, z: f32| view() * Vec3::new(x, -1.0, z).extend(1.0);
        let floor = [
            corner(-9.0, 9.0),
            corner(9.0, 9.0),
            corner(9.0, -9.0),
            corner(-9.0, -9.0),
        ];
        let part = part_of(&before(&floor), size).expect("it is in front");
        assert!(part.offset.y > 50 && part.offset.y + part.extent.height as i32 == 100);
        assert!(before(&floor.map(|corner| corner * -1.0)).len() >= 3);
        let behind = [corner(-1.0, 1.0), corner(1.0, 1.0), corner(1.0, 2.0)];
        assert!(part_of(&before(&behind), size).is_none());
    }

    #[test]
    fn a_part_has_all_of_it() {
        let size = vk::Extent2D {
            width: 200,
            height: 200,
        };
        let part = round(Vec3::new(0.0, 0.5, -1.0)).part(&view(), size);
        let part = part.expect("it is in front");
        // From 0.4 to 0.6 up, seen from 0.9 to 1.1 away.
        assert!(part.offset.y <= 33 && part.offset.y + part.extent.height as i32 >= 64);
        assert!(part.offset.x <= 88 && part.offset.x + part.extent.width as i32 >= 112);
    }
}
