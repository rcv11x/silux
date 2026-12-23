//! Silux's graphics test: a night round of a computer museum. For now, the
//! engine by itself, with the first display case in a window of its own.
//!
//!     cargo run --release -- --case ../../../museo/motor/case.bin
//!     cargo run --release -- --case case.bin --window --pictures 600 --validate
//!     cargo run --release -- --case case.bin --out a.png --share 0
//!     cargo run --release -- --list
//!
//! Dragging with the mouse goes round it and the wheel gets closer; 1 and 2 are
//! the two pictures of reference, the space bar goes back to walking between
//! them and Esc leaves. It ends with an error if the validation layers complain
//! even once.

mod camera;
mod draw;
mod gpu;
mod memory;
mod scene;
mod screen;
mod still;

use std::path::PathBuf;
use std::time::Instant;

use ash::{khr, vk};
use raw_window_handle::{HasDisplayHandle, HasWindowHandle};
use winit::application::ApplicationHandler;
use winit::event::{ElementState, KeyEvent, MouseButton, MouseScrollDelta, WindowEvent};
use winit::event_loop::{ActiveEventLoop, EventLoop};
use winit::keyboard::{Key, NamedKey};
use winit::window::{Fullscreen, Window, WindowId};

use camera::Camera;
use draw::Drawing;
use gpu::{Error, Gpu, Vulkan};
use memory::Memory;
use scene::Scene;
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
    case: Option<PathBuf>,
    /// Where to leave one picture, instead of opening a window.
    out: Option<PathBuf>,
    share: f32,
    size: Option<(u32, u32)>,
    window: bool,
    validate: bool,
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
            "--case" => found.case = Some(value()?.into()),
            "--out" => found.out = Some(value()?.into()),
            "--share" => found.share = value()?.parse()?,
            "--size" => {
                let both = value()?;
                let (wide, high) = both.split_once('x').ok_or("--size is like 2560x1440")?;
                found.size = Some((wide.parse()?, high.parse()?));
            }
            "--window" => found.window = true,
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

/// How fast it goes, read twice a second: faster than that can't be read.
struct Pace {
    since: Instant,
    pictures: u32,
    on_card: f32,
    shown: String,
}

impl Pace {
    fn count(&mut self, on_card: Option<f32>) {
        self.pictures += 1;
        self.on_card += on_card.unwrap_or(0.0);
        let seconds = self.since.elapsed().as_secs_f32();
        if seconds >= 0.5 {
            let (each, card) = (
                seconds * 1000.0 / self.pictures as f32,
                self.on_card / self.pictures as f32,
            );
            self.shown = format!("{:.0} FPS  {each:.2} ms", 1000.0 / each).replace('.', ",");
            println!("{}  ({card:.2} ms on the card)", self.shown);
            (self.since, self.pictures, self.on_card) = (Instant::now(), 0, 0.0);
        }
    }
}

struct Running {
    window: Window,
    gpu: Gpu,
    memory: Memory,
    scene: Scene,
    drawing: Drawing,
    screen: Screen,
    ahead: Vec<Ahead>,
    camera: Camera,
    pace: Pace,
    last: Instant,
    made: u32,
    dragging: bool,
    mouse: Option<(f64, f64)>,
}

