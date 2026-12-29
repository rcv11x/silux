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

use winit::application::ApplicationHandler;
use winit::event::{ElementState, KeyEvent, MouseButton, WindowEvent};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop, EventLoopProxy};
use winit::keyboard::{Key, NamedKey};
use winit::window::{Window, WindowId};

use crate::advice::{self, Card, Gauge, Speed};
use crate::gpu::Error;
use crate::ink::{width, At, Face, Ink, Page};
use crate::levels::LEVELS;

const NIGHT: Ink = [0.052, 0.047, 0.042, 1.0];
const PLATE: Ink = [0.115, 0.102, 0.088, 1.0];
const CHOSEN: Ink = [0.215, 0.165, 0.105, 1.0];
const PAPER: Ink = [0.96, 0.93, 0.86, 1.0];
const DIM: Ink = [0.70, 0.66, 0.58, 1.0];
const FAINT: Ink = [0.40, 0.37, 0.33, 1.0];
const BRASS: Ink = [0.86, 0.71, 0.42, 1.0];
const LIT: Ink = [1.0, 0.62, 0.27, 1.0];
const RED: Ink = [0.95, 0.48, 0.38, 1.0];
const DARK: Ink = [0.10, 0.07, 0.04, 1.0];

/// How big it is, before the desktop's own scale.
const SIZE: (f32, f32) = (980.0, 720.0);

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

    /// How that folder is called, to find it.
    fn called(&self) -> String {
        let name = self.results.file_name().unwrap_or_default();
        name.to_string_lossy().into_owned()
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

const WHATS: [(What, &str, &str); 2] = [
    (
        What::Test,
        "La prueba",
        "Una ronda por todo el museo, de unos tres minutos y medio. Al acabar, los resultados.",
    ),
    (
        What::Walk,
        "Paseo libre",
        "A tu ritmo y sin medir nada. Las teclas salen en pantalla al empezar.",
    ),
];

/// As many as there are to choose: the made to measure ones aren't for here.
const MANY: usize = 4;
const CALLED: [(&str, &str); MANY] = [
    ("Ligero", "1080p"),
    ("Normal", "1440p"),
    ("Normal con rayos", "1440p, con trazado de rayos"),
    (
        "Extremo",
        "4K, con trazado de rayos. Para gráficas muy potentes",
    ),
];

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
        let cards = asking.said(&["--about"]).map(|told| advice::read(&told));
        let first = cards.as_ref().ok().and_then(|cards| cards.first().cloned());
        let _ = tell.send_event(Heard::Cards(cards));
        if let Some(card) = first {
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
    let traced = if card.rays { gauge(true) } else { None };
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
            let mut kept = None;
            if let Some(out) = child.stdout.take() {
                for line in BufReader::new(out).lines().map_while(Result::ok) {
                    if line.contains("triangles, loaded in") {
                        let _ = tell.send_event(Heard::Opened);
                    }
                    if let Some(name) = line.strip_prefix("to send: ") {
                        kept = Some(name.to_owned());
                    }
                }
            }
            let status = child.wait().map_err(|wrong| wrong.to_string())?;
            let wrong = wrong.and_then(|thread| thread.join().ok());
            if status.success() {
                return Ok(kept);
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

struct Shown {
    window: Rc<Window>,
    /// Kept for as long as what it paints on.
    _context: softbuffer::Context<Rc<Window>>,
    surface: softbuffer::Surface<Rc<Window>, Rc<Window>>,
}

impl Shown {
    fn new(events: &ActiveEventLoop) -> Result<Self, Error> {
        // On a small screen, or one that makes everything big, with room round it for the
        // desktop's own bars: its last button is at the foot. The smallest, if there are several.
        let room = events.available_monitors().map(|one| {
            let size = one.size().to_logical::<f32>(one.scale_factor());
            (size.width * 0.94 / SIZE.0).min(size.height * 0.84 / SIZE.1)
        });
        let much = room.filter(|much| *much > 0.0).fold(1.0, f32::min);
        let size = winit::dpi::LogicalSize::new(SIZE.0 * much, SIZE.1 * much);
        let about = Window::default_attributes()
            .with_title("Silux: el museo de noche")
            .with_inner_size(size);
        let window = Rc::new(events.create_window(about)?);
        let context =
            softbuffer::Context::new(window.clone()).map_err(|wrong| wrong.to_string())?;
        let surface = softbuffer::Surface::new(&context, window.clone());
        Ok(Self {
            window,
            _context: context,
            surface: surface.map_err(|wrong| wrong.to_string())?,
        })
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
    wrong: Option<Error>,
}

impl Menu {
    fn new(place: Place, tell: EventLoopProxy<Heard>) -> Self {
        Self {
            missing: place.missing(),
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
    fn never(&self, level: usize) -> Option<&'static str> {
        advice::never(self.card()?, &LEVELS[level])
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

    fn again(&self) {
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
        let (page, places) = self.page((size.width as usize, size.height as usize));
        self.places = places;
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

    /// All that is seen, and what in it can be pressed.
    fn page(&self, (wide, high): (usize, usize)) -> (Page, Vec<(Press, [f32; 4])>) {
        let s = (wide as f32 / SIZE.0).min(high as f32 / SIZE.1);
        let mut page = Page::new(wide, high);
        page.plate([0.0; 2], [wide as f32, high as f32], 0.0, NIGHT);
        let mut places = Vec::new();
        let plain = |size: f32| (Face::Plain, size * s);
        let bold = |size: f32| (Face::Bold, size * s);
        let (left, right) = (48.0 * s, (SIZE.0 - 48.0) * s);
        page.write(bold(38.0), [left, 74.0 * s], "Silux", LIT);
        page.write(
            plain(19.0),
            [left + 112.0 * s, 74.0 * s],
            "El museo de noche",
            PAPER,
        );
        match self.cards.as_ref() {
            None => page.write_to(plain(14.0), [right, 74.0 * s], "Mirando tu gráfica…", DIM),
            Some(Ok(cards)) if cards.is_empty() => {}
            Some(Err(_)) => {}
            Some(Ok(cards)) => {
                let card = &cards[0];
                page.write_to(bold(14.0), [right, 58.0 * s], &card.name, PAPER);
                let much = format!("{} GB de memoria gráfica", advice::gigabytes(card.memory));
                page.write_to(plain(13.0), [right, 77.0 * s], &much, DIM);
            }
        }
        page.write(bold(16.0), [left, 124.0 * s], "¿Qué quieres hacer?", BRASS);
        let each = (right - left - 16.0 * s) / 2.0;
        for (n, (_, name, more)) in WHATS.iter().enumerate() {
            let at = [left + n as f32 * (each + 16.0 * s), 138.0 * s];
            let size = [each, 92.0 * s];
            let on = n == self.what;
            page.plate(at, size, 10.0 * s, if on { CHOSEN } else { PLATE });
            mark(&mut page, [at[0] + 24.0 * s, at[1] + 28.0 * s], on, s);
            page.write(
                bold(18.0),
                [at[0] + 44.0 * s, at[1] + 34.0 * s],
                name,
                PAPER,
            );
            for (k, line) in lines(more, plain(13.5), each - 64.0 * s).iter().enumerate() {
                let y = at[1] + (57.0 + 18.0 * k as f32) * s;
                page.write(plain(13.5), [at[0] + 44.0 * s, y], line, DIM);
            }
            places.push((Press::What(n), [at[0], at[1], size[0], size[1]]));
        }
        page.write(bold(16.0), [left, 268.0 * s], "Calidad", BRASS);
        let suits = self.suits();
        if self.card().is_some() && self.gauge.is_none() {
            let body = "Midiendo tu gráfica para recomendarte una. La primera vez tarda un poco…";
            page.write_to(plain(13.0), [right, 268.0 * s], body, DIM);
        }
        for (n, (name, what)) in CALLED.iter().enumerate() {
            let at = [left, (282.0 + 66.0 * n as f32) * s];
            let size = [right - left, 58.0 * s];
            let never = self.never(n);
            let on = n == self.level && never.is_none();
            page.plate(at, size, 10.0 * s, if on { CHOSEN } else { PLATE });
            mark(&mut page, [at[0] + 24.0 * s, at[1] + 24.0 * s], on, s);
            let ink = if never.is_some() { FAINT } else { PAPER };
            let end = page.write(bold(17.0), [at[0] + 44.0 * s, at[1] + 30.0 * s], name, ink);
            page.write(
                plain(14.0),
                [end + 14.0 * s, at[1] + 30.0 * s],
                what,
                if never.is_some() { FAINT } else { DIM },
            );
            if suits == Some(n) {
                let how = bold(13.0);
                let body = "Recomendada para tu gráfica";
                let long = width(how.0, how.1, body) + 22.0 * s;
                let from = [right - long - 14.0 * s, at[1] + 13.0 * s];
                page.plate(from, [long, 24.0 * s], 12.0 * s, BRASS);
                page.write(how, [from[0] + 11.0 * s, from[1] + 17.0 * s], body, DARK);
            }
            let warns = self
                .card()
                .map(|card| advice::warns(card, self.gauge, &LEVELS[n]));
            let (body, ink) = match (never, warns.flatten()) {
                (Some(never), _) => (never.to_owned(), RED),
                (None, Some(warns)) => (warns, RED),
                (None, None) => (String::new(), DIM),
            };
            page.write(
                plain(13.0),
                [at[0] + 44.0 * s, at[1] + 49.0 * s],
                &body,
                ink,
            );
            places.push((Press::Level(n), [at[0], at[1], size[0], size[1]]));
        }
        self.foot(&mut page, &mut places, s);
        (page, places)
    }

    /// What there is to be told, and the two buttons.
    fn foot(&self, page: &mut Page, places: &mut Vec<(Press, [f32; 4])>, s: f32) {
        let (left, right) = (48.0 * s, (SIZE.0 - 48.0) * s);
        let how = (Face::Plain, 14.0 * s);
        let mut folder = false;
        let (body, ink) = if !self.missing.is_empty() {
            let gone = self.missing.join(", ");
            let body = format!(
                "Faltan archivos en la carpeta «datos», o están a medias: {gone}. Vuelve a descomprimirlo todo y ábrelo desde la carpeta que sale, no desde dentro del comprimido."
            );
            (body, RED)
        } else if self.opening {
            (
                "Abriendo el museo… La primera vez puede tardar un rato.".into(),
                PAPER,
            )
        } else if let Some(Err(why)) = &self.ended {
            (why.clone(), RED)
        } else if let Some(Ok(Some(name))) = &self.ended {
            folder = true;
            let within = self.place.called();
            let body = format!("Los resultados están en la carpeta «{within}», en {name}. No se ha enviado nada: si quieres compartirlos, manda ese archivo.");
            (body, PAPER)
        } else {
            match &self.cards {
                Some(Err(why)) => (why.clone(), RED),
                Some(Ok(cards)) if cards.is_empty() => (advice::NO_CARD.into(), RED),
                _ => ("Con las flechas y Intro, o con el ratón. Dentro del museo, Esc para volver aquí.".into(), DIM),
            }
        };
        for (k, line) in lines(&body, how, right - left).iter().take(4).enumerate() {
            page.write(how, [left, (574.0 + 20.0 * k as f32) * s], line, ink);
        }
        let mut button = |what: Press, body: &str, x: f32, wide: f32, (back, ink): (Ink, Ink)| {
            let (at, size) = ([x, 656.0 * s], [wide, 42.0 * s]);
            page.plate(at, size, 10.0 * s, back);
            let how = (Face::Bold, 16.0 * s);
            page.write_round(how, [x + wide / 2.0, at[1] + 27.0 * s], body, ink);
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
                "Abrir la carpeta",
                left + 236.0 * s,
                200.0 * s,
                (PLATE, PAPER),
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

    fn user_event(&mut self, events: &ActiveEventLoop, heard: Heard) {
        match heard {
            Heard::Cards(cards) => self.cards = Some(cards),
            Heard::Gauged(gauge) => {
                let traces = self.card().is_some_and(|card| card.rays);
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
            WindowEvent::Resized(_)
            | WindowEvent::ScaleFactorChanged { .. }
            | WindowEvent::Focused(_)
            | WindowEvent::Occluded(_) => {}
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

/// The menu as it would be seen, to a file: to look at it where there is no screen.
pub fn picture(path: &Path, place: Place, told: &str, scale: f32) -> Result<(), Error> {
    let events = EventLoop::<Heard>::with_user_event().build()?;
    let mut menu = Menu::new(place, events.create_proxy());
    menu.cards = Some(Ok(advice::read(told)));
    menu.gauge = advice::gauge_of(told);
    menu.level = menu.suits().unwrap_or(0);
    let size = ((SIZE.0 * scale) as usize, (SIZE.1 * scale) as usize);
    let (page, _) = menu.page(size);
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
        all.extend(CALLED.iter().flat_map(|(a, b)| [*a, *b]));
        all.extend(advice::SAID);
        for body in all {
            for c in body.chars() {
                let one = width(Face::Plain, 10.0, &c.to_string());
                assert!(one > 0.0, "there is no «{c}», of «{body}»");
            }
        }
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
