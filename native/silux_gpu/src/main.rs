//! Silux's graphics test: a night round of a computer museum. For now, the
//! engine by itself, with the first display case in a window of its own.
//!
//!     cargo run --release -- --case ../../../museo/motor/case.bin
//!     cargo run --release -- --case case.bin --window --pictures 600 --validate
//!     cargo run --release -- --case case.bin --out a.png --share 0
//!     cargo run --release -- --list
//!
//! With `--museum` and its file, all the museum is round it, and it starts with
//! the guard's round. W, A, S and D leave the guard and go wherever one wants,
//! with the mouse to look and Shift to hurry; the space bar goes back to the
//! round, from its start. B, or `--steady`, and the steps aren't felt.
//!
//! `--level` says how much to ask of the card: `light`, `normal`, `normal-rays`,
//! `extreme` or `custom`, which takes the `--size` one wants and `--rays`. Each
//! draws as many points as it says, whatever the screen has. Without it, it is
//! `custom` at the window's size. `custom-light` is the same with the quality of
//! `light`, for small cards. `--weigh` says what takes up its memory.
//!
//! Without it, dragging with the mouse goes round the case and the wheel gets
//! closer; 1 and 2 are the two pictures of reference, the space bar goes back to
//! walking between them and Esc leaves. It ends with an error if the validation
//! layers complain even once.

mod bounce;
mod bounds;
mod busy;
mod camera;
mod canvas;
mod cast;
mod draw;
mod flicker;
mod gpu;
mod lamps;
mod levels;
mod memory;
mod mirrors;
mod moon;
mod moves;
mod museum;
mod panes;
mod pipeline;
mod rays;
mod scene;
mod screen;
mod still;

use std::path::PathBuf;
use std::time::{Duration, Instant};

use ash::{khr, vk};
use raw_window_handle::{HasDisplayHandle, HasWindowHandle};
use winit::application::ApplicationHandler;
use winit::event::{
    DeviceEvent, DeviceId, ElementState, KeyEvent, MouseButton, MouseScrollDelta, StartCause,
    WindowEvent,
};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop};
use winit::keyboard::{Key, KeyCode, NamedKey, PhysicalKey};
use winit::window::{CursorGrabMode, Fullscreen, Window, WindowId};

use camera::{Camera, Steps};
use canvas::Canvas;
use draw::Drawing;
use gpu::{Error, Gpu, Vulkan};
use levels::Level;
use memory::Memory;
use museum::ROOMS;
use scene::Scene;
use screen::{Next, Screen, AHEAD};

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
    /// What there is round it.
    museum: Option<PathBuf>,
    /// Where to leave one picture, instead of opening a window.
    out: Option<PathBuf>,
    views: Option<PathBuf>,
    share: f32,
    pace: f32,
    again: usize,
    drift: f32,
    /// A moment of the round, in seconds, for a picture of it.
    moment: Option<f32>,
    /// From when to when of the round, and how many pictures a second: all of
    /// them one after another, to time them and, with `out`, to keep them.
    round: Option<still::Round>,
    /// What flickers in those pictures, each beside what it looks like drawn that
    /// many times; or, instead, what gets lighter or darker at once.
    truth: Option<usize>,
    held: bool,
    jumps: bool,
    /// Where to write what each step of each picture takes.
    times: Option<PathBuf>,
    size: Option<(u32, u32)>,
    /// How much to ask of the card, by its name.
    level: Option<String>,
    rays: bool,
    weigh: bool,
    window: bool,
    /// Walking free, the steps don't move the head. The B key changes it.
    steady: bool,
    /// Goes there and back once, says how fast and ends.
    measure: bool,
    validate: bool,
    pictures: Option<u32>,
    bus: Option<String>,
}

impl Options {
    fn level(&self) -> Result<Level, Error> {
        let name = self.level.as_deref().unwrap_or("custom");
        Ok(levels::chosen(name, self.size, self.rays)?)
    }
}

