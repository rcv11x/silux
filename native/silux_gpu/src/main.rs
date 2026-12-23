//! Silux's graphics test: a night round of a computer museum. For now, the
//! engine by itself, in a window of its own.
//!
//!     cargo run --release -- --list
//!     cargo run --release -- --window --pictures 240 --validate
//!
//! It ends with an error if the validation layers complain even once.

mod gpu;
mod screen;

use std::time::Instant;

use ash::{khr, vk};
use raw_window_handle::{HasDisplayHandle, HasWindowHandle};
use winit::application::ApplicationHandler;
use winit::event::{ElementState, KeyEvent, WindowEvent};
use winit::event_loop::{ActiveEventLoop, EventLoop};
use winit::keyboard::{Key, NamedKey};
use winit::window::{Fullscreen, Window, WindowId};

use gpu::{Error, Gpu, Vulkan};
use screen::{Screen, AHEAD};

/// All of an image, for the many calls that ask which part.
pub fn whole(aspect: vk::ImageAspectFlags) -> vk::ImageSubresourceRange {
    vk::ImageSubresourceRange::default()
        .aspect_mask(aspect)
        .level_count(vk::REMAINING_MIP_LEVELS)
        .layer_count(vk::REMAINING_ARRAY_LAYERS)
}

#[derive(Clone, Default)]
struct Options {
    list: bool,
    window: bool,
    validate: bool,
    fullscreen: bool,
    pictures: Option<u32>,
    bus: Option<String>,
}

fn options() -> Result<Options, Error> {
    let mut found = Options::default();
    let mut words = std::env::args().skip(1);
    while let Some(word) = words.next() {
        let mut value = || words.next().ok_or(format!("{word} needs a value"));
        match word.as_str() {
            "--list" => found.list = true,
            "--window" => found.window = true,
            "--fullscreen" => (found.window, found.fullscreen) = (true, true),
            "--validate" => found.validate = true,
            "--pictures" => found.pictures = Some(value()?.parse()?),
            "--card" => found.bus = Some(value()?),
            _ => return Err(format!("what is {word}?").into()),
        }
    }
    Ok(found)
}

/// One picture on its way: its commands and when they have finished.
struct Ahead {
    pool: vk::CommandPool,
    commands: vk::CommandBuffer,
    done: vk::Fence,
}

impl Ahead {
    fn new(gpu: &Gpu) -> Result<Self, Error> {
        let pool = vk::CommandPoolCreateInfo::default().queue_family_index(gpu.family);
        // SAFETY: the device is alive; they are destroyed in `close`.
        unsafe {
            let pool = gpu.device.create_command_pool(&pool, None)?;
            let asked = vk::CommandBufferAllocateInfo::default()
                .command_pool(pool)
                .command_buffer_count(1);
            let commands = gpu.device.allocate_command_buffers(&asked)?;
            let signaled = vk::FenceCreateInfo::default().flags(vk::FenceCreateFlags::SIGNALED);
            Ok(Self {
                pool,
                commands: commands[0],
                done: gpu.device.create_fence(&signaled, None)?,
            })
        }
    }

    fn close(self, gpu: &Gpu) {
        // SAFETY: only called with the card idle.
        unsafe {
            gpu.device.destroy_fence(self.done, None);
            gpu.device.destroy_command_pool(self.pool, None);
        }
    }
}

struct Running {
    window: Window,
    gpu: Gpu,
    screen: Screen,
    ahead: Vec<Ahead>,
    made: u32,
    began: Instant,
}

