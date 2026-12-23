//! What the panes of the case reflect of what is inside. They are flat, so it
//! is the case seen from the eye's other self, behind each of them: exact, and
//! drawn only for the ones that are seen from inside.

use ash::vk;
use glam::{Mat4, Vec3, Vec4};

use crate::draw::{Frame, LIGHT, NEAREST, NEW, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::whole;

/// The back one, the left, the right, the top and the front one: the same order
/// as in `glass.frag`.
pub const COUNT: usize = 5;

/// From where to where the glass goes, inside: `room.case`.
const LOW: Vec3 = Vec3::new(-0.4385, -0.308, 0.84);
const HIGH: Vec3 = Vec3::new(0.4385, 0.308, 1.338);

/// Which way each one faces, towards the inside.
const FACES: [Vec3; COUNT] = [Vec3::NEG_Y, Vec3::X, Vec3::NEG_X, Vec3::NEG_Z, Vec3::Y];

pub struct Panes {
    pub images: Vec<Image>,
    pub size: vk::Extent2D,
}

impl Panes {
    pub fn new(gpu: &Gpu, memory: &mut Memory, size: vk::Extent2D) -> Result<Self, Error> {
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let like = Like::flat(LIGHT, size.width, size.height, usage);
        let images = (0..COUNT)
            .map(|_| memory.image(gpu, "seen in a pane", like))
            .collect::<Result<Vec<_>, _>>()?;
        // The ones that aren't drawn are never looked at, but they have to be
        // as the programs are told they are.
        memory.at_once(gpu, |commands| {
            for image in &images {
                let all = whole(vk::ImageAspectFlags::COLOR);
                let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
                change(gpu, commands, image.handle, all, (NEW, SEEN), none, READ);
            }
        })?;
        Ok(Self { images, size })
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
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
/// inside.
pub fn seen_in(n: usize, frame: &Frame, size: vk::Extent2D) -> Option<(Frame, vk::Rect2D)> {
    let faces = *FACES.get(n)?;
    let corners = corners(faces);
    let eye = frame.eye.truncate();
    let away = (eye - corners[0]).dot(faces);
    if away <= 0.0 {
        return None;
    }
    let part = part_of(&corners.map(|corner| frame.now * corner.extend(1.0)), size)?;
    let turned = Mat4::from_cols(
        (Vec3::X - 2.0 * faces.x * faces).extend(0.0),
        (Vec3::Y - 2.0 * faces.y * faces).extend(0.0),
        (Vec3::Z - 2.0 * faces.z * faces).extend(0.0),
        (2.0 * corners[0].dot(faces) * faces).extend(1.0),
    );
    let mut told = *frame;
    told.seen = frame.seen * turned;
    told.eye = (eye - 2.0 * away * faces).extend(1.0);
    // The pane's own blur comes later.
    told.lens.y = 0.0;
    Some((told, part))
}

/// The box four corners are in, once seen; nothing if they are all out of the
/// picture by the same side.
fn part_of(corners: &[Vec4; 4], size: vk::Extent2D) -> Option<vk::Rect2D> {
    let out = |side: fn(&Vec4) -> f32| corners.iter().all(|corner| side(corner) > corner.w);
    if out(|c| c.x) || out(|c| -c.x) || out(|c| c.y) || out(|c| -c.y) {
        return None;
    }
    if corners.iter().all(|corner| corner.w < NEAREST) {
        return None;
    }
    if corners.iter().any(|corner| corner.w < NEAREST) {
        return Some(size.into());
    }
    let side = |of: fn(&Vec4) -> f32, long: u32| {
        let places = corners.map(|corner| (of(&corner) / corner.w * 0.5 + 0.5) * long as f32);
        let low = places.iter().copied().fold(f32::INFINITY, f32::min) - 2.0;
        let high = places.iter().copied().fold(f32::NEG_INFINITY, f32::max) + 2.0;
        let (low, high) = (low.clamp(0.0, long as f32), high.clamp(0.0, long as f32));
        (low as i32, (high.ceil() - low.floor()) as u32)
    };
    let (x, wide) = side(|corner| corner.x, size.width);
    let (y, high) = side(|corner| corner.y, size.height);
    (wide > 0 && high > 0).then_some(vk::Rect2D {
        offset: vk::Offset2D { x, y },
        extent: vk::Extent2D {
            width: wide.min(size.width - x as u32),
            height: high.min(size.height - y as u32),
        },
    })
}
