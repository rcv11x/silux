//! What polished things see round them, drawn once, when the scene is loaded,
//! from a few places of it and all round each: the light that never changes,
//! and what each thing is like, for the torch's to be worked out on it.

use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Vec3, Vec4};

use crate::draw::{
    view_all, Moment, BOTH, DEEP, DEPTH, DRAWN, LIGHT, NEW, ON_COLOUR, ON_DEPTH, READ, SEEN,
};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, halves, Image, Like, Memory, FILLED};
use crate::scene::{Scene, Told};
use crate::whole;

/// As many places as `frame.glsl` has room for.
pub const MOST: usize = 32;
/// What is kept of what is seen from them: its light, its colour and which way
/// it faces. The same as `near.frag` writes.
pub const KEPT: [vk::Format; 3] = [LIGHT, vk::Format::R8G8B8A8_SRGB, vk::Format::R8G8B8A8_UNORM];
/// What the scene marks the room with: see `common.glsl`.
const ROOM: u32 = 128;
/// Points to a side of what is kept, and of what is drawn: twice as many,
/// joined four by four, for the edges.
const SIDE: u32 = 256;
const DRAWN_SIDE: u32 = 2 * SIDE;
/// Nothing nearer than this to a place is seen from it, in metres. The same
/// as in `common.glsl`.
const NEAREST: f32 = 0.004;

/// What they send back of the torch's light: its points to a side, and in how
/// small squares `relight.comp` goes over it.
const RELIT_SIDE: u32 = SIDE / 2;
const SQUARE: u32 = 8;
pub const WORKED: Moment = (
    vk::PipelineStageFlags2::COMPUTE_SHADER,
    vk::AccessFlags2::SHADER_STORAGE_WRITE,
);

pub struct Mirrors {
    pub kept: [Image; KEPT.len()],
    pub depth: Image,
    /// What the torch does to it, made again for every picture, and the first
    /// of its levels as `relight.comp` writes it.
    pub relit: Image,
    pub to_relight: vk::ImageView,
    /// Six to each place.
    layers: u32,
    /// Points to a side of the light that is kept, the one of the three that is seen.
    fine: u32,
}

/// `Shape` in `common.glsl`, whole.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Look {
    pub told: Told,
    pub through: [[f32; 4]; 4],
}

/// How the scene is drawn: the pipeline, its layout and what it reads.
type With = (vk::Pipeline, vk::PipelineLayout, vk::DescriptorSet);

/// What each of the six sides of a cube has at its right, below and ahead.
const SIDES: [[Vec3; 3]; 6] = [
    [Vec3::NEG_Z, Vec3::NEG_Y, Vec3::X],
    [Vec3::Z, Vec3::NEG_Y, Vec3::NEG_X],
    [Vec3::X, Vec3::Z, Vec3::Y],
    [Vec3::X, Vec3::NEG_Z, Vec3::NEG_Y],
    [Vec3::X, Vec3::NEG_Y, Vec3::Z],
    [Vec3::NEG_X, Vec3::NEG_Y, Vec3::NEG_Z],
];

/// From the scene to one side of the cube round `at`, by columns.
fn through(at: Vec3, side: &[Vec3; 3]) -> [[f32; 4]; 4] {
    let [right, below, ahead] = side;
    let rows = [
        right.extend(-right.dot(at)),
        below.extend(-below.dot(at)),
        Vec4::new(0.0, 0.0, 0.0, NEAREST),
        ahead.extend(-ahead.dot(at)),
    ];
    std::array::from_fn(|column| rows.map(|row| row[column]))
}

/// The same for each of what is kept.
fn each<T>(mut make: impl FnMut(vk::Format) -> Result<T, Error>) -> Result<[T; 3], Error> {
    let [light, colour, way] = KEPT;
    Ok([make(light)?, make(colour)?, make(way)?])
}

impl Mirrors {
    /// Empty: `draw` fills them. `finer`, the light of what they see with as many points as it
    /// is drawn with: where no ray finds what is reflected, it is all there is of it.
    pub fn new(gpu: &Gpu, memory: &mut Memory, places: usize, finer: bool) -> Result<Self, Error> {
        let fine = if finer { DRAWN_SIDE } else { SIDE };
        let layers = 6 * places.clamp(1, MOST) as u32;
        let mut depth = Like::flat(
            DEPTH,
            DRAWN_SIDE,
            DRAWN_SIDE,
            vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT | vk::ImageUsageFlags::SAMPLED,
        );
        (depth.aspect, depth.layers) = (vk::ImageAspectFlags::DEPTH, layers);
        let relit = memory.image(gpu, "mirrors under the torch", relit(layers))?;
        let first = whole(vk::ImageAspectFlags::COLOR).level_count(1);
        let asked = vk::ImageViewCreateInfo::default()
            .image(relit.handle)
            .view_type(vk::ImageViewType::TYPE_2D_ARRAY)
            .format(LIGHT)
            .subresource_range(first);
        Ok(Self {
            kept: each(|format| memory.image(gpu, "mirrors", kept(format, layers, fine)))?,
            depth: memory.image(gpu, "mirrors' depth", depth)?,
            // SAFETY: the image is alive, and `close` destroys the view first.
            to_relight: unsafe { gpu.device.create_image_view(&asked, None)? },
            relit,
            layers,
            fine,
        })
    }

