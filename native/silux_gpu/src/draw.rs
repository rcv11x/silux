//! Drawing a picture: the torch's shadows, the scene, the glass over it and
//! turning its light into what a screen shows.

use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Vec3, Vec4};
use gpu_allocator::MemoryLocation;

use crate::gpu::{Error, Gpu};
use crate::memory::{change, copy_in, Buffer, Image, Like, Memory};
use crate::scene::{Scene, Shot, Told, CORNER};
use crate::screen::AHEAD;
use crate::whole;

const LIGHT: vk::Format = vk::Format::R16G16B16A16_SFLOAT;
const DEPTH: vk::Format = vk::Format::D32_SFLOAT;
const SAMPLES: vk::SampleCountFlags = vk::SampleCountFlags::TYPE_4;
const SHADOW_SIDE: u32 = 4096;
const SHEET_MAPS: u32 = 16;
const TEXT: usize = 96;

/// The same as `Frame` in `common.glsl`.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Frame {
    seen: Mat4,
    lit: Mat4,
    eye: Vec4,
    torch_at: Vec4,
    torch_way: Vec4,
    torch_cone: Vec4,
    look: Vec4,
}

/// The same as `Text` in `show.frag`.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Text {
    exposure: f32,
    scale: f32,
    length: u32,
    letters: [u8; TEXT],
}

/// Things that go with the window's size.
struct Targets {
    size: vk::Extent2D,
    rough: Image,
    depth: Image,
    picture: Image,
}

pub struct Drawing {
    layout: vk::PipelineLayout,
    sets_layout: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    sets: Vec<vk::DescriptorSet>,
    frames: Vec<Buffer>,
    smooth: vk::Sampler,
    compare: vk::Sampler,
    shadow: Image,
    targets: Targets,
    of_shadow: vk::Pipeline,
    of_case: vk::Pipeline,
    of_glass: vk::Pipeline,
    of_show: vk::Pipeline,
    clocks: vk::QueryPool,
}

/// Reversed and with no end: as fine far away as near.
fn through(degrees_across: f32, aspect: f32, near: f32) -> Mat4 {
    let x = 1.0 / (degrees_across.to_radians() / 2.0).tan();
    Mat4::from_cols(
        Vec4::new(x, 0.0, 0.0, 0.0),
        Vec4::new(0.0, -x * aspect, 0.0, 0.0),
        Vec4::new(0.0, 0.0, 0.0, -1.0),
        Vec4::new(0.0, 0.0, near, 0.0),
    )
}

fn from_to(at: Vec3, target: Vec3) -> Mat4 {
    let way = (target - at).normalize_or(Vec3::Y);
    let (z, up) = (
        -way,
        if way.z.abs() > 0.999 {
            Vec3::Y
        } else {
            Vec3::Z
        },
    );
    let x = up.cross(z).normalize();
    let y = z.cross(x);
    Mat4::from_cols(
        Vec4::new(x.x, y.x, z.x, 0.0),
        Vec4::new(x.y, y.y, z.y, 0.0),
        Vec4::new(x.z, y.z, z.z, 0.0),
        Vec4::new(-x.dot(at), -y.dot(at), -z.dot(at), 1.0),
    )
}

