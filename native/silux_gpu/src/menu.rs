//! What is seen when it is opened with nothing asked for: what to do, how much to ask of the
//! card and which one suits it. The window is painted by the processor, and the museum and all
//! that touches Vulkan go in a program of their own: whatever is missing or falls down there,
//! here there is still somebody to say it in plain words.
//!
//! It is opened beside a folder with all it needs: see `Place`.

use std::io::{BufRead, BufReader, Read};
use std::num::NonZeroU32;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use winit::application::ApplicationHandler;
use winit::dpi::LogicalSize;
use winit::event::{ElementState, KeyEvent, MouseButton, StartCause, WindowEvent};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop, EventLoopProxy};
use winit::keyboard::{Key, NamedKey};
use winit::window::{Window, WindowId};

use crate::advice::{self, Card, Gauge, Speed};
use crate::backdrop::{self, Backdrop};
use crate::badge;
use crate::gpu::Error;
use crate::ink::{width, At, Face, Ink, Page};
use crate::levels::LEVELS;
use crate::tour::Tour;
use crate::trial::WAKING;

const NIGHT: Ink = [
    backdrop::NIGHT[0],
    backdrop::NIGHT[1],
    backdrop::NIGHT[2],
    1.0,
];
const PLATE: Ink = [0.115, 0.102, 0.088, 0.93];
const CHOSEN: Ink = [0.215, 0.165, 0.105, 0.96];
const PAPER: Ink = [0.98, 0.95, 0.89, 1.0];
const DIM: Ink = [0.86, 0.82, 0.74, 1.0];
const FAINT: Ink = [0.68, 0.64, 0.58, 1.0];
const BRASS: Ink = [0.93, 0.78, 0.48, 1.0];
const LIT: Ink = [1.0, 0.62, 0.27, 1.0];
const RED: Ink = [1.0, 0.63, 0.53, 1.0];
const DARK: Ink = [0.10, 0.07, 0.04, 1.0];

/// How big it is, before the desktop's own scale.
const SIZE: (f32, f32) = (1160.0, 850.0);
/// The smallest anything is written.
const SMALL: f32 = 16.0;
/// How much of the screen's height it takes: on a big one with nothing made bigger by the
/// desktop, it would be a stamp.
const HIGH: (f32, f32) = (0.60, 0.84);
/// How often what moves while something is being done does so: enough to be seen, and next to
/// nothing beside what is being measured.
const STEPS: Duration = Duration::from_millis(100);
/// How many lines there is room for between the levels and the buttons.
const FOOT: usize = 3;

/// Where everything is: the program, and beside it what it draws and what comes out of it.
#[derive(Clone, Debug)]
pub struct Place {
    data: PathBuf,
    results: PathBuf,
}

impl Place {
    const MUSEUM: &str = "museum.bin";
    const CASE: &str = "case-museum.bin";
    const ROUND: &str = "ronda.txt";
    const LIST: &str = "lista.txt";
    const BEHIND: &str = "fondo.png";

    /// Beside the program, wherever it was unpacked: if it was only half of it, the menu says so.
    pub fn beside() -> Option<Self> {
        let own = std::env::current_exe().ok()?;
        own.parent().map(Self::of)
    }

    pub fn of(base: &Path) -> Self {
        Self {
            data: base.join("datos"),
            results: base.join("resultados"),
        }
    }

    /// The files that aren't there, or that aren't as big as they were made: half of it unpacked is
    /// what goes wrong most often. What there has to be is in a list among them, a line to each:
    /// how many bytes, and its name.
    fn missing(&self) -> Vec<String> {
        let Ok(list) = std::fs::read_to_string(self.data.join(Self::LIST)) else {
            return vec![Self::LIST.to_owned()];
        };
        let gone = |line: &str| {
            let (bytes, name) = line.split_once(' ')?;
            let there = std::fs::metadata(self.data.join(name)).ok();
            let whole = there.is_some_and(|there| bytes.parse() == Ok(there.len()));
            (!whole).then(|| name.to_owned())
        };
        list.lines().filter_map(gone).collect()
    }

    /// Where what comes out of a test can be left: beside the program or, if nothing can be
    /// written there, at home.
    fn settle(&mut self) {
        let writes = |folder: &Path| {
            let trial = folder.join(".prueba");
            let done = std::fs::create_dir_all(folder).and_then(|()| std::fs::write(&trial, ""));
            // Whether it goes or not, it has been written.
            let _ = std::fs::remove_file(&trial);
            done.is_ok()
        };
        let home = std::env::var_os("HOME").map(|home| Path::new(&home).join("Silux-resultados"));
        if !writes(&self.results) {
            if let Some(home) = home.filter(|home| writes(home)) {
                self.results = home;
            }
        }
    }

    /// Where that file of results is, whole, for whoever looks for it: without whose home it is,
    /// and without its first folders if it is longer than that.
    fn whole(&self, name: &str, how: (Face, f32), wide: f32) -> String {
        let path = self.results.join(name);
        let home = std::env::var_os("HOME").map(PathBuf::from);
        let under = home.and_then(|home| Some(path.strip_prefix(home).ok()?.to_owned()));
        let mut said = match &under {
            Some(under) => format!("~/{}", under.display()),
            None => path.display().to_string(),
        };
        while width(how.0, how.1, &said) > wide {
            let rest = said.trim_start_matches("…/").split_once('/');
            let Some((_, rest)) = rest.filter(|(_, rest)| !rest.is_empty()) else {
                break;
            };
            said = format!("…/{rest}");
        }
        said
    }

    /// How long the test is, as a clock says it: all of the round, and what it waits before it.
    fn lasts(&self) -> Option<String> {
        let long = Tour::how_long(&self.data.join(Self::ROUND)).ok()?;
        let long = (long + WAKING).round() as u32;
        Some(format!("{}:{:02}", long / 60, long % 60))
    }