    /// Works out what the torch does to what they see. The shadow map has to be
    /// ready to be read, and `with` and what it reads, bound.
    pub fn relight(&self, gpu: &Gpu, commands: vk::CommandBuffer, with: vk::Pipeline) {
        let flat = whole(vk::ImageAspectFlags::COLOR);
        let turn = |layouts, before, after| {
            change(
                gpu,
                commands,
                self.relit.handle,
                flat,
                layouts,
                before,
                after,
            );
        };
        let working = vk::ImageLayout::GENERAL;
        // The picture before this one may still be reading it.
        turn((NEW, working), (READ.0, vk::AccessFlags2::NONE), WORKED);
        let squares = RELIT_SIDE / SQUARE;
        // SAFETY: the caller is recording these commands, with what they read
        // bound and alive until they are carried out.
        unsafe {
            let device = &gpu.device;
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::COMPUTE, with);
            device.cmd_dispatch(commands, squares, squares, self.layers);
        }
        let to = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
        let copied = (
            vk::PipelineStageFlags2::BLIT,
            vk::AccessFlags2::TRANSFER_READ | vk::AccessFlags2::TRANSFER_WRITE,
        );
        turn((working, to), WORKED, copied);
        halves(gpu, commands, &self.relit, relit(self.layers));
    }

    /// Draws the scene from each of its places.
    pub fn draw(
        &self,
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        with: With,
    ) -> Result<(), Error> {
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_SRC;
        let drawn = each(|format| {
            let like = Like::flat(format, DRAWN_SIDE, DRAWN_SIDE, usage);
            memory.image(gpu, "one side of a mirror", like)
        })?;
        let depths = (0..self.layers)
            .map(|layer| self.deep(gpu, layer))
            .collect::<Result<Vec<_>, _>>()?;
        let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
        let to = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
        let from = vk::ImageLayout::TRANSFER_SRC_OPTIMAL;
        let copied = (
            vk::PipelineStageFlags2::BLIT,
            vk::AccessFlags2::TRANSFER_READ,
        );
        let (flat, part) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        let turned = |commands, image: &Image, part, layouts, before, after| {
            change(gpu, commands, image.handle, part, layouts, before, after);
        };
        memory.at_once(gpu, |commands| {
            for image in &self.kept {
                turned(commands, image, flat, (NEW, to), none, FILLED);
            }
            turned(commands, &self.depth, part, (NEW, ON_DEPTH), none, DEEP);
        })?;
        // Each side by itself: all of the museum over a hundred times is half a second for a fast
        // card, and the system takes one that works on the same thing for two for a hung one.
        for (n, depth) in depths.iter().enumerate() {
            memory.at_once(gpu, |commands| {
                let turn = |image: &Image, part, layouts, before, after| {
                    turned(commands, image, part, layouts, before, after);
                };
                let start = (copied.0, vk::AccessFlags2::NONE);
                for image in &drawn {
                    turn(image, flat, (NEW, ON_COLOUR), start, DRAWN);
                }
                let at = scene.mirrors.get(n / 6).copied().unwrap_or_default();
                let look = through(at, &SIDES[n % 6]);
                // The last ones only see the room.
                let only = if n / 6 + scene.far >= scene.mirrors.len() {
                    ROOM
                } else {
                    0
                };
                let onto = [drawn[0].view, drawn[1].view, drawn[2].view];
                one(gpu, commands, scene, with, (onto, *depth), (look, only));
                for ((drawn, kept), format) in drawn.iter().zip(&self.kept).zip(KEPT) {
                    turn(drawn, flat, (ON_COLOUR, from), DRAWN, copied);
                    let side = side_of(format, self.fine);
                    keep(gpu, commands, drawn, (kept, side), n as u32);
                }
            })?;
        }
        memory.at_once(gpu, |commands| {
            for (image, format) in self.kept.iter().zip(KEPT) {
                halves(gpu, commands, image, kept(format, self.layers, self.fine));
            }
            turned(commands, &self.depth, part, (ON_DEPTH, SEEN), DEEP, READ);
        })?;
        for view in depths {
            // SAFETY: `at_once` has waited for the card.
            unsafe { gpu.device.destroy_image_view(view, None) };
        }
        for image in drawn {
            memory.forget_image(gpu, image)?;
        }
        Ok(())
    }

    /// One layer of the depth, to draw on.
    fn deep(&self, gpu: &Gpu, layer: u32) -> Result<vk::ImageView, Error> {
        let part = whole(vk::ImageAspectFlags::DEPTH)
            .base_array_layer(layer)
            .layer_count(1);
        let asked = vk::ImageViewCreateInfo::default()
            .image(self.depth.handle)
            .view_type(vk::ImageViewType::TYPE_2D)
            .format(DEPTH)
            .subresource_range(part);
        // SAFETY: the image is alive, and `draw` destroys the view.
        Ok(unsafe { gpu.device.create_image_view(&asked, None)? })
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        for image in self.kept {
            memory.forget_image(gpu, image)?;
        }
        // SAFETY: only called with the card idle.
        unsafe { gpu.device.destroy_image_view(self.to_relight, None) };
        memory.forget_image(gpu, self.relit)?;
        memory.forget_image(gpu, self.depth)
    }
}