impl Running {
    fn new(events: &ActiveEventLoop, wanted: &Options) -> Result<Self, Error> {
        let mut about = Window::default_attributes()
            .with_title("Silux")
            .with_inner_size(winit::dpi::LogicalSize::new(1280, 720));
        if wanted.fullscreen {
            about = about.with_fullscreen(Some(Fullscreen::Borderless(None)));
        }
        let window = events.create_window(about)?;
        let display = events.display_handle()?.as_raw();
        let needed = ash_window::enumerate_required_extensions(display)?;
        let vulkan = Vulkan::open(needed, wanted.validate)?;
        let surfaces = khr::surface::Instance::new(vulkan.entry(), vulkan.instance());
        // SAFETY: the window lives as long as its surface: see `close`.
        let surface = unsafe {
            ash_window::create_surface(
                vulkan.entry(),
                vulkan.instance(),
                display,
                window.window_handle()?.as_raw(),
                None,
            )?
        };
        let gpu = vulkan.device(wanted.bus.as_deref(), true)?;
        let size = window.inner_size();
        let size = vk::Extent2D {
            width: size.width,
            height: size.height,
        };
        let screen = Screen::new(&gpu, surfaces, surface, size)?;
        println!(
            "{} ({}), {}x{}, {:?}",
            gpu.card.name, gpu.card.driver, screen.size.width, screen.size.height, screen.mode
        );
        let ahead = (0..AHEAD)
            .map(|_| Ahead::new(&gpu))
            .collect::<Result<_, _>>()?;
        Ok(Self {
            window,
            gpu,
            screen,
            ahead,
            made: 0,
            began: Instant::now(),
        })
    }

    fn picture(&mut self) -> Result<(), Error> {
        let now = self.made as usize % AHEAD;
        let ahead = &self.ahead[now];
        let device = &self.gpu.device;
        // SAFETY: everything used here is alive, and what the card may still
        // be using is waited for before it is touched.
        unsafe {
            device.wait_for_fences(&[ahead.done], true, u64::MAX)?;
            let Some(image) = self.screen.next(now)? else {
                let size = self.window.inner_size();
                let size = vk::Extent2D {
                    width: size.width,
                    height: size.height,
                };
                return self.screen.resize(&self.gpu, size);
            };
            device.reset_fences(&[ahead.done])?;
            device.reset_command_pool(ahead.pool, vk::CommandPoolResetFlags::empty())?;
            let once = vk::CommandBufferBeginInfo::default()
                .flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT);
            device.begin_command_buffer(ahead.commands, &once)?;
            let picture = self.screen.images[image as usize];
            let colour = vk::PipelineStageFlags2::COLOR_ATTACHMENT_OUTPUT;
            let write = vk::AccessFlags2::COLOR_ATTACHMENT_WRITE;
            let change = |from, to, before: (_, _), after: (_, _)| {
                [vk::ImageMemoryBarrier2::default()
                    .image(picture)
                    .old_layout(from)
                    .new_layout(to)
                    .src_stage_mask(before.0)
                    .src_access_mask(before.1)
                    .dst_stage_mask(after.0)
                    .dst_access_mask(after.1)
                    .subresource_range(whole(vk::ImageAspectFlags::COLOR))]
            };
            let nothing = vk::AccessFlags2::NONE;
            let (drawn, shown) = (
                vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL,
                vk::ImageLayout::PRESENT_SRC_KHR,
            );
            let first = change(
                vk::ImageLayout::UNDEFINED,
                drawn,
                (colour, nothing),
                (colour, write),
            );
            let wait = vk::DependencyInfo::default().image_memory_barriers(&first);
            device.cmd_pipeline_barrier2(ahead.commands, &wait);
            let slow = (self.made as f32 / 240.0 * std::f32::consts::TAU).sin() * 0.5 + 0.5;
            let clear = vk::ClearValue {
                color: vk::ClearColorValue {
                    float32: [0.02, 0.05 + 0.05 * slow, 0.07, 1.0],
                },
            };
            let targets = [vk::RenderingAttachmentInfo::default()
                .image_view(self.screen.views[image as usize])
                .image_layout(drawn)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(vk::AttachmentStoreOp::STORE)
                .clear_value(clear)];
            let drawing = vk::RenderingInfo::default()
                .render_area(vk::Rect2D {
                    extent: self.screen.size,
                    ..Default::default()
                })
                .layer_count(1)
                .color_attachments(&targets);
            device.cmd_begin_rendering(ahead.commands, &drawing);
            device.cmd_end_rendering(ahead.commands);
            // Up to the same stage that says it is ready: otherwise nothing
            // makes showing it wait for this change to finish.
            let last = change(drawn, shown, (colour, write), (colour, nothing));
            let wait = vk::DependencyInfo::default().image_memory_barriers(&last);
            device.cmd_pipeline_barrier2(ahead.commands, &wait);
            device.end_command_buffer(ahead.commands)?;
            let commands = [vk::CommandBufferSubmitInfo::default().command_buffer(ahead.commands)];
            let free = [vk::SemaphoreSubmitInfo::default()
                .semaphore(self.screen.free[now])
                .stage_mask(colour)];
            let ready = [vk::SemaphoreSubmitInfo::default()
                .semaphore(self.screen.ready[image as usize])
                .stage_mask(colour)];
            let work = [vk::SubmitInfo2::default()
                .command_buffer_infos(&commands)
                .wait_semaphore_infos(&free)
                .signal_semaphore_infos(&ready)];
            device.queue_submit2(self.gpu.queue, &work, ahead.done)?;
            if !self.screen.show(&self.gpu, image)? {
                let size = self.window.inner_size();
                let size = vk::Extent2D {
                    width: size.width,
                    height: size.height,
                };
                self.screen.resize(&self.gpu, size)?;
            }
        }
        self.made += 1;
        Ok(())
    }

    fn close(self) {
        let seconds = self.began.elapsed().as_secs_f32();
        let pace = self.made as f32 / seconds;
        println!("{} pictures in {seconds:.2} s: {pace:.0} FPS", self.made);
        self.gpu.wait();
        for ahead in self.ahead {
            ahead.close(&self.gpu);
        }
        self.screen.close(&self.gpu);
        self.gpu.close();
        drop(self.window);
    }
}

