//! What a test shows: the figures in a corner while it goes on, and when it is over
//! what came out, with its table and its curve, beside the strip of paper on the
//! guard's desk. Only what it looks like: the sums are in `trial.rs`.
//!
//! What isn't known is a dash. Silux will send these words already translated; until
//! then they are here, all together.

use std::sync::mpsc::{sync_channel, Receiver, SyncSender};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;

use crate::ink::{width, At, Face, Ink, Page};
use crate::museum::ROOMS;
use crate::sensors::Seen;
use crate::slip::{PAGE, PAPER};
use crate::trial::{Moment, Part, Spread, Stage, Trial};

const PAPER_WHITE: Ink = [0.96, 0.93, 0.86, 1.0];
const DIM: Ink = [0.75, 0.71, 0.63, 1.0];
const FAINT: Ink = [0.96, 0.93, 0.86, 0.14];
const BRASS: Ink = [0.86, 0.71, 0.42, 1.0];
/// A valve's own light.
const LIT: Ink = [1.0, 0.62, 0.27, 1.0];
const RED: Ink = [0.93, 0.42, 0.33, 1.0];
const PLATE: Ink = [0.045, 0.040, 0.036, 0.74];

pub const NAMES: [&str; ROOMS.len()] = [
    "Mesa del vigilante",
    "Las válvulas",
    "Las cintas",
    "El patio",
];
const SHORT: [&str; ROOMS.len()] = ["MESA", "VÁLVULAS", "CINTAS", "PATIO"];
const SAID: [&str; ROOMS.len()] = ["La mesa", "Las válvulas", "Las cintas", "El patio"];
pub const NO_SCORE: &str = "Sin puntuación oficial todavía: el museo está en pruebas.";

/// That the processor held the card back, in which rooms and for how much of the time: what
/// comes out then isn't what the card can do. Nothing, if it didn't.
fn held_back(trial: &Trial) -> Option<String> {
    let with_its_share = |name: &str, part: Option<Part>| {
        let part = part.filter(Part::is_held_back)?;
        let share = said(part.waits.map(|waits| 100.0 * waits), 0);
        Some(format!("{} ({share} %)", name.to_lowercase()))
    };
    let rooms: Vec<_> = SAID
        .iter()
        .enumerate()
        .filter_map(|(n, name)| with_its_share(name, trial.part(Some(n))))
        .collect();
    let (last, others) = rooms.split_last()?;
    let there = match others {
        [] => last.clone(),
        _ if rooms.len() == SAID.len() => with_its_share("toda la ronda", trial.part(None))?,
        _ => format!("{} y {last}", others.join(", ")),
    };
    Some(format!(
        "Ha frenado el procesador: la gráfica lo esperó en {there}. No mide solo tu gráfica."
    ))
}

/// How much is taken of the card's memory, counted as Silux does (`render.size`): a card
/// of sixteen gigabytes doesn't say it has seventeen.
fn memory(taken: u64, all: u64) -> String {
    let gib = |bytes: u64| {
        let some = (bytes > 0).then(|| bytes as f32 / (1u64 << 30) as f32);
        said(some, 1)
    };
    format!("{} de {} GiB", gib(taken), gib(all))
}

/// A figure as it is read in Spanish, or a dash.
pub fn said(value: Option<f32>, after: usize) -> String {
    let Some(value) = value.filter(|value| value.is_finite()) else {
        return "—".into();
    };
    let plain = format!("{value:.after$}").replace('.', ",");
    let (whole, rest) = plain
        .split_once(',')
        .map_or((plain.as_str(), None), |(a, b)| (a, Some(b)));
    // Thousands apart, from five figures on: a clock reads better whole.
    let mut spaced = String::new();
    let many = whole.len();
    for (n, figure) in whole.chars().enumerate() {
        if n > 0 && many > 4 && (many - n) % 3 == 0 {
            spaced.push(' ');
        }
        spaced.push(figure);
    }
    match rest {
        Some(rest) => format!("{spaced},{rest}"),
        None => spaced,
    }
}

fn with(value: Option<f32>, after: usize, unit: &str) -> String {
    match value {
        Some(_) => format!("{} {unit}", said(value, after)),
        None => "—".into(),
    }
}

/// Minutes and seconds.
fn time(seconds: f32) -> String {
    let whole = seconds.max(0.0).ceil() as u32;
    format!("{}:{:02}", whole / 60, whole % 60)
}

/// The words that fit in there, with dots for the rest.
fn fitted(how: (Face, f32), body: &str, wide: f32) -> String {
    if width(how.0, how.1, body) <= wide {
        return body.to_owned();
    }
    let mut kept = body.to_owned();
    while kept.pop().is_some() {
        let with_dots = format!("{}…", kept.trim_end());
        if width(how.0, how.1, &with_dots) <= wide {
            return with_dots;
        }
    }
    kept
}