/// Puts a side that has just been drawn in its layer, as big as that is.
fn keep(
    gpu: &Gpu,
    commands: vk::CommandBuffer,
    drawn: &Image,
    (kept, side): (&Image, u32),
    layer: u32,
) {
    let layers = vk::ImageSubresourceLayers::default()
        .aspect_mask(vk::ImageAspectFlags::COLOR)
        .layer_count(1);
    let end = |side: u32| {
        let (x, z) = (side as i32, 1);
        [vk::Offset3D::default(), vk::Offset3D { x, y: x, z }]
    };
    let step = [vk::ImageBlit::default()
        .src_subresource(layers)
        .src_offsets(end(DRAWN_SIDE))
        .dst_subresource(layers.base_array_layer(layer))
        .dst_offsets(end(side))];
    // SAFETY: `draw` has just left one to be read and the other written.
    unsafe {
        gpu.device.cmd_blit_image(
            commands,
            drawn.handle,
            vk::ImageLayout::TRANSFER_SRC_OPTIMAL,
            kept.handle,
            vk::ImageLayout::TRANSFER_DST_OPTIMAL,
            &step,
            vk::Filter::LINEAR,
        );
    }
}

/// Points to a side of what is kept: of its colour and of which way it faces, only what the
/// torch needs, that has fewer.
fn side_of(format: vk::Format, fine: u32) -> u32 {
    if format == LIGHT {
        fine
    } else {
        SIDE
    }
}

/// What is kept of each, every level more blurred than the one before.
fn kept(format: vk::Format, layers: u32, fine: u32) -> Like {
    let side = side_of(format, fine);
    let usage = vk::ImageUsageFlags::SAMPLED
        | vk::ImageUsageFlags::TRANSFER_SRC
        | vk::ImageUsageFlags::TRANSFER_DST;
    let mut like = Like::flat(format, side, side, usage);
    (like.layers, like.levels) = (layers, side.ilog2() + 1);
    like
}

fn relit(layers: u32) -> Like {
    let usage = vk::ImageUsageFlags::STORAGE
        | vk::ImageUsageFlags::SAMPLED
        | vk::ImageUsageFlags::TRANSFER_SRC
        | vk::ImageUsageFlags::TRANSFER_DST;
    let mut like = Like::flat(LIGHT, RELIT_SIDE, RELIT_SIDE, usage);
    (like.layers, like.levels) = (layers, RELIT_SIDE.ilog2() + 1);
    like
}

/// One side: everything but the glass, or only what is marked with `only`.
fn one(
    gpu: &Gpu,
    commands: vk::CommandBuffer,
    scene: &Scene,
    with: With,
    (colours, depth): ([vk::ImageView; KEPT.len()], vk::ImageView),
    (through, only): ([[f32; 4]; 4], u32),
) {
    let on = |view, layout| {
        vk::RenderingAttachmentInfo::default()
            .image_view(view)
            .image_layout(layout)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .store_op(vk::AttachmentStoreOp::STORE)
    };
    let (colours, depth) = (colours.map(|view| on(view, ON_COLOUR)), on(depth, ON_DEPTH));
    let size = vk::Extent2D {
        width: DRAWN_SIDE,
        height: DRAWN_SIDE,
    };
    let pass = vk::RenderingInfo::default()
        .render_area(size.into())
        .layer_count(1)
        .color_attachments(&colours)
        .depth_attachment(&depth);
    let (device, graphics) = (&gpu.device, vk::PipelineBindPoint::GRAPHICS);
    let (with, layout, set) = with;
    // SAFETY: `at_once` is recording, and waits for all of this to end.
    unsafe {
        device.cmd_begin_rendering(commands, &pass);
        view_all(device, commands, size);
        device.cmd_bind_pipeline(commands, graphics, with);
        device.cmd_bind_descriptor_sets(commands, graphics, layout, 0, &[set], &[0]);
        let corners = [scene.points.handle, scene.corners.handle];
        device.cmd_bind_vertex_buffers(commands, 0, &corners, &[0, 0]);
        device.cmd_bind_index_buffer(commands, scene.order.handle, 0, vk::IndexType::UINT32);
        // A flock has flown before anybody sees what is reflected.
        let solid = scene.shapes.iter().filter(|s| s.solid() && !s.flock());
        for shape in solid.filter(|shape| shape.told.flags & only == only) {
            let look = Look {
                told: shape.told,
                through,
            };
            device.cmd_push_constants(commands, layout, BOTH, 0, bytemuck::bytes_of(&look));
            device.cmd_draw_indexed(commands, shape.count, 1, shape.first, 0, 0);
        }
        device.cmd_end_rendering(commands);
    }
}
