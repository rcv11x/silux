//! What the panes of the case reflect of what is inside. They are flat, so it
//! is the case seen from the eye's other self, behind each of them: exact, and
//! drawn only for the ones that are seen from inside.

use ash::vk;
use glam::{Mat4, Vec2, Vec3, Vec4};

use crate::bounds::{before, part_of, Bounds};
use crate::draw::{halved, Frame, LIGHT, NEW, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::whole;

/// The back one, the left, the right, the top and the front one, in the same
/// order as in `glass.frag`; and two that aren't panes, but are as flat: the
/// water of the museum's courtyard and its floor, which goes last, because how
/// far what it reflects is has to be kept.
pub const COUNT: usize = 7;
pub const WATER: usize = 5;

/// From where to where the glass goes, inside: `room.case`.
const LOW: Vec3 = Vec3::new(-0.4385, -0.308, 0.84);
const HIGH: Vec3 = Vec3::new(0.4385, 0.308, 1.338);

/// Which way each one faces, towards the inside.
const FACES: [Vec3; COUNT] = [
    Vec3::NEG_Y,
    Vec3::X,
    Vec3::NEG_X,
    Vec3::NEG_Z,
    Vec3::Y,
    Vec3::Z,
    Vec3::Z,
];
/// Further from the case than this, nobody tells what its panes reflect. It comes little by
/// little from there on, and is all of it at two thirds: `glass.frag` has the same.
const FAR: f32 = 9.0;

/// Which of them is the floor, the only one so rough that what it reflects is
/// looked at in several sizes: from its own down to the thirtieth part of the picture.
pub const FLOOR: usize = COUNT - 1;
const SMALLEST: u32 = 32;

pub struct Panes {
    pub images: Vec<Image>,
    /// How big they are, but for the floor's.
    pub size: vk::Extent2D,
    /// What the floor's is like, and the largest of its sizes, to draw on.
    pub floor: Like,
    pub onto_floor: vk::ImageView,
}

impl Panes {
    /// Of a picture of that `size`: half of it, and the floor's half too, or whole.
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        size: vk::Extent2D,
        floor_size: vk::Extent2D,
    ) -> Result<Self, Error> {
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let picture = size;
        let size = halved(size);
        let like = Like::flat(LIGHT, size.width, size.height, usage);
        let mut floor = Like::flat(LIGHT, floor_size.width, floor_size.height, usage);
        let sizes = (SMALLEST * floor_size.width)
            .div_ceil(picture.width.max(1))
            .max(1)
            .ilog2()
            + 1;
        let most = floor_size.width.min(floor_size.height).max(1).ilog2() + 1;
        floor.levels = sizes.min(most);
        floor.usage |= vk::ImageUsageFlags::TRANSFER_SRC | vk::ImageUsageFlags::TRANSFER_DST;
        let images = (0..COUNT)
            .map(|n| memory.image(gpu, "seen in a pane", if n == FLOOR { floor } else { like }))
            .collect::<Result<Vec<_>, _>>()?;
        let asked = vk::ImageViewCreateInfo::default()
            .image(images[FLOOR].handle)
            .view_type(vk::ImageViewType::TYPE_2D)
            .format(LIGHT)
            .subresource_range(whole(vk::ImageAspectFlags::COLOR).level_count(1));
        // SAFETY: the image is alive, and `close` destroys the view first.
        let onto_floor = unsafe { gpu.device.create_image_view(&asked, None)? };
        // The ones that aren't drawn are never looked at, but they have to be
        // as the programs are told they are.
        memory.at_once(gpu, |commands| {
            for image in &images {
                let all = whole(vk::ImageAspectFlags::COLOR);
                let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
                change(gpu, commands, image.handle, all, (NEW, SEEN), none, READ);
            }
        })?;
        Ok(Self {
            images,
            size,
            floor,
            onto_floor,
        })
    }

    /// How big what the `n`th of them reflects is drawn.
    pub fn size_of(&self, n: usize) -> vk::Extent2D {
        if n == FLOOR {
            vk::Extent2D {
                width: self.floor.size.width,
                height: self.floor.size.height,
            }
        } else {
            self.size
        }
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        // SAFETY: whoever closes it has waited for the card to finish.
        unsafe { gpu.device.destroy_image_view(self.onto_floor, None) };
        for image in self.images {
            memory.forget_image(gpu, image)?;
        }
        Ok(())
    }
}