/// How the test is called, and what it is made on.
#[derive(Clone, Debug, Default)]
pub struct Heading {
    /// Out of `levels.rs`.
    pub level: String,
    pub size: (u32, u32),
    pub rays: bool,
    pub card: String,
    pub driver: String,
}

impl Heading {
    fn level(&self) -> &str {
        match self.level.as_str() {
            "light" => "Ligero",
            "normal" => "Normal",
            "normal-rays" => "Normal con rayos",
            "extreme" => "Extremo",
            _ if self.rays => "Personalizado, con rayos",
            _ => "Personalizado",
        }
    }

    fn size(&self) -> String {
        format!("{} × {}", self.size.0, self.size.1)
    }
}

/// How the round is shared among the rooms: which one, and from when to when.
pub type Stretches = Vec<(usize, f32, f32)>;

/// What the corner says at some moment.
#[derive(Clone)]
pub struct Now {
    /// Pictures a second in the last half a second.
    pub fps: Option<f32>,
    pub spread: Spread,
    pub least: Option<f32>,
    pub most: Option<f32>,
    pub seen: Seen,
    /// Bytes the engine has of the card's memory and how many it has, and triangles sent
    /// for the last picture.
    pub taken: u64,
    pub memory: u64,
    pub sent: u64,
    pub room: usize,
    /// Of the test; or nothing, for whoever is only having a look round.
    pub stage: Option<Stage>,
    pub laps: usize,
    pub left: f32,
    /// How many milliseconds high the curve is.
    pub height: f32,
}

/// Part of a page: from where, and how big.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Patch {
    pub from: [i32; 2],
    pub size: [i32; 2],
}

/// Where each thing of the corner is. Its page has all there may be, one under another:
/// the whole box, the one with only the pictures a second, and which keys there are. Which
/// is seen is only which part is shown, so a key changes nothing but that.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Corner {
    pub page: (usize, usize),
    pub whole: Patch,
    pub short: Patch,
    pub keys: Patch,
    /// Of the curve, from the corner of the whole box.
    pub curve: Patch,
    /// How far from the edges of the picture all of it goes.
    pub away: i32,
}

/// For a picture that high: always the same share of it, whatever it is.
pub fn corner(high: u32) -> Corner {
    let s = high as f32 / 1080.0;
    let whole = |v: f32| (v * s).round() as i32;
    let patch = |x, y, w, h| Patch {
        from: [whole(x), whole(y)],
        size: [whole(w), whole(h)],
    };
    Corner {
        page: (
            (226.0 * s).ceil() as usize + 1,
            (331.0 * s).ceil() as usize + 1,
        ),
        whole: patch(0.0, 0.0, 226.0, 235.0),
        short: patch(0.0, 239.0, 112.0, 44.0),
        keys: patch(0.0, 287.0, 160.0, 42.0),
        curve: patch(12.0, 167.0, 202.0, 40.0),
        away: whole(20.0),
    }
}

/// The pictures a second, big, always in the same place whatever they are.
fn big(page: &mut Page, top: f32, fps: Option<f32>, s: f32) {
    let how = (Face::Bold, 32.0 * s);
    let end = 12.0 * s + width(how.0, how.1, "888");
    page.write_to(how, [end, top + 33.0 * s], &said(fps, 0), PAPER_WHITE);
    let at = [end + 5.0 * s, top + 33.0 * s];
    page.write((Face::Plain, 11.5 * s), at, "FPS", DIM);
}

