//! What polished things see round them: the light that never changes, drawn
//! once, when the scene is loaded, from a few places of it and all round each.

use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Vec3, Vec4};

use crate::draw::{
    view_all, BOTH, DEEP, DEPTH, DRAWN, LIGHT, NEW, ON_COLOUR, ON_DEPTH, READ, SEEN,
};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, halves, Image, Like, Memory, FILLED};
use crate::scene::{Scene, Told};
use crate::whole;

/// As many places as `frame.glsl` has room for.
pub const MOST: usize = 16;
/// What the scene marks the room with: see `common.glsl`.
const ROOM: u32 = 128;
/// Points to a side of what is kept, and of what is drawn: twice as many,
/// joined four by four, for the edges.
const SIDE: u32 = 256;
const DRAWN_SIDE: u32 = 2 * SIDE;
/// Nothing nearer than this to a place is seen from it, in metres. The same
/// as in `common.glsl`.
const NEAREST: f32 = 0.004;

pub struct Mirrors {
    pub light: Image,
    pub depth: Image,
    /// Six to each place.
    layers: u32,
}

/// `Shape` in `common.glsl`, whole.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Look {
    told: Told,
    through: [[f32; 4]; 4],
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

impl Mirrors {
    /// Empty: `draw` fills them.
    pub fn new(gpu: &Gpu, memory: &mut Memory, places: usize) -> Result<Self, Error> {
        let layers = 6 * places.clamp(1, MOST) as u32;
        let mut depth = Like::flat(
            DEPTH,
            DRAWN_SIDE,
            DRAWN_SIDE,
            vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT | vk::ImageUsageFlags::SAMPLED,
        );
        (depth.aspect, depth.layers) = (vk::ImageAspectFlags::DEPTH, layers);
        Ok(Self {
            light: memory.image(gpu, "mirrors", kept(layers))?,
            depth: memory.image(gpu, "mirrors' depth", depth)?,
            layers,
        })
    }

    /// Draws the scene from each of its places.
    pub fn draw(
        &self,
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        with: With,
    ) -> Result<(), Error> {
        let drawn = Like::flat(
            LIGHT,
            DRAWN_SIDE,
            DRAWN_SIDE,
            vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_SRC,
        );
        let drawn = memory.image(gpu, "one side of a mirror", drawn)?;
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
        memory.at_once(gpu, |commands| {
            let turn = |image: &Image, part, layouts, before, after| {
                change(gpu, commands, image.handle, part, layouts, before, after);
            };
            turn(&self.light, flat, (NEW, to), none, FILLED);
            turn(&self.depth, part, (NEW, ON_DEPTH), none, DEEP);
            for (n, depth) in depths.iter().enumerate() {
                let start = (copied.0, vk::AccessFlags2::NONE);
                turn(&drawn, flat, (NEW, ON_COLOUR), start, DRAWN);
                let at = scene.mirrors.get(n / 6).copied().unwrap_or_default();
                let look = through(at, &SIDES[n % 6]);
                // The last ones only see the room.
                let only = if n / 6 + scene.far >= scene.mirrors.len() {
                    ROOM
                } else {
                    0
                };
                one(
                    gpu,
                    commands,
                    scene,
                    with,
                    (drawn.view, *depth),
                    (look, only),
                );
                turn(&drawn, flat, (ON_COLOUR, from), DRAWN, copied);
                self.keep(gpu, commands, &drawn, n as u32);
            }
            halves(gpu, commands, &self.light, kept(self.layers));
            turn(&self.depth, part, (ON_DEPTH, SEEN), DEEP, READ);
        })?;
        for view in depths {
            // SAFETY: `at_once` has waited for the card.
            unsafe { gpu.device.destroy_image_view(view, None) };
        }
        memory.forget_image(gpu, drawn)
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

    /// Puts a side that has just been drawn in its layer, at half its size.
    fn keep(&self, gpu: &Gpu, commands: vk::CommandBuffer, drawn: &Image, layer: u32) {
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
            .dst_offsets(end(SIDE))];
        // SAFETY: `draw` has just left one to be read and the other written.
        unsafe {
            gpu.device.cmd_blit_image(
                commands,
                drawn.handle,
                vk::ImageLayout::TRANSFER_SRC_OPTIMAL,
                self.light.handle,
                vk::ImageLayout::TRANSFER_DST_OPTIMAL,
                &step,
                vk::Filter::LINEAR,
            );
        }
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_image(gpu, self.light)?;
        memory.forget_image(gpu, self.depth)
    }
}

/// What is kept of the light, each level more blurred than the one before.
fn kept(layers: u32) -> Like {
    let usage = vk::ImageUsageFlags::SAMPLED
        | vk::ImageUsageFlags::TRANSFER_SRC
        | vk::ImageUsageFlags::TRANSFER_DST;
    let mut like = Like::flat(LIGHT, SIDE, SIDE, usage);
    (like.layers, like.levels) = (layers, SIDE.ilog2() + 1);
    like
}

/// One side: everything but the glass, or only what is marked with `only`.
fn one(
    gpu: &Gpu,
    commands: vk::CommandBuffer,
    scene: &Scene,
    with: With,
    onto: (vk::ImageView, vk::ImageView),
    (through, only): ([[f32; 4]; 4], u32),
) {
    let on = |view, layout| {
        vk::RenderingAttachmentInfo::default()
            .image_view(view)
            .image_layout(layout)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .store_op(vk::AttachmentStoreOp::STORE)
    };
    let (colours, depth) = ([on(onto.0, ON_COLOUR)], on(onto.1, ON_DEPTH));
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
        device.cmd_bind_descriptor_sets(commands, graphics, layout, 0, &[set], &[]);
        device.cmd_bind_vertex_buffers(commands, 0, &[scene.corners.handle], &[0]);
        device.cmd_bind_index_buffer(commands, scene.order.handle, 0, vk::IndexType::UINT32);
        let solid = scene.shapes.iter().filter(|shape| shape.told.kind != 2);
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