impl Drawing {
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        shown_as: vk::Format,
        size: vk::Extent2D,
    ) -> Result<Self, Error> {
        let device = &gpu.device;
        let both = vk::ShaderStageFlags::VERTEX | vk::ShaderStageFlags::FRAGMENT;
        let kinds = [
            (vk::DescriptorType::UNIFORM_BUFFER, 1),
            (vk::DescriptorType::SAMPLER, 1),
            (vk::DescriptorType::SAMPLER, 1),
            (vk::DescriptorType::SAMPLED_IMAGE, 1),
            (vk::DescriptorType::SAMPLED_IMAGE, 1),
            (vk::DescriptorType::SAMPLED_IMAGE, 1),
            (vk::DescriptorType::SAMPLED_IMAGE, SHEET_MAPS),
        ];
        let bindings: Vec<_> = (0..)
            .zip(kinds)
            .map(|(n, (kind, count))| {
                vk::DescriptorSetLayoutBinding::default()
                    .binding(n)
                    .descriptor_type(kind)
                    .descriptor_count(count)
                    .stage_flags(both)
            })
            .collect();
        // The sheets that aren't painted yet have nothing in their place.
        let mut how = vec![vk::DescriptorBindingFlags::empty(); kinds.len()];
        how[6] = vk::DescriptorBindingFlags::PARTIALLY_BOUND;
        let mut how = vk::DescriptorSetLayoutBindingFlagsCreateInfo::default().binding_flags(&how);
        let asked = vk::DescriptorSetLayoutCreateInfo::default()
            .bindings(&bindings)
            .push_next(&mut how);
        let sizes: Vec<_> = kinds
            .iter()
            .map(|(kind, count)| {
                vk::DescriptorPoolSize::default()
                    .ty(*kind)
                    .descriptor_count(count * AHEAD as u32)
            })
            .collect();
        let pushed = [vk::PushConstantRange::default().stage_flags(both).size(128)];
        let filter = vk::SamplerCreateInfo::default()
            .mag_filter(vk::Filter::LINEAR)
            .min_filter(vk::Filter::LINEAR)
            .mipmap_mode(vk::SamplerMipmapMode::LINEAR)
            .address_mode_u(vk::SamplerAddressMode::CLAMP_TO_EDGE)
            .address_mode_v(vk::SamplerAddressMode::CLAMP_TO_EDGE)
            .address_mode_w(vk::SamplerAddressMode::CLAMP_TO_EDGE)
            .max_lod(vk::LOD_CLAMP_NONE);
        // SAFETY: the device is alive; all of it is destroyed in `close`.
        let (sets_layout, layout, pool, smooth, compare, clocks) = unsafe {
            let sets_layout = device.create_descriptor_set_layout(&asked, None)?;
            let layouts = [sets_layout];
            let layout = vk::PipelineLayoutCreateInfo::default()
                .set_layouts(&layouts)
                .push_constant_ranges(&pushed);
            let pool = vk::DescriptorPoolCreateInfo::default()
                .max_sets(AHEAD as u32)
                .pool_sizes(&sizes);
            let fine = filter.anisotropy_enable(true).max_anisotropy(16.0);
            let closer = filter
                .compare_enable(true)
                .compare_op(vk::CompareOp::GREATER_OR_EQUAL);
            let clocks = vk::QueryPoolCreateInfo::default()
                .query_type(vk::QueryType::TIMESTAMP)
                .query_count(2 * AHEAD as u32);
            let clocks = device.create_query_pool(&clocks, None)?;
            device.reset_query_pool(clocks, 0, 2 * AHEAD as u32);
            (
                sets_layout,
                device.create_pipeline_layout(&layout, None)?,
                device.create_descriptor_pool(&pool, None)?,
                device.create_sampler(&fine, None)?,
                device.create_sampler(&closer, None)?,
                clocks,
            )
        };
        let layouts = [sets_layout; AHEAD];
        let asked = vk::DescriptorSetAllocateInfo::default()
            .descriptor_pool(pool)
            .set_layouts(&layouts);
        // SAFETY: the pool was made for exactly these.
        let sets = unsafe { device.allocate_descriptor_sets(&asked)? };
        let frames = (0..AHEAD)
            .map(|_| {
                let size = std::mem::size_of::<Frame>() as u64;
                let usage = vk::BufferUsageFlags::UNIFORM_BUFFER;
                memory.buffer(gpu, "frame", size, usage, MemoryLocation::CpuToGpu)
            })
            .collect::<Result<Vec<_>, _>>()?;
        let mut like = Like::flat(
            DEPTH,
            SHADOW_SIDE,
            SHADOW_SIDE,
            vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT | vk::ImageUsageFlags::SAMPLED,
        );
        like.aspect = vk::ImageAspectFlags::DEPTH;
        let shadow = memory.image(gpu, "shadow", like)?;
        let targets = Targets::new(gpu, memory, size)?;
        let make = |plan: &Plan| pipeline(gpu, layout, plan);
        let made = Self {
            layout,
            sets_layout,
            pool,
            sets,
            frames,
            smooth,
            compare,
            shadow,
            targets,
            of_shadow: make(&Plan {
                vertex: include_bytes!(concat!(env!("OUT_DIR"), "/shadow.vert.spv")),
                fragment: None,
                colour: None,
                samples: vk::SampleCountFlags::TYPE_1,
                depth: Some(true),
                over: false,
                shapes: true,
            })?,
            of_case: make(&Plan {
                vertex: include_bytes!(concat!(env!("OUT_DIR"), "/case.vert.spv")),
                fragment: Some(include_bytes!(concat!(env!("OUT_DIR"), "/case.frag.spv"))),
                colour: Some(LIGHT),
                samples: SAMPLES,
                depth: Some(true),
                over: false,
                shapes: true,
            })?,
            of_glass: make(&Plan {
                vertex: include_bytes!(concat!(env!("OUT_DIR"), "/case.vert.spv")),
                fragment: Some(include_bytes!(concat!(env!("OUT_DIR"), "/glass.frag.spv"))),
                colour: Some(LIGHT),
                samples: SAMPLES,
                depth: Some(false),
                over: true,
                shapes: true,
            })?,
            of_show: make(&Plan {
                vertex: include_bytes!(concat!(env!("OUT_DIR"), "/show.vert.spv")),
                fragment: Some(include_bytes!(concat!(env!("OUT_DIR"), "/show.frag.spv"))),
                colour: Some(shown_as),
                samples: vk::SampleCountFlags::TYPE_1,
                depth: None,
                over: false,
                shapes: false,
            })?,
            clocks,
        };
        made.describe(gpu, scene);
        Ok(made)
    }

    /// Says where everything the programs read is.
    fn describe(&self, gpu: &Gpu, scene: &Scene) {
        let read = vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL;
        let image = |view| {
            [vk::DescriptorImageInfo::default()
                .image_view(view)
                .image_layout(read)]
        };
        for (set, frame) in self.sets.iter().zip(&self.frames) {
            let write = |n| {
                vk::WriteDescriptorSet::default()
                    .dst_set(*set)
                    .dst_binding(n)
            };
            let frame = [vk::DescriptorBufferInfo::default()
                .buffer(frame.handle)
                .range(vk::WHOLE_SIZE)];
            let smooth = [vk::DescriptorImageInfo::default().sampler(self.smooth)];
            let compare = [vk::DescriptorImageInfo::default().sampler(self.compare)];
            let (shadow, tones) = (image(self.shadow.view), image(scene.tones.view));
            let picture = image(self.targets.picture.view);
            let sheets: Vec<_> = scene
                .sheets
                .iter()
                .zip(0..SHEET_MAPS)
                .filter_map(|(sheet, n)| Some((n, image(sheet.as_ref()?.view))))
                .collect();
            let (sampler, sampled) = (
                vk::DescriptorType::SAMPLER,
                vk::DescriptorType::SAMPLED_IMAGE,
            );
            let mut all = vec![
                write(0)
                    .descriptor_type(vk::DescriptorType::UNIFORM_BUFFER)
                    .buffer_info(&frame),
                write(1).descriptor_type(sampler).image_info(&smooth),
                write(2).descriptor_type(sampler).image_info(&compare),
                write(3).descriptor_type(sampled).image_info(&shadow),
                write(4).descriptor_type(sampled).image_info(&tones),
                write(5).descriptor_type(sampled).image_info(&picture),
            ];
            all.extend(sheets.iter().map(|(n, sheet)| {
                write(6)
                    .dst_array_element(*n)
                    .descriptor_type(sampled)
                    .image_info(sheet)
            }));
            // SAFETY: only called with the card idle, with things that are alive.
            unsafe { gpu.device.update_descriptor_sets(&all, &[]) };
        }
    }

    /// The window has another size. The card has to be idle.
    pub fn resize(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        size: vk::Extent2D,
    ) -> Result<(), Error> {
        if size.width == self.targets.size.width && size.height == self.targets.size.height {
            return Ok(());
        }
        let old = std::mem::replace(&mut self.targets, Targets::new(gpu, memory, size)?);
        old.close(gpu, memory)?;
        self.describe(gpu, scene);
        Ok(())
    }

    /// How long the card took with the last picture made in this turn, in
    /// milliseconds. Its fence has been waited for.
    pub fn took(&self, gpu: &Gpu, now: usize) -> Option<f32> {
        let mut ticks = [0u64; 2];
        let kind = vk::QueryResultFlags::TYPE_64;
        // SAFETY: two numbers are asked for and there is room for two.
        unsafe {
            gpu.device
                .get_query_pool_results(self.clocks, 2 * now as u32, &mut ticks, kind)
                .ok()?
        };
        Some((ticks[1].wrapping_sub(ticks[0])) as f32 * gpu.tick / 1e6)
    }

    /// Records a whole picture on `image`, which is left as `shown`.
    #[allow(clippy::too_many_arguments)]
    pub fn picture(
        &mut self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        now: usize,
        scene: &Scene,
        view: &Shot,
        image: (vk::Image, vk::ImageView),
        shown: vk::ImageLayout,
        figures: &str,
    ) -> Result<(), Error> {
        let size = self.targets.size;
        let aspect = size.width as f32 / size.height as f32;
        let across = 2.0 * (18.0 / view.lens).atan().to_degrees();
        let way = (view.torch_to - view.torch_at).normalize_or(Vec3::Y);
        let cone = |(degrees, soft): (f32, f32)| {
            let half = (degrees.to_radians() / 2.0).cos();
            (half, 1.0 / ((1.0 - half) * soft).max(1e-5))
        };
        let (spot, spill) = (cone(view.spot), cone(view.spill));
        let strength = view.watts / (4.0 * std::f32::consts::PI);
        let frame = Frame {
            seen: through(across, aspect, 0.02) * from_to(view.at, view.target),
            lit: through(view.spill.0 + 3.0, 1.0, 0.15) * from_to(view.torch_at, view.torch_to),
            eye: view.at.extend(1.0),
            torch_at: view.torch_at.extend(strength),
            torch_way: way.extend(view.share),
            torch_cone: Vec4::new(spot.0, spot.1, spill.0, spill.1),
            look: Vec4::new(view.exposure.exp2(), 0.0, SHADOW_SIDE as f32, 0.0),
        };
        let room = self.frames.get_mut(now).ok_or("no such turn")?;
        copy_in(room, bytemuck::bytes_of(&frame))?;

        let device = &gpu.device;
        let depths = vk::PipelineStageFlags2::EARLY_FRAGMENT_TESTS
            | vk::PipelineStageFlags2::LATE_FRAGMENT_TESTS;
        let deep = (
            depths,
            vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_READ
                | vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_WRITE,
        );
        let colour = vk::PipelineStageFlags2::COLOR_ATTACHMENT_OUTPUT;
        let drawn = (
            colour,
            vk::AccessFlags2::COLOR_ATTACHMENT_WRITE | vk::AccessFlags2::COLOR_ATTACHMENT_READ,
        );
        let read = (
            vk::PipelineStageFlags2::FRAGMENT_SHADER,
            vk::AccessFlags2::SHADER_SAMPLED_READ,
        );
        let (new, on_colour, on_depth, seen) = (
            vk::ImageLayout::UNDEFINED,
            vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL,
            vk::ImageLayout::DEPTH_ATTACHMENT_OPTIMAL,
            vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL,
        );
        // Shown on a screen it waits for its semaphore; copied, for this.
        let next = if shown == vk::ImageLayout::TRANSFER_SRC_OPTIMAL {
            (
                vk::PipelineStageFlags2::COPY,
                vk::AccessFlags2::TRANSFER_READ,
            )
        } else {
            (
                vk::PipelineStageFlags2::COLOR_ATTACHMENT_OUTPUT,
                vk::AccessFlags2::NONE,
            )
        };
        let (flat, deep_part) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        let far = vk::ClearValue {
            depth_stencil: vk::ClearDepthStencilValue {
                depth: 0.0,
                stencil: 0,
            },
        };
        let square = vk::Extent2D {
            width: SHADOW_SIDE,
            height: SHADOW_SIDE,
        };
        let both = vk::ShaderStageFlags::VERTEX | vk::ShaderStageFlags::FRAGMENT;
        let graphics = vk::PipelineBindPoint::GRAPHICS;
        let set = [*self.sets.get(now).ok_or("no such turn")?];
        let t = &self.targets;
        // SAFETY: everything is alive, and each image goes from one use to the
        // next through the changes recorded between them.
        unsafe {
            device.reset_query_pool(self.clocks, 2 * now as u32, 2);
            let top = vk::PipelineStageFlags2::TOP_OF_PIPE;
            device.cmd_write_timestamp2(commands, top, self.clocks, 2 * now as u32);
            device.cmd_bind_descriptor_sets(commands, graphics, self.layout, 0, &set, &[]);
            device.cmd_bind_vertex_buffers(commands, 0, &[scene.corners.handle], &[0]);
            device.cmd_bind_index_buffer(commands, scene.order.handle, 0, vk::IndexType::UINT32);

            // What the torch reaches.
            let start = (read.0 | depths, vk::AccessFlags2::NONE);
            change(
                gpu,
                commands,
                self.shadow.handle,
                deep_part,
                (new, on_depth),
                start,
                deep,
            );
            let depth = vk::RenderingAttachmentInfo::default()
                .image_view(self.shadow.view)
                .image_layout(on_depth)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(vk::AttachmentStoreOp::STORE)
                .clear_value(far);
            let area = |extent| vk::Rect2D {
                extent,
                ..Default::default()
            };
            let pass = vk::RenderingInfo::default()
                .render_area(area(square))
                .layer_count(1)
                .depth_attachment(&depth);
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, square);
            device.cmd_bind_pipeline(commands, graphics, self.of_shadow);
            for shape in scene.shapes.iter().filter(|shape| shape.told.kind != 2) {
                device.cmd_draw_indexed(commands, shape.count, 1, shape.first, 0, 0);
            }
            device.cmd_end_rendering(commands);
            change(
                gpu,
                commands,
                self.shadow.handle,
                deep_part,
                (on_depth, seen),
                deep,
                read,
            );

            // The scene, and the glass over it. The picture before this one
            // draws on the same image, and has to have finished.
            let start = (colour, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
            change(
                gpu,
                commands,
                t.rough.handle,
                flat,
                (new, on_colour),
                start,
                drawn,
            );
            let start = (read.0 | colour, vk::AccessFlags2::NONE);
            change(
                gpu,
                commands,
                t.picture.handle,
                flat,
                (new, on_colour),
                start,
                drawn,
            );
            let start = (depths, vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_WRITE);
            change(
                gpu,
                commands,
                t.depth.handle,
                deep_part,
                (new, on_depth),
                start,
                deep,
            );
            let colours = [vk::RenderingAttachmentInfo::default()
                .image_view(t.rough.view)
                .image_layout(on_colour)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(vk::AttachmentStoreOp::DONT_CARE)
                .resolve_mode(vk::ResolveModeFlags::AVERAGE)
                .resolve_image_view(t.picture.view)
                .resolve_image_layout(on_colour)];
            let depth = vk::RenderingAttachmentInfo::default()
                .image_view(t.depth.view)
                .image_layout(on_depth)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(vk::AttachmentStoreOp::DONT_CARE)
                .clear_value(far);
            let pass = vk::RenderingInfo::default()
                .render_area(area(size))
                .layer_count(1)
                .color_attachments(&colours)
                .depth_attachment(&depth);
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            let tell = |told: &Told| {
                device.cmd_push_constants(commands, self.layout, both, 0, bytemuck::bytes_of(told));
            };
            device.cmd_bind_pipeline(commands, graphics, self.of_case);
            for shape in scene.shapes.iter().filter(|shape| shape.told.kind != 2) {
                tell(&shape.told);
                device.cmd_draw_indexed(commands, shape.count, 1, shape.first, 0, 0);
            }
            device.cmd_bind_pipeline(commands, graphics, self.of_glass);
            // The inner skins of the valves can wait: their outside is enough.
            for shape in scene
                .shapes
                .iter()
                .filter(|s| s.told.kind == 2 && s.told.flags & 4 == 0)
            {
                tell(&shape.told);
                device.cmd_draw_indexed(commands, shape.count, 1, shape.first, 0, 0);
            }
            device.cmd_end_rendering(commands);
            change(
                gpu,
                commands,
                t.picture.handle,
                flat,
                (on_colour, seen),
                drawn,
                read,
            );

            // And from light to what a screen shows.
            let start = (colour, vk::AccessFlags2::NONE);
            change(gpu, commands, image.0, flat, (new, on_colour), start, drawn);
            let colours = [vk::RenderingAttachmentInfo::default()
                .image_view(image.1)
                .image_layout(on_colour)
                .load_op(vk::AttachmentLoadOp::DONT_CARE)
                .store_op(vk::AttachmentStoreOp::STORE)];
            let pass = vk::RenderingInfo::default()
                .render_area(area(size))
                .layer_count(1)
                .color_attachments(&colours);
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            device.cmd_bind_pipeline(commands, graphics, self.of_show);
            let text = written(figures, view.exposure.exp2(), size.height);
            device.cmd_push_constants(commands, self.layout, both, 0, bytemuck::bytes_of(&text));
            device.cmd_draw(commands, 3, 1, 0, 0);
            device.cmd_end_rendering(commands);
            change(
                gpu,
                commands,
                image.0,
                flat,
                (on_colour, shown),
                drawn,
                next,
            );
            let end = vk::PipelineStageFlags2::BOTTOM_OF_PIPE;
            device.cmd_write_timestamp2(commands, end, self.clocks, 2 * now as u32 + 1);
        }
        Ok(())
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        // SAFETY: only called with the card idle.
        unsafe {
            for each in [self.of_shadow, self.of_case, self.of_glass, self.of_show] {
                gpu.device.destroy_pipeline(each, None);
            }
            gpu.device.destroy_query_pool(self.clocks, None);
            gpu.device.destroy_sampler(self.smooth, None);
            gpu.device.destroy_sampler(self.compare, None);
            gpu.device.destroy_descriptor_pool(self.pool, None);
            gpu.device.destroy_pipeline_layout(self.layout, None);
            gpu.device
                .destroy_descriptor_set_layout(self.sets_layout, None);
        }
        for frame in self.frames {
            memory.forget_buffer(gpu, frame)?;
        }
        memory.forget_image(gpu, self.shadow)?;
        self.targets.close(gpu, memory)
    }
}