pub fn figures(now: &Now, high: u32) -> Page {
    let places = corner(high);
    let s = high as f32 / 1080.0;
    let mut page = Page::new(places.page.0, places.page.1);
    let plate = |page: &mut Page, patch: Patch| {
        let [from, size] = [patch.from, patch.size].map(|two| two.map(|v| v as f32));
        page.plate(from, size, 8.0 * s, PLATE);
    };
    let (left, right, middle) = (12.0 * s, 214.0 * s, 113.0 * s);
    plate(&mut page, places.whole);
    big(&mut page, 0.0, now.fps, s);
    let took = now.fps.filter(|fps| *fps > 0.0).map(|fps| 1000.0 / fps);
    let how = (Face::Bold, 14.0 * s);
    page.write_to(how, [right, 33.0 * s], &with(took, 1, "ms"), PAPER_WHITE);

    // A table of two columns: what each is on its left, and the figure ending always in
    // the same place, for it not to dance.
    let (name, value) = ((Face::Plain, 11.5 * s), (Face::Bold, 11.5 * s));
    let mut pair = |y: f32, column: usize, what: &str, says: String| {
        let (from, to) = match column {
            0 => (left, middle - 7.0 * s),
            1 => (middle + 7.0 * s, right),
            _ => (left, right),
        };
        page.write(name, [from, y * s], what, DIM);
        page.write_to(value, [to, y * s], &says, PAPER_WHITE);
    };
    let both = now.spread.figures();
    pair(53.0, 0, "media", said(both.map(|(mean, _)| mean), 0));
    pair(53.0, 1, "1 % bajo", said(both.map(|(_, low)| low), 0));
    pair(68.0, 2, "mejor medio segundo", said(now.most, 0));
    pair(83.0, 2, "peor medio segundo", said(now.least, 0));
    pair(106.0, 0, "uso", with(now.seen.busy, 0, "%"));
    pair(106.0, 1, "temp.", with(now.seen.degrees, 0, "°C"));
    pair(121.0, 0, "gasto", with(now.seen.watts, 0, "W"));
    pair(121.0, 1, "reloj", with(now.seen.megahertz, 0, "MHz"));
    pair(136.0, 2, "VRAM", memory(now.taken, now.memory));
    let millions = (now.sent > 0).then_some(now.sent as f32 / 1e6);
    pair(151.0, 2, "triángulos", with(millions, 1, "M"));
    let place = match now.stage {
        Some(Stage::Warming(_)) => "Preparando".to_owned(),
        Some(Stage::Going(lap, _)) if now.laps > 1 => {
            format!("{} · {}/{}", SAID[now.room.min(3)], lap + 1, now.laps)
        }
        _ => SAID[now.room.min(3)].to_owned(),
    };
    let left_to_go = now.stage.map_or(String::new(), |_| time(now.left));
    pair(224.0, 2, &place, left_to_go);

    rule(&mut page, [left, 90.5 * s], right - left, s);
    // Behind the curve, that the card draws; and how high it is.
    let [from, size] = [places.curve.from, places.curve.size].map(|two| two.map(|v| v as f32));
    page.plate(from, size, 3.0 * s, [0.96, 0.93, 0.86, 0.06]);
    let high = with(Some(now.height), 0, "ms");
    let at = [from[0] + 4.0 * s, from[1] + 10.0 * s];
    page.write((Face::Plain, 9.0 * s), at, &high, DIM);

    plate(&mut page, places.short);
    big(&mut page, places.short.from[1] as f32, now.fps, s);

    plate(&mut page, places.keys);
    for (y, body, ink) in [
        (17.0, "F3 datos · Esc salir", PAPER_WHITE),
        (33.0, "F3 stats · Esc quit", DIM),
    ] {
        let at = [12.0 * s, places.keys.from[1] as f32 + y * s];
        page.write(name, at, body, ink);
    }
    page
}

fn rule(page: &mut Page, at: At, wide: f32, s: f32) {
    page.plate(at, [wide, s.max(1.0)], 0.0, FAINT);
}

/// How big the page of what came out is, and where it goes.
pub fn sheet((wide, high): (u32, u32)) -> ((usize, usize), [i32; 2]) {
    let s = high as f32 / 1080.0;
    let (own, tall) = (1060.0 * s, 980.0 * s);
    let at = [wide as f32 - own - 50.0 * s, (high as f32 - tall) / 2.0];
    (
        (own.ceil() as usize, tall.ceil() as usize),
        at.map(|v| v.max(0.0).round() as i32),
    )
}

