//! What is seen: the swapchain of a window, and handing pictures to it. The
//! test never waits for the screen: the last picture ready is what is shown.

use ash::{khr, vk};

use crate::gpu::{Error, Gpu};
use crate::memory::{change, Memory};

/// Pictures being made at once: one on the card and the next being asked for.
pub const AHEAD: usize = 2;

/// What there is to draw on.
pub enum Next {
    Image(u32),
    /// The window has another size.
    Changed,
    /// Nothing for now: it isn't being seen.
    NotYet,
}

pub struct Screen {
    surfaces: khr::surface::Instance,
    pub surface: vk::SurfaceKHR,
    chains: khr::swapchain::Device,
    chain: vk::SwapchainKHR,
    pub images: Vec<vk::Image>,
    pub views: Vec<vk::ImageView>,
    pub size: vk::Extent2D,
    pub format: vk::Format,
    pub mode: vk::PresentModeKHR,
    /// One for each picture ahead: when the image can be drawn on.
    pub free: [vk::Semaphore; AHEAD],
    /// One for each image: when it can be shown.
    pub ready: Vec<vk::Semaphore>,
}

impl Screen {
    pub fn new(
        gpu: &Gpu,
        surfaces: khr::surface::Instance,
        surface: vk::SurfaceKHR,
        size: vk::Extent2D,
    ) -> Result<Self, Error> {
        let chains = khr::swapchain::Device::new(&gpu.instance, &gpu.device);
        let plain = vk::SemaphoreCreateInfo::default();
        // SAFETY: the device is alive; they are destroyed in `close`.
        let free = unsafe {
            [
                gpu.device.create_semaphore(&plain, None)?,
                gpu.device.create_semaphore(&plain, None)?,
            ]
        };
        let mut screen = Self {
            surfaces,
            surface,
            chains,
            chain: vk::SwapchainKHR::null(),
            images: Vec::new(),
            views: Vec::new(),
            size,
            format: vk::Format::UNDEFINED,
            mode: vk::PresentModeKHR::FIFO,
            free,
            ready: Vec::new(),
        };
        screen.resize(gpu, size)?;
        Ok(screen)
    }

    /// Made again at another size, or because the old one no longer fits.
    pub fn resize(&mut self, gpu: &Gpu, wanted: vk::Extent2D) -> Result<(), Error> {
        gpu.wait();
        let card = gpu.card.handle;
        // SAFETY: only questions about a surface that is alive.
        let (can, formats, modes, shows) = unsafe {
            (
                self.surfaces
                    .get_physical_device_surface_capabilities(card, self.surface)?,
                self.surfaces
                    .get_physical_device_surface_formats(card, self.surface)?,
                self.surfaces
                    .get_physical_device_surface_present_modes(card, self.surface)?,
                self.surfaces.get_physical_device_surface_support(
                    card,
                    gpu.family,
                    self.surface,
                )?,
            )
        };
        if !shows {
            return Err("this card can't show anything in this window".into());
        }
        // Written as it is: the picture comes with the screen's curve already.
        let format = formats
            .iter()
            .find(|each| {
                matches!(
                    each.format,
                    vk::Format::B8G8R8A8_UNORM | vk::Format::R8G8B8A8_UNORM
                ) && each.color_space == vk::ColorSpaceKHR::SRGB_NONLINEAR
            })
            .or(formats.first())
            .ok_or("the window takes no format")?;
        self.mode = [vk::PresentModeKHR::MAILBOX, vk::PresentModeKHR::IMMEDIATE]
            .into_iter()
            .find(|mode| modes.contains(mode))
            .unwrap_or(vk::PresentModeKHR::FIFO);
        self.format = format.format;
        self.size = if can.current_extent.width == u32::MAX {
            wanted
        } else {
            can.current_extent
        };
        self.size.width = self
            .size
            .width
            .clamp(can.min_image_extent.width, can.max_image_extent.width);
        self.size.height = self
            .size
            .height
            .clamp(can.min_image_extent.height, can.max_image_extent.height);
        let most = if can.max_image_count == 0 {
            u32::MAX
        } else {
            can.max_image_count
        };
        let old = self.chain;
        let asked = vk::SwapchainCreateInfoKHR::default()
            .surface(self.surface)
            .min_image_count((can.min_image_count + 1).max(3).min(most))
            .image_format(format.format)
            .image_color_space(format.color_space)
            .image_extent(self.size)
            .image_array_layers(1)
            .image_usage(vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_DST)
            .image_sharing_mode(vk::SharingMode::EXCLUSIVE)
            .pre_transform(can.current_transform)
            .composite_alpha(vk::CompositeAlphaFlagsKHR::OPAQUE)
            .present_mode(self.mode)
            .clipped(true)
            .old_swapchain(old);
        // SAFETY: the card has nothing in hand: it was waited for above.
        unsafe {
            self.chain = self.chains.create_swapchain(&asked, None)?;
            self.forget_images(gpu);
            if old != vk::SwapchainKHR::null() {
                self.chains.destroy_swapchain(old, None);
            }
            self.images = self.chains.get_swapchain_images(self.chain)?;
            for image in &self.images {
                let view = vk::ImageViewCreateInfo::default()
                    .image(*image)
                    .view_type(vk::ImageViewType::TYPE_2D)
                    .format(self.format)
                    .subresource_range(crate::whole(vk::ImageAspectFlags::COLOR));
                self.views.push(gpu.device.create_image_view(&view, None)?);
                self.ready.push(
                    gpu.device
                        .create_semaphore(&vk::SemaphoreCreateInfo::default(), None)?,
                );
            }
        }
        Ok(())
    }