    fn asked(&self, what: What, level: usize, card: Option<&Card>) -> Vec<String> {
        let path = |path: PathBuf| path.to_string_lossy().into_owned();
        let mut asked = vec![
            "--case".to_owned(),
            path(self.data.join(Self::CASE)),
            "--museum".into(),
            path(self.data.join(Self::MUSEUM)),
            "--level".into(),
            LEVELS[level].name.into(),
        ];
        if what == What::Test {
            asked.extend([
                "--test".into(),
                "--views".into(),
                path(self.data.join(Self::ROUND)),
                "--to-send".into(),
                "--results".into(),
                path(self.results.clone()),
            ]);
        } else {
            asked.push("--free".into());
        }
        if let Some(bus) = card.and_then(|card| card.bus.clone()) {
            asked.extend(["--card".into(), bus]);
        }
        asked
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum What {
    Test,
    Walk,
}

/// `{}`, how long it is.
const WHATS: [(What, &str, &str); 2] = [
    (
        What::Test,
        "La prueba",
        "Un recorrido por todo el museo, siempre igual. Dura {} y al acabar salen los resultados.",
    ),
    (
        What::Walk,
        "Paseo libre",
        "A tu ritmo y sin medir nada. Las teclas salen en pantalla al empezar.",
    ),
];

/// As many as there are to choose: the made to measure ones aren't for here. How each is called,
/// how big its picture is and what changes from one to the next, for whom.
const MANY: usize = 4;
const CALLED: [(&str, &str, &str); MANY] = [
    (
        "Ligero",
        "1080p",
        "Texturas y sombras con menos detalle. Para portátiles y gráficas modestas.",
    ),
    (
        "Normal",
        "1440p",
        "Texturas y sombras con todo el detalle, sin trazado de rayos. Para casi todas las gráficas.",
    ),
    (
        "Normal con rayos",
        "1440p",
        "Como Normal, con sombras y reflejos por trazado de rayos. Para gráficas potentes.",
    ),
    (
        "Extremo",
        "4K",
        "Lo mismo en 4K y con un reflejo más entre espejos. Para las más potentes.",
    ),
];
const GAUGING: &str = "Midiendo tu gráfica para recomendarte una calidad…";
const LOOKING: &str = "Mirando qué gráfica tienes…";
const NOT_GAUGED: &str = "No he podido medir tu gráfica: empieza por Ligero.";
const OPENING: &str = "Abriendo el museo… La primera vez puede tardar cerca de un minuto.";
const HOW: &str =
    "Elige con las flechas y pulsa Intro para empezar, o usa el ratón. Dentro del museo, Esc para volver aquí.";
const CUT_SHORT: &str =
    "Has salido antes de que acabara la prueba, así que no hay archivo de resultados.";
const NOT_KEPT: &str = "La prueba ha terminado, pero no se ha podido guardar el resultado: mira si queda sitio en el disco y si se puede escribir en la carpeta del museo.";
const DONE: &str = "Prueba terminada. Tu archivo de resultados es este:";
const NOT_SENT: &str =
    "Es un texto corto que puedes abrir y leer. No se ha enviado a nadie: si quieres compartirlo, manda ese archivo.";

/// What the other program did.
#[derive(Clone, Debug)]
enum Heard {
    /// The cards there are, or why they can't be told.
    Cards(Result<Vec<Card>, String>),
    Gauged(Gauge),
    /// The museum is up.
    Opened,
    /// It is over: what it left written, or what went wrong.
    Closed(Result<Option<String>, String>),
}

/// Runs this same program with something asked for, and what it says as it goes.
fn ours(asked: &[String]) -> std::io::Result<Command> {
    let mut made = Command::new(std::env::current_exe()?);
    made.args(asked)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    Ok(made)
}

/// The one that is finding something out, for it to be stopped if there is something better to do
/// with the card; and whether it has been.
#[derive(Clone, Default)]
struct Asking(Arc<Mutex<(Option<Child>, bool)>>);

impl Asking {
    /// No more of it: a test that begins has the card for itself.
    fn stop(&self) {
        if let Ok(mut asking) = self.0.lock() {
            asking.1 = true;
            if let Some(child) = &mut asking.0 {
                let _ = child.kill();
            }
        }
    }

    /// The whole of what it says, once it ends; or why it couldn't.
    fn said(&self, asked: &[&str]) -> Result<String, String> {
        let asked: Vec<_> = asked.iter().map(|word| (*word).to_owned()).collect();
        let plain = |wrong: std::io::Error| wrong.to_string();
        let gone = |_| "nobody is asking".to_owned();
        let mut child = ours(&asked).map_err(plain)?;
        let (mut told, mut wrong) = (String::new(), String::new());
        let (out, errors) = {
            let mut asking = self.0.lock().map_err(gone)?;
            if asking.1 {
                return Err("nobody is asking".into());
            }
            let mut child = child.spawn().map_err(plain)?;
            let both = (child.stdout.take(), child.stderr.take());
            asking.0 = Some(child);
            both
        };
        // A page at most of either: neither waits for the other to be read.
        if let Some(mut out) = out {
            out.read_to_string(&mut told).map_err(plain)?;
        }
        if let Some(mut errors) = errors {
            errors.read_to_string(&mut wrong).map_err(plain)?;
        }
        let child = self.0.lock().map_err(gone)?.0.take();
        let status = child.ok_or("it is gone")?.wait().map_err(plain)?;
        if status.success() {
            return Ok(told);
        }
        Err(advice::why(&wrong, Some(status)))
    }
}

/// Finds out which cards there are and how fast the first of them goes, out of the way.
fn ask_about(place: Place, asking: Asking, tell: EventLoopProxy<Heard>) {
    std::thread::spawn(move || {
        // With two, the first it goes in: that one is what all the rest is about.
        let ordered = |mut cards: Vec<Card>| {
            cards.sort_by_key(|card| advice::too_small(card).is_some());
            cards
        };
        let cards = asking.said(&["--about"]);
        let cards = cards.map(|told| ordered(advice::read(&told)));
        let first = cards.as_ref().ok().and_then(|cards| cards.first().cloned());
        let _ = tell.send_event(Heard::Cards(cards));
        // One nothing goes in has nothing to be recommended.
        if let Some(card) = first.filter(|card| advice::too_small(card).is_none()) {
            measure(&place, &card, &asking, &tell);
        }
    });
}

/// How fast that one goes. It waits for it.
fn measure(place: &Place, card: &Card, asking: &Asking, tell: &EventLoopProxy<Heard>) {
    let case = place.data.join(Place::CASE);
    let case = case.to_string_lossy();
    let gauge = |rays: bool| -> Speed {
        let mut asked = vec!["--gauge", "--case", &case, "--size", "1920x1080"];
        if rays {
            asked.push("--rays");
        }
        if let Some(bus) = &card.bus {
            asked.extend(["--card", bus]);
        }
        asking.said(&asked).ok()?.trim().parse().ok()
    };
    let plain = gauge(false);
    // With no hardware for it, it would take a long while to say what is already known.
    let traced = if advice::traces(card) {
        gauge(true)
    } else {
        None
    };
    let _ = tell.send_event(Heard::Gauged(Gauge { plain, traced }));
}

/// Opens the museum, and tells when it is up and how it ended.
fn open(asked: Vec<String>, tell: EventLoopProxy<Heard>) {
    std::thread::spawn(move || {
        let ended = || -> Result<Option<String>, String> {
            let mut child = ours(&asked)
                .and_then(|mut made| made.spawn())
                .map_err(|wrong| wrong.to_string())?;
            let wrong = child.stderr.take().map(|mut from| {
                std::thread::spawn(move || {
                    let mut all = String::new();
                    let _ = from.read_to_string(&mut all);
                    all
                })
            });
            let tests = asked.iter().any(|word| word == "--test");
            let (mut kept, mut lost) = (None, false);
            if let Some(out) = child.stdout.take() {
                for line in BufReader::new(out).lines().map_while(Result::ok) {
                    if line.contains("triangles, loaded in") {
                        let _ = tell.send_event(Heard::Opened);
                    }
                    if let Some(name) = line.strip_prefix("to send: ") {
                        kept = Some(name.to_owned());
                    }
                    lost |= line.starts_with("the result can't be kept");
                }
            }
            let status = child.wait().map_err(|wrong| wrong.to_string())?;
            let wrong = wrong.and_then(|thread| thread.join().ok());
            // Once it is kept it is there, whatever goes wrong afterwards.
            if kept.is_some() {
                return Ok(kept);
            }
            if status.success() {
                return match (tests, lost) {
                    (true, true) => Err(NOT_KEPT.to_owned()),
                    (true, false) => Err(CUT_SHORT.to_owned()),
                    _ => Ok(None),
                };
            }
            Err(advice::why(&wrong.unwrap_or_default(), Some(status)))
        };
        let _ = tell.send_event(Heard::Closed(ended()));
    });
}

/// Something that can be pressed, and where it is.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Press {
    What(usize),
    Level(usize),
    Start,
    Leave,
    Folder,
}

/// How many times its own size it is on a screen like that, before the desktop's scale.
fn fitting(wide: f32, high: f32) -> f32 {
    let most = (wide * 0.94 / SIZE.0).min(high * HIGH.1 / SIZE.1);
    (high * HIGH.0 / SIZE.1).max(1.0).min(most)
}

/// The same out of the points a screen has and how many times bigger the desktop makes things on
/// it: how big the window is, before that.
fn sized(points: winit::dpi::PhysicalSize<u32>, scale: f64) -> Option<LogicalSize<f32>> {
    let room = points.to_logical::<f32>(scale);
    let much = fitting(room.width, room.height);
    (much > 0.0).then(|| LogicalSize::new(SIZE.0 * much, SIZE.1 * much))
}

struct Shown {
    window: Rc<Window>,
    /// Whether the desktop has said how much bigger it really makes things here.
    told: bool,
    /// Kept for as long as what it paints on.
    _context: softbuffer::Context<Rc<Window>>,
    surface: softbuffer::Surface<Rc<Window>, Rc<Window>>,
}

impl Shown {
    fn new(events: &ActiveEventLoop) -> Result<Self, Error> {
        // On a small screen, or one that makes everything big, with room round it for the
        // desktop's own bars: its last button is at the foot. The smallest, if there are several.
        // And on a big one with everything small, bigger.
        let all = events.available_monitors();
        let all = all.filter_map(|one| sized(one.size(), one.scale_factor()));
        let size = all.min_by(|a, b| a.height.total_cmp(&b.height));
        let size = size.unwrap_or(LogicalSize::new(SIZE.0, SIZE.1));
        let about = Window::default_attributes()
            .with_title("Silux: el museo de noche")
            .with_inner_size(size);
        let window = Rc::new(events.create_window(badge::on(about))?);
        badge::give(&window);
        let context =
            softbuffer::Context::new(window.clone()).map_err(|wrong| wrong.to_string())?;
        let surface = softbuffer::Surface::new(&context, window.clone());
        Ok(Self {
            window,
            told: false,
            _context: context,
            surface: surface.map_err(|wrong| wrong.to_string())?,
        })
    }