/// What came out. `saved`, where it was kept, if it was.
pub fn results(
    trial: &Trial,
    heading: &Heading,
    stretches: &Stretches,
    saved: Option<&str>,
    size: (u32, u32),
) -> Page {
    let ((wide, tall), _) = sheet(size);
    let s = size.1 as f32 / 1080.0;
    let mut page = Page::new(wide, tall);
    page.plate(
        [0.0, 0.0],
        [wide as f32, tall as f32],
        16.0 * s,
        [0.045, 0.040, 0.036, 0.86],
    );
    let (left, right) = (40.0 * s, wide as f32 - 40.0 * s);
    let plain = |size: f32| (Face::Plain, size * s);
    let bold = |size: f32| (Face::Bold, size * s);
    page.write(bold(30.0), [left, 62.0 * s], "Ronda de noche", PAPER_WHITE);
    if let Some(began) = trial.began {
        let when = format!("{}  {}", began.date(), began.clock());
        page.write_to(plain(15.0), [right, 60.0 * s], &when, DIM);
    }
    let mut what = format!("{} · {}", heading.level(), heading.size());
    if trial.laps > 1 {
        what += &format!(" · {} vueltas", trial.laps);
    }
    page.write(bold(17.0), [left, 92.0 * s], &what, BRASS);
    let on = format!("{} · {}", heading.card, heading.driver);
    let on = fitted(plain(14.0), &on, right - left);
    page.write(plain(14.0), [left, 116.0 * s], &on, DIM);

    let whole = trial.part(None);
    let of = |what: fn(&Part) -> Option<f32>| whole.as_ref().and_then(what);
    let mean = of(|part| Some(part.figures.mean));
    let end = page.write(
        bold(104.0),
        [left - 5.0 * s, 226.0 * s],
        &said(mean, 0),
        LIT,
    );
    page.write(bold(20.0), [end + 14.0 * s, 200.0 * s], "FPS", PAPER_WHITE);
    page.write(plain(15.0), [end + 14.0 * s, 224.0 * s], "de media", DIM);
    let four = [
        (said(of(|p| Some(p.figures.low)), 0), "1 % más bajo"),
        (said(of(|p| p.least), 0), "peor medio segundo"),
        (said(of(|p| p.most), 0), "mejor medio segundo"),
        (said(mean.map(|mean| 1000.0 / mean), 1), "ms por imagen"),
    ];
    for (n, (value, name)) in four.iter().enumerate() {
        let x = right - 165.0 * s * (4 - n) as f32 + 14.0 * s;
        page.write(bold(31.0), [x, 202.0 * s], value, PAPER_WHITE);
        page.write(plain(13.0), [x, 224.0 * s], name, DIM);
    }

    // First what changes what all the rest means.
    let notes = [held_back(trial), Some(NO_SCORE.to_owned())];
    let mut y = 262.0;
    for note in notes.into_iter().flatten() {
        page.plate([left, (y - 14.0) * s], [3.0 * s, 18.0 * s], 1.5 * s, RED);
        page.write(plain(14.5), [left + 14.0 * s, y * s], &note, RED);
        y += 26.0;
    }

    // The table: a row to each room, and then all of it.
    y += 18.0;
    let columns = [
        (310.0, "Hora"),
        (385.0, "FPS"),
        (500.0, "1 % más bajo"),
        (655.0, "Peor medio segundo"),
        (740.0, "Vatios"),
        (860.0, "Reloj"),
        (980.0, "Temp. máx."),
    ];
    page.write(plain(13.0), [left, y * s], "Sala", DIM);
    for (x, name) in columns {
        page.write_to(plain(13.0), [left + x * s, y * s], name, DIM);
    }
    y += 10.0;
    rule(&mut page, [left, y * s], right - left, s);
    for n in 0..=ROOMS.len() {
        let all = n == ROOMS.len();
        if all {
            rule(&mut page, [left, (y + 9.0) * s], right - left, s);
            y += 9.0;
        }
        y += 29.0;
        let part = if all { whole } else { trial.part(Some(n)) };
        let how = if all { bold(16.0) } else { plain(16.0) };
        let name = if all { "Toda la ronda" } else { NAMES[n] };
        page.write(how, [left, y * s], name, PAPER_WHITE);
        let hour = if all { None } else { trial.entered[n] };
        let of = |what: fn(&Part) -> Option<f32>| part.as_ref().and_then(what);
        let row = [
            match (all, hour) {
                (true, _) => String::new(),
                (_, Some(hour)) => hour.clock(),
                _ => "—".into(),
            },
            said(of(|p| Some(p.figures.mean)), 0),
            said(of(|p| Some(p.figures.low)), 0),
            said(of(|p| p.least), 0),
            with(of(|p| p.watts), 0, "W"),
            with(of(|p| p.megahertz), 0, "MHz"),
            with(of(|p| p.hottest), 0, "°C"),
        ];
        for (k, ((x, _), value)) in columns.iter().zip(row).enumerate() {
            let (how, ink) = match k {
                1 => (bold(16.0), LIT),
                0 => (plain(16.0), DIM),
                _ => (how, PAPER_WHITE),
            };
            page.write_to(how, [left + x * s, y * s], &value, ink);
        }
    }

    y += 48.0;
    page.write(
        bold(15.0),
        [left, y * s],
        "FPS a lo largo de la ronda",
        PAPER_WHITE,
    );
    let place = [
        left + 40.0 * s,
        (y + 18.0) * s,
        right,
        tall as f32 - 74.0 * s,
    ];
    chart(&mut page, place, (trial, stretches), mean, s);

    let foot = tall as f32 - 22.0 * s;
    let kept = match saved {
        Some(path) => format!("Guardado en {path}"),
        None => "No se ha podido guardar".into(),
    };
    let kept = fitted(plain(13.0), &kept, right - left - 120.0 * s);
    page.write(plain(13.0), [left, foot], &kept, DIM);
    page.write_to(plain(13.0), [right, foot], "Esc para salir", DIM);
    page
}

