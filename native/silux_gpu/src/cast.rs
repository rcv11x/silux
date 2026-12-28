//! The rays of a picture, once the scene is drawn: from each point, one to the
//! torch and one to what it reflects. As few leave noise, so each is joined with
//! those of the pictures before it and with the ones beside it. The programs are
//! `cast.frag`, `blurred.comp`, `steady.frag` and `clean.frag`, and `join.frag` adds what
//! they find to the light.

use ash::vk;

use crate::draw::{view_all, Moment, DRAWN, LIGHT, NEW, ON_COLOUR, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::mirrors::WORKED;
use crate::screen::AHEAD;
use crate::whole;

/// How much of the bulb is seen, and how far what hides it is.
pub const SHADE: vk::Format = vk::Format::R16G16_SFLOAT;
/// And that much by itself.
pub const SHADED: vk::Format = vk::Format::R16_SFLOAT;

/// Which way a surface faces, and how rough it is.
const FACES: vk::Format = LIGHT;

/// What each sample of the scene leaves for the rays to finish, after its light:
/// what the torch would give it, what it sends on of what it reflects, what would come to
/// it off what the torch falls on, and which way it faces.
pub fn left(gpu: &Gpu) -> [vk::Format; 4] {
    let small = vk::Format::B10G11R11_UFLOAT_PACK32;
    let needed = vk::FormatFeatureFlags::COLOR_ATTACHMENT_BLEND
        | vk::FormatFeatureFlags::SAMPLED_IMAGE
        | vk::FormatFeatureFlags::COLOR_ATTACHMENT;
    // SAFETY: only a question about a card that is there.
    let can = unsafe {
        let card = gpu.card.handle;
        let told = gpu
            .instance
            .get_physical_device_format_properties(card, small);
        told.optimal_tiling_features.contains(needed)
    };
    let light = if can { small } else { LIGHT };
    [light, light, light, FACES]
}

/// What a step of it draws on: what is reflected, how much of the bulb is seen and how much
/// of the light that bounces.
pub type Three = [Image; 3];

pub struct Cast {
    size: vk::Extent2D,
    /// By samples: see `left`.
    pub samples: [Image; 4],
    /// And with them, where each was cast from: how far, which way it faces and how
    /// rough it is; and how much of the light that bounces gets there.
    pub found: [Image; 4],
    /// Each turn's, joined with those before it.
    pub steady: Vec<Three>,
    pub clean: Three,
}

/// Which of what is found `blurred.comp` writes to, two of them, and `calm.comp`.
pub const WRITTEN: [usize; 3] = [0, 3, 1];
/// How many points a group of each takes each way: one of every two across, and one of
/// every four.
const OF_TWO: [u32; 2] = [16, 8];
const OF_FOUR: [u32; 2] = [16, 16];

pub struct With {
    pub cast: vk::Pipeline,
    pub blurred: vk::Pipeline,
    pub calm: vk::Pipeline,
    pub steady: vk::Pipeline,
    pub clean: vk::Pipeline,
}

impl Cast {
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        size: vk::Extent2D,
        samples: vk::SampleCountFlags,
    ) -> Result<Self, Error> {
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::SAMPLED;
        let written = usage | vk::ImageUsageFlags::STORAGE;
        let mut used = |name: &str, format, samples, usage| {
            let mut like = Like::flat(format, size.width, size.height, usage);
            like.samples = samples;
            memory.image(gpu, name, like)
        };
        let one = vk::SampleCountFlags::TYPE_1;
        let found = [
            used("rays, found", LIGHT, one, written)?,
            used("rays, shade", SHADE, one, written)?,
            used("rays, from where", LIGHT, one, usage)?,
            used("rays, all round", SHADED, one, written)?,
        ];
        let mut image = |name: &str, format, samples| used(name, format, samples, usage);
        let [torch, shine, bounced, faces] = left(gpu);
        let made = Self {
            size,
            samples: [
                image("rays, by the torch", torch, samples)?,
                image("rays, of what shines", shine, samples)?,
                image("rays, of what bounces", bounced, samples)?,
                image("rays, which way it faces", faces, samples)?,
            ],
            found,
            steady: (0..AHEAD)
                .map(|_| {
                    Ok([
                        image("rays, steady", LIGHT, one)?,
                        image("rays, how steady", LIGHT, one)?,
                        image("rays, all round, steady", SHADE, one)?,
                    ])
                })
                .collect::<Result<Vec<_>, Error>>()?,
            clean: [
                image("rays, clean", LIGHT, one)?,
                image("rays, clean shade", SHADED, one)?,
                image("rays, all round, clean", SHADED, one)?,
            ],
        };
        // The first picture finds something, though it won't use it, where the
        // one before it should be.
        memory.at_once(gpu, |commands| {
            let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
            let flat = whole(vk::ImageAspectFlags::COLOR);
            for image in made.steady.iter().flatten() {
                change(gpu, commands, image.handle, flat, (NEW, SEEN), none, READ);
            }
        })?;
        Ok(made)
    }

    /// Casts them, joins them with those of before and cleans what they find; `done` is told
    /// after each of the three. What the scene left has to be ready to be read, and its set
    /// bound.
    pub fn draw(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        with: &With,
        now: usize,
        done: &dyn Fn(),
    ) {
        self.step(gpu, commands, with.cast, &self.found);
        self.waiting(gpu, commands, with);
        done();
        if let Some(steady) = self.steady.get(now) {
            self.step(gpu, commands, with.steady, steady);
        }
        done();
        self.step(gpu, commands, with.clean, &self.clean);
        done();
    }

    /// What isn't looked for from every point, over what the first step left for it: what ends
    /// up blurred, and the torch where no edge of a shadow is near.
    fn waiting(&self, gpu: &Gpu, commands: vk::CommandBuffer, with: &With) {
        let turn = |layouts, before, after| {
            for which in WRITTEN {
                let flat = whole(vk::ImageAspectFlags::COLOR);
                let image = self.found[which].handle;
                change(gpu, commands, image, flat, layouts, before, after);
            }
        };
        turn((SEEN, vk::ImageLayout::GENERAL), READ, WORKED);
        // Neither reads what the other writes.
        for (with, group) in [(with.calm, OF_FOUR), (with.blurred, OF_TWO)] {
            let across = self.size.width.div_ceil(group[0]);
            let down = self.size.height.div_ceil(group[1]);
            // SAFETY: as in `step`.
            unsafe {
                let device = &gpu.device;
                device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::COMPUTE, with);
                device.cmd_dispatch(commands, across, down, 1);
            }
        }
        turn((vk::ImageLayout::GENERAL, SEEN), WORKED, READ);
    }

    fn step(&self, gpu: &Gpu, commands: vk::CommandBuffer, with: vk::Pipeline, onto: &[Image]) {
        let flat = whole(vk::ImageAspectFlags::COLOR);
        // The picture before this one may still be reading them.
        let used: Moment = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        for image in onto {
            let layouts = (NEW, ON_COLOUR);
            change(gpu, commands, image.handle, flat, layouts, used, DRAWN);
        }
        let on = |image: &Image| {
            vk::RenderingAttachmentInfo::default()
                .image_view(image.view)
                .image_layout(ON_COLOUR)
                .load_op(vk::AttachmentLoadOp::DONT_CARE)
                .store_op(vk::AttachmentStoreOp::STORE)
        };
        let colours: Vec<_> = onto.iter().map(on).collect();
        let pass = vk::RenderingInfo::default()
            .render_area(self.size.into())
            .layer_count(1)
            .color_attachments(&colours);
        let device = &gpu.device;
        // SAFETY: the caller is recording these commands, with its set bound, and
        // all of it is alive until they have been carried out.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, self.size);
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, with);
            device.cmd_draw(commands, 3, 1, 0, 0);
            device.cmd_end_rendering(commands);
        }
        for image in onto {
            let layouts = (ON_COLOUR, SEEN);
            change(gpu, commands, image.handle, flat, layouts, DRAWN, READ);
        }
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        let all = self.samples.into_iter().chain(self.found);
        let all = all
            .chain(self.steady.into_iter().flatten())
            .chain(self.clean);
        for image in all {
            memory.forget_image(gpu, image)?;
        }
        Ok(())
    }
}