    /// The desktop says how much bigger it makes things here. With Wayland a screen only says it
    /// in whole numbers, and one at 125 % says that it is at 200 %: it came out so small that it
    /// couldn't be read. Only the first time: from then on it is as big as whoever has it wants.
    fn told(&mut self, scale: f64) {
        if std::mem::replace(&mut self.told, true) {
            return;
        }
        let here = self.window.current_monitor();
        let all = self.window.available_monitors();
        let all = here.into_iter().chain(all);
        let Some(size) = all.map(|one| sized(one.size(), scale)).next().flatten() else {
            return;
        };
        let _ = self.window.request_inner_size(size);
    }
}

struct Menu {
    place: Place,
    tell: EventLoopProxy<Heard>,
    asking: Asking,
    shown: Option<Shown>,
    what: usize,
    /// Which level is chosen, and whether by whoever looks: until then, the one that suits.
    level: usize,
    picked: bool,
    cards: Option<Result<Vec<Card>, String>>,
    gauge: Option<Gauge>,
    /// Whether the museum is on its way up, or up.
    opening: bool,
    /// How the last one ended.
    ended: Option<Result<Option<String>, String>>,
    mouse: At,
    places: Vec<(Press, [f32; 4])>,
    /// What there should be to open and there isn't: see `Place::missing`.
    missing: Vec<String>,
    /// How long the test is, if that is known: see `Place::lasts`.
    lasts: Option<String>,
    behind: Backdrop,
    /// All of it as it was last painted, but for what moves; since when that does, and when it
    /// does next.
    painted: Option<Page>,
    since: Instant,
    next: Instant,
    wrong: Option<Error>,
}

impl Menu {
    fn new(place: Place, tell: EventLoopProxy<Heard>) -> Self {
        Self {
            missing: place.missing(),
            lasts: place.lasts(),
            behind: Backdrop::read(&place.data.join(Place::BEHIND)),
            painted: None,
            since: Instant::now(),
            next: Instant::now(),
            place,
            tell,
            asking: Asking::default(),
            shown: None,
            what: 0,
            level: 0,
            picked: false,
            cards: None,
            gauge: None,
            opening: false,
            ended: None,
            mouse: [-1.0; 2],
            places: Vec::new(),
            wrong: None,
        }
    }