/// A round step for a scale that gets that high, for it to have from three to six.
fn step(most: f32) -> f32 {
    let steps = [5.0, 10.0, 20.0, 25.0, 50.0, 100.0, 200.0, 250.0, 500.0];
    *steps
        .iter()
        .find(|step| most / **step <= 5.5)
        .unwrap_or(&1000.0)
}

/// The curve, between those left, top, right and end: each round, and how each room did.
fn chart(
    page: &mut Page,
    [left, top, right, end]: [f32; 4],
    (trial, stretches): (&Trial, &Stretches),
    mean: Option<f32>,
    s: f32,
) {
    let small = (Face::Plain, 12.0 * s);
    let lasts = stretches.last().map_or(1.0, |(_, _, to)| to.max(1.0));
    let highest = trial.moments.iter().map(|m| m.fps).fold(10.0, f32::max);
    let step = step(highest);
    // Room over it for the names of the rooms.
    let most = (highest * 1.16 / step).ceil() * step;
    let at = |second: f32, fps: f32| {
        [
            left + (right - left) * (second / lasts).clamp(0.0, 1.0),
            end - (end - top) * (fps / most).clamp(0.0, 1.0),
        ]
    };
    for (n, (room, from, to)) in stretches.iter().enumerate() {
        let (a, b) = (at(*from, 0.0)[0], at(*to, 0.0)[0]);
        let much = if n % 2 == 0 { 0.055 } else { 0.020 };
        page.plate([a, top], [b - a, end - top], 0.0, [0.96, 0.93, 0.86, much]);
        let name = SHORT[(*room).min(3)];
        let how = (Face::Bold, 11.0 * s);
        if width(how.0, how.1, name) < b - a - 6.0 * s {
            page.write_round(how, [(a + b) / 2.0, top + 17.0 * s], name, DIM);
        }
    }
    let mut value = 0.0;
    while value <= most + 0.1 {
        let y = at(0.0, value)[1];
        rule(page, [left, y - 0.5 * s], right - left, s);
        page.write_to(
            small,
            [left - 9.0 * s, y + 4.0 * s],
            &said(Some(value), 0),
            DIM,
        );
        value += step;
    }
    let of_lap =
        |lap: usize| -> Vec<&Moment> { trial.moments.iter().filter(|m| m.lap == lap).collect() };
    let several = trial.laps > 1;
    for lap in 0..trial.laps {
        let line: Vec<At> = of_lap(lap).iter().map(|m| at(m.at - 0.25, m.fps)).collect();
        let (Some(first), Some(last), false) = (line.first(), line.last(), several) else {
            page.stroke(&line, 1.6 * s, [LIT[0], LIT[1], LIT[2], 0.55]);
            continue;
        };
        // A glow under it, that goes out on its way down.
        let mut under = line.clone();
        under.push([last[0], end]);
        under.push([first[0], end]);
        page.fill_by(&[under], |_, y| {
            let share = ((end - y) / (end - top)).clamp(0.0, 1.0);
            [LIT[0], LIT[1], LIT[2], 0.05 + 0.26 * share]
        });
        page.stroke(&line, 2.4 * s, LIT);
    }
    if let Some(mean) = mean {
        let y = at(0.0, mean)[1];
        let mut x = left;
        while x < right {
            let long = (7.0 * s).min(right - x);
            page.plate([x, y - 0.75 * s], [long, 1.5 * s], 0.0, PAPER_WHITE);
            x += 13.0 * s;
        }
        let body = format!("media {}", said(Some(mean), 0));
        tag(page, [right - 6.0 * s, y - 8.0 * s], &body, s, true);
    }
    // The worst half a second of all, that is what one looks for.
    let worst = trial.moments.iter().min_by(|a, b| a.fps.total_cmp(&b.fps));
    if let Some(worst) = worst {
        let spot = at(worst.at - 0.25, worst.fps);
        page.plate(
            [spot[0] - 4.5 * s, spot[1] - 4.5 * s],
            [9.0 * s; 2],
            4.5 * s,
            PAPER_WHITE,
        );
        page.plate(
            [spot[0] - 2.5 * s, spot[1] - 2.5 * s],
            [5.0 * s; 2],
            2.5 * s,
            RED,
        );
        let to_the_left = spot[0] > (left + right) / 2.0;
        let x = spot[0] + if to_the_left { -10.0 * s } else { 10.0 * s };
        let body = format!("lo peor: {}", said(Some(worst.fps), 0));
        let y = (spot[1] + 18.0 * s).min(end - 6.0 * s);
        tag(page, [x, y], &body, s, to_the_left);
    }
}

