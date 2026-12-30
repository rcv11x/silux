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
//! round, from its start. B, or `--steady`, and the steps aren't felt. The wheel or
//! the right button get nearer, C crouches, Q goes on tiptoe, F puts the torch out, E
//! reads the card in front, H hides all that is written, P keeps a photo and F1 says
//! all this; a controller does the same: see `asked.rs`.
//!
//! `--level` says how much to ask of the card: `light`, `normal`, `normal-rays`,
//! `extreme` or `custom`, which takes the `--size` one wants and `--rays`. Each
//! draws as many points as it says, whatever the screen has. Without it, it is
//! `custom` at the window's size. `custom-light` is the same with the quality of
//! `light`, for small cards. `--weigh` says what takes up its memory. `--plain`, with `--out`
//! or `--round`, leaves out what things are made of seen from near, to know what it costs;
//! and `--without` some of what rays do, by their names in `levels.rs`.
//!
//! `--test` times the round, once or as many as `--laps` says, with nothing to touch
//! but F3 and Esc. It ends on the guard's desk with what came out, and keeps it for
//! Silux in `--results`: see `trial.rs`. `--leave`, and it ends by itself. With `--views` and
//! a way of its own (`tour.rs`) it times that one instead, with the rooms it goes by.
//!
//! F3, or Select on a controller, goes from the simple figures in the corner to all of them
//! and to none; `--figures simple`, `all` or `none` says with which it begins. `--flip`
//! presses F3 every second, to see that it holds nothing back. `--seen FILE`, with
//! `--pictures`, keeps the last thing that was seen, with all that is written over it, and
//! `--moment` begins the round there.
//!
//! `--ending` opens a prototype of how the round could end, that isn't in it: see
//! `ending.rs`.
//!
//! Without a museum, dragging with the mouse goes round the case and the wheel gets
//! closer; 1 and 2 are the two pictures of reference, the space bar goes back to
//! walking between them and Esc leaves. It ends with an error if the validation
//! layers complain even once.

mod advice;
mod afar;
mod apart;
mod asked;
mod backdrop;
mod badge;
mod blocks;
mod board;
mod bounce;
mod bounds;
mod busy;
mod camera;
mod canvas;
mod cast;
mod corner;
mod crack;
mod debris;
mod draw;
mod ending;
mod flicker;
mod floors;
mod gait;
mod gpu;
mod guard;
mod hour;
mod ink;
mod kept;
mod lamps;
mod levels;
mod memory;
mod menu;
mod mirrors;
mod mishaps;
mod moon;
mod moth;
mod moves;
mod museum;
mod pad;
mod panel;
mod panes;
mod parts;
mod pilots;
mod pipeline;
mod rays;
mod scene;
mod screen;
mod sensors;
mod setup;
mod shatter;
mod slip;
mod spill;
mod still;
mod teletype;
mod tour;
mod trace;
mod trial;
mod visit;
mod walls;
mod worked;

use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use ash::{khr, vk};
use glam::Vec4;
use raw_window_handle::{HasDisplayHandle, HasWindowHandle};
use winit::application::ApplicationHandler;
use winit::event::{
    DeviceEvent, DeviceId, ElementState, KeyEvent, MouseButton, MouseScrollDelta, StartCause,
    WindowEvent,
};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop, EventLoopProxy};
use winit::keyboard::{Key, NamedKey};
use winit::window::{CursorGrabMode, Fullscreen, Window, WindowId};