    /// The first card can't show anything on this screen: with the next, if there is one.
    fn try_another(&mut self) {
        let Some(Ok(cards)) = &mut self.cards else {
            return;
        };
        if cards.len() < 2 {
            return;
        }
        let one = cards.remove(0);
        let body = format!(
            "{}: {} Uso la otra, {}: vuelve a pulsar Empezar.",
            one.name,
            advice::ELSEWHERE,
            cards[0].name
        );
        (self.gauge, self.picked, self.ended) = (None, false, Some(Err(body)));
    }

    fn card(&self) -> Option<&Card> {
        self.cards.as_ref()?.as_ref().ok()?.first()
    }

    /// Why that level can't be asked for, if it can't.
    fn never(&self, level: usize) -> Option<String> {
        advice::never(self.card()?, &LEVELS[level])
    }

    /// Whether the card is being looked at or measured, that takes a while the first time.
    fn is_gauging(&self) -> bool {
        match &self.cards {
            None => true,
            Some(Ok(cards)) => cards.first().is_some_and(|card| {
                self.gauge.is_none() && !self.opening && advice::too_small(card).is_none()
            }),
            Some(Err(_)) => false,
        }
    }

    /// Whether there is something going on that whoever looks has to wait for.
    fn works(&self) -> bool {
        self.opening || self.is_gauging()
    }

    /// Whether there is anything to start.
    fn ready(&self) -> bool {
        !self.opening
            && self.card().is_some()
            && self.never(self.level).is_none()
            && self.missing.is_empty()
    }

    /// The one that suits the card, once that is known.
    fn suits(&self) -> Option<usize> {
        advice::suits(self.card()?, self.gauge?)
    }

    fn start(&mut self) {
        if !self.ready() {
            return;
        }
        self.asking.stop();
        let what = WHATS[self.what].0;
        if what == What::Test {
            self.place.settle();
        }
        let asked = self.place.asked(what, self.level, self.card());
        // Whoever starts with one has chosen it, though they haven't touched it.
        (self.opening, self.ended, self.picked) = (true, None, true);
        open(asked, self.tell.clone());
        self.again();
    }

    fn again(&mut self) {
        self.painted = None;
        if let Some(shown) = &self.shown {
            shown.window.request_redraw();
        }
    }

    fn press(&mut self, events: &ActiveEventLoop, what: Press) {
        match what {
            Press::What(which) => self.what = which,
            Press::Level(which) if self.never(which).is_none() => {
                (self.level, self.picked) = (which, true);
            }
            Press::Level(_) => {}
            Press::Start => self.start(),
            Press::Leave => events.exit(),
            Press::Folder => {
                // Whatever the desktop opens folders with; if it has nothing, nothing happens.
                let _ = Command::new("xdg-open").arg(&self.place.results).spawn();
            }
        }
        self.again();
    }

    /// The next level there is that way, from the one that is chosen.
    fn step(&mut self, up: bool) {
        let mut to = self.level;
        loop {
            to = match (up, to) {
                (true, 0) => return,
                (true, _) => to - 1,
                (false, _) if to + 1 >= MANY => return,
                (false, _) => to + 1,
            };
            if self.never(to).is_none() {
                break;
            }
        }
        (self.level, self.picked) = (to, true);
    }

    fn paint(&mut self) -> Result<(), Error> {
        let Some(shown) = &self.shown else {
            return Ok(());
        };
        let size = shown.window.inner_size();
        let (Some(wide), Some(high)) = (NonZeroU32::new(size.width), NonZeroU32::new(size.height))
        else {
            return Ok(());
        };
        let size = (size.width as usize, size.height as usize);
        let page = match self.painted.take() {
            Some(page) if (page.wide, page.high) == size => page,
            _ => {
                let (page, places) = self.page(size);
                self.places = places;
                page
            }
        };
        // What moves goes over a copy: the rest is the same until something happens.
        let moves = self.works().then(|| {
            let mut page = page.clone();
            self.moves(&mut page, self.since.elapsed().as_secs_f32());
            page
        });
        let page = self.painted.insert(page);
        let page = moves.as_ref().unwrap_or(page);
        let Some(shown) = &mut self.shown else {
            return Ok(());
        };
        let wrong = |wrong: softbuffer::SoftBufferError| wrong.to_string();
        shown.surface.resize(wide, high).map_err(wrong)?;
        let mut onto = shown.surface.buffer_mut().map_err(wrong)?;
        let points = page.bytes().as_chunks::<4>().0;
        for (to, [r, g, b, _]) in onto.iter_mut().zip(points) {
            *to = u32::from(*r) << 16 | u32::from(*g) << 8 | u32::from(*b);
        }
        onto.present().map_err(wrong)?;
        Ok(())
    }

    /// How big everything is in a window like that, and where its left and its right are: in the
    /// middle, if there is more than it needs.
    fn fits((wide, high): (usize, usize)) -> (f32, f32, f32) {
        let s = (wide as f32 / SIZE.0).min(high as f32 / SIZE.1);
        let over = (wide as f32 - SIZE.0 * s) / 2.0;
        (s, over + 48.0 * s, over + (SIZE.0 - 48.0) * s)
    }