/// A few words on a plate of their own, for the curve not to go through them.
fn tag(page: &mut Page, at: At, body: &str, s: f32, ends_there: bool) {
    let how = (Face::Bold, 12.0 * s);
    let wide = width(how.0, how.1, body);
    let x = if ends_there { at[0] - wide } else { at[0] };
    let own = [0.045, 0.040, 0.036, 0.82];
    page.plate(
        [x - 5.0 * s, at[1] - 12.5 * s],
        [wide + 10.0 * s, 17.0 * s],
        4.0 * s,
        own,
    );
    page.write(how, [x, at[1]], body, PAPER_WHITE);
}

/// The same in a few lines, for whoever reads it where there is no picture.
pub fn plainly(trial: &Trial, heading: &Heading) -> String {
    let mut made = format!(
        "{} · {} · {}\n",
        heading.level(),
        heading.size(),
        heading.card
    );
    for n in 0..=ROOMS.len() {
        let (name, part) = match NAMES.get(n) {
            Some(name) => (*name, trial.part(Some(n))),
            None => ("Toda la ronda", trial.part(None)),
        };
        let of = |what: fn(&Part) -> Option<f32>| part.as_ref().and_then(what);
        made += &format!(
            "{name:<20}{:>6} FPS{:>6} el 1 % más bajo{:>6} el peor medio segundo{:>8}{:>8}\n",
            said(of(|p| Some(p.figures.mean)), 1),
            said(of(|p| Some(p.figures.low)), 1),
            said(of(|p| p.least), 1),
            with(of(|p| p.watts), 0, "W"),
            with(of(|p| p.hottest), 0, "°C"),
        );
    }
    let whole = trial.part(None);
    if let Some((mean, slow)) = whole.as_ref().and_then(|part| part.worked) {
        made += &format!(
            "Procesador: {} ms por imagen ({} en el 1 % más lento); él solo llegaría a {} FPS\n",
            said(Some(1000.0 * mean), 2),
            said(Some(1000.0 * slow), 2),
            said(whole.and_then(|part| part.at_most()), 0),
        );
    }
    if let Some(held) = held_back(trial) {
        made += &format!("{held}\n");
    }
    made + NO_SCORE
}

/// The strip of paper: what the watchman's clock prints of the round, with the hour
/// each room was gone into and what the card did in it. All of it, as it was.
pub fn paper(trial: &Trial) -> Page {
    let mut page = Page::new(PAGE.0, PAGE.1);
    let (wide, tall) = (PAPER as f32, PAGE.1 as f32);
    const INK: Ink = [0.115, 0.125, 0.225, 0.93];
    const STAMP: Ink = [0.700, 0.130, 0.095, 0.92];
    page.plate([0.0, 0.0], [wide, tall], 0.0, [0.925, 0.902, 0.836, 1.0]);
    // The shadow on its right: dark by the paper, and nothing a little further.
    let dark = |x: f32, _: f32| {
        let share = 1.0 - ((x - wide - 4.0) / 56.0).clamp(0.0, 1.0);
        [0.0, 0.0, 0.0, 0.62 * share * share]
    };
    let beside = vec![
        [wide, 0.0],
        [PAGE.0 as f32, 0.0],
        [PAGE.0 as f32, tall],
        [wide, tall],
    ];
    page.fill_by(&[beside], dark);
    let middle = wide / 2.0;
    let (left, right) = (56.0, wide - 56.0);
    let line = |page: &mut Page, y: f32| page.plate([left, y], [right - left, 3.0], 0.0, INK);

    let mut y = 0.150 * tall;
    page.write_round((Face::TypedBold, 60.0), [middle, y], "RONDA DE NOCHE", INK);
    page.write_round((Face::Typed, 37.0), [middle, y + 54.0], "NIGHT WATCH", INK);
    y += 122.0;
    if let Some(began) = trial.began {
        page.write_round((Face::Typed, 37.0), [middle, y], &began.date(), INK);
    }
    y += 44.0;
    line(&mut page, y);
    y += 74.0;
    let how = (Face::Typed, 39.0);
    let dot = width(how.0, how.1, ".");
    for (n, name) in SHORT.iter().enumerate() {
        let hour = trial.entered[n].map_or("—".into(), |hour| hour.clock());
        let ends = page.write(how, [left, y], name, INK) + dot * 0.5;
        let begins = right - width(how.0, how.1, &hour) - dot * 0.5;
        let dots = ((begins - ends) / dot).floor().max(0.0) as usize;
        page.write_to(how, [begins, y], &".".repeat(dots), INK);
        page.write_to(how, [right, y], &hour, INK);
        let fps = trial.part(Some(n)).map(|part| part.figures.mean);
        page.write_to(
            (Face::TypedBold, 39.0),
            [right, y + 50.0],
            &with(fps, 0, "FPS"),
            INK,
        );
        y += 124.0;
    }
    y -= 18.0;
    line(&mut page, y);
    y += 218.0;
    let whole = trial.part(None);
    let mean = said(whole.map(|part| part.figures.mean), 0);
    page.write_round((Face::Bold, 212.0), [middle, y], &mean, STAMP);
    page.write_round(
        (Face::TypedBold, 40.0),
        [middle, y + 74.0],
        "FPS DE MEDIA",
        INK,
    );
    page.write_round((Face::Typed, 34.0), [middle, y + 122.0], "AVERAGE FPS", INK);
    y += 176.0;
    line(&mut page, y);
    y += 76.0;
    for (body, how) in [
        ("SIN PUNTUACIÓN OFICIAL", (Face::TypedBold, 34.0)),
        ("NO OFFICIAL SCORE YET", (Face::Typed, 34.0)),
    ] {
        page.write_round(how, [middle, y], body, STAMP);
        y += 48.0;
    }
    y += 44.0;
    page.write_round((Face::Typed, 30.0), [middle, y], "RELOJ Nº 74589", INK);
    page
}