impl Targets {
    fn new(gpu: &Gpu, memory: &mut Memory, size: vk::Extent2D) -> Result<Self, Error> {
        let (w, h) = (size.width.max(1), size.height.max(1));
        let colour = vk::ImageUsageFlags::COLOR_ATTACHMENT;
        let mut rough = Like::flat(LIGHT, w, h, colour);
        rough.samples = SAMPLES;
        let mut depth = Like::flat(DEPTH, w, h, vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT);
        (depth.samples, depth.aspect) = (SAMPLES, vk::ImageAspectFlags::DEPTH);
        let picture = Like::flat(LIGHT, w, h, colour | vk::ImageUsageFlags::SAMPLED);
        Ok(Self {
            size,
            rough: memory.image(gpu, "light, in samples", rough)?,
            depth: memory.image(gpu, "depth", depth)?,
            picture: memory.image(gpu, "light", picture)?,
        })
    }

    fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_image(gpu, self.rough)?;
        memory.forget_image(gpu, self.depth)?;
        memory.forget_image(gpu, self.picture)
    }
}

unsafe fn view_all(device: &ash::Device, commands: vk::CommandBuffer, size: vk::Extent2D) {
    let port = [vk::Viewport {
        width: size.width as f32,
        height: size.height as f32,
        max_depth: 1.0,
        ..Default::default()
    }];
    // SAFETY: the caller is recording these commands.
    unsafe {
        device.cmd_set_viewport(commands, 0, &port);
        device.cmd_set_scissor(
            commands,
            0,
            &[vk::Rect2D {
                extent: size,
                ..Default::default()
            }],
        );
    }
}