    /// What moves while something is being done, `gone` seconds after it began to: a light that
    /// comes and goes along a line, over the levels or over what is said at the foot.
    fn moves(&self, page: &mut Page, gone: f32) {
        let (s, left, right) = Self::fits((page.wide, page.high));
        let y = if self.opening { 688.0 } else { 296.0 } * s;
        let (long, high) = (right - left, 5.0 * s);
        page.plate([left, y], [long, high], high / 2.0, CHOSEN);
        let share = 0.5 - 0.5 * (gone * std::f32::consts::TAU / 2.6).cos();
        let own = long * 0.22;
        let from = [left + (long - own) * share, y];
        page.plate(from, [own, high], high / 2.0, LIT);
    }

    /// All that is seen, and what in it can be pressed.
    fn page(&mut self, size: (usize, usize)) -> (Page, Vec<(Press, [f32; 4])>) {
        let (s, left, right) = Self::fits(size);
        let mut page = Page::over_that(size.0, size.1, self.behind.laid(size));
        let mut places = Vec::new();
        let plain = |size: f32| (Face::Plain, size * s);
        let bold = |size: f32| (Face::Bold, size * s);
        let end = page.write(bold(42.0), [left, 68.0 * s], "Silux", LIT);
        let title = [end + 16.0 * s, 68.0 * s];
        page.write(plain(23.0), title, "El museo de noche", PAPER);
        let which = format!("Versión de prueba {}", advice::VERSION);
        page.write(plain(SMALL), [left, 97.0 * s], &which, BRASS);
        if let Some(card) = self.card() {
            page.write_to(bold(18.0), [right, 66.0 * s], &card.name, PAPER);
            let whose = if card.integrated {
                "compartida con el equipo"
            } else {
                "gráfica"
            };
            let much = format!("{} GB de memoria {whose}", advice::gigabytes(card.memory));
            page.write_to(plain(17.0), [right, 93.0 * s], &much, DIM);
        }
        page.write(bold(20.0), [left, 144.0 * s], "¿Qué quieres hacer?", BRASS);
        let each = (right - left - 16.0 * s) / 2.0;
        for (n, (_, name, more)) in WHATS.iter().enumerate() {
            let at = [left + n as f32 * (each + 16.0 * s), 158.0 * s];
            let size = [each, 92.0 * s];
            let on = n == self.what;
            page.plate(at, size, 10.0 * s, if on { CHOSEN } else { PLATE });
            mark(&mut page, [at[0] + 26.0 * s, at[1] + 25.0 * s], on, s);
            let from = [at[0] + 48.0 * s, at[1] + 32.0 * s];
            page.write(bold(20.0), from, name, PAPER);
            let more = match &self.lasts {
                Some(lasts) => more.replace("{}", lasts),
                None => more.replace("Dura {} y al", "Al"),
            };
            let how = plain(SMALL);
            for (k, line) in lines(&more, how, each - 62.0 * s).iter().enumerate() {
                let y = at[1] + (57.0 + 22.0 * k as f32) * s;
                page.write(how, [from[0], y], line, DIM);
            }
            places.push((Press::What(n), [at[0], at[1], size[0], size[1]]));
        }
        page.write(bold(20.0), [left, 285.0 * s], "Calidad", BRASS);
        let suits = self.suits();
        let doing = match (&self.cards, self.gauge) {
            _ if self.is_gauging() && self.cards.is_none() => LOOKING,
            _ if self.is_gauging() => GAUGING,
            (Some(Ok(_)), Some(Gauge { plain: None, .. })) => NOT_GAUGED,
            _ => "",
        };
        page.write_to(bold(17.0), [right, 284.0 * s], doing, PAPER);
        for (n, (name, big, more)) in CALLED.iter().enumerate() {
            let at = [left, (310.0 + 94.0 * n as f32) * s];
            let size = [right - left, 86.0 * s];
            let never = self.never(n);
            let on = n == self.level && never.is_none();
            page.plate(at, size, 10.0 * s, if on { CHOSEN } else { PLATE });
            let warns = self
                .card()
                .and_then(|card| advice::warns(card, self.gauge, &LEVELS[n]));
            let (ink, less) = match never {
                Some(_) => (FAINT, FAINT),
                None => (PAPER, DIM),
            };
            let warns = never.or(warns);
            // With nothing to be warned of, the other two lines go in the middle.
            let down = if warns.is_some() { 0.0 } else { 9.0 * s };
            let line = |y: f32| [at[0] + 48.0 * s, at[1] + y * s + down];
            mark(&mut page, [at[0] + 26.0 * s, line(20.0)[1]], on, s);
            let end = page.write(bold(20.0), line(27.0), name, ink);
            page.write(plain(18.0), [end + 14.0 * s, line(27.0)[1]], big, less);
            page.write(plain(SMALL), line(51.0), more, less);
            if let Some(warns) = &warns {
                page.write(bold(SMALL), line(74.0), warns, RED);
            }
            let needs = advice::needs(&LEVELS[n]);
            let how = bold(17.0);
            let side = right - 18.0 * s;
            page.write_to(how, [side, line(26.0)[1]], &needs, ink);
            page.write_to(
                plain(SMALL),
                [side, line(49.0)[1]],
                "de memoria gráfica",
                less,
            );
            if suits == Some(n) {
                let body = "Recomendada";
                let long = width(how.0, how.1, body) + 28.0 * s;
                let from = [side - 180.0 * s - long, line(6.0)[1]];
                page.plate(from, [long, 29.0 * s], 14.5 * s, BRASS);
                page.write(how, [from[0] + 14.0 * s, from[1] + 20.5 * s], body, DARK);
            }
            places.push((Press::Level(n), [at[0], at[1], size[0], size[1]]));
        }
        self.foot(&mut page, &mut places, size);
        (page, places)
    }