/// How much of the corner is seen: F3 goes from one to the next.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Shown {
    All,
    Pictures,
    Nothing,
}

impl Shown {
    pub fn next(self) -> Self {
        match self {
            Self::All => Self::Pictures,
            Self::Pictures => Self::Nothing,
            Self::Nothing => Self::All,
        }
    }

    /// Which part of its page that is.
    pub fn patch(self, places: &Corner) -> Patch {
        match self {
            Self::All => places.whole,
            Self::Pictures => places.short,
            Self::Nothing => Patch::default(),
        }
    }
}

/// Writes the corner on a thread of its own, seen or not: a millisecond of letters would
/// be one more for the picture it fell on.
pub struct Scribe {
    to: Option<SyncSender<(Now, u32)>>,
    done: Arc<Mutex<Option<Page>>>,
    thread: Option<JoinHandle<()>>,
}

impl Default for Scribe {
    fn default() -> Self {
        let (to, from): (_, Receiver<(Now, u32)>) = sync_channel(1);
        let done = Arc::new(Mutex::new(None));
        let into = done.clone();
        let thread = std::thread::spawn(move || {
            for (now, high) in from {
                let page = figures(&now, high);
                if let Ok(mut into) = into.lock() {
                    *into = Some(page);
                }
            }
        });
        Self {
            to: Some(to),
            done,
            thread: Some(thread),
        }
    }
}

impl Scribe {
    /// If it is still at the one before, this one is left out.
    pub fn ask(&self, now: Now, high: u32) {
        if let Some(to) = &self.to {
            let _ = to.try_send((now, high));
        }
    }

    pub fn done(&self) -> Option<Page> {
        self.done.try_lock().ok()?.take()
    }
}