use apart::Apart;
use asked::{Asked, Mode};
use camera::{Camera, Steps};
use canvas::Canvas;
use corner::{corner, Keys, Note, Now, Patch, Scribe, Shown};
use draw::{Drawing, Written};
use gpu::{Error, Gpu, Vulkan};
use hour::Hour;
use kept::Kept;
use levels::{Level, Quality};
use memory::{Like, Memory};
use museum::{Museum, Stretches, Which, ROOMS};
use pad::Pad;
use panel::Heading;
use scene::{How, Scene};
use screen::{Next, Screen, AHEAD};
use sensors::Sensors;
use setup::{Others, Tuning};
use tour::Tour;
use trace::Trace;
use trial::{About, Picture, Print, Setup, Stage, Tally, Trial};
use worked::Worked;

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
    /// Several, from where a file says, as whoever walks free sees them; and without the
    /// torch.
    views: Option<PathBuf>,
    unlit: bool,
    /// Without what things are made of, seen from near; and without some of what rays do.
    plain: bool,
    without: String,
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
    /// Walking free from the beginning, and not after the guard until one takes a step.
    free: bool,
    /// The round, timed, as many times as `laps`; where to keep what comes out, and
    /// whether to leave as soon as it is over.
    test: bool,
    laps: usize,
    results: Option<PathBuf>,
    leave: bool,
    /// How much of the corner is seen at first, and whether it changes every second.
    figures: Option<Shown>,
    flip: bool,
    /// Where to keep what is seen in the window as it is left, with all that is written
    /// over it.
    seen: Option<PathBuf>,
    /// The prototype of the end, over and over, instead of the round.
    ending: bool,
    /// Goes there and back once, says how fast and ends.
    measure: bool,
    validate: bool,
    pictures: Option<u32>,
    bus: Option<String>,
    /// What there is to choose, with the museum in that folder; and the same, to a file, with
    /// what is told there of the cards.
    menu: Option<PathBuf>,
    menu_told: Option<PathBuf>,
    /// What there is to tell of each card; and how fast one draws the first display case.
    about: bool,
    gauge: bool,
    /// Where to leave all the places one can walk to.
    reached: Option<PathBuf>,
    /// What comes out of a test goes in a few lines and a picture, for whoever made it to send
    /// them if they want: nothing else is written.
    to_send: bool,
    /// The rooms that are never seen together, in the same place of the card; and saying when
    /// each would be seen, for the pictures of `--round`: see `blocks.rs`.
    blocks: bool,
    watches: bool,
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
            "--unlit" => found.unlit = true,
            "--plain" => found.plain = true,
            "--without" => found.without = value()?,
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
            "--free" => found.free = true,
            "--test" => found.test = true,
            "--laps" => found.laps = value()?.parse()?,
            "--results" => found.results = Some(value()?.into()),
            "--leave" => found.leave = true,
            "--figures" => {
                found.figures = Some(match value()?.as_str() {
                    "simple" => Shown::Simple,
                    "all" => Shown::All,
                    "none" => Shown::Nothing,
                    _ => return Err("--figures is simple, all or none".into()),
                });
            }
            "--seen" => found.seen = Some(value()?.into()),
            "--flip" => found.flip = true,
            "--ending" => found.ending = true,
            "--measure" => found.measure = true,
            "--validate" => found.validate = true,
            "--pictures" => found.pictures = Some(value()?.parse()?),
            "--card" => found.bus = Some(value()?),
            "--menu" => found.menu = Some(value()?.into()),
            "--menu-told" => found.menu_told = Some(value()?.into()),
            "--about" => found.about = true,
            "--gauge" => found.gauge = true,
            "--reached" => found.reached = Some(value()?.into()),
            "--to-send" => found.to_send = true,
            "--blocks" => found.blocks = true,
            "--watch-blocks" => (found.blocks, found.watches) = (true, true),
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
    fn new() -> Self {
        Self {
            since: Instant::now(),
            pictures: 0,
            on_card: 0.0,
        }
    }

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
        *self = Self::new();
        Some(1000.0 / each)
    }
}

/// What a test has besides its sums: where it will be kept, and what it is made with.
struct Tested {
    trial: Trial,
    /// The way it goes by, if it isn't the guard's round; and, of the picture there is now, how
    /// what changes by itself in the rooms that go apart is.
    tour: Option<Tour>,
    told: Option<Vec4>,
    results: Option<PathBuf>,
    /// Whether what is kept is only what whoever made it may send: see `panel::to_send`.
    sends: bool,
    /// The files it is made with, each known by its bytes, and which scene it is. The engine's
    /// own, and then the museum's, the display case's and those of the rooms that go apart.
    engine: Option<Print>,
    files: Vec<Option<Print>>,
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

/// What is written over the picture while it goes on. All of it is counted and written
/// whether it is seen or not: F3 only changes which part of a page is shown, so it can't
/// hold a picture back nor change what a test gives.
struct Figures {
    shown: Shown,
    /// Whether it changes by itself every second.
    flips: bool,
    /// Whether it is to walk about, and so there is more to say.
    visits: bool,
    scribe: Scribe,
    /// How far down the curve goes in what is written, once there is something.
    under: Option<f32>,
    tally: Tally,
    trace: Trace,
    /// Seconds since it all began, and from when to when of them the keys are told: at
    /// first, and when they are asked for.
    age: f32,
    help: (f32, f32),
    /// Whether nothing at all is seen, for a clean picture.
    hidden: bool,
    /// What is said for a moment, and since when; and how much of the note that a card can
    /// be read is seen.
    note: Option<(Note, f32)>,
    reads: f32,
}

impl Figures {
    /// For how long the keys are seen, and a note.
    const HELP: f32 = 11.0;
    const NOTE: f32 = 2.6;

    /// What is said once, as it opens, has to be read by somebody who doesn't expect it.
    fn lasts(note: Note) -> f32 {
        if note == Note::Slow {
            3.5 * Self::NOTE
        } else {
            Self::NOTE
        }
    }