    /// What there is to be told, and the two buttons.
    fn foot(&self, page: &mut Page, places: &mut Vec<(Press, [f32; 4])>, size: (usize, usize)) {
        let (s, left, right) = Self::fits(size);
        let how = (Face::Plain, 17.0 * s);
        let strong = (Face::Bold, 18.0 * s);
        let mut folder = false;
        let small = self.card().and_then(advice::too_small);
        let (body, ink) = if !self.missing.is_empty() {
            let gone = self.missing.join(", ");
            let body = format!(
                "Faltan archivos en la carpeta «datos», o están a medias: {gone}. Vuelve a descomprimirlo todo y ábrelo desde la carpeta que sale, no desde dentro del comprimido."
            );
            (body, RED)
        } else if let Some(small) = small {
            (small, RED)
        } else if self.opening {
            (OPENING.into(), PAPER)
        } else if let Some(Err(why)) = &self.ended {
            (why.clone(), RED)
        } else if let Some(Ok(Some(name))) = &self.ended {
            folder = true;
            let from = [left - 16.0 * s, 690.0 * s];
            page.plate(from, [right - left + 32.0 * s, 94.0 * s], 10.0 * s, PLATE);
            page.write(strong, [left, 716.0 * s], DONE, PAPER);
            let whole = self.place.whole(name, strong, right - left);
            page.write(strong, [left, 743.0 * s], &whole, BRASS);
            let how = (Face::Plain, SMALL * s);
            page.write(how, [left, 769.0 * s], NOT_SENT, DIM);
            (String::new(), PAPER)
        } else {
            match &self.cards {
                Some(Err(why)) => (why.clone(), RED),
                Some(Ok(cards)) if cards.is_empty() => (advice::NO_CARD.into(), RED),
                _ => (HOW.into(), DIM),
            }
        };
        let body = lines(&body, how, right - left);
        for (k, line) in body.iter().take(FOOT).enumerate() {
            page.write(how, [left, (717.0 + 23.0 * k as f32) * s], line, ink);
        }
        let mut button = |what: Press, body: &str, x: f32, wide: f32, (back, ink): (Ink, Ink)| {
            let (at, size) = ([x, 791.0 * s], [wide, 46.0 * s]);
            page.plate(at, size, 10.0 * s, back);
            let how = (Face::Bold, 18.0 * s);
            page.write_round(how, [x + wide / 2.0, at[1] + 29.5 * s], body, ink);
            places.push((what, [at[0], at[1], size[0], size[1]]));
        };
        let on = if self.ready() {
            (LIT, DARK)
        } else {
            (PLATE, FAINT)
        };
        button(Press::Start, "Empezar", left, 220.0 * s, on);
        if folder {
            button(
                Press::Folder,
                "Abrir la carpeta de resultados",
                left + 236.0 * s,
                340.0 * s,
                (CHOSEN, PAPER),
            );
        }
        button(
            Press::Leave,
            "Salir",
            right - 130.0 * s,
            130.0 * s,
            (PLATE, PAPER),
        );
    }

    fn under(&self) -> Option<Press> {
        let [x, y] = self.mouse;
        let within = |[left, top, wide, high]: [f32; 4]| {
            x >= left && y >= top && x < left + wide && y < top + high
        };
        let mut all = self.places.iter();
        all.find(|(_, place)| within(*place)).map(|(what, _)| *what)
    }
}

/// Whether something is the one that is chosen.
fn mark(page: &mut Page, [x, y]: At, on: bool, s: f32) {
    let disc = |page: &mut Page, r: f32, ink: Ink| {
        page.plate([x - r * s, y - r * s], [2.0 * r * s; 2], r * s, ink);
    };
    disc(page, 8.0, if on { LIT } else { FAINT });
    disc(page, 6.0, NIGHT);
    if on {
        disc(page, 4.0, LIT);
    }
}

/// Some words, cut in lines no longer than that.
fn lines(body: &str, how: (Face, f32), wide: f32) -> Vec<String> {
    let mut made: Vec<String> = Vec::new();
    for word in body.split_whitespace() {
        if let Some(last) = made.last_mut() {
            let longer = format!("{last} {word}");
            if width(how.0, how.1, &longer) <= wide {
                *last = longer;
                continue;
            }
        }
        made.push(word.to_owned());
    }
    made
}

impl ApplicationHandler<Heard> for Menu {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.shown.is_none() {
            match Shown::new(events) {
                Ok(shown) => {
                    shown.window.request_redraw();
                    self.shown = Some(shown);
                }
                Err(wrong) => {
                    self.wrong = Some(wrong);
                    events.exit();
                }
            }
        }
    }

    fn new_events(&mut self, _events: &ActiveEventLoop, why: StartCause) {
        if let (StartCause::ResumeTimeReached { .. }, Some(shown)) = (why, &self.shown) {
            shown.window.request_redraw();
        }
    }

    fn about_to_wait(&mut self, events: &ActiveEventLoop) {
        // Still, it takes nothing from anybody.
        if self.shown.is_none() || !self.works() {
            events.set_control_flow(ControlFlow::Wait);
            return;
        }
        // Whatever else happens, when it was going to be: a mouse that moves doesn't stop it.
        let now = Instant::now();
        if self.next <= now {
            self.next = now + STEPS;
        }
        events.set_control_flow(ControlFlow::WaitUntil(self.next));
    }

    fn user_event(&mut self, events: &ActiveEventLoop, heard: Heard) {
        match heard {
            Heard::Cards(cards) => self.cards = Some(cards),
            Heard::Gauged(gauge) => {
                let traces = self.card().is_some_and(advice::traces);
                let whole = gauge.plain.is_some() && (gauge.traced.is_some() || !traces);
                // One that was stopped half way has nothing to say: it is asked for again
                // afterwards.
                if whole || !self.opening {
                    self.gauge = Some(gauge);
                }
            }
            // Nothing of ours is left on the screen: neither to be seen nor to be drawn.
            Heard::Opened => self.shown = None,
            Heard::Closed(how) => {
                let elsewhere = how.as_ref().is_err_and(|why| why == advice::ELSEWHERE);
                (self.opening, self.ended) = (false, Some(how));
                self.missing = self.place.missing();
                if elsewhere {
                    self.try_another();
                }
                if self.gauge.is_none() {
                    if let Some(card) = self.card().cloned() {
                        self.asking = Asking::default();
                        let (place, tell) = (self.place.clone(), self.tell.clone());
                        let asking = self.asking.clone();
                        std::thread::spawn(move || measure(&place, &card, &asking, &tell));
                    }
                }
                self.resumed(events);
            }
        }
        // One that was chosen before knowing that it can't be isn't chosen.
        self.picked &= self.never(self.level).is_none();
        if !self.picked {
            // Until there is one to recommend, the lightest: it is the one that always goes.
            self.level = self.suits().unwrap_or(0);
        }
        self.again();
    }