impl Drop for Scribe {
    fn drop(&mut self) {
        // With nobody to ask it anything, it ends.
        self.to = None;
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::trial::Picture;

    #[test]
    fn figures_are_said_as_they_are_read() {
        assert_eq!(said(Some(9.74), 1), "9,7");
        assert_eq!(said(Some(2950.4), 0), "2950");
        assert_eq!(said(Some(1_234_567.0), 0), "1 234 567");
        assert_eq!(said(None, 0), "—");
        assert_eq!(said(Some(f32::NAN), 0), "—");
        assert_eq!(
            (with(None, 0, "W"), with(Some(300.0), 0, "W")),
            ("—".into(), "300 W".into())
        );
        assert_eq!((time(71.2), time(-3.0)), ("1:12".into(), "0:00".into()));
    }

    /// What an RX 9070 XT says it has, as Silux tells it.
    #[test]
    fn a_card_of_sixteen_does_not_say_seventeen() {
        assert_eq!(memory(4_402_341_478, 17_095_983_104), "4,1 de 15,9 GiB");
        assert_eq!(memory(0, 0), "— de — GiB");
    }

    #[test]
    fn a_long_name_ends_in_dots_and_fits() {
        let how = (Face::Plain, 14.0);
        let long = "A graphics card with a name that goes on and on";
        let kept = fitted(how, long, 120.0);
        assert!(kept.ends_with('…') && width(how.0, how.1, &kept) <= 120.0);
        assert_eq!(fitted(how, "short", 120.0), "short");
    }

    #[test]
    fn a_scale_has_a_few_round_steps() {
        for most in [7.0, 31.0, 58.0, 104.0, 163.0, 240.0, 900.0] {
            let many = most / step(most);
            assert!((1.0..=5.5).contains(&many), "{most}: {many}");
        }
    }

    fn trial(laps: usize) -> Trial {
        let mut trial = Trial::new(laps, 20.0);
        while !trial.is_over() {
            let picture = Picture {
                took: 0.02,
                room: (trial.moment() / 5.0) as usize % 4,
                ..Picture::default()
            };
            trial.go_on(picture, Seen::default(), || None);
        }
        trial
    }

    /// It is said where and how much, it fits in its line, and nothing is said if the card
    /// never waited.
    #[test]
    fn what_the_processor_held_back_is_said() {
        let held = |rooms: &[usize]| {
            let mut trial = Trial::new(1, 20.0);
            while !trial.is_over() {
                let room = (trial.moment() / 5.0) as usize % 4;
                let starved = rooms.contains(&room);
                let picture = Picture {
                    took: 0.02,
                    card: Some(if starved { 0.0176 } else { 0.0199 }),
                    room,
                    worked: 0.015,
                    starved,
                };
                trial.go_on(picture, Seen::default(), || None);
            }
            held_back(&trial)
        };
        assert_eq!(held(&[]), None);
        let one = held(&[1]).expect("it was held back");
        assert!(one.contains("en las válvulas (12 %)."), "{one}");
        let three = held(&[0, 1, 3]).expect("it was held back");
        let there = "en la mesa (12 %), las válvulas (12 %) y el patio (12 %).";
        assert!(three.contains(there), "{three}");
        let all = held(&[0, 1, 2, 3]).expect("it was held back");
        assert!(all.contains("en toda la ronda (12 %)."), "{all}");
        for said in [one, three, all] {
            assert!(width(Face::Plain, 14.5, &said) <= 1060.0 - 94.0, "{said}");
        }
    }

    fn nothing(laps: usize) -> Now {
        Now {
            fps: None,
            spread: Spread::default(),
            least: None,
            most: None,
            seen: Seen::default(),
            taken: 0,
            memory: 0,
            sent: 0,
            room: 1,
            stage: (laps == 1).then_some(Stage::Warming(1.0)),
            laps,
            left: 60.0,
            height: 20.0,
        }
    }

    /// Whatever it says, each figure of the table ends where it did: only its own points
    /// change, and never those beside it.
    #[test]
    fn the_figures_do_not_dance() {
        let page = |fps: f32, watts: f32| {
            let mut now = nothing(1);
            (now.fps, now.seen.watts) = (Some(fps), Some(watts));
            figures(&now, 1080)
        };
        let (one, other) = (page(98.0, 98.0), page(143.0, 304.0));
        let same = |from: [usize; 2], to: [usize; 2]| {
            (from[1]..to[1]).all(|y| (from[0]..to[0]).all(|x| one.point(x, y) == other.point(x, y)))
        };
        // The unit after the figure, and the names on its left.
        assert!(same([80, 8], [112, 36]) && same([95, 111], [106, 123]));
        assert!(same([12, 111], [44, 123]) && !same([50, 111], [94, 123]));
    }

    /// All of the corner fits in its page, and one thing isn't over another.
    #[test]
    fn each_part_of_the_corner_has_its_own_place() {
        for high in [720, 800, 1080, 1440, 2160] {
            let places = corner(high);
            let end = |patch: Patch, k: usize| patch.from[k] + patch.size[k];
            for patch in [places.whole, places.short, places.keys] {
                assert!(end(patch, 0) as usize <= places.page.0);
                assert!(end(patch, 1) as usize <= places.page.1);
            }
            assert!(end(places.whole, 1) <= places.short.from[1]);
            assert!(end(places.short, 1) <= places.keys.from[1]);
            assert!(end(places.curve, 1) <= end(places.whole, 1));
            // Small: hardly more than a tenth of the picture across.
            assert!(places.whole.size[0] * 7 < (high * 16 / 9) as i32);
        }
    }

    /// Of any size and with nothing known of the card, all of it is written in its page.
    #[test]
    fn it_is_written_whatever_there_is() {
        let stretches: Stretches = (0..4)
            .map(|n| (n, n as f32 * 5.0, n as f32 * 5.0 + 5.0))
            .collect();
        for (size, laps) in [((1280, 800), 1), ((1920, 1080), 3), ((3840, 2160), 1)] {
            let trial = trial(laps);
            let page = results(&trial, &Heading::default(), &stretches, None, size);
            let ((wide, high), [x, y]) = sheet(size);
            assert_eq!((page.wide, page.high), (wide, high));
            assert!(x >= 0 && y >= 0 && x as usize + wide <= size.0 as usize);
            let page = figures(&nothing(laps), size.1);
            assert_eq!((page.wide, page.high), corner(size.1).page);
        }
        let page = paper(&trial(1));
        assert_eq!((page.wide, page.high), PAGE);
        assert_eq!(page.point(10, 10)[3], 255);
        assert!(page.point(PAPER + 6, 100)[3] > page.point(PAPER + 40, 100)[3]);
    }

    #[test]
    fn the_scribe_leaves_what_it_writes() {
        let scribe = Scribe::default();
        assert!(scribe.done().is_none());
        drop(scribe);
    }
}
