//! The torch's light once it has fallen on something: the scene is seen from
//! the torch, and what it lights becomes a few small lamps. Nothing is worked
//! out beforehand, so the torch can point anywhere.

use ash::vk;

use crate::draw::{view_all, BOTH, DEEP, DEPTH, DRAWN, NEW, ON_COLOUR, ON_DEPTH, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::scene::Scene;
use crate::whole;

/// What each thing sends on: a colour, no brighter than the light it gets.
pub const SENT: vk::Format = vk::Format::R8G8B8A8_SRGB;
/// Where each lamp is, and the rest of `gather.frag`.
pub const LAMPS: vk::Format = vk::Format::R16G16B16A16_SFLOAT;
const SEEN_SIDE: u32 = 256;
/// As many as `gather.frag` makes, and what is said of each.
const COUNT: (u32, u32) = (32, 3);

pub struct Bounce {
    pub thrown: Image,
    depth: Image,
    pub lamps: Image,
}

impl Bounce {
    pub fn new(gpu: &Gpu, memory: &mut Memory) -> Result<Self, Error> {
        let read = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let sunk = vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT;
        let mut depth = Like::flat(DEPTH, SEEN_SIDE, SEEN_SIDE, sunk);
        depth.aspect = vk::ImageAspectFlags::DEPTH;
        let thrown = Like::flat(SENT, SEEN_SIDE, SEEN_SIDE, read);
        let lamps = Like::flat(LAMPS, COUNT.0, COUNT.1, read);
        Ok(Self {
            thrown: memory.image(gpu, "what the torch falls on", thrown)?,
            depth: memory.image(gpu, "how far that is", depth)?,
            lamps: memory.image(gpu, "lamps", lamps)?,
        })
    }

    /// Makes this picture's lamps, with what throws the scene and what gathers
    /// it. The shadow map has to be ready to be read.
    pub fn draw(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        scene: &Scene,
        layout: vk::PipelineLayout,
        (throw, gather): (vk::Pipeline, vk::Pipeline),
    ) {
        let (flat, part) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        // The picture before this one may still be reading them.
        let used = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        let sunk = (DEEP.0, vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_WRITE);
        let turn = |image: &Image, part, layouts, before, after| {
            change(gpu, commands, image.handle, part, layouts, before, after);
        };
        turn(&self.thrown, flat, (NEW, ON_COLOUR), used, DRAWN);
        turn(&self.depth, part, (NEW, ON_DEPTH), sunk, DEEP);
        let on = |view, layout, end| {
            vk::RenderingAttachmentInfo::default()
                .image_view(view)
                .image_layout(layout)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(end)
        };
        let (keep, drop) = (
            vk::AttachmentStoreOp::STORE,
            vk::AttachmentStoreOp::DONT_CARE,
        );
        let colours = [on(self.thrown.view, ON_COLOUR, keep)];
        let depth = on(self.depth.view, ON_DEPTH, drop);
        let size = vk::Extent2D {
            width: SEEN_SIDE,
            height: SEEN_SIDE,
        };
        let pass = vk::RenderingInfo::default()
            .render_area(size.into())
            .layer_count(1)
            .color_attachments(&colours)
            .depth_attachment(&depth);
        let (device, graphics) = (&gpu.device, vk::PipelineBindPoint::GRAPHICS);
        // SAFETY: the caller is recording these commands, with the scene and
        // its set bound, and all of it is alive until they are carried out.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            device.cmd_bind_pipeline(commands, graphics, throw);
            for shape in scene.shapes.iter().filter(|shape| shape.told.kind != 2) {
                let told = bytemuck::bytes_of(&shape.told);
                device.cmd_push_constants(commands, layout, BOTH, 0, told);
                device.cmd_draw_indexed(commands, shape.count, 1, shape.first, 0, 0);
            }
            device.cmd_end_rendering(commands);
        }
        turn(&self.thrown, flat, (ON_COLOUR, SEEN), DRAWN, READ);
        turn(&self.lamps, flat, (NEW, ON_COLOUR), used, DRAWN);
        let colours = [on(self.lamps.view, ON_COLOUR, keep)];
        let size = vk::Extent2D {
            width: COUNT.0,
            height: COUNT.1,
        };
        let pass = vk::RenderingInfo::default()
            .render_area(size.into())
            .layer_count(1)
            .color_attachments(&colours);
        // SAFETY: as above.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            device.cmd_bind_pipeline(commands, graphics, gather);
            device.cmd_draw(commands, 3, 1, 0, 0);
            device.cmd_end_rendering(commands);
        }
        turn(&self.lamps, flat, (ON_COLOUR, SEEN), DRAWN, READ);
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_image(gpu, self.thrown)?;
        memory.forget_image(gpu, self.depth)?;
        memory.forget_image(gpu, self.lamps)
    }
}