    fn window_event(&mut self, events: &ActiveEventLoop, _which: WindowId, event: WindowEvent) {
        match event {
            // Whoever shuts it while the museum comes up still sees the museum.
            WindowEvent::CloseRequested if self.opening => self.shown = None,
            WindowEvent::CloseRequested => events.exit(),
            WindowEvent::RedrawRequested => {
                if let Err(wrong) = self.paint() {
                    self.wrong = Some(wrong);
                    events.exit();
                }
                // It is painted: again, only when something changes.
                return;
            }
            WindowEvent::CursorMoved { position, .. } => {
                self.mouse = [position.x as f32, position.y as f32];
                return;
            }
            WindowEvent::MouseInput {
                state: ElementState::Pressed,
                button: MouseButton::Left,
                ..
            } if !self.opening => {
                if let Some(what) = self.under() {
                    self.press(events, what);
                }
            }
            WindowEvent::KeyboardInput {
                event:
                    KeyEvent {
                        logical_key: Key::Named(key),
                        state: ElementState::Pressed,
                        ..
                    },
                ..
            } if !self.opening => match key {
                NamedKey::Escape => events.exit(),
                NamedKey::Enter => self.start(),
                NamedKey::ArrowUp => self.step(true),
                NamedKey::ArrowDown => self.step(false),
                NamedKey::ArrowLeft | NamedKey::ArrowRight | NamedKey::Tab => {
                    self.what = 1 - self.what;
                }
                _ => return,
            },
            WindowEvent::ScaleFactorChanged { scale_factor, .. } => {
                if let Some(shown) = &mut self.shown {
                    shown.told(scale_factor);
                }
            }
            WindowEvent::Resized(_) | WindowEvent::Focused(_) | WindowEvent::Occluded(_) => {}
            _ => return,
        }
        self.again();
    }
}

/// Shows it until whoever is there leaves.
pub fn show(place: Place) -> Result<(), Error> {
    let events = EventLoop::<Heard>::with_user_event().build()?;
    events.set_control_flow(ControlFlow::Wait);
    let tell = events.create_proxy();
    let mut menu = Menu::new(place, tell.clone());
    ask_about(menu.place.clone(), menu.asking.clone(), tell);
    let ended = events.run_app(&mut menu);
    // Whoever leaves leaves nothing behind.
    menu.asking.stop();
    ended?;
    menu.wrong.map_or(Ok(()), Err)
}

/// What there is to say when not even the menu can be shown, for whoever opened it from the
/// desktop and has no terminal to read it in: with whatever the desktop has to say things, and
/// in a file beside the program.
pub fn aloud(place: &Place, said: &str) {
    let base = place.data.parent().unwrap_or(&place.data);
    let _ = std::fs::write(base.join("no-se-ha-abierto.txt"), format!("{said}\n"));
    const WAYS: [(&str, &[&str]); 4] = [
        (
            "zenity",
            &["--error", "--title=Silux", "--no-markup", "--text"],
        ),
        ("kdialog", &["--title", "Silux", "--error"]),
        ("xmessage", &["-center"]),
        ("notify-send", &["Silux"]),
    ];
    for (program, before) in WAYS {
        let mut asked = Command::new(program);
        asked.args(before).arg(said).stdin(Stdio::null());
        let ended = asked.stdout(Stdio::null()).stderr(Stdio::null()).status();
        if ended.is_ok_and(|ended| ended.success()) {
            return;
        }
    }
}

