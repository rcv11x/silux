//! What is seen: the swapchain of a window, and handing pictures to it. The
//! test never waits for the screen: the last picture ready is what is shown.

use ash::{khr, vk};

use crate::gpu::{Error, Gpu};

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
