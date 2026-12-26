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
//! `--test` times the round, once or as many as `--laps` says, with nothing to touch
//! but F3 and Esc. It ends on the guard's desk with what came out, and keeps it for
//! Silux in `--results`: see `trial.rs`. `--leave`, and it ends by itself.
//!
//! F3, or Select on a controller, goes from all the figures in the corner to only the
//! pictures a second and to none. A test begins with all of them, and the rest with
//! none; `--figures all`, `fps` or `none` says another thing. `--flip` presses F3 every
//! second, to see that it holds nothing back.
//!
//! `--ending` opens a prototype of how the round could end, that isn't in it: see
//! `ending.rs`.
//!
//! Without a museum, dragging with the mouse goes round the case and the wheel gets
//! closer; 1 and 2 are the two pictures of reference, the space bar goes back to
//! walking between them and Esc leaves. It ends with an error if the validation
//! layers complain even once.

mod asked;
mod board;
mod bounce;
mod bounds;
mod busy;
mod camera;
mod canvas;
mod cast;
mod debris;
mod draw;
mod ending;
mod flicker;
mod gpu;
mod hour;
mod ink;
mod kept;
mod lamps;
mod levels;
mod memory;
mod mirrors;
mod mishaps;
mod moon;
mod moth;
mod moves;
mod museum;
mod pad;
mod panel;
mod panes;
mod pipeline;
mod rays;
mod scene;
mod screen;
mod sensors;
mod setup;
mod slip;
mod spill;
mod still;
mod teletype;
mod trace;
mod trial;
mod walls;

use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use ash::{khr, vk};
use raw_window_handle::{HasDisplayHandle, HasWindowHandle};
use winit::application::ApplicationHandler;
use winit::event::{
    DeviceEvent, DeviceId, ElementState, KeyEvent, MouseButton, MouseScrollDelta, StartCause,
    WindowEvent,
};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop};
use winit::window::{CursorGrabMode, Fullscreen, Window, WindowId};

use asked::{Asked, Mode};
use camera::{Camera, Steps};
use canvas::Canvas;
use draw::{Drawing, Written};
use gpu::{Error, Gpu, Vulkan};
use hour::Hour;
use kept::Kept;
use levels::Level;
use memory::{Like, Memory};
use museum::{Which, ROOMS};
use pad::Pad;
use panel::{Heading, Now, Patch, Scribe, Shown, Stretches};
use scene::{How, Scene};
use screen::{Next, Screen, AHEAD};
use sensors::Sensors;
use setup::{Others, Tuning};
use trace::Trace;
use trial::{About, Picture, Print, Setup, Stage, Tally, Trial};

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
    /// The round, timed, as many times as `laps`; where to keep what comes out, and
    /// whether to leave as soon as it is over.
    test: bool,
    laps: usize,
    results: Option<PathBuf>,
    leave: bool,
    /// How much of the corner is seen at first, and whether it changes every second.
    figures: Option<Shown>,
    flip: bool,
    /// The prototype of the end, over and over, instead of the round.
    ending: bool,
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
            "--test" => found.test = true,
            "--laps" => found.laps = value()?.parse()?,
            "--results" => found.results = Some(value()?.into()),
            "--leave" => found.leave = true,
            "--figures" => {
                found.figures = Some(match value()?.as_str() {
                    "all" => Shown::All,
                    "fps" => Shown::Pictures,
                    "none" => Shown::Nothing,
                    _ => return Err("--figures is all, fps or none".into()),
                });
            }
            "--flip" => found.flip = true,
            "--ending" => found.ending = true,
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
}

impl Pace {
    /// With `room`, where one is goes after it. Pictures a second, each time there is
    /// something new to say.
    fn count(&mut self, on_card: Option<f32>, room: Option<&str>) -> Option<f32> {
        self.pictures += 1;
        self.on_card += on_card.unwrap_or(0.0);
        let seconds = self.since.elapsed().as_secs_f32();
        if seconds < 0.5 {
            return None;
        }
        let (each, card) = (
            seconds * 1000.0 / self.pictures as f32,
            self.on_card / self.pictures as f32,
        );
        let mut said = format!("{:.0} FPS  {each:.2} ms", 1000.0 / each).replace('.', ",");
        if let Some(room) = room {
            said += &format!("  {room}");
        }
        println!("{said}  ({card:.2} ms on the card)");
        (self.since, self.pictures, self.on_card) = (Instant::now(), 0, 0.0);
        Some(1000.0 / each)
    }
}