/// The menu as it would be seen, to a file: to look at it where there is no screen. What is told
/// of the cards is as `--about` says it; besides, how it was gauged, how big the window is, how
/// long something has been going on, and how the last one ended, a line to each.
pub fn picture(path: &Path, place: Place, told: &str) -> Result<(), Error> {
    let events = EventLoop::<Heard>::with_user_event().build()?;
    let mut menu = Menu::new(place, events.create_proxy());
    let of = |name: &str| {
        let mut all = told.lines().filter_map(|line| line.split_once('\t'));
        all.find(|(is, _)| *is == name).map(|(_, value)| value)
    };
    menu.cards = of("card").map(|_| Ok(advice::read(told)));
    menu.gauge = advice::gauge_of(told);
    menu.level = menu.suits().unwrap_or(0);
    menu.opening = of("opening").is_some();
    menu.ended = match (of("kept"), of("wrong")) {
        (Some(name), _) => Some(Ok(Some(name.to_owned()))),
        (_, Some(wrong)) => Some(Err(advice::why(wrong, None))),
        _ => None,
    };
    let number = |name: &str| of(name).and_then(|value| value.parse::<f32>().ok());
    let size = match (number("wide"), number("high")) {
        (Some(wide), Some(high)) => (wide as usize, high as usize),
        _ => ((SIZE.0 * 1.5) as usize, (SIZE.1 * 1.5) as usize),
    };
    let (mut page, _) = menu.page(size);
    if menu.works() {
        menu.moves(&mut page, number("gone").unwrap_or(0.8));
    }
    crate::kept::picture(path, (size.0 as u32, size.1 as u32), page.bytes())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// All that is written here has its letters: one that is missing leaves no hole to be seen.
    #[test]
    fn it_can_be_written_whole() {
        let mut all: Vec<&str> = Vec::new();
        all.extend(WHATS.iter().flat_map(|(_, a, b)| [*a, *b]));
        all.extend(CALLED.iter().flat_map(|(a, b, c)| [*a, *b, *c]));
        all.extend([
            GAUGING, LOOKING, NOT_GAUGED, OPENING, HOW, DONE, NOT_SENT, CUT_SHORT, NOT_KEPT,
        ]);
        all.extend(advice::SAID);
        for body in all {
            for c in body.chars().filter(|c| !"{}".contains(*c)) {
                let one = width(Face::Plain, 10.0, &c.to_string());
                assert!(one > 0.0, "there is no «{c}», of «{body}»");
            }
        }
    }

    /// All of it has room where it goes, in a window of its own size: any other is the same,
    /// bigger or smaller.
    #[test]
    fn it_all_has_room() {
        let wide = SIZE.0 - 96.0;
        for (_, _, more) in WHATS {
            let made = lines(&more.replace("{}", "13:33"), (Face::Plain, SMALL), 462.0);
            assert!(made.len() <= 2, "{more}");
        }
        for (name, _, more) in CALLED {
            let long = width(Face::Plain, SMALL, more);
            assert!(long < wide - 48.0 - 200.0, "{name}: {long}");
        }
        let own = [OPENING, HOW, CUT_SHORT, NOT_KEPT];
        for body in advice::SAID.into_iter().chain(own) {
            let made = lines(body, (Face::Plain, 17.0), wide);
            assert!(made.len() <= FOOT, "{body}");
        }
        assert!(width(Face::Plain, SMALL, NOT_SENT) < wide);
        for doing in [GAUGING, LOOKING, NOT_GAUGED] {
            assert!(width(Face::Bold, 17.0, doing) < wide - 120.0);
        }
    }

    /// As the web's own rule says what can be read: four and a half times as much light for what
    /// is small, and seven for most of it.
    #[test]
    fn it_can_be_read_over_all_there_is_behind() {
        let light = |ink: Ink| {
            let each = |v: f32| match v {
                v if v <= 0.040_45 => v / 12.92,
                v => ((v + 0.055) / 1.055).powf(2.4),
            };
            0.2126 * each(ink[0]) + 0.7152 * each(ink[1]) + 0.0722 * each(ink[2])
        };
        let over = |a: Ink, b: Ink| {
            let (a, b) = (light(a), light(b));
            (a.max(b) + 0.05) / (a.min(b) + 0.05)
        };
        // The brightest place there can be in the picture behind.
        let bright = [backdrop::MOST, backdrop::MOST, backdrop::MOST, 1.0];
        for back in [NIGHT, PLATE, CHOSEN, bright] {
            for ink in [PAPER, DIM, BRASS] {
                assert!(over(ink, back) > 7.0, "{ink:?} over {back:?}");
            }
            for ink in [FAINT, RED, LIT] {
                assert!(over(ink, back) > 4.5, "{ink:?} over {back:?}");
            }
        }
        assert!(over(DARK, LIT) > 7.0 && over(DARK, BRASS) > 7.0);
    }

    /// It goes in every screen with its buttons, and it isn't a stamp on a big one.
    #[test]
    fn it_is_as_big_as_the_screen_lets_it() {
        // 1080p, the same with the desktop at 150 % and at 200 %, an old laptop, 1440p, and 4K
        // with nothing made bigger.
        for (wide, high) in [
            (1920.0, 1080.0),
            (1280.0, 720.0),
            (960.0, 540.0),
            (1366.0, 768.0),
            (2560.0, 1440.0),
            (3840.0, 2160.0),
        ] {
            let much = fitting(wide, high);
            assert!(much * SIZE.0 <= wide * 0.95 && much * SIZE.1 <= high * 0.85);
            assert!(much * SIZE.1 >= high * 0.59, "{wide} × {high}: {much}");
        }
        assert_eq!(fitting(1920.0, 1080.0), 1.0);
        assert!(fitting(3840.0, 2160.0) > 1.5);
        // The smallest letters, in points of the screen: at 125 %, not as if it were at 200 %.
        let points = winit::dpi::PhysicalSize::new(1920, 1080);
        for scale in [1.0, 1.25, 1.5, 1.75, 2.0] {
            let much = sized(points, scale).unwrap().width / SIZE.0;
            assert!(much * SMALL * scale as f32 > 15.9, "{scale}");
        }
    }

    /// Of a long path, what is left is its end, that is what one looks for.
    #[test]
    fn where_the_results_are_is_said_whole_or_from_its_end() {
        let how = (Face::Bold, 18.0);
        let place = Place::of(Path::new("/a/very/long/way/to/where/it/was/unpacked"));
        let whole = place.whole("resultado-light.txt", how, 2000.0);
        assert_eq!(
            whole,
            "/a/very/long/way/to/where/it/was/unpacked/resultados/resultado-light.txt"
        );
        let short = place.whole("resultado-light.txt", how, 420.0);
        assert!(short.starts_with("…/") && short.ends_with("/resultados/resultado-light.txt"));
        assert!(width(how.0, how.1, &short) <= 420.0);
        let home = std::env::var("HOME").unwrap_or("/nowhere".into());
        let own = Place::of(&Path::new(&home).join("Silux-museo"));
        assert_eq!(
            own.whole("a.txt", how, 2000.0),
            "~/Silux-museo/resultados/a.txt"
        );
    }

    #[test]
    fn what_is_long_goes_in_several_lines() {
        let how = (Face::Plain, 14.0);
        let made = lines("uno dos tres cuatro cinco seis siete", how, 90.0);
        assert!(made.len() > 1);
        assert!(made.iter().all(|line| width(how.0, how.1, line) <= 90.0));
        assert_eq!(made.join(" "), "uno dos tres cuatro cinco seis siete");
    }

    #[test]
    fn a_test_goes_by_its_round_and_a_walk_goes_by_none() {
        let place = Place {
            data: "/there/datos".into(),
            results: "/there/resultados".into(),
        };
        let test = place.asked(What::Test, 1, None);
        assert!(test.windows(2).any(|two| two == ["--level", "normal"]));
        assert!(test.contains(&"--to-send".to_owned()));
        assert!(test.contains(&"/there/datos/ronda.txt".to_owned()));
        let walk = place.asked(What::Walk, 0, None);
        assert!(!walk
            .iter()
            .any(|word| word == "--test" || word == "--views"));
        assert!(walk.contains(&"--free".to_owned()) && !test.contains(&"--free".to_owned()));
        assert_eq!(LEVELS[MANY - 1].name, "extreme");
    }
}
