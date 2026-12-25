//! A picture as big as the level says, on a screen of another size: it is drawn
//! whole, and then made to fit, with black where it doesn't reach. So the 4K of
//! the highest level is 4K on any screen.

use ash::vk;

use crate::draw::{DRAWN, NEW};
use crate::gpu::{Error, Gpu};
use crate::memory::{change, Image, Like, Memory};
use crate::whole;

pub struct Canvas {
    pub image: Image,
    pub size: vk::Extent2D,
}

/// Where it goes on a screen: as big as it can be without losing its shape.
fn fitted(size: vk::Extent2D, screen: vk::Extent2D) -> [vk::Offset3D; 2] {
    let (w, h) = (size.width.max(1) as f32, size.height.max(1) as f32);
    let share = (screen.width as f32 / w).min(screen.height as f32 / h);
    let (wide, high) = (
        ((w * share).round() as u32).clamp(1, screen.width.max(1)),
        ((h * share).round() as u32).clamp(1, screen.height.max(1)),
    );
    let (left, top) = ((screen.width - wide) / 2, (screen.height - high) / 2);
    let at = |x: u32, y: u32, z| vk::Offset3D {
        x: x as i32,
        y: y as i32,
        z,
    };
    [at(left, top, 0), at(left + wide, top + high, 1)]
}

impl Canvas {
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        format: vk::Format,
        size: vk::Extent2D,
    ) -> Result<Self, Error> {
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_SRC;
        let like = Like::flat(format, size.width, size.height, usage);
        let image = memory.image(gpu, "canvas", like)?;
        Ok(Self { image, size })
    }

    /// Onto the screen's `image`, which is left ready to be shown.
    pub fn show(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        image: vk::Image,
        screen: vk::Extent2D,
    ) {
        let flat = whole(vk::ImageAspectFlags::COLOR);
        let to = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
        let copied = (
            vk::PipelineStageFlags2::ALL_TRANSFER,
            vk::AccessFlags2::TRANSFER_WRITE,
        );
        // Its semaphore is waited for before either.
        let start = (
            DRAWN.0 | vk::PipelineStageFlags2::ALL_TRANSFER,
            vk::AccessFlags2::NONE,
        );
        change(gpu, commands, image, flat, (NEW, to), start, copied);
        let layers = vk::ImageSubresourceLayers::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .layer_count(1);
        let all = [
            vk::Offset3D::default(),
            vk::Offset3D {
                x: self.size.width as i32,
                y: self.size.height as i32,
                z: 1,
            },
        ];
        let step = [vk::ImageBlit::default()
            .src_subresource(layers)
            .src_offsets(all)
            .dst_subresource(layers)
            .dst_offsets(fitted(self.size, screen))];
        // SAFETY: the caller is recording these commands, with images that are
        // alive until they have been carried out.
        unsafe {
            let black = vk::ClearColorValue::default();
            gpu.device
                .cmd_clear_color_image(commands, image, to, &black, &[flat]);
            change(gpu, commands, image, flat, (to, to), copied, copied);
            gpu.device.cmd_blit_image(
                commands,
                self.image.handle,
                vk::ImageLayout::TRANSFER_SRC_OPTIMAL,
                image,
                to,
                &step,
                vk::Filter::LINEAR,
            );
        }
        let shown = vk::ImageLayout::PRESENT_SRC_KHR;
        let end = (
            vk::PipelineStageFlags2::ALL_COMMANDS,
            vk::AccessFlags2::NONE,
        );
        change(gpu, commands, image, flat, (to, shown), copied, end);
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_image(gpu, self.image)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn placed(size: (u32, u32), screen: (u32, u32)) -> [i32; 4] {
        let made = |(width, height)| vk::Extent2D { width, height };
        let [from, to] = fitted(made(size), made(screen));
        [from.x, from.y, to.x, to.y]
    }

    /// 4K on a screen of 1440p fills it; on one of 16:10 there are two bands, and
    /// a small one on a big screen grows.
    #[test]
    fn it_fits_without_losing_its_shape() {
        let four_k = (3840, 2160);
        assert_eq!(placed(four_k, (2560, 1440)), [0, 0, 2560, 1440]);
        assert_eq!(placed(four_k, (1280, 800)), [0, 40, 1280, 760]);
        assert_eq!(placed((1920, 1080), four_k), [0, 0, 3840, 2160]);
        assert_eq!(placed((1920, 1080), (3440, 1440)), [440, 0, 3000, 1440]);
    }
}
