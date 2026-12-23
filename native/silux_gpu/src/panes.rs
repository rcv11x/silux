//! What the panes of the case reflect of what is inside. They are flat, so it
//! is the case seen from the eye's other self, behind each of them: exact, and
//! drawn only for the ones that are seen from inside.

use ash::vk;
use glam::{Mat4, Vec2, Vec3};

use crate::bounds::part_of;
use crate::draw::{Frame, LIGHT, NEW, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::whole;

/// The back one, the left, the right, the top and the front one, in the same
/// order as in `glass.frag`; and one that isn't a pane, but is as flat: the
/// water of the museum's courtyard.
pub const COUNT: usize = 6;
pub const WATER: usize = 5;
/// How low the water is, as `grey_museum.py` has it.
const LEVEL: f32 = -0.16;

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
];
/// Further from the case than this, nobody tells what its panes reflect.
const FAR: f32 = 4.5;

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
/// inside. With no museum there is no `water`, by two of its corners.
pub fn seen_in(
    n: usize,
    frame: &Frame,
    size: vk::Extent2D,
    water: Option<(Vec2, Vec2)>,
) -> Option<(Frame, vk::Rect2D)> {
    let faces = *FACES.get(n)?;
    let eye = frame.eye.truncate();
    let corners = if n == WATER {
        let (low, high) = water?;
        [
            low,
            Vec2::new(high.x, low.y),
            high,
            Vec2::new(low.x, high.y),
        ]
        .map(|corner| corner.extend(LEVEL))
    } else if eye.distance(Vec3::Z) > FAR {
        return None;
    } else {
        corners(faces)
    };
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