struct App {
    wanted: Options,
    running: Option<Running>,
    wrong: Option<Error>,
}

impl App {
    fn stop(&mut self, events: &ActiveEventLoop, wrong: Option<Error>) {
        if let Some(running) = self.running.take() {
            running.close();
        }
        self.wrong = self.wrong.take().or(wrong);
        events.exit();
    }
}

impl ApplicationHandler for App {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.running.is_none() {
            match Running::new(events, &self.wanted) {
                Ok(running) => {
                    running.window.request_redraw();
                    self.running = Some(running);
                }
                Err(wrong) => self.stop(events, Some(wrong)),
            }
        }
    }

    fn window_event(&mut self, events: &ActiveEventLoop, _window: WindowId, event: WindowEvent) {
        match event {
            WindowEvent::CloseRequested => self.stop(events, None),
            WindowEvent::KeyboardInput {
                event:
                    KeyEvent {
                        logical_key: Key::Named(NamedKey::Escape),
                        state: ElementState::Pressed,
                        ..
                    },
                ..
            } => self.stop(events, None),
            WindowEvent::RedrawRequested => {
                let Some(running) = self.running.as_mut() else {
                    return;
                };
                if let Err(wrong) = running.picture() {
                    self.stop(events, Some(wrong));
                } else if self
                    .wanted
                    .pictures
                    .is_some_and(|most| running.made >= most)
                {
                    self.stop(events, None);
                } else {
                    running.window.request_redraw();
                }
            }
            _ => {}
        }
    }
}

fn run() -> Result<(), Error> {
    gpu::keep_others_out();
    let wanted = options()?;
    if wanted.window {
        let events = EventLoop::new()?;
        let mut app = App {
            wanted,
            running: None,
            wrong: None,
        };
        events.run_app(&mut app)?;
        if let Some(wrong) = app.wrong {
            return Err(wrong);
        }
    } else {
        let vulkan = Vulkan::open(&[], wanted.validate)?;
        for card in vulkan.cards()? {
            let (major, minor) = (
                vk::api_version_major(card.version),
                vk::api_version_minor(card.version),
            );
            let bus = card.bus.as_deref().unwrap_or("not on a bus");
            println!(
                "{bus}  {}  Vulkan {major}.{minor}  {}",
                card.name, card.driver
            );
        }
        if !wanted.list {
            vulkan.device(wanted.bus.as_deref(), false)?.close();
        }
    }
    match gpu::complaints() {
        0 => Ok(()),
        many => Err(format!("the validation layers complained {many} times").into()),
    }
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(wrong) => {
            eprintln!("silux_gpu: {wrong}");
            std::process::ExitCode::FAILURE
        }
    }
}