    fn new(shown: Shown, flips: bool, visits: bool) -> Self {
        Self {
            shown,
            flips,
            visits,
            scribe: Scribe::default(),
            under: None,
            // A test begins its own as its round does.
            tally: Tally::of_a_visit(),
            trace: Trace::default(),
            age: 0.0,
            help: (0.6, if visits { Self::HELP } else { 7.0 }),
            hidden: false,
            note: None,
            reads: 0.0,
        }
    }

    /// The last picture came `since` after the one before; `reads`, whether there is a card
    /// in front.
    fn count(&mut self, since: f32, reads: bool) {
        let before = self.age.floor();
        self.age += since;
        self.tally.count();
        if self.tally.is_settled() {
            self.trace.add(since);
        }
        if self.flips && self.age.floor() > before {
            self.shown = self.shown.next();
        }
        let wanted = f32::from(u8::from(reads));
        self.reads += (wanted - self.reads) * (1.0 - (-since * 9.0).exp());
        let age = self.age;
        self.note = (self.note).filter(|(note, from)| age - from < Self::lasts(*note));
    }

    /// The keys, seen for a while or, if they already are, no longer.
    fn ask_for_help(&mut self) {
        self.hidden = false;
        self.help = if self.helps() > 0.5 {
            (self.help.0, self.age + 0.4)
        } else {
            (self.age, self.age + Self::HELP)
        };
    }

    fn say(&mut self, note: Note) {
        self.note = Some((note, self.age));
    }

    /// How much of the keys is seen.
    fn helps(&self) -> f32 {
        let eased = |from: f32, to: f32| ((self.age - from) / (to - from)).clamp(0.0, 1.0);
        let (from, to) = self.help;
        eased(from, from + 0.5) * (1.0 - eased(to - 0.7, to))
    }

    /// Which parts of its page go where, and where the curve does, on a picture that big.
    fn placed(&self, size: (u32, u32), s: f32, pad: bool) -> ([Written; 3], [[i32; 2]; 2]) {
        let Some(under) = self.under.filter(|_| !self.hidden) else {
            return Default::default();
        };
        let places = corner(s, self.visits);
        let part = |(patch, at): (Patch, [i32; 2]), share| Written {
            at,
            from: patch.from,
            size: patch.size,
            share,
        };
        let which = match (self.visits, pad) {
            (false, _) => Keys::Test,
            (true, false) => Keys::Board,
            (true, true) => Keys::Pad,
        };
        let note = match self.note {
            Some((note, from)) => {
                let (gone, long) = (self.age - from, Self::lasts(note));
                let share = (gone / 0.2).min((long - gone) / 0.5);
                (note, share.clamp(0.0, 1.0))
            }
            None if pad => (Note::PadReads, self.reads),
            None => (Note::Read, self.reads),
        };
        let all = [
            part(places.figures(self.shown), 1.0),
            part(places.keys(which, size.1), self.helps()),
            part(places.note(note.0, size), note.1),
        ];
        let curve = match self.shown {
            Shown::All => places.curve(under),
            _ => Default::default(),
        };
        (all, curve)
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
    worked: Worked,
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
    /// How big what is written over the picture is: see `corner::scale`.
    s: f32,
    /// A controller, and how it was the last time.
    pad: Pad,
    held: pad::Told,
    /// Whether the last thing that was done was with it, and not with the keys.
    by_pad: bool,
    on_card: Option<f32>,
    sent: Sent,
    /// Of each room in this round of a test, how many pictures and how long they took.
    rooms: [(u32, f32); ROOMS.len()],
    level: Level,
    heading: Heading,
    stretches: Stretches,
    memories: (u64, u64),
}

/// Which screen server there is, to take it to where the museum is read.
struct Display(raw_window_handle::RawDisplayHandle);

// SAFETY: only a connection that both Xlib, as `winit` opens it, and Wayland let several threads
// use; and it is there until the program ends.
unsafe impl Send for Display {}

/// The museum ready to be seen, or why it isn't, from the thread that reads it.
type Loaded = Result<Box<Running>, String>;

impl Running {
    /// The window it will be in: nothing but this has to be asked for from the first thread.
    fn window(events: &ActiveEventLoop, wanted: &Options) -> Result<(Window, Display), Error> {
        let mut about = Window::default_attributes()
            .with_title("Silux")
            .with_inner_size(winit::dpi::PhysicalSize::new(1600, 900));
        if !wanted.window {
            about = about.with_fullscreen(Some(Fullscreen::Borderless(None)));
        }
        let display = Display(events.display_handle()?.as_raw());
        let window = events.create_window(badge::on(about))?;
        badge::give(&window);
        Ok((window, display))
    }