fn options() -> Result<Options, Error> {
    let mut found = Options::default();
    let mut words = std::env::args().skip(1);
    while let Some(word) = words.next() {
        let mut value = || words.next().ok_or(format!("{word} needs a value"));
        match word.as_str() {
            "--list" => found.list = true,
            "--case" => found.case = Some(value()?.into()),
            "--museum" => found.museum = Some(value()?.into()),
            "--out" => found.out = Some(value()?.into()),
            "--share" => found.share = value()?.parse()?,
            "--pace" => found.pace = value()?.parse()?,
            "--size" => {
                let both = value()?;
                let (wide, high) = both.split_once('x').ok_or("--size is like 2560x1440")?;
                found.size = Some((wide.parse()?, high.parse()?));
            }
            "--views" => found.views = Some(value()?.into()),
            "--again" => found.again = value()?.parse()?,
            "--drift" => found.drift = value()?.parse()?,
            "--moment" => found.moment = Some(value()?.parse()?),
            "--round" => {
                let all = value()?;
                let numbers = all.split(':').map(str::parse);
                let numbers = numbers.collect::<Result<Vec<f32>, _>>()?;
                let [from, to, rate] = numbers[..] else {
                    return Err("--round is like 0:120:60, from, to and pictures a second".into());
                };
                found.round = Some(still::Round { from, to, rate });
            }
            "--truth" => found.truth = Some(value()?.parse::<usize>()?.max(1)),
            "--held" => found.held = true,
            "--jumps" => found.jumps = true,
            "--times" => found.times = Some(value()?.into()),
            "--level" => found.level = Some(value()?),
            "--rays" => found.rays = true,
            "--weigh" => found.weigh = true,
            "--window" => found.window = true,
            "--steady" => found.steady = true,
            "--measure" => found.measure = true,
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

/// Going once from the first picture to the second and back, timed: what a test
/// will do with a room.
#[derive(Default)]
struct Lap {
    seconds: f32,
    /// Seconds that each picture took, once it has warmed up.
    each: Vec<f32>,
}

impl Lap {
    const WARMING: f32 = 3.0;

    fn count(&mut self, seconds: f32) {
        self.seconds += seconds;
        if self.seconds > Self::WARMING {
            self.each.push(seconds);
        }
    }

    fn over(&self) -> bool {
        self.seconds >= Self::WARMING + camera::LAP
    }

    /// Pictures a second, and those of the slowest hundredth.
    fn result(&self) -> Option<(f32, f32)> {
        let mut each = self.each.clone();
        each.sort_by(f32::total_cmp);
        let slowest = each.get(each.len() * 99 / 100)?;
        Some((each.len() as f32 / each.iter().sum::<f32>(), 1.0 / slowest))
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
    /// With `room`, where one is goes after it.
    fn count(&mut self, on_card: Option<f32>, room: Option<&str>) {
        self.pictures += 1;
        self.on_card += on_card.unwrap_or(0.0);
        let seconds = self.since.elapsed().as_secs_f32();
        if seconds >= 0.5 {
            let (each, card) = (
                seconds * 1000.0 / self.pictures as f32,
                self.on_card / self.pictures as f32,
            );
            self.shown = format!("{:.0} FPS  {each:.2} ms", 1000.0 / each).replace('.', ",");
            if let Some(room) = room {
                self.shown += &format!("  {room}");
            }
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
    /// Where it is drawn, when it isn't the screen itself.
    canvas: Option<Canvas>,
    ahead: Vec<Ahead>,
    camera: Camera,
    pace: Pace,
    last: Instant,
    made: u32,
    dragging: bool,
    mouse: Option<(f64, f64)>,
    /// Which of W, S, A and D are down, and Shift.
    down: [bool; 5],
    /// Whether it has the keyboard: without it, it stands still and leaves the
    /// card to whatever one has gone to.
    focused: bool,
    lap: Option<Lap>,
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
        let level = wanted.level()?;
        let gpu = vulkan.device(wanted.bus.as_deref(), true, level.quality.rays)?;
        // Before it has anything of ours to do.
        let busy = gpu.card.bus.as_deref().filter(|_| wanted.measure);
        if let Some(busy) = busy.and_then(busy::before).filter(|b| *b > busy::TOO_BUSY) {
            println!(
                "Another program is already using this graphics card: it is {busy} % busy. \
                 Close it for the figure to be the card's own."
            );
        }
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
        let rooms = wanted.museum.as_deref();
        let scene = Scene::load(&gpu, &mut memory, path, rooms, level.quality.drop)?;
        println!(
            "{} triangles, loaded in {:.1?}",
            scene.triangles,
            began.elapsed()
        );
        // As big as the level says, and only then as big as the screen.
        let canvas = match level.size {
            (0, 0) => None,
            (width, height) => {
                let size = vk::Extent2D { width, height };
                println!("{}: drawn at {width}x{height}", level.name);
                Some(Canvas::new(&gpu, &mut memory, screen.format, size)?)
            }
        };
        let size = canvas.as_ref().map_or(screen.size, |canvas| canvas.size);
        let how = (size, level.quality);
        let drawing = Drawing::new(&gpu, &mut memory, &scene, screen.format, how)?;
        if let Err(wrong) = level.fits(memory.taken_up().iter().map(|(_, size)| size).sum()) {
            println!("{wrong}");
        }
        if wanted.weigh {
            still::weigh(&memory);
        }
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
        // What is measured is always the same way.
        let mut camera = Camera::new(first, last, wanted.museum.is_some() && !wanted.measure);
        camera.sways = !wanted.steady;
        Ok(Self {
            window,
            gpu,
            memory,
            scene,
            drawing,
            screen,
            canvas,
            ahead,
            camera,
            pace,
            last: Instant::now(),
            made: 0,
            dragging: false,
            mouse: None,
            down: [false; 5],
            focused: true,
            lap: wanted.measure.then(Lap::default),
        })
    }

    fn resize(&mut self) -> Result<(), Error> {
        let size = self.window.inner_size();
        let size = vk::Extent2D {
            width: size.width,
            height: size.height,
        };
        self.screen.resize(&self.gpu, size)?;
        if self.canvas.is_some() {
            return Ok(());
        }
        self.drawing
            .resize(&self.gpu, &mut self.memory, &self.scene, self.screen.size)
    }

    fn steps(&self) -> Steps {
        let [ahead, back, left, right, hurry] = self.down;
        let way = |one: bool, other: bool| f32::from(u8::from(one)) - f32::from(u8::from(other));
        Steps {
            ahead: way(ahead, back),
            aside: way(right, left),
            hurry,
        }
    }

    /// A key that is held down to walk. Any of the four leaves the guard.
    fn key(&mut self, key: PhysicalKey, down: bool) {
        let which = match key {
            PhysicalKey::Code(KeyCode::KeyW | KeyCode::ArrowUp) => 0,
            PhysicalKey::Code(KeyCode::KeyS | KeyCode::ArrowDown) => 1,
            PhysicalKey::Code(KeyCode::KeyA | KeyCode::ArrowLeft) => 2,
            PhysicalKey::Code(KeyCode::KeyD | KeyCode::ArrowRight) => 3,
            PhysicalKey::Code(KeyCode::ShiftLeft | KeyCode::ShiftRight) => 4,
            _ => return,
        };
        self.down[which] = down;
        let museum = self.scene.museum.is_some() && self.lap.is_none();
        if down && which < 4 && museum && !self.camera.is_free() {
            self.camera.leave();
            self.drawing.cut();
            self.hold_mouse(true);
        }
    }

    /// Walking free the mouse only looks round: it has no arrow, and it doesn't
    /// leave the window.
    fn hold_mouse(&self, held: bool) {
        let window = &self.window;
        if held {
            let locked = window.set_cursor_grab(CursorGrabMode::Locked);
            if let Err(wrong) = locked.or_else(|_| window.set_cursor_grab(CursorGrabMode::Confined))
            {
                println!("the mouse can't be held: {wrong}");
            }
        } else if let Err(wrong) = window.set_cursor_grab(CursorGrabMode::None) {
            println!("the mouse can't be let go: {wrong}");
        }
        window.set_cursor_visible(!held);
    }

    fn picture(&mut self) -> Result<(), Error> {
        let since = self.last.elapsed().as_secs_f32();
        self.last = Instant::now();
        let museum = self.scene.museum.as_ref();
        if self.focused {
            let steps = self.steps();
            if self.camera.go_on(since.min(0.1), museum, steps) {
                self.drawing.cut();
            }
            if let Some(lap) = &mut self.lap {
                lap.count(since);
            }
        }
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
        let image = match self.screen.next(now)? {
            Next::Image(image) => image,
            Next::Changed => return self.resize(),
            Next::NotYet => return Ok(()),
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
        let (onto, left) = match &self.canvas {
            Some(canvas) => (
                (canvas.image.handle, canvas.image.view),
                vk::ImageLayout::TRANSFER_SRC_OPTIMAL,
            ),
            None => (target, vk::ImageLayout::PRESENT_SRC_KHR),
        };
        self.drawing.picture(
            &self.gpu,
            ahead.commands,
            now,
            &self.scene,
            &self.camera.view(),
            onto,
            left,
            &self.pace.shown,
        )?;
        if let Some(canvas) = &self.canvas {
            canvas.show(&self.gpu, ahead.commands, target.0, self.screen.size);
        }
        let colour = vk::PipelineStageFlags2::COLOR_ATTACHMENT_OUTPUT
            | vk::PipelineStageFlags2::ALL_TRANSFER;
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
        let room = museum.and_then(|museum| ROOMS.get(museum.room(self.camera.view().at)));
        self.pace.count(took, room.copied());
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
            canvas,
            ahead,
            ..
        } = self;
        gpu.wait();
        for each in ahead {
            each.close(&gpu);
        }
        drawing.close(&gpu, &mut memory)?;
        if let Some(canvas) = canvas {
            canvas.close(&gpu, &mut memory)?;
        }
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
                        physical_key,
                        state,
                        repeat: false,
                        ..
                    },
                ..
            } => {
                let down = state == ElementState::Pressed;
                running.key(physical_key, down);
                match logical_key.as_ref() {
                    _ if !down => {}
                    Key::Named(NamedKey::Escape) => self.stop(events, None),
                    Key::Named(NamedKey::Space) => {
                        running.camera.walk(running.scene.museum.is_some());
                        running.drawing.cut();
                        running.hold_mouse(false);
                    }
                    // Some get dizzy: the steps aren't felt, walking free.
                    Key::Character("b" | "B") => {
                        running.camera.sways = !running.camera.sways;
                    }
                    Key::Character(which @ ("1" | "2")) => {
                        running.camera.stand(which == "2");
                        running.drawing.cut();
                        running.hold_mouse(false);
                    }
                    _ => {}
                }
            }
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left,
                ..
            } => {
                running.dragging = state == ElementState::Pressed;
            }
            WindowEvent::CursorMoved { position, .. } => {
                let drags = running.dragging && !running.camera.is_free();
                if let (true, Some((x, y))) = (drags, running.mouse) {
                    running
                        .camera
                        .turn((position.x - x) as f32, (position.y - y) as f32);
                }
                running.mouse = Some((position.x, position.y));
            }
            WindowEvent::MouseWheel { .. } if running.camera.is_free() => {}
            WindowEvent::MouseWheel { delta, .. } => running.camera.nearer(match delta {
                MouseScrollDelta::LineDelta(_, lines) => lines,
                MouseScrollDelta::PixelDelta(moved) => moved.y as f32 / 60.0,
            }),
            WindowEvent::Focused(focused) => {
                running.focused = focused;
                (running.dragging, running.down) = (false, [false; 5]);
                running.hold_mouse(focused && running.camera.is_free());
                println!(
                    "the window {} the focus",
                    if focused { "has" } else { "lost" }
                );
                if focused {
                    events.set_control_flow(ControlFlow::Wait);
                    running.window.request_redraw();
                } else if running.lap.as_ref().is_some_and(|lap| !lap.over()) {
                    // Half of its pictures would be of something else.
                    let why = "this measure doesn't count: another window took the focus";
                    self.stop(events, Some(why.into()));
                }
            }
            WindowEvent::RedrawRequested => {
                let lap = running.lap.as_ref().is_some_and(Lap::over);
                if let Err(wrong) = running.picture() {
                    self.stop(events, Some(wrong));
                } else if lap
                    || self
                        .wanted
                        .pictures
                        .is_some_and(|most| running.made >= most)
                {
                    if let Some((usual, slowest)) = running.lap.as_ref().and_then(Lap::result) {
                        println!("{usual:.1} FPS, and {slowest:.1} in the slowest hundredth");
                    }
                    self.stop(events, None);
                } else if running.focused {
                    running.window.request_redraw();
                } else {
                    // Now and then, for whoever still sees it beside the rest.
                    let next = Instant::now() + Duration::from_millis(250);
                    events.set_control_flow(ControlFlow::WaitUntil(next));
                }
            }
            _ => {}
        }
    }

    fn device_event(&mut self, _events: &ActiveEventLoop, _which: DeviceId, event: DeviceEvent) {
        if let (Some(running), DeviceEvent::MouseMotion { delta: (x, y) }) =
            (self.running.as_mut(), event)
        {
            if running.focused && running.camera.is_free() {
                running.camera.look(x as f32, y as f32);
            }
        }
    }

    fn new_events(&mut self, _events: &ActiveEventLoop, why: StartCause) {
        if let (StartCause::ResumeTimeReached { .. }, Some(running)) = (why, &self.running) {
            running.window.request_redraw();
        }
    }
}

fn run() -> Result<(), Error> {
    gpu::keep_others_out();
    let wanted = options()?;
    let apart = wanted.out.is_some() || wanted.round.is_some();
    if let (Some(case), true) = (&wanted.case, apart) {
        let level = wanted.level()?;
        let size = Some(level.size).filter(|size| *size != (0, 0));
        still::make(&still::Wanted {
            case,
            museum: wanted.museum.as_deref(),
            out: wanted.out.as_deref(),
            moment: wanted.moment,
            round: wanted.round,
            truth: wanted.truth,
            held: wanted.held,
            jumps: wanted.jumps,
            times: wanted.times.as_deref(),
            views: wanted.views.as_deref(),
            share: wanted.share,
            pace: wanted.pace,
            again: wanted.again,
            drift: wanted.drift,
            size: size.unwrap_or((2560, 1440)),
            quality: level.quality,
            weigh: wanted.weigh,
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