/// The corner of the glass that pane has at its middle, and what it goes to each
/// way from there.
fn corners(faces: Vec3) -> [Vec3; 4] {
    let (middle, half) = (0.5 * (LOW + HIGH), 0.5 * (HIGH - LOW));
    let on = middle - faces * half;
    let (one, other) = if faces.x != 0.0 {
        (Vec3::Y, Vec3::Z)
    } else if faces.y != 0.0 {
        (Vec3::X, Vec3::Z)
    } else {
        (Vec3::X, Vec3::Y)
    };
    let (one, other) = (one * half, other * half);
    [
        on - one - other,
        on + one - other,
        on + one + other,
        on - one + other,
    ]
}

/// What the programs are told to draw what the `n`th pane reflects, and which
/// part of a picture of that `size` it takes up. Nothing, if it isn't seen from
/// inside. With no museum there is no `ground`: its water and its floor, by two
/// corners of each and how high they are.
pub fn seen_in(
    n: usize,
    frame: &Frame,
    size: vk::Extent2D,
    ground: Option<[(Vec2, Vec2, f32); 2]>,
) -> Option<(Frame, vk::Rect2D)> {
    let faces = *FACES.get(n)?;
    let eye = frame.eye.truncate();
    // What is behind the pane isn't seen in it. In the case there is nothing.
    let mut level = f32::NEG_INFINITY;
    let corners = if let Some(which) = n.checked_sub(WATER) {
        let (low, high, up) = *ground.as_ref()?.get(which)?;
        level = up;
        [
            low,
            Vec2::new(high.x, low.y),
            high,
            Vec2::new(low.x, high.y),
        ]
        .map(|corner| corner.extend(level))
    } else if eye.distance(Vec3::Z) > FAR {
        return None;
    } else {
        corners(faces)
    };
    let away = (eye - corners[0]).dot(faces);
    if away <= 0.0 {
        return None;
    }
    let seen = corners.map(|corner| frame.now * corner.extend(1.0));
    let mut part = part_of(&before(&seen), size)?;
    if n == FLOOR {
        // Its smaller sizes would have in them what was left past the edge.
        part = size.into();
    }
    let mut told = turned(frame, faces, corners[0].dot(faces));
    told.panes.y = level;
    Some((told, part))
}

/// The same from the eye's other self behind something flat, that faces that way and is that
/// far along it.
fn turned(frame: &Frame, faces: Vec3, level: f32) -> Frame {
    let over = Mat4::from_cols(
        (Vec3::X - 2.0 * faces.x * faces).extend(0.0),
        (Vec3::Y - 2.0 * faces.y * faces).extend(0.0),
        (Vec3::Z - 2.0 * faces.z * faces).extend(0.0),
        (2.0 * level * faces).extend(1.0),
    );
    let mut told = *frame;
    told.seen = frame.seen * over;
    told.eye = over * frame.eye.truncate().extend(1.0);
    // The pane's own blur comes later.
    told.lens.y = 0.0;
    told
}

/// A mirror on a wall as it is seen: what the programs are told, which part of the picture it
/// takes up, on which axis it stands and where, and towards which end of it it faces.
pub struct Glass {
    pub told: Frame,
    pub part: vk::Rect2D,
    pub axis: usize,
    pub level: f32,
    pub faces: f32,
}

impl Glass {
    /// Which way it faces and how far along it is, as the programs read it.
    pub fn plane(&self) -> Vec4 {
        let mut way = Vec4::W * self.level * self.faces;
        way[self.axis] = self.faces;
        way
    }

    /// Whether some of that is before it: the mirror itself isn't, that would cover what it shows.
    pub fn is_before(&self, what: &Bounds) -> bool {
        let far = |at: Vec3| (at[self.axis] - self.level) * self.faces;
        far(what.low).max(far(what.high)) > 0.0
    }
}