    fn new((window, display): (Window, Display), wanted: &Options) -> Result<Self, Error> {
        let Display(display) = display;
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
        let onto = Some((&surfaces, surface));
        let gpu = vulkan.device(wanted.bus.as_deref(), onto, level.quality.rays)?;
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
        screen.tell(&gpu, &mut memory, panel::wait(screen.size).bytes())?;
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
        // What is measured is the same whatever rooms there are to walk in: those are for
        // whoever walks free, and for the other way through the museum, that goes by all.
        let apart = match (&wanted.views, wanted.test) {
            _ if wanted.ending || wanted.measure => Apart::None,
            (None, true) => Apart::None,
            _ => Apart::All,
        };
        if let Some(museum) = rooms.filter(|_| wanted.test && apart == Apart::All) {
            let gone = apart::missing(museum);
            if !gone.is_empty() {
                let gone = gone.join(", ");
                return Err(format!("this round needs {gone} beside {}", museum.display()).into());
            }
        }
        // Read whole before anything is timed.
        let print = |path: &Path| Print::of(path).ok();
        let (mut engine, mut files) = (None, Vec::new());
        if let Some(museum) = rooms.filter(|_| wanted.test) {
            engine = print(Path::new("/proc/self/exe"));
            files.extend([museum, path].map(print));
            files.extend(apart::beside(museum, apart).iter().map(|room| print(room)));
        }
        let how = How {
            drop: level.quality.drop,
            tested: wanted.test && !wanted.ending,
            ending: wanted.ending,
            apart,
            // Whoever walks free gets as near as they like to anything.
            coarser: level
                .quality
                .coarser(level.size.0)
                .filter(|_| wanted.test || wanted.ending),
            way: wanted.views.as_deref(),
            blocks: wanted.blocks,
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
        drawing.measures = !wanted.test;
        let s = corner::scale(size.height, corner::seen(size, screen.size));
        let page = corner(s, !wanted.test).page;
        drawing.hang(&gpu, &mut memory, &scene, page)?;
        let taken: u64 = memory.taken_up().iter().map(|(_, size)| size).sum();
        // What waits for its turn does it in the computer's memory, and not in the card's.
        let taken = taken - scene.blocks.as_ref().map_or(0, |blocks| blocks.waits());
        if let Err(wrong) = level.fits(taken) {
            println!("{wrong}");
        }
        if gpu.card.integrated {
            println!(
                "This graphics card is part of the processor: the museum will go slowly on it. \
                 Any level can be tried, and light is the one it can do the most with."
            );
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
        // What is measured is always the same way.
        let mut camera = Camera::new(first, last, wanted.museum.is_some() && !wanted.measure);
        camera.sways = !wanted.steady;
        camera.begin(wanted.moment.filter(|_| !wanted.test).unwrap_or_default());
        let museum = scene.museum.as_ref();
        if wanted.free && museum.is_some() && !timed {
            camera.set_off();
        }
        let tour = wanted.views.as_deref().zip(museum);
        let tour = tour.map(|(path, museum)| Tour::read(path, museum, &first));
        let tour = tour.transpose()?;
        let lasts = tour.as_ref().map(Tour::lasts);
        let stretches = tour.as_ref().map(|tour| tour.stretches().clone());
        let stretches = stretches.or_else(|| museum.map(Museum::stretches));
        let stretches = stretches.unwrap_or_default();
        let tested = museum.filter(|_| wanted.test).map(|museum| Tested {
            trial: Trial::new(wanted.laps, lasts.unwrap_or(museum.lasts())),
            tour,
            told: None,
            results: wanted.results.clone(),
            sends: wanted.to_send,
            engine,
            files,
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
        let shown = wanted.figures.unwrap_or(Shown::Simple);
        let mut figures = Figures::new(shown, wanted.flip, !wanted.test);
        if gpu.card.integrated && !wanted.test && level.name != "light" {
            figures.say(Note::Slow);
        }
        Ok(Self {
            tested,
            sensors: Sensors::of(gpu.card.bus.as_deref()),
            figures,
            s,
            pad: Pad::new(!wanted.test),
            held: pad::Told::default(),
            by_pad: false,
            on_card: None,
            sent: Sent::default(),
            rooms: Default::default(),
            level,
            heading,
            stretches,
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
            pace: Pace::new(),
            worked: Worked::here(),
            last: Instant::now(),
            made: 0,
            dragging: false,
            mouse: None,
            down: [false; 5],
            focused: true,
            lap: wanted.measure.then(Lap::default),
        })
    }

    /// As big as the window, if it no longer is.
    fn fit(&mut self) -> Result<(), Error> {
        let (size, now) = (self.window.inner_size(), self.screen.size);
        if size.width == 0
            || size.height == 0
            || (size.width, size.height) == (now.width, now.height)
        {
            return Ok(());
        }
        self.resize()
    }

    fn resize(&mut self) -> Result<(), Error> {
        let size = self.window.inner_size();
        let size = vk::Extent2D {
            width: size.width,
            height: size.height,
        };
        self.screen.resize(&self.gpu, size)?;
        let screen = self.screen.size;
        // What is drawn on a canvas is as big as before, but not as it is seen.
        let size = self.canvas.as_ref().map_or(screen, |canvas| canvas.size);
        let s = corner::scale(size.height, corner::seen(size, screen));
        let changed = self.heading.size != (size.width, size.height) || self.s != s;
        (self.heading.size, self.s) = ((size.width, size.height), s);
        self.drawing
            .resize(&self.gpu, &mut self.memory, &self.scene, size)?;
        if !changed {
            return Ok(());
        }
        // What is written goes with the size of the picture, too.
        if self.is_over() {
            return self.say();
        }
        self.figures.under = None;
        self.figures.tally.unsettle();
        let page = corner(s, self.figures.visits).page;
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
        if let Some(folder) = folder.filter(|_| tested.sends) {
            let kept = Kept::to_send(folder, level.name, tested.trial.began)?;
            let held = self.screen.mode == vk::PresentModeKHR::FIFO;
            let busy = tested.setup.busy.filter(|busy| *busy > busy::TOO_BUSY);
            let (trial, taken) = (&tested.trial, self.memories.0);
            let lines = panel::to_send(trial, &self.heading, taken, (held, busy));
            std::fs::write(&kept.report, lines)?;
            println!("to send: {}", kept.report_name().unwrap_or_default());
            return Ok(kept);
        }
        let kept = Kept::new(folder, called, level.name, tested.trial.began);
        let about = About {
            level: level.name,
            size: self.heading.size,
            rays: level.quality.rays,
            samples: level.quality.samples.as_raw(),
            round: (tested.tour.as_ref()).map_or("guard", |_| "balcony"),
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
            engine: tested.engine,
            scene,
            files: &tested.files,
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
        // In the picture that may be sent there is no path of whoever made it.
        let saved = tested.kept.as_ref().map(|kept| match kept.report_name() {
            Some(name) if tested.sends => {
                let folder = tested.results.as_deref().and_then(Path::file_name);
                let folder = folder.unwrap_or_default().to_string_lossy();
                vec![format!("la carpeta «{folder}»:"), name.to_owned()]
            }
            _ => vec![kept.said()],
        });
        let saved = saved.unwrap_or_default();
        let trial = &tested.trial;
        let came_out = panel::results(
            trial,
            &self.heading,
            &self.stretches,
            &saved,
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
        let (trial, tour) = (&mut tested.trial, tested.tour.as_ref());
        // What is seen then, of which room it is and how what changes by itself is.
        let seen = |moment: f32| match tour {
            Some(tour) => {
                let (view, told) = tour.seen(museum, moment, any);
                (view, tour.part(moment), Some(told))
            }
            None => {
                let (view, room) = museum.at(moment, any);
                (view, room, None)
            }
        };
        let was_over = trial.is_over();
        let picture = Picture {
            took: since.min(1.0),
            card: self.on_card.map(|took| took / 1000.0),
            room: seen(trial.moment()).1,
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
                self.figures.tally = Tally::of_a_round();
            }
        }
        if let (Stage::Going(_, gone), Some(room)) = (trial.stage, self.rooms.get_mut(picture.room))
        {
            // For the teletype: each room as it goes, until its line is typed.
            (room.0, room.1) = (room.0 + 1, room.1 + picture.took);
            let types = !teletype::is_typed(picture.room, gone);
            if let Some(went) = (self.drawing.went.get_mut(picture.room)).filter(|_| types) {
                *went = Some(room.0 as f32 / room.1);
            }
        }
        let (view, told) = match trial.stage {
            Stage::Over(gone) => (slip::view(museum, any, gone), None),
            _ => {
                let (view, _, told) = seen(trial.moment());
                (view, told)
            }
        };
        let ends = trial.is_over() && !was_over;
        self.camera.put(view);
        tested.told = told;
        ends
    }

    /// What there is to say in the corner, if there is something new.
    fn told(&self, fps: f32) -> Now {
        let tally = &self.figures.tally;
        Now {
            fps,
            second: tally.slowest(),
            seen: self.sensors.last(),
            taken: self.memories.0,
            memory: self.memories.1,
            worked: tally.worked,
        }
    }

    /// With the keys, with a stick or with both.
    fn steps(&self) -> Steps {
        let [ahead, back, left, right, hurry] = self.down;
        let way = |one: bool, other: bool| f32::from(u8::from(one)) - f32::from(u8::from(other));
        let [aside, down] = self.held.walks;
        Steps {
            ahead: way(ahead, back) - down,
            aside: way(right, left) + aside,
            hurry,
        }
    }

    /// What has been done with a controller since the last picture: none of its buttons
    /// leaves.
    fn listen(&mut self, since: f32) {
        /// Radians a second a stick turns the head as far as it goes, across and up.
        const TURNS: [f32; 2] = [2.5, 1.7];
        let mut told = self.pad.taken();
        let mode = self.mode();
        if !self.focused {
            told = pad::Told {
                there: told.there,
                ..Default::default()
            };
        }
        // It is told how to do things with what one does them with: one that is only plugged in
        // doesn't count.
        let moved = [told.walks, told.looks].iter().flatten().any(|v| *v != 0.0);
        self.by_pad |= moved || !told.buttons.is_empty();
        for (button, down) in std::mem::take(&mut told.buttons) {
            if let Some(what) = asked::button(mode, button) {
                self.go(what, down);
            }
        }
        if mode == Mode::Visit {
            if told.walks != [0.0; 2] {
                self.leave_the_guard();
            }
            if self.camera.is_free() {
                // Finer near the middle, for one to look at something without passing it.
                let [x, y] = told.looks;
                let much = x.hypot(y) * since.min(0.1);
                self.camera.look(x * much * TURNS[0], y * much * TURNS[1]);
                self.camera.hands.pull(told.pulls);
            }
            self.held = told;
        }
    }

    /// Does what a key or a button asks for. Whether that is to leave.
    fn go(&mut self, what: Asked, down: bool) -> bool {
        if !down && !what.is_held() {
            return false;
        }
        // What one does with one's own hands is done walking free.
        let hands = [Asked::Stretch, Asked::Crouch, Asked::Torch, Asked::Read];
        if down && hands.contains(&what) {
            self.leave_the_guard();
        }
        let free = self.camera.is_free();
        match what {
            Asked::Leave => return true,
            Asked::Walk(which) => self.walk(which, down),
            Asked::Figures => {
                self.figures.shown = self.figures.shown.next();
                self.figures.hidden = false;
            }
            Asked::Help => self.figures.ask_for_help(),
            Asked::Hide => self.figures.hidden = !self.figures.hidden,
            Asked::Photo => self.photo(),
            Asked::Round => {
                self.camera.walk(self.scene.museum.is_some());
                self.drawing.cut();
                self.hold_mouse(false);
            }
            // Some get dizzy: the steps aren't felt, walking free.
            Asked::Sways => self.camera.sways = !self.camera.sways,
            Asked::Stand(other) => {
                self.camera.stand(other);
                self.drawing.cut();
                self.hold_mouse(false);
            }
            _ if !free => {}
            Asked::Stretch => self.camera.hands.stretch(down),
            Asked::Crouch => self.camera.hands.crouch(),
            Asked::Torch => self.camera.hands.torch = !self.camera.hands.torch,
            Asked::Read => {
                let museum = self.scene.museum.as_ref();
                let card = museum.and_then(|museum| self.camera.card(museum));
                self.camera.hands.read(card);
            }
        }
        false
    }

    /// Keeps what is seen, with the figures if they are, but without the keys nor what is
    /// only said for a moment.
    fn photo(&mut self) {
        let over = self.drawing.over;
        (self.drawing.over[1], self.drawing.over[2]) = Default::default();
        let done = kept::photo(Hour::now()).and_then(|path| {
            self.keep_picture(&path)?;
            Ok(path)
        });
        self.drawing.over = over;
        // What it takes to write it isn't of the scene.
        self.start_counting_again();
        self.figures.say(match done {
            Ok(path) => {
                println!("a photo is kept in {}", path.display());
                Note::Kept
            }
            Err(wrong) => {
                println!("the photo can't be kept: {wrong}");
                Note::NotKept
            }
        });
    }

    /// What was being counted has something in it that isn't of the scene: a new half of a
    /// second begins, and the first ones are left out.
    fn start_counting_again(&mut self) {
        self.pace = Pace::new();
        self.worked.since();
        self.figures.tally.unsettle();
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
        if down && which < 4 {
            self.leave_the_guard();
            if self.camera.hands.is_reading() {
                // Whoever walks on has read enough.
                self.camera.hands.read(None);
            }
        }
    }

    /// From here on one goes wherever one wants.
    fn leave_the_guard(&mut self) {
        let museum = self.scene.museum.is_some() && self.lap.is_none();
        if museum && !self.camera.is_free() {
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
        self.listen(since);
        let museum = self.scene.museum.as_ref().filter(|_| self.tested.is_none());
        let reads = museum.is_some_and(|museum| self.camera.card(museum).is_some());
        self.figures.count(since, reads);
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
            let (wide, high) = self.heading.size;
            self.camera.aspect = wide as f32 / high.max(1) as f32;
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
        if self.drawing.measures && self.made >= AHEAD as u32 {
            self.camera.measured = self.drawing.middle(now);
        }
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
            let nothing = Written::default();
            ([came_out, nothing, nothing], Default::default())
        } else {
            if let Some(corner::Written { page, under }) = self.figures.scribe.done() {
                // One of before the window changed isn't as big.
                if (page.wide, page.high) == corner(self.s, self.figures.visits).page {
                    self.drawing.write(now, &page)?;
                    self.figures.under = Some(under);
                }
            }
            match self.lap {
                Some(_) => Default::default(),
                None => {
                    let size = self.heading.size;
                    self.figures
                        .placed(size, self.s, self.by_pad && self.held.there)
                }
            }
        };
        self.drawing.thick = self.s;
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
        let view = self.camera.view();
        // After a cut, with the rooms that are seen from where it goes on.
        let blocks = self.scene.blocks.as_ref();
        if let Some(blocks) = blocks.filter(|_| self.drawing.begins()) {
            blocks.settle(&self.gpu, &self.memory, view.at)?;
        }
        let told = self.tested.as_ref().and_then(|tested| tested.told);
        self.drawing.apart = told.unwrap_or_else(|| self.camera.inside.told(view.time));
        self.drawing.picture(
            &self.gpu,
            ahead.commands,
            now,
            &self.scene,
            &view,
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
        let room = museum.map(|museum| museum.part(self.camera.view().at));
        let name = room.and_then(|room| ROOMS.get(room)).map(|room| &room.said);
        // Without the keyboard only a few pictures a second are made, and on purpose: that
        // isn't how fast it goes, and what was said last stays.
        if !self.focused && over.is_none() {
            self.start_counting_again();
        } else if let Some(fps) = self.pace.count(took, name.copied()) {
            let worked = self.worked.since();
            if over.is_none() {
                self.figures.tally.went(fps, worked);
                let told = self.told(fps);
                self.figures.scribe.ask(told, self.s, self.figures.visits);
            }
        }
        // To hand it over may wait for the screen too, inside the driver.
        let since_waiting = Instant::now();
        let fits = self.screen.show(&self.gpu, image)?;
        self.sent.waited += since_waiting.elapsed().as_secs_f32();
        if !fits {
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
    /// How the thread that reads the museum says that it is ready; and whether it is at it.
    tell: EventLoopProxy<Loaded>,
    loading: bool,
    /// Whether the window has the keyboard, for when it is.
    focused: bool,
    running: Option<Box<Running>>,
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

impl ApplicationHandler<Loaded> for App {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.running.is_some() || self.loading {
            return;
        }
        // Apart: a desktop asks each window now and then whether it is there, and one that takes
        // a minute to answer is taken for hung.
        match Running::window(events, &self.wanted) {
            Ok(there) => {
                self.loading = true;
                let (wanted, tell) = (self.wanted.clone(), self.tell.clone());
                std::thread::spawn(move || {
                    let made = Running::new(there, &wanted);
                    let made = made.map(Box::new).map_err(|wrong| advice::words(&wrong));
                    // If nobody is there any more, it has nowhere to go.
                    let _ = tell.send_event(made);
                });
            }
            Err(wrong) => self.stop(events, Some(wrong)),
        }
    }

    fn user_event(&mut self, events: &ActiveEventLoop, loaded: Loaded) {
        self.loading = false;
        let mut running = match loaded {
            Ok(running) => running,
            Err(wrong) => return self.stop(events, Some(wrong.into())),
        };
        // It may have changed since it was asked for.
        running.focused = self.focused;
        running.last = Instant::now();
        let fits = running.fit();
        running.window.request_redraw();
        self.running = Some(running);
        if let Err(wrong) = fits {
            self.stop(events, Some(wrong));
        } else if !self.focused && self.wanted.test {
            let why = "this measure doesn't count: another window took the focus";
            self.stop(events, Some(why.into()));
        }
    }

    fn window_event(&mut self, events: &ActiveEventLoop, _window: WindowId, event: WindowEvent) {
        if let WindowEvent::Focused(focused) = event {
            self.focused = focused;
        }
        let Some(running) = self.running.as_mut() else {
            // Whoever changes their mind while it is read doesn't have to wait for it.
            let escapes = matches!(&event, WindowEvent::KeyboardInput { event, .. }
                if event.logical_key == Key::Named(NamedKey::Escape));
            if self.loading && (escapes || matches!(event, WindowEvent::CloseRequested)) {
                // At once: what others leave for the end isn't safe with a thread half way.
                extern "C" {
                    fn _exit(code: std::ffi::c_int) -> !;
                }
                // SAFETY: nothing of this program is left to be used.
                unsafe { _exit(0) }
            }
            return;
        };
        match event {
            WindowEvent::CloseRequested => self.stop(events, None),
            // On Wayland nobody else says that it has another size, and with a screen that makes
            // everything bigger it always has: it is told once the window is there.
            WindowEvent::Resized(_) => {
                if let Err(wrong) = running.fit() {
                    self.stop(events, Some(wrong));
                }
            }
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
                running.by_pad = false;
                let what = asked::key(running.mode(), &logical_key.as_ref(), physical_key);
                if what.is_some_and(|what| running.go(what, down)) {
                    self.stop(events, None);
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
            // In the museum, the lens gets nearer; round the first case alone, one does.
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Right,
                ..
            } if running.scene.museum.is_some() => {
                let held = state == ElementState::Pressed;
                if held {
                    running.leave_the_guard();
                }
                running.camera.hands.aim(held);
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
            WindowEvent::MouseWheel { delta, .. } => {
                let steps = match delta {
                    MouseScrollDelta::LineDelta(_, lines) => lines,
                    MouseScrollDelta::PixelDelta(moved) => moved.y as f32 / 60.0,
                };
                if running.scene.museum.is_some() {
                    running.leave_the_guard();
                    running.camera.hands.wheel(steps);
                } else {
                    running.camera.nearer(steps);
                }
            }
            WindowEvent::Focused(focused) => {
                running.focused = focused;
                running.figures.tally.unsettle();
                (running.dragging, running.down) = (false, [false; 5]);
                running.camera.hands.aim(false);
                running.camera.hands.stretch(false);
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
                    let kept = self.wanted.seen.as_deref();
                    let kept = kept.map_or(Ok(()), |path| running.keep_picture(path));
                    self.stop(events, kept.err());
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
                /// Radians for each point the mouse moves.
                const EACH: f32 = 0.0022;
                running.camera.look(x as f32 * EACH, y as f32 * EACH);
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
    // With nothing asked for, whoever opened it is the one to choose.
    let place = match &wanted.menu {
        Some(folder) => Some(menu::Place::of(folder)),
        None if std::env::args().len() == 1 => menu::Place::beside(),
        None => None,
    };
    if let Some(place) = place {
        return match (&wanted.menu_told, &wanted.out) {
            (Some(told), Some(out)) => {
                let told = std::fs::read_to_string(told)?;
                menu::picture(out, place, &told)
            }
            _ => {
                let shown = std::panic::catch_unwind(|| menu::show(place.clone()));
                let ended = shown.unwrap_or_else(|_| Err("no window can be opened here".into()));
                if let Err(wrong) = &ended {
                    menu::aloud(&place, &advice::why(&advice::words(wrong), None));
                }
                ended
            }
        };
    }
    if wanted.about {
        for card in Vulkan::open(&[], wanted.validate)?.about()? {
            println!("{}", advice::told(&card));
        }
        return Ok(());
    }
    let quick = wanted.gauge || wanted.reached.is_some();
    let apart = wanted.out.is_some() || wanted.round.is_some() || quick;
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
            unlit: wanted.unlit,
            share: wanted.share,
            pace: wanted.pace,
            again: wanted.again,
            drift: wanted.drift,
            size: size.unwrap_or((2560, 1440)),
            quality: Quality {
                grain: !wanted.plain,
                traced: level.quality.traced.without(&wanted.without)?,
                ..level.quality
            },
            weigh: wanted.weigh,
            gauge: wanted.gauge,
            reached: wanted.reached.as_deref(),
            bus: wanted.bus.as_deref(),
            validate: wanted.validate,
            ending: wanted.ending,
            blocks: wanted.blocks,
            watches: wanted.watches,
        })?;
    } else if wanted.plain || !wanted.without.is_empty() {
        let said = "--plain and --without are for pictures and for --round";
        return Err(format!("{said}: no figure comes of them").into());
    } else if wanted.case.is_some() {
        let events = EventLoop::<Loaded>::with_user_event().build()?;
        let mut app = App {
            wanted,
            tell: events.create_proxy(),
            loading: false,
            focused: true,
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
            eprintln!("silux_gpu: {}", advice::words(&wrong));
            std::process::ExitCode::FAILURE
        }
    }
}