impl Running {
    fn new(events: &ActiveEventLoop, wanted: &Options) -> Result<Self, Error> {
        let mut about = Window::default_attributes()
            .with_title("Silux")
            .with_inner_size(winit::dpi::PhysicalSize::new(1600, 900));
        if !wanted.window {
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
        let mut memory = Memory::new(&gpu)?;
        let began = Instant::now();
        let path = wanted
            .case
            .as_deref()
            .ok_or("--case says which display case to show")?;
        let scene = Scene::load(&gpu, &mut memory, path)?;
        println!(
            "{} triangles, loaded in {:.1?}",
            scene.triangles,
            began.elapsed()
        );
        let drawing = Drawing::new(&gpu, &mut memory, &scene, screen.format, screen.size)?;
        let ahead = (0..AHEAD)
            .map(|_| Ahead::new(&gpu))
            .collect::<Result<_, _>>()?;
        let (first, last) = match scene.shots[..] {
            [first, last, ..] => (first, last),
            _ => return Err("the display case has no pictures to go between".into()),
        };
        let pace = Pace {
            since: Instant::now(),
            pictures: 0,
            on_card: 0.0,
            shown: String::new(),
        };
        Ok(Self {
            window,
            gpu,
            memory,
            scene,
            drawing,
            screen,
            ahead,
            camera: Camera::new(first, last),
            pace,
            last: Instant::now(),
            made: 0,
            dragging: false,
            mouse: None,
        })
    }

    fn resize(&mut self) -> Result<(), Error> {
        let size = self.window.inner_size();
        let size = vk::Extent2D {
            width: size.width,
            height: size.height,
        };
        self.screen.resize(&self.gpu, size)?;
        self.drawing
            .resize(&self.gpu, &mut self.memory, &self.scene, self.screen.size)
    }

    fn picture(&mut self) -> Result<(), Error> {
        self.camera
            .go_on(self.last.elapsed().as_secs_f32().min(0.1));
        self.last = Instant::now();
        let now = self.made as usize % AHEAD;
        let ahead = &self.ahead[now];
        let device = &self.gpu.device;
        // SAFETY: the fence is this turn's own.
        unsafe { device.wait_for_fences(&[ahead.done], true, u64::MAX)? };
        let took = if self.made >= AHEAD as u32 {
            self.drawing.took(&self.gpu, now)
        } else {
            None
        };
        let Some(image) = self.screen.next(now)? else {
            return self.resize();
        };
        let which = image as usize;
        let target = (self.screen.images[which], self.screen.views[which]);
        // SAFETY: what the card may still be using was waited for just above.
        unsafe {
            device.reset_fences(&[ahead.done])?;
            device.reset_command_pool(ahead.pool, vk::CommandPoolResetFlags::empty())?;
            let once = vk::CommandBufferBeginInfo::default()
                .flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT);
            device.begin_command_buffer(ahead.commands, &once)?;
        }
        self.drawing.picture(
            &self.gpu,
            ahead.commands,
            now,
            &self.scene,
            &self.camera.view(),
            target,
            vk::ImageLayout::PRESENT_SRC_KHR,
            &self.pace.shown,
        )?;
        let colour = vk::PipelineStageFlags2::COLOR_ATTACHMENT_OUTPUT;
        let commands = [vk::CommandBufferSubmitInfo::default().command_buffer(ahead.commands)];
        let free = [vk::SemaphoreSubmitInfo::default()
            .semaphore(self.screen.free[now])
            .stage_mask(colour)];
        let ready = [vk::SemaphoreSubmitInfo::default()
            .semaphore(self.screen.ready[which])
            .stage_mask(colour)];
        let work = [vk::SubmitInfo2::default()
            .command_buffer_infos(&commands)
            .wait_semaphore_infos(&free)
            .signal_semaphore_infos(&ready)];
        // SAFETY: the commands are whole and what they use is alive.
        unsafe {
            device.end_command_buffer(ahead.commands)?;
            device.queue_submit2(self.gpu.queue, &work, ahead.done)?;
        }
        self.made += 1;
        self.pace.count(took);
        if !self.screen.show(&self.gpu, image)? {
            self.resize()?;
        }
        Ok(())
    }

    fn close(self) -> Result<(), Error> {
        let Self {
            window,
            gpu,
            mut memory,
            scene,
            drawing,
            screen,
            ahead,
            ..
        } = self;
        gpu.wait();
        for each in ahead {
            each.close(&gpu);
        }
        drawing.close(&gpu, &mut memory)?;
        scene.close(&gpu, &mut memory)?;
        memory.close(&gpu);
        screen.close(&gpu);
        gpu.close();
        drop(window);
        Ok(())
    }
}

struct App {
    wanted: Options,
    running: Option<Running>,
    wrong: Option<Error>,
}

impl App {
    fn stop(&mut self, events: &ActiveEventLoop, wrong: Option<Error>) {
        let closing = self
            .running
            .take()
            .and_then(|running| running.close().err());
        self.wrong = self.wrong.take().or(wrong).or(closing);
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
        let Some(running) = self.running.as_mut() else {
            return;
        };
        match event {
            WindowEvent::CloseRequested => self.stop(events, None),
            WindowEvent::KeyboardInput {
                event:
                    KeyEvent {
                        logical_key,
                        state: ElementState::Pressed,
                        ..
                    },
                ..
            } => match logical_key.as_ref() {
                Key::Named(NamedKey::Escape) => self.stop(events, None),
                Key::Named(NamedKey::Space) => running.camera.walk(),
                Key::Character("1") => running.camera.stand(false),
                Key::Character("2") => running.camera.stand(true),
                _ => {}
            },
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left,
                ..
            } => {
                running.dragging = state == ElementState::Pressed;
            }
            WindowEvent::CursorMoved { position, .. } => {
                if let (true, Some((x, y))) = (running.dragging, running.mouse) {
                    running
                        .camera
                        .turn((position.x - x) as f32, (position.y - y) as f32);
                }
                running.mouse = Some((position.x, position.y));
            }
            WindowEvent::MouseWheel { delta, .. } => running.camera.nearer(match delta {
                MouseScrollDelta::LineDelta(_, lines) => lines,
                MouseScrollDelta::PixelDelta(moved) => moved.y as f32 / 60.0,
            }),
            WindowEvent::RedrawRequested => {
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
    if let (Some(case), Some(out)) = (&wanted.case, &wanted.out) {
        still::make(&still::Wanted {
            case,
            out,
            share: wanted.share,
            size: wanted.size.unwrap_or((2560, 1440)),
            bus: wanted.bus.as_deref(),
            validate: wanted.validate,
        })?;
    } else if wanted.case.is_some() {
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
    } else if wanted.list {
        for card in Vulkan::open(&[], wanted.validate)?.cards()? {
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
    } else {
        return Err(
            "--case says which display case to show, and --list which cards there are".into(),
        );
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
