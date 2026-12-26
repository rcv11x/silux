//! The moon over the museum: it doesn't move, so what it reaches is drawn once.
//! And, by the way, what time it is there: where what turns has got to.

use ash::vk;
use glam::{Mat4, Vec4};

use crate::draw::{view_all, DEEP, DEPTH, NEW, ON_DEPTH, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::scene::Scene;
use crate::whole;

pub struct Moon {
    pub map: Image,
    side: u32,
    pub through: Mat4,
    /// Towards it, and whether there is a museum.
    pub way: Vec4,
    pub light: Vec4,
    /// Two corners of each room it is over.
    pub rooms: [Vec4; 4],
    pub taken: f32,
    pub now: f32,
    /// And in the picture before this one.
    pub was: f32,
    /// When the great machine comes on.
    pub started: f32,
    /// Where a drop falls on the water, when for the first time and how often.
    pub drip: Vec4,
    /// Two corners of the water, and where threads of it fall: see `ending.rs`.
    pub pool: Vec4,
    pub falls: Vec4,
}

impl Moon {
    /// With no museum there is no moon, and a map of nothing. `side`, its points:
    /// with 4096, each is a centimetre of the museum.
    pub fn new(gpu: &Gpu, memory: &mut Memory, scene: &Scene, side: u32) -> Result<Self, Error> {
        let side = if scene.museum.is_some() { side } else { 1 };
        let usage = vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let mut like = Like::flat(DEPTH, side, side, usage);
        like.aspect = vk::ImageAspectFlags::DEPTH;
        let map = memory.image(gpu, "what the moon reaches", like)?;
        let mut made = Self {
            map,
            side,
            through: Mat4::IDENTITY,
            way: Vec4::ZERO,
            light: Vec4::ZERO,
            rooms: [Vec4::ZERO; 4],
            taken: 0.0,
            now: 0.0,
            was: 0.0,
            started: 0.0,
            drip: Vec4::ZERO,
            pool: Vec4::ZERO,
            falls: Vec4::ZERO,
        };
        if let Some(museum) = &scene.museum {
            made.through = museum.seen_by_the_moon();
            made.way = museum.moon_way.extend(1.0);
            made.light = museum.moon_light.extend(0.0);
            made.rooms = museum.corners();
            (made.taken, made.now) = (museum.taken, museum.taken);
            (made.started, made.drip) = (museum.begins(1), museum.drip);
            let [(low, high), _] = museum.ground();
            made.pool = Vec4::new(low.x, low.y, high.x, high.y);
            if museum.ending {
                made.falls = crate::debris::falls();
            }
        }
        Ok(made)
    }

    /// Fills the map, with what draws it, its layout and what it reads.
    pub fn draw(
        &self,
        gpu: &Gpu,
        memory: &Memory,
        scene: &Scene,
        (with, layout, set): (vk::Pipeline, vk::PipelineLayout, vk::DescriptorSet),
    ) -> Result<(), Error> {
        let part = whole(vk::ImageAspectFlags::DEPTH);
        let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
        let depth = vk::RenderingAttachmentInfo::default()
            .image_view(self.map.view)
            .image_layout(ON_DEPTH)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .store_op(vk::AttachmentStoreOp::STORE);
        let size = vk::Extent2D {
            width: self.side,
            height: self.side,
        };
        let pass = vk::RenderingInfo::default()
            .render_area(size.into())
            .layer_count(1)
            .depth_attachment(&depth);
        let (device, graphics) = (&gpu.device, vk::PipelineBindPoint::GRAPHICS);
        memory.at_once(gpu, |commands| {
            let map = self.map.handle;
            change(gpu, commands, map, part, (NEW, ON_DEPTH), none, DEEP);
            // SAFETY: `at_once` is recording, and waits for all of this to end.
            unsafe {
                device.cmd_begin_rendering(commands, &pass);
                view_all(device, commands, size);
                device.cmd_bind_pipeline(commands, graphics, with);
                device.cmd_bind_descriptor_sets(commands, graphics, layout, 0, &[set], &[0]);
                device.cmd_bind_vertex_buffers(commands, 0, &[scene.points.handle], &[0]);
                let kind = vk::IndexType::UINT32;
                device.cmd_bind_index_buffer(commands, scene.order.handle, 0, kind);
                // What flies is left out, or its shade would stay where it began.
                let solid = scene.shapes.iter().filter(|s| s.solid() && !s.flock());
                for shape in solid.filter(|_| scene.museum.is_some()) {
                    device.cmd_draw_indexed(commands, shape.count, 1, shape.first, 0, 0);
                }
                device.cmd_end_rendering(commands);
            }
            change(gpu, commands, map, part, (ON_DEPTH, SEEN), DEEP, READ);
        })
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_image(gpu, self.map)
    }
}