/// What a test has besides its sums: where it will be kept, and what it is made with.
struct Tested {
    trial: Trial,
    results: Option<PathBuf>,
    /// The files it is made with, each known by its bytes, and which scene it is.
    prints: [Option<Print>; 3],
    scene: Option<Which>,
    setup: Setup,
    /// What the card had done for other programs before it began, and when that was.
    others: Option<Others>,
    since: Instant,
    /// Once it is over, its files; and whether its picture is still to be made.
    kept: Option<Kept>,
    pending: bool,
}

/// How the last picture was sent: how long nothing was done, for the card to finish one or
/// for the screen to give room for the next, and whether the card had nothing else to do.
#[derive(Clone, Copy, Debug, Default)]
struct Sent {
    waited: f32,
    starved: bool,
}

impl Sent {
    /// What takes less than this hasn't waited, in seconds.
    const AT_ONCE: f32 = 1e-4;
}

/// The corner with the figures. All of it is counted and written whether it is seen or
/// not: F3 only changes which part of a page is shown, so it can't hold a picture back
/// nor change what a test gives.
struct Figures {
    shown: Shown,
    /// Whether it changes by itself every second.
    flips: bool,
    scribe: Scribe,
    /// Whether there is something written yet.
    written: bool,
    tally: Tally,
    trace: Trace,
    pad: Pad,
    /// Seconds since it all began, for the keys to be told only at first.
    age: f32,
}

impl Figures {
    fn new(shown: Shown, flips: bool) -> Self {
        Self {
            shown,
            flips,
            scribe: Scribe::default(),
            written: false,
            tally: Tally::default(),
            trace: Trace::default(),
            pad: Pad::default(),
            age: 0.0,
        }
    }

    fn count(&mut self, since: f32) {
        let before = self.age.floor();
        self.age += since;
        self.tally.count(since);
        if self.tally.is_settled() {
            self.trace.add(since);
        }
        let by_itself = u32::from(self.flips && self.age.floor() > before);
        for _ in 0..self.pad.taken() + by_itself {
            self.shown = self.shown.next();
        }
    }