/// The figures, in the letters `show.frag` knows.
fn written(figures: &str, exposure: f32, height: u32) -> Text {
    const KNOWN: &str = "0123456789 ,FPSms-+";
    let mut text = Text {
        exposure,
        scale: (height as f32 / 480.0).round().max(1.0),
        length: 0,
        letters: [0; TEXT],
    };
    for (place, letter) in text.letters.iter_mut().zip(figures.chars()) {
        *place = KNOWN.find(letter).unwrap_or(10) as u8;
        text.length += 1;
    }
    text
}

struct Plan<'a> {
    vertex: &'a [u8],
    fragment: Option<&'a [u8]>,
    colour: Option<vk::Format>,
    samples: vk::SampleCountFlags,
    /// Whether depth is looked at, and whether it is written.
    depth: Option<bool>,
    over: bool,
    shapes: bool,
}

fn pipeline(gpu: &Gpu, layout: vk::PipelineLayout, plan: &Plan) -> Result<vk::Pipeline, Error> {
    let device = &gpu.device;
    let load = |code: &[u8]| -> Result<vk::ShaderModule, Error> {
        let words = ash::util::read_spv(&mut std::io::Cursor::new(code))?;
        let asked = vk::ShaderModuleCreateInfo::default().code(&words);
        // SAFETY: the code comes from `build.rs`, which has just checked it.
        Ok(unsafe { device.create_shader_module(&asked, None)? })
    };
    let vertex = load(plan.vertex)?;
    let fragment = plan.fragment.map(load).transpose()?;
    let stage = |kind, module| {
        vk::PipelineShaderStageCreateInfo::default()
            .stage(kind)
            .module(module)
            .name(c"main")
    };
    let mut stages = vec![stage(vk::ShaderStageFlags::VERTEX, vertex)];
    stages.extend(fragment.map(|module| stage(vk::ShaderStageFlags::FRAGMENT, module)));
    let corners = [vk::VertexInputBindingDescription::default().stride(CORNER)];
    let formats = [
        (vk::Format::R32G32B32_SFLOAT, 0),
        (vk::Format::R16G16B16A16_SNORM, 12),
        (vk::Format::R16G16_UNORM, 20),
        (vk::Format::R8G8B8A8_UNORM, 24),
        (vk::Format::R8G8B8A8_UNORM, 28),
        (vk::Format::R16G16B16A16_SFLOAT, 32),
    ];
    let parts: Vec<_> = (0..)
        .zip(formats)
        .map(|(n, (format, offset))| {
            vk::VertexInputAttributeDescription::default()
                .location(n)
                .format(format)
                .offset(offset)
        })
        .collect();
    let mut input = vk::PipelineVertexInputStateCreateInfo::default();
    if plan.shapes {
        let parts = if plan.fragment.is_some() {
            &parts[..]
        } else {
            &parts[..1]
        };
        input = input
            .vertex_binding_descriptions(&corners)
            .vertex_attribute_descriptions(parts);
    }
    let triangles = vk::PipelineInputAssemblyStateCreateInfo::default()
        .topology(vk::PrimitiveTopology::TRIANGLE_LIST);
    let port = vk::PipelineViewportStateCreateInfo::default()
        .viewport_count(1)
        .scissor_count(1);
    let mut raster = vk::PipelineRasterizationStateCreateInfo::default()
        .polygon_mode(vk::PolygonMode::FILL)
        .line_width(1.0);
    if plan.fragment.is_none() {
        // A little further from the torch, so that nothing shades itself.
        raster = raster
            .depth_bias_enable(true)
            .depth_bias_constant_factor(-2.0)
            .depth_bias_slope_factor(-1.5);
    }
    let samples =
        vk::PipelineMultisampleStateCreateInfo::default().rasterization_samples(plan.samples);
    let depth = vk::PipelineDepthStencilStateCreateInfo::default()
        .depth_test_enable(plan.depth.is_some())
        .depth_write_enable(plan.depth == Some(true))
        .depth_compare_op(vk::CompareOp::GREATER_OR_EQUAL);
    let (one, rest) = (vk::BlendFactor::ONE, vk::BlendFactor::ONE_MINUS_SRC_ALPHA);
    let blend = [vk::PipelineColorBlendAttachmentState::default()
        .color_write_mask(vk::ColorComponentFlags::RGBA)
        .blend_enable(plan.over)
        .src_color_blend_factor(one)
        .dst_color_blend_factor(rest)
        .src_alpha_blend_factor(one)
        .dst_alpha_blend_factor(rest)];
    let colours: &[vk::Format] = plan.colour.as_slice();
    let blend = vk::PipelineColorBlendStateCreateInfo::default()
        .attachments(if colours.is_empty() { &[] } else { &blend });
    let moving = [vk::DynamicState::VIEWPORT, vk::DynamicState::SCISSOR];
    let moving = vk::PipelineDynamicStateCreateInfo::default().dynamic_states(&moving);
    let mut onto = vk::PipelineRenderingCreateInfo::default().color_attachment_formats(colours);
    if plan.depth.is_some() {
        onto = onto.depth_attachment_format(DEPTH);
    }
    let asked = vk::GraphicsPipelineCreateInfo::default()
        .stages(&stages)
        .vertex_input_state(&input)
        .input_assembly_state(&triangles)
        .viewport_state(&port)
        .rasterization_state(&raster)
        .multisample_state(&samples)
        .depth_stencil_state(&depth)
        .color_blend_state(&blend)
        .dynamic_state(&moving)
        .layout(layout)
        .push_next(&mut onto);
    // SAFETY: everything `asked` points to is alive until the call ends, and
    // the modules aren't needed after it.
    unsafe {
        let made = device.create_graphics_pipelines(vk::PipelineCache::null(), &[asked], None);
        device.destroy_shader_module(vertex, None);
        if let Some(fragment) = fragment {
            device.destroy_shader_module(fragment, None);
        }
        made.map_err(|(_, wrong)| wrong)?
            .into_iter()
            .next()
            .ok_or_else(|| "no pipeline".into())
    }
}