/// The mirror that has those two corners, in a picture of that `size`. Unlike a pane it has a
/// wall behind it, and the eye's other self is in it or past it: what is seen starts at its
/// glass.
pub fn in_a_mirror(frame: &Frame, size: vk::Extent2D, (low, high): (Vec3, Vec3)) -> Option<Glass> {
    let axis = usize::from(high.x - low.x >= high.y - low.y);
    let eye = frame.eye.truncate();
    let faces = (eye[axis] - 0.5 * (low[axis] + high[axis])).signum();
    let level = if faces > 0.0 { high[axis] } else { low[axis] };
    if (eye[axis] - level) * faces < 0.02 {
        return None;
    }
    let corners = [(low, low), (high, low), (high, high), (low, high)].map(|(aside, up)| {
        let mut corner = aside.with_z(up.z);
        corner[axis] = level;
        frame.now * corner.extend(1.0)
    });
    let part = part_of(&before(&corners), size)?;
    let mut way = Vec3::ZERO;
    way[axis] = faces;
    let mut told = turned(frame, way, level * faces);
    told.seen = cut(told.seen, way, level * faces)?;
    told.panes.y = f32::NEG_INFINITY;
    Some(Glass {
        told,
        part,
        axis,
        level,
        faces,
    })
}

/// The same view, that starts at that plane and not at the eye (Lengyel, 2005): it is as near
/// as can be, and what is far stays under it.
fn cut(seen: Mat4, faces: Vec3, level: f32) -> Option<Mat4> {
    let back = seen.inverse();
    // How fast one leaves the plane along each corner of the picture.
    let corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
    let fastest = corners
        .map(|(x, y)| (back * Vec4::new(x, y, 0.0, 1.0)).truncate().dot(faces))
        .into_iter()
        .fold(0.0, f32::max);
    if fastest <= 1e-6 {
        return None;
    }
    let rows = seen.transpose();
    let depth = rows.w_axis - faces.extend(-level) / fastest;
    Some(Mat4::from_cols(rows.x_axis, rows.y_axis, depth, rows.w_axis).transpose())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::draw::from_a_lamp;
    use bytemuck::Zeroable;

    const SIZE: vk::Extent2D = vk::Extent2D {
        width: 1000,
        height: 1000,
    };
    /// A mirror over a basin, on a wall that looks towards where y is less, and who is before it.
    const CORNERS: (Vec3, Vec3) = (Vec3::new(2.4, 4.0, 1.1), Vec3::new(4.0, 4.01, 1.9));
    const EYE: Vec3 = Vec3::new(3.0, 2.0, 1.6);

    fn looking(to: Vec3) -> Frame {
        let mut frame = Frame::zeroed();
        frame.now = from_a_lamp(60.0, EYE, to);
        (frame.seen, frame.eye) = (frame.now, EYE.extend(1.0));
        frame
    }

    #[test]
    fn a_mirror_shows_what_is_before_it_and_not_its_wall() {
        let frame = looking(Vec3::new(3.4, 4.0, 1.5));
        let glass = in_a_mirror(&frame, SIZE, CORNERS).unwrap();
        assert!(glass.axis == 1 && glass.level == 4.0 && glass.faces == -1.0);
        assert!(glass.told.eye.truncate().distance(Vec3::new(3.0, 6.0, 1.6)) < 1e-4);
        let depth = |y: f32| {
            let seen = glass.told.seen * Vec4::new(3.3, y, 1.5, 1.0);
            assert!(seen.w > 0.0);
            seen.z / seen.w
        };
        // Its wall, what it is hung from and the next room are nearer than what is drawn.
        assert!(depth(4.1) > 1.0 && depth(4.01) > 1.0 && depth(5.0) > 1.0);
        // The nearer, the more, and as far as one can see it is still there.
        let away = [3.99, 3.0, 1.0, -4.0, -60.0].map(depth);
        assert!(away[0] <= 1.0 && away.is_sorted_by(|one, other| one > other) && away[4] >= 0.0);
        // A point is where one that was on the other side of the glass would be.
        let (there, twin) = (Vec3::new(3.3, 2.5, 1.2), Vec3::new(3.3, 5.5, 1.2));
        let one = glass.told.seen * there.extend(1.0);
        let other = frame.seen * twin.extend(1.0);
        let on = |seen: Vec4| Vec2::new(seen.x, seen.y) / seen.w;
        assert!(on(one).distance(on(other)) < 1e-4);
    }

    #[test]
    fn from_beside_it_a_mirror_shows_nothing() {
        let mut frame = looking(Vec3::new(3.4, 4.0, 1.5));
        frame.eye.y = 3.99;
        assert!(in_a_mirror(&frame, SIZE, CORNERS).is_none());
        // Nor with one's back to it.
        let frame = looking(Vec3::new(3.0, 0.0, 1.5));
        assert!(in_a_mirror(&frame, SIZE, CORNERS).is_none());
    }
}