    /// The next image to draw on.
    pub fn next(&self, ahead: usize) -> Result<Next, Error> {
        // SAFETY: that semaphore was waited for by the last picture that used it.
        let got = unsafe {
            self.chains.acquire_next_image(
                self.chain,
                // A window nobody sees gets no image, and waiting for one for
                // ever would leave it deaf to everything else.
                100_000_000,
                self.free[ahead],
                vk::Fence::null(),
            )
        };
        match got {
            Ok((image, _late)) => Ok(Next::Image(image)),
            Err(vk::Result::ERROR_OUT_OF_DATE_KHR) => Ok(Next::Changed),
            Err(vk::Result::TIMEOUT | vk::Result::NOT_READY) => Ok(Next::NotYet),
            Err(other) => Err(other.into()),
        }
    }

    /// Something still, four bytes to each of its points, for whoever waits for the rest to be
    /// read: a black window for that long is taken for one that has hung. Nothing, if it can't.
    pub fn tell(&self, gpu: &Gpu, memory: &mut Memory, points: &[u8]) -> Result<(), Error> {
        let turned = match self.format {
            vk::Format::B8G8R8A8_UNORM | vk::Format::B8G8R8A8_SRGB => true,
            vk::Format::R8G8B8A8_UNORM | vk::Format::R8G8B8A8_SRGB => false,
            _ => return Ok(()),
        };
        let Next::Image(which) = self.next(0)? else {
            return Ok(());
        };
        let mut points = points.to_vec();
        if turned {
            let all = points.as_chunks_mut::<4>().0;
            all.iter_mut().for_each(|p| p.swap(0, 2));
        }
        let (n, usage) = (which as usize, vk::BufferUsageFlags::TRANSFER_SRC);
        let from = memory.filled(gpu, "what is told", &points, usage)?;
        // On its own, for what comes after it in the queue to wait for the image too.
        let everything = vk::PipelineStageFlags2::ALL_COMMANDS;
        let turn = |free: &[vk::SemaphoreSubmitInfo], ready: &[vk::SemaphoreSubmitInfo]| {
            let work = [vk::SubmitInfo2::default()
                .wait_semaphore_infos(free)
                .signal_semaphore_infos(ready)];
            // SAFETY: both are alive, and nobody else is using them yet.
            unsafe { (gpu.device).queue_submit2(gpu.queue, &work, vk::Fence::null()) }
        };
        let one = |semaphore: vk::Semaphore| {
            [vk::SemaphoreSubmitInfo::default()
                .semaphore(semaphore)
                .stage_mask(everything)]
        };
        turn(&one(self.free[0]), &[])?;
        let flat = crate::whole(vk::ImageAspectFlags::COLOR);
        let filled = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
        let copied = (
            vk::PipelineStageFlags2::COPY,
            vk::AccessFlags2::TRANSFER_WRITE,
        );
        let none = (everything, vk::AccessFlags2::NONE);
        memory.at_once(gpu, |commands| {
            let image = self.images[n];
            let layouts = (vk::ImageLayout::UNDEFINED, filled);
            change(gpu, commands, image, flat, layouts, none, copied);
            let all = [vk::BufferImageCopy::default()
                .image_subresource(
                    vk::ImageSubresourceLayers::default()
                        .aspect_mask(vk::ImageAspectFlags::COLOR)
                        .layer_count(1),
                )
                .image_extent(self.size.into())];
            // SAFETY: as many points as the image has, in a buffer that is let go after it.
            unsafe {
                (gpu.device)
                    .cmd_copy_buffer_to_image(commands, from.handle, image, filled, &all);
            }
            let layouts = (filled, vk::ImageLayout::PRESENT_SRC_KHR);
            change(gpu, commands, image, flat, layouts, copied, none);
        })?;
        turn(&[], &one(self.ready[n]))?;
        self.show(gpu, which)?;
        memory.forget_buffer(gpu, from)
    }

    /// Shows it. Gives whether the window still fits.
    pub fn show(&self, gpu: &Gpu, image: u32) -> Result<bool, Error> {
        let (chains, images) = ([self.chain], [image]);
        let ready = [self.ready[image as usize]];
        let asked = vk::PresentInfoKHR::default()
            .wait_semaphores(&ready)
            .swapchains(&chains)
            .image_indices(&images);
        // SAFETY: the image was drawn by what signals `ready`.
        match unsafe { self.chains.queue_present(gpu.queue, &asked) } {
            Ok(late) => Ok(!late),
            Err(vk::Result::ERROR_OUT_OF_DATE_KHR) => Ok(false),
            Err(other) => Err(other.into()),
        }
    }

    fn forget_images(&mut self, gpu: &Gpu) {
        // SAFETY: only called with the card idle.
        unsafe {
            for view in self.views.drain(..) {
                gpu.device.destroy_image_view(view, None);
            }
            for ready in self.ready.drain(..) {
                gpu.device.destroy_semaphore(ready, None);
            }
        }
    }

    pub fn close(mut self, gpu: &Gpu) {
        gpu.wait();
        self.forget_images(gpu);
        // SAFETY: the card is idle and nothing else uses them.
        unsafe {
            for free in self.free {
                gpu.device.destroy_semaphore(free, None);
            }
            self.chains.destroy_swapchain(self.chain, None);
            self.surfaces.destroy_surface(self.surface, None);
        }
    }
}
