//! What `ink.rs` writes, on the card: an image that is written again whenever what it
//! says changes, between one picture and the next.

use ash::vk;
use gpu_allocator::MemoryLocation;

use crate::gpu::{Error, Gpu};
use crate::ink::Page;
use crate::memory::{change, copy_in, halves, Buffer, Image, Like, Memory, FILLED};
use crate::screen::AHEAD;
use crate::whole;

pub struct Board {
    pub image: Image,
    like: Like,
    /// Each turn writes on its own: the card may still be copying the other's.
    ways: Vec<Buffer>,
    /// The turn that has something new to take.
    fresh: Option<usize>,
}

impl Board {
    /// With nothing written on it. `levels`, how many sizes of it: one for what is
    /// shown as it is, and more for what is seen from afar.
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        (format, levels): (vk::Format, u32),
        (wide, high): (usize, usize),
    ) -> Result<Self, Error> {
        let none = vk::ImageUsageFlags::empty();
        let mut like = Like::flat(format, wide.max(1) as u32, high.max(1) as u32, none);
        like.levels = levels;
        let bytes = like.size.width as usize * like.size.height as usize * 4;
        let image = memory.painted(gpu, "what is written", like, &vec![0; bytes])?;
        let usage = vk::BufferUsageFlags::TRANSFER_SRC;
        let to_card = MemoryLocation::CpuToGpu;
        let ways = (0..AHEAD)
            .map(|_| memory.buffer(gpu, "what is written", bytes as u64, usage, to_card))
            .collect::<Result<_, _>>()?;
        Ok(Self {
            image,
            like,
            ways,
            fresh: None,
        })
    }

    /// Leaves the page for the picture of this turn to take. Only with what that turn
    /// did before finished.
    pub fn write(&mut self, now: usize, page: &Page) -> Result<(), Error> {
        let size = (
            self.like.size.width as usize,
            self.like.size.height as usize,
        );
        if (page.wide, page.high) != size {
            return Err("a page has to be as big as its board".into());
        }
        let way = self.ways.get_mut(now).ok_or("no such turn")?;
        copy_in(way, page.bytes())?;
        self.fresh = Some(now);
        Ok(())
    }

    /// Copies what is new, if there is something, before anybody reads it.
    pub fn take(&mut self, gpu: &Gpu, commands: vk::CommandBuffer) {
        let Some(way) = self.fresh.take().and_then(|now| self.ways.get(now)) else {
            return;
        };
        let to = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
        let seen = (
            vk::PipelineStageFlags2::FRAGMENT_SHADER,
            vk::AccessFlags2::SHADER_SAMPLED_READ,
        );
        // All that was there goes: it is written again whole.
        let again = (vk::ImageLayout::UNDEFINED, to);
        let all = whole(vk::ImageAspectFlags::COLOR);
        change(gpu, commands, self.image.handle, all, again, seen, FILLED);
        let first = [vk::BufferImageCopy::default()
            .image_subresource(
                vk::ImageSubresourceLayers::default()
                    .aspect_mask(vk::ImageAspectFlags::COLOR)
                    .layer_count(1),
            )
            .image_extent(self.like.size)];
        // SAFETY: the caller is recording these commands, and `way` has every point of
        // the image and isn't written again until this turn comes back.
        unsafe {
            gpu.device.cmd_copy_buffer_to_image(
                commands,
                way.handle,
                self.image.handle,
                to,
                &first,
            );
        }
        halves(gpu, commands, &self.image, self.like);
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        for way in self.ways {
            memory.forget_buffer(gpu, way)?;
        }
        memory.forget_image(gpu, self.image)
    }
}