    /// Which parts of its page go where, and where the curve does, on a picture that high.
    fn placed(&self, high: u32) -> ([Written; 2], [[i32; 2]; 2]) {
        if !self.written {
            return Default::default();
        }
        let places = panel::corner(high);
        let part = |patch: Patch, at, share| Written {
            at,
            from: patch.from,
            size: patch.size,
            share,
        };
        let away = places.away;
        let top = part(self.shown.patch(&places), [away; 2], 1.0);
        // Which keys there are: a few seconds, down in the other corner.
        let eased = |from: f32, to: f32| ((self.age - from) / (to - from)).clamp(0.0, 1.0);
        let share = eased(0.4, 1.0) * (1.0 - eased(6.0, 7.0));
        let low = high as i32 - away - places.keys.size[1];
        let keys = part(places.keys, [away, low], share);
        let curve = match self.shown {
            Shown::All => [places.curve.from.map(|v| v + away), places.curve.size],
            _ => Default::default(),
        };
        ([top, keys], curve)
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
    tested: Option<Tested>,
    sensors: Sensors,
    /// The figures in the corner; how long the card worked on the last picture that is
    /// known of, and what doesn't change: how the test is called, how the round is
    /// shared, and how much of the card's memory is taken, out of how much.
    figures: Figures,
    on_card: Option<f32>,
    sent: Sent,
    /// Of each room in this round of a test, how many pictures and how long they took.
    rooms: [(u32, f32); ROOMS.len()],
    level: Level,
    heading: Heading,
    stretches: Stretches,
    memories: (u64, u64),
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
        let timed = wanted.measure || wanted.test;
        let busy = gpu.card.bus.as_deref().filter(|_| timed);
        let busy = busy.and_then(busy::before);
        if let Some(busy) = busy.filter(|b| *b > busy::TOO_BUSY) {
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
        if (wanted.test || wanted.ending) && rooms.is_none() {
            return Err("--test and --ending need a --museum".into());
        }
        if wanted.test && wanted.ending {
            return Err("the prototype of the end isn't part of a test".into());
        }
        // Read whole before anything is timed.
        let print = |path: Option<&Path>| Print::of(path.filter(|_| wanted.test)?).ok();
        let itself = Path::new("/proc/self/exe");
        let prints = [rooms, Some(path), Some(itself)].map(print);
        let how = How {
            drop: level.quality.drop,
            tested: wanted.test && !wanted.ending,
            ending: wanted.ending,
        };
        let scene = Scene::load(&gpu, &mut memory, path, rooms, how)?;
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
        let mut drawing = Drawing::new(&gpu, &mut memory, &scene, screen.format, how)?;
        // With nothing timed there is nothing to type of each room.
        drawing.went = Default::default();
        let page = panel::corner(size.height).page;
        drawing.hang(&gpu, &mut memory, &scene, page)?;
        let taken = memory.taken_up().iter().map(|(_, size)| size).sum();
        if let Err(wrong) = level.fits(taken) {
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
        };
        // What is measured is always the same way.
        let mut camera = Camera::new(first, last, wanted.museum.is_some() && !wanted.measure);
        camera.sways = !wanted.steady;
        let museum = scene.museum.as_ref();
        let tested = museum.filter(|_| wanted.test).map(|museum| Tested {
            trial: Trial::new(wanted.laps, museum.lasts()),
            results: wanted.results.clone(),
            prints,
            scene: rooms.and_then(Which::of),
            setup: Setup {
                tuning: Tuning::of(gpu.card.bus.as_deref()),
                processor: setup::processor(),
                busy,
                others: None,
            },
            others: Others::now(gpu.card.bus.as_deref()),
            since: Instant::now(),
            kept: None,
            pending: false,
        });
        let heading = Heading {
            level: level.name.to_owned(),
            size: (size.width, size.height),
            rays: level.quality.rays,
            card: gpu.card.name.clone(),
            driver: gpu.card.driver.clone(),
        };
        Ok(Self {
            tested,
            sensors: Sensors::of(gpu.card.bus.as_deref()),
            figures: Figures::new(
                match wanted.figures {
                    Some(shown) => shown,
                    None if wanted.test => Shown::All,
                    // Whoever only wants to see the museum sees nothing else.
                    None => Shown::Nothing,
                },
                wanted.flip,
            ),
            on_card: None,
            sent: Sent::default(),
            rooms: Default::default(),
            level,
            heading,
            stretches: museum.map(|museum| museum.stretches()).unwrap_or_default(),
            memories: (taken, memory::size(&gpu)),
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
        let size = self.screen.size;
        let changed = self.heading.size != (size.width, size.height);
        self.heading.size = (size.width, size.height);
        self.drawing
            .resize(&self.gpu, &mut self.memory, &self.scene, size)?;
        if !changed {
            return Ok(());
        }
        // What is written goes with the size of the picture, too.
        if self.is_over() {
            return self.say();
        }
        self.figures.written = false;
        self.figures.tally.unsettle();
        let page = panel::corner(size.height).page;
        self.drawing
            .hang(&self.gpu, &mut self.memory, &self.scene, page)
    }

    /// Whether there was a test, and what is seen now is what came out.
    fn is_over(&self) -> bool {
        let tested = self.tested.as_ref();
        tested.is_some_and(|tested| tested.trial.is_over())
    }

    /// Whether there is nothing left to do but to look at it.
    fn is_kept(&self) -> bool {
        let tested = self.tested.as_ref();
        tested.is_some_and(|tested| match tested.trial.stage {
            Stage::Over(gone) => gone > 3.0 && !tested.pending,
            _ => false,
        })
    }

    /// The test is over: what came out is kept, printed on the strip of paper and
    /// written beside it.
    fn finish(&mut self) -> Result<(), Error> {
        match self.keep() {
            Ok(kept) => {
                println!("kept in {}", kept.said());
                if let Some(tested) = &mut self.tested {
                    (tested.kept, tested.pending) = (Some(kept), true);
                }
            }
            // That it can't be kept is no reason for not showing it.
            Err(wrong) => println!("the result can't be kept: {wrong}"),
        }
        self.scene.shapes.append(&mut self.scene.slip);
        self.say()
    }

    /// Writes the file of the test. Only of one that got to its end: half of a round is no
    /// result.
    fn keep(&mut self) -> Result<Kept, Error> {
        let tested = self.tested.as_mut().ok_or("there is no test")?;
        let now = Others::now(self.gpu.card.bus.as_deref());
        let gone = tested.since.elapsed().as_secs_f64();
        let both = now.as_ref().zip(tested.others.as_ref());
        tested.setup.others = both.and_then(|(now, before)| now.share_since(before, gone));
        let level = self.level;
        let scene = tested.scene.as_ref();
        let called = scene.map_or("unknown", |scene| &scene.name);
        let folder = tested.results.as_deref();
        let kept = Kept::new(folder, called, level.name, tested.trial.began);
        let [museum, case, engine] = tested.prints;
        let about = About {
            level: level.name,
            size: self.heading.size,
            rays: level.quality.rays,
            samples: level.quality.samples.as_raw(),
            screen: (self.screen.size.width, self.screen.size.height),
            window: self.window.fullscreen().is_none(),
            card: &self.gpu.card.name,
            vendor: self.gpu.card.vendor,
            driver: &self.gpu.card.driver,
            vulkan: (
                vk::api_version_major(self.gpu.card.version),
                vk::api_version_minor(self.gpu.card.version),
            ),
            triangles: self.scene.triangles,
            taken: self.memories.0,
            engine,
            scene,
            files: [museum, case],
            setup: &tested.setup,
        };
        println!("{}", panel::plainly(&tested.trial, &self.heading));
        let kept = kept?;
        let chart = kept.picture_name();
        std::fs::write(&kept.report, trial::report(&tested.trial, &about, chart))?;
        Ok(kept)
    }

    /// Writes what came out, for the next picture to have it.
    fn say(&mut self) -> Result<(), Error> {
        let Some(tested) = &self.tested else {
            return Ok(());
        };
        self.gpu.wait();
        let now = self.made as usize % AHEAD;
        let size = self.heading.size;
        let (page, _) = panel::sheet(size);
        self.drawing
            .hang(&self.gpu, &mut self.memory, &self.scene, page)?;
        let saved = tested.kept.as_ref().map(Kept::said);
        let trial = &tested.trial;
        let came_out = panel::results(
            trial,
            &self.heading,
            &self.stretches,
            saved.as_deref(),
            size,
        );
        self.drawing.write(now, &came_out)?;
        self.drawing.print(now, &panel::paper(trial))
    }

    /// The picture of the end, as it is seen, for whoever made the test.
    fn keep_picture(&mut self, path: &Path) -> Result<(), Error> {
        let (wide, high) = self.heading.size;
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_SRC;
        let like = Like::flat(self.screen.format, wide, high, usage);
        self.gpu.wait();
        let image = self.memory.image(&self.gpu, "the end", like)?;
        let onto = (image.handle, image.view);
        let now = self.made as usize % AHEAD;
        let (gpu, drawing, scene) = (&self.gpu, &mut self.drawing, &self.scene);
        let view = self.camera.view();
        let points = self.memory.read_back(gpu, like, |commands, left| {
            drawing.picture(gpu, commands, now, scene, &view, onto, left)?;
            Ok(image.handle)
        });
        self.memory.forget_image(&self.gpu, image)?;
        // It was one more picture: the next turn is the other's.
        self.made += 1;
        let mut points = points?;
        // As the screen has them, blue may go first.
        let turned = [vk::Format::B8G8R8A8_UNORM, vk::Format::B8G8R8A8_SRGB];
        if turned.contains(&self.screen.format) {
            points
                .as_chunks_mut::<4>()
                .0
                .iter_mut()
                .for_each(|p| p.swap(0, 2));
        }
        points
            .as_chunks_mut::<4>()
            .0
            .iter_mut()
            .for_each(|p| p[3] = 255);
        kept::picture(path, (wide, high), &points)
    }

    /// The test goes on: the last picture took so long. Whether it has just ended.
    fn test(&mut self, since: f32) -> bool {
        let (Some(tested), Some(museum)) = (&mut self.tested, &self.scene.museum) else {
            return false;
        };
        let Some(any) = self.scene.shots.first() else {
            return false;
        };
        let trial = &mut tested.trial;
        let was_over = trial.is_over();
        let picture = Picture {
            took: since.min(1.0),
            card: self.on_card.map(|took| took / 1000.0),
            room: museum.at(trial.moment(), any).1,
            // All of it but what was waited for: getting the last picture ready, sending
            // it, and whatever the system did meanwhile.
            worked: (since - self.sent.waited).max(0.0),
            starved: self.sent.starved,
        };
        if trial.go_on(picture, self.sensors.last(), Hour::now) {
            self.drawing.cut();
            (self.drawing.went, self.rooms) = Default::default();
            if trial.stage == Stage::Going(0, 0.0) {
                // What it took to get ready isn't of the round.
                self.figures.tally = Tally::default();
            }
        }
        if let (Stage::Going(_, gone), Some(room)) = (trial.stage, self.rooms.get_mut(picture.room))
        {
            // For the teletype: each room as it goes, until its line is typed.
            (room.0, room.1) = (room.0 + 1, room.1 + picture.took);
            if !teletype::is_typed(picture.room, gone) {
                self.drawing.went[picture.room] = Some(room.0 as f32 / room.1);
            }
        }
        self.camera.put(match trial.stage {
            Stage::Over(gone) => slip::view(museum, any, gone),
            _ => museum.at(trial.moment(), any).0,
        });
        trial.is_over() && !was_over
    }

    /// What there is to say in the corner, if there is something new.
    fn told(&self, fps: f32, room: usize) -> Now {
        let trial = self.tested.as_ref().map(|tested| &tested.trial);
        let Tally {
            spread,
            least,
            most,
            ..
        } = self.figures.tally.clone();
        Now {
            fps: Some(fps),
            spread,
            least,
            most,
            seen: self.sensors.last(),
            taken: self.memories.0,
            memory: self.memories.1,
            sent: self.drawing.sent(),
            room,
            stage: trial.map(|trial| trial.stage),
            laps: trial.map_or(1, |trial| trial.laps),
            left: trial.map_or(0.0, Trial::left),
            height: self.figures.trace.height(),
        }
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

    /// What this window is open for.
    fn mode(&self) -> Mode {
        match self.tested {
            Some(_) => Mode::Test,
            None => Mode::Visit,
        }
    }

    /// A key that is held down to walk. Any of the first four leaves the guard.
    fn walk(&mut self, which: usize, down: bool) {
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
        self.figures.count(since);
        if self.tested.is_some() {
            if self.focused || self.is_over() {
                let ended = self.test(since);
                if ended {
                    self.finish()?;
                    self.drawing.cut();
                }
            }
        } else if self.focused {
            let museum = self.scene.museum.as_ref();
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
        let since_waiting = Instant::now();
        // SAFETY: the fence is this turn's own.
        unsafe { device.wait_for_fences(&[ahead.done], true, u64::MAX)? };
        let for_the_card = since_waiting.elapsed().as_secs_f32();
        self.sent = Sent {
            waited: for_the_card,
            starved: false,
        };
        let took = if self.made >= AHEAD as u32 {
            self.drawing.took(&self.gpu, now)
        } else {
            None
        };
        self.on_card = took;
        // What came out fades in once the desk is seen; the corner, only if it is wanted.
        let over = self
            .tested
            .as_ref()
            .and_then(|tested| match tested.trial.stage {
                Stage::Over(gone) => Some(gone),
                _ => None,
            });
        (self.drawing.over, self.drawing.curve) = if let Some(gone) = over {
            let share = ((gone - 0.9) / 0.7).clamp(0.0, 1.0);
            let ((wide, high), at) = panel::sheet(self.heading.size);
            let came_out = Written {
                at,
                from: [0; 2],
                size: [wide as i32, high as i32],
                share: share * share * (3.0 - 2.0 * share),
            };
            ([came_out, Written::default()], Default::default())
        } else {
            let high = self.heading.size.1;
            if let Some(page) = self.figures.scribe.done() {
                // One of before the window changed isn't as big.
                if (page.wide, page.high) == panel::corner(high).page {
                    self.drawing.write(now, &page)?;
                    self.figures.written = true;
                }
            }
            match self.lap {
                Some(_) => Default::default(),
                None => self.figures.placed(high),
            }
        };
        self.drawing.trace = self.figures.trace.told();
        let since_waiting = Instant::now();
        let next = self.screen.next(now)?;
        let for_the_screen = since_waiting.elapsed().as_secs_f32();
        self.sent.waited += for_the_screen;
        let image = match next {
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
        let last = &self.ahead[(self.made as usize + AHEAD - 1) % AHEAD];
        // SAFETY: the commands are whole and what they use is alive; and the fence of the
        // last picture is only looked at.
        unsafe {
            device.end_command_buffer(ahead.commands)?;
            // The card has already done all it had, and this is only coming now: unless it
            // was the screen that gave no room for it, it has been waiting for this.
            let idle = self.made > 0 && device.get_fence_status(last.done)?;
            self.sent.starved = idle && for_the_screen < Sent::AT_ONCE;
            device.queue_submit2(self.gpu.queue, &work, ahead.done)?;
        }
        self.made += 1;
        let museum = self.scene.museum.as_ref();
        let room = museum.map(|museum| museum.room(self.camera.view().at));
        let name = room.and_then(|room| ROOMS.get(room));
        if let Some(fps) = self.pace.count(took, name.copied()) {
            if over.is_none() {
                self.figures.tally.went(fps);
                let told = self.told(fps, room.unwrap_or_default());
                self.figures.scribe.ask(told, self.heading.size.1);
            }
        }
        if !self.screen.show(&self.gpu, image)? {
            self.resize()?;
        }
        // Once it is all there, it is kept as it is seen.
        let Some(tested) = self.tested.as_mut().filter(|t| t.pending) else {
            return Ok(());
        };
        if over.is_some_and(|gone| gone > 2.6) {
            tested.pending = false;
            if let Some(path) = tested.kept.as_ref().map(|kept| kept.picture.clone()) {
                if let Err(wrong) = self.keep_picture(&path) {
                    println!("the picture can't be kept: {wrong}");
                }
            }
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
            sensors,
            ..
        } = self;
        sensors.close();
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
        if self
            .running
            .as_ref()
            .is_some_and(|r| r.tested.is_some() && !r.is_over())
        {
            println!("the test is cancelled: nothing of it is kept");
        }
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
                match asked::key(running.mode(), &logical_key.as_ref(), physical_key) {
                    Some(Asked::Walk(which)) => running.walk(which, down),
                    _ if !down => {}
                    None => {}
                    Some(Asked::Leave) => self.stop(events, None),
                    Some(Asked::Figures) => {
                        running.figures.shown = running.figures.shown.next();
                    }
                    Some(Asked::Round) => {
                        running.camera.walk(running.scene.museum.is_some());
                        running.drawing.cut();
                        running.hold_mouse(false);
                    }
                    // Some get dizzy: the steps aren't felt, walking free.
                    Some(Asked::Sways) => {
                        running.camera.sways = !running.camera.sways;
                    }
                    Some(Asked::Stand(other)) => {
                        running.camera.stand(other);
                        running.drawing.cut();
                        running.hold_mouse(false);
                    }
                }
            }
            WindowEvent::MouseInput { .. }
            | WindowEvent::CursorMoved { .. }
            | WindowEvent::MouseWheel { .. }
                if !asked::mouse(running.mode()) => {}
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
                running.figures.tally.unsettle();
                (running.dragging, running.down) = (false, [false; 5]);
                running.hold_mouse(focused && running.camera.is_free());
                println!(
                    "the window {} the focus",
                    if focused { "has" } else { "lost" }
                );
                if focused {
                    events.set_control_flow(ControlFlow::Wait);
                    running.window.request_redraw();
                } else if running.lap.as_ref().is_some_and(|lap| !lap.over())
                    || (running.tested.as_mut()).is_some_and(|tested| tested.trial.is_spoilt())
                {
                    let why = "this measure doesn't count: another window took the focus";
                    self.stop(events, Some(why.into()));
                }
            }
            WindowEvent::RedrawRequested => {
                let lap = running.lap.as_ref().is_some_and(Lap::over);
                if let Err(wrong) = running.picture() {
                    self.stop(events, Some(wrong));
                } else if lap
                    || (self.wanted.leave && running.is_kept())
                    || self
                        .wanted
                        .pictures
                        .is_some_and(|most| running.made >= most)
                {
                    if let Some((usual, slowest)) = running.lap.as_ref().and_then(Lap::result) {
                        println!("{usual:.1} FPS, and {slowest:.1} in the slowest hundredth");
                    }
                    self.stop(events, None);
                } else if running.focused && running.is_over() {
                    // There is nothing to time any more: as many as one can see.
                    let next = Instant::now() + Duration::from_millis(12);
                    events.set_control_flow(ControlFlow::WaitUntil(next));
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
            let looks = asked::mouse(running.mode()) && running.camera.is_free();
            if running.focused && looks {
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
            ending: wanted.ending,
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
