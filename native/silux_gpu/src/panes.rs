//! What the panes of the case reflect of what is inside. They are flat, so it
//! is the case seen from the eye's other self, behind each of them: exact, and
//! drawn only for the ones that are seen from inside.

use ash::vk;
use glam::{Mat4, Vec2, Vec3};

use crate::bounds::{before, part_of};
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
/// How high the water and the floor are, as `grey_museum.py` has them.
const LEVELS: [f32; 2] = [-0.16, 0.0];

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
/// Further from the case than this, nobody tells what its panes reflect.
const FAR: f32 = 4.5;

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
/// corners of each.
pub fn seen_in(
    n: usize,
    frame: &Frame,
    size: vk::Extent2D,
    ground: Option<[(Vec2, Vec2); 2]>,
) -> Option<(Frame, vk::Rect2D)> {
    let faces = *FACES.get(n)?;
    let eye = frame.eye.truncate();
    // What is behind the pane isn't seen in it. In the case there is nothing.
    let mut level = f32::NEG_INFINITY;
    let corners = if let Some(which) = n.checked_sub(WATER) {
        let (low, high) = *ground.as_ref()?.get(which)?;
        level = *LEVELS.get(which)?;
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
    told.panes.y = level;
    Some((told, part))
}
