//! What a test shows when it is over: what came out, with its table and its curve, beside
//! the strip of paper on the guard's desk. Only what it looks like: the sums are in
//! `trial.rs`, and what is seen while it goes on, in `corner.rs`.
//!
//! What isn't known is a dash. Silux will send these words already translated; until
//! then they are here, all together.

use crate::ink::{width, At, Face, Ink, Page};
use crate::museum::{Stretches, ROOMS};
use crate::slip::{PAGE, PAPER};
use crate::trial::{Moment, Part, Trial};

const PAPER_WHITE: Ink = [0.96, 0.93, 0.86, 1.0];
const DIM: Ink = [0.75, 0.71, 0.63, 1.0];
const FAINT: Ink = [0.96, 0.93, 0.86, 0.14];
const BRASS: Ink = [0.86, 0.71, 0.42, 1.0];
/// A valve's own light.
const LIT: Ink = [1.0, 0.62, 0.27, 1.0];
const RED: Ink = [0.93, 0.42, 0.33, 1.0];

pub const NO_SCORE: &str = "Sin puntuación oficial todavía: el museo está en pruebas.";
/// With more rooms than these, each takes up less on the paper and has its number in the table,
/// for the curve to say it where a name has no room.
const FEW: usize = 5;

/// That the processor held the card back, in which rooms and for how much of the time: what
/// comes out then isn't what the card can do. Nothing, if it didn't.
fn held_back(trial: &Trial) -> Option<String> {
    let with_its_share = |name: &str, part: Option<Part>| {
        let part = part.filter(Part::is_held_back)?;
        let share = said(part.waits.map(|waits| 100.0 * waits), 0);
        Some(format!("{name} ({share} %)"))
    };
    let all = trial.order.iter();
    let rooms: Vec<_> = all
        .filter_map(|room| with_its_share(ROOMS[*room].there, trial.part(Some(*room))))
        .collect();
    let (last, others) = rooms.split_last()?;
    let there = match others {
        [] => last.clone(),
        _ if rooms.len() == trial.order.len() => with_its_share("toda la ronda", trial.part(None))?,
        // All of them would have no room in a line.
        [_, _, _, ..] => format!("{} de las {} salas", rooms.len(), trial.order.len()),
        _ => format!("{} y {last}", others.join(", ")),
    };
    Some(format!(
        "Ha frenado el procesador: la gráfica lo esperó en {there}. No mide solo tu gráfica."
    ))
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

fn rule(page: &mut Page, at: At, wide: f32, s: f32) {
    page.plate(at, [wide, s.max(1.0)], 0.0, FAINT);
}

/// All of a window while the museum is read: the first time, the card's programs have to be made
/// too, and that takes a while.
pub fn wait(size: ash::vk::Extent2D) -> Page {
    let (wide, high) = (size.width as f32, size.height as f32);
    let s = high / 1080.0;
    let mut page = Page::new(size.width as usize, size.height as usize);
    page.plate([0.0; 2], [wide, high], 0.0, [0.020, 0.018, 0.016, 1.0]);
    let middle = |down: f32| [wide / 2.0, high / 2.0 + down * s];
    page.write_round(
        (Face::Bold, 34.0 * s),
        middle(0.0),
        "Abriendo el museo…",
        LIT,
    );
    let more = "La primera vez puede tardar cerca de un minuto.";
    page.write_round((Face::Plain, 18.0 * s), middle(40.0), more, DIM);
    page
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

/// What came out. `saved`, where it was kept, if it was: the place and, if it goes in a line of
/// its own, the file.
pub fn results(
    trial: &Trial,
    heading: &Heading,
    stretches: &Stretches,
    saved: &[String],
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
    let many = trial.order.len();
    let (tall_row, letter) = if many > FEW {
        (24.0, 15.0)
    } else {
        (29.0, 16.0)
    };
    for (n, room) in (trial.order.iter().copied().map(Some))
        .chain([None])
        .enumerate()
    {
        let all = room.is_none();
        if all {
            rule(&mut page, [left, (y + 9.0) * s], right - left, s);
            y += 9.0;
        }
        y += tall_row;
        let part = trial.part(room);
        let how = if all { bold(letter) } else { plain(letter) };
        let name = room.map_or("Toda la ronda", |room| ROOMS[room].name);
        let mut from = left;
        if many > FEW && !all {
            page.write_to(
                plain(letter),
                [left + 16.0 * s, y * s],
                &(n + 1).to_string(),
                BRASS,
            );
            from += 26.0 * s;
        }
        page.write(how, [from, y * s], name, PAPER_WHITE);
        let of = |what: fn(&Part) -> Option<f32>| part.as_ref().and_then(what);
        let row = [
            match room.map(|room| trial.entered[room]) {
                None => String::new(),
                Some(Some(hour)) => hour.clock(),
                Some(None) => "—".into(),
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
                1 => (bold(letter), LIT),
                0 => (plain(letter), DIM),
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
        tall as f32 - 88.0 * s,
    ];
    chart(&mut page, place, (trial, stretches), mean, s);

    // Where to find it is what is looked for next: as clear as what came out.
    let foot = tall as f32 - 22.0 * s;
    let room = right - left - 160.0 * s;
    let (kept, ink) = match saved {
        [] => ("No se ha podido guardar el resultado.".into(), RED),
        [place, ..] => (format!("Resultado guardado en {place}"), PAPER_WHITE),
    };
    let up = if saved.len() > 1 { 25.0 * s } else { 0.0 };
    let kept = fitted(bold(17.0), &kept, room);
    page.write(bold(17.0), [left, foot - up], &kept, ink);
    if let Some(name) = saved.get(1) {
        let name = fitted(plain(16.0), name, room);
        page.write(plain(16.0), [left, foot], &name, BRASS);
    }
    page.write_to(plain(16.0), [right, foot], "Esc para cerrar", PAPER_WHITE);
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
        let how = (Face::Bold, 11.0 * s);
        let fits = |name: &str| width(how.0, how.1, name) < b - a - 4.0 * s;
        // Its name or, if there is no room for it, its number in the table.
        let place = trial.order.iter().position(|one| one == room);
        let number = place.filter(|_| trial.order.len() > FEW);
        let number = number.map(|place| (place + 1).to_string());
        let name = Some(ROOMS[*room].short.to_owned()).filter(|name| fits(name));
        if let Some(name) = name.or(number.filter(|name| fits(name))) {
            page.write_round(how, [(a + b) / 2.0, top + 17.0 * s], &name, DIM);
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

/// What whoever made the test may want to send: the card, what it was asked for and what it
/// gave. Nothing else, of the computer nor of whose it is. `taken`, bytes of the card's memory.
/// `held`, whether the screen only takes a picture each time it is painted: then no figure can
/// go over that, and whoever reads it has to know.
/// And `busy`, how much of the card something else was already using, if that was enough to tell.
pub fn to_send(
    trial: &Trial,
    heading: &Heading,
    taken: u64,
    (held, busy): (bool, Option<u32>),
) -> String {
    let whole = trial.part(None);
    let mean = whole.map(|part| part.figures.mean);
    let gib = taken as f64 / f64::from(1 << 30);
    let lines = [
        ("Versión de prueba", crate::advice::VERSION.to_owned()),
        ("Gráfica", heading.card.clone()),
        ("Controlador", heading.driver.clone()),
        ("Calidad", heading.level().to_owned()),
        ("Resolución", heading.size()),
        ("FPS de media", said(mean, 1)),
        ("FPS en el peor segundo", said(trial.worst_second(), 1)),
        (
            "Memoria gráfica usada",
            format!("{} GB", said(Some(gib as f32), 2)),
        ),
    ];
    let mut made = String::from("Silux · El museo de noche · resultado de la prueba\n\n");
    for (name, value) in lines {
        made += &format!("{name}: {value}\n");
    }
    if held {
        made += "\nOjo: la pantalla ha frenado la prueba, porque este escritorio solo deja enseñar una imagen por cada refresco. La gráfica puede dar más.\n";
    }
    if let Some(busy) = busy {
        made += &format!(
            "\nOjo: al empezar, otro programa ya usaba la gráfica (al {busy} %). Cerrado, puede dar más.\n"
        );
    }
    if let Some(slowed) = held_back(trial) {
        made += &format!("\n{slowed}\n");
    }
    made
}

/// The same in a few lines, for whoever reads it where there is no picture.
pub fn plainly(trial: &Trial, heading: &Heading) -> String {
    let mut made = format!(
        "{} · {} · {}\n",
        heading.level(),
        heading.size(),
        heading.card
    );
    for room in (trial.order.iter().copied().map(Some)).chain([None]) {
        let name = room.map_or("Toda la ronda", |room| ROOMS[room].name);
        let part = trial.part(room);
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
    // A few rooms have two lines each; many, one, with its hour first.
    let few = trial.order.len() <= FEW;
    let size = if few { 39.0 } else { 33.0 };
    let (how, bold) = ((Face::Typed, size), (Face::TypedBold, size));
    let dot = width(how.0, how.1, ".");
    for room in &trial.order {
        let name = ROOMS[*room].short;
        let hour = trial.entered[*room].map_or("—".into(), |hour| hour.clock());
        let fps = trial.part(Some(*room)).map(|part| part.figures.mean);
        let (first, last, end) = if few {
            (name.to_owned(), hour, how)
        } else {
            (format!("{hour} {name}"), said(fps, 0), bold)
        };
        let ends = page.write(how, [left, y], &first, INK) + dot * 0.5;
        let begins = right - width(end.0, end.1, &last) - dot * 0.5;
        let dots = ((begins - ends) / dot).floor().max(0.0) as usize;
        page.write_to(how, [begins, y], &".".repeat(dots), INK);
        page.write_to(end, [right, y], &last, INK);
        if few {
            page.write_to(bold, [right, y + 50.0], &with(fps, 0, "FPS"), INK);
        }
        y += if few { 124.0 } else { 58.0 };
    }
    y -= if few { 18.0 } else { 8.0 };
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sensors::Seen;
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

    /// With all the rooms there may be, gone by in another order than theirs, each is told in
    /// the one it was gone by, and all of it has room.
    #[test]
    fn every_room_is_told_in_its_order() {
        let order: Vec<usize> = (0..ROOMS.len()).map(|n| (n + 4) % ROOMS.len()).collect();
        let mut trial = Trial::new(1, 5.0 * ROOMS.len() as f32);
        while !trial.is_over() {
            let picture = Picture {
                took: 0.02,
                room: order[(trial.moment() / 5.0) as usize % ROOMS.len()],
                ..Picture::default()
            };
            trial.go_on(picture, Seen::default(), || None);
        }
        assert_eq!(trial.order, order);
        let lines = plainly(&trial, &Heading::default());
        let told: Vec<_> = lines.lines().skip(1).take(ROOMS.len()).collect();
        for (line, room) in told.iter().zip(&order) {
            assert!(line.starts_with(ROOMS[*room].name), "{line}");
        }
        let stretches: Stretches = (order.iter().enumerate())
            .map(|(n, room)| (*room, n as f32 * 5.0, n as f32 * 5.0 + 5.0))
            .collect();
        for size in [(1366, 768), (2560, 1440)] {
            let page = results(&trial, &Heading::default(), &stretches, &[], size);
            assert_eq!((page.wide, page.high), sheet(size).0);
        }
        // An hour, the longest name and a figure in a line of the paper.
        let how = (Face::Typed, 33.0);
        let longest = ROOMS.iter().map(|room| width(how.0, how.1, room.short));
        let longest = longest.fold(0.0, f32::max);
        assert!(width(how.0, how.1, "00:00:00 . 999 ") + longest < PAPER as f32 - 112.0);
        assert_eq!(paper(&trial).point(10, 10)[3], 255);
    }

    /// Whoever sends it says with it which one they tried.
    #[test]
    fn what_is_sent_says_its_version() {
        let said = to_send(&trial(1), &Heading::default(), 0, (false, None));
        let which = format!("Versión de prueba: {}\n", crate::advice::VERSION);
        assert!(said.contains(&which), "{said}");
    }

    /// Of any size and with nothing known of the card, all of it is written in its page.
    #[test]
    fn it_is_written_whatever_there_is() {
        let stretches: Stretches = (0..4)
            .map(|n| (n, n as f32 * 5.0, n as f32 * 5.0 + 5.0))
            .collect();
        for (size, laps) in [((1280, 800), 1), ((1920, 1080), 3), ((3840, 2160), 1)] {
            let trial = trial(laps);
            let saved = ["there:".to_owned(), "a.txt".to_owned()];
            let page = results(&trial, &Heading::default(), &stretches, &saved, size);
            let ((wide, high), [x, y]) = sheet(size);
            assert_eq!((page.wide, page.high), (wide, high));
            assert!(x >= 0 && y >= 0 && x as usize + wide <= size.0 as usize);
        }
        let page = paper(&trial(1));
        assert_eq!((page.wide, page.high), PAGE);
        assert_eq!(page.point(10, 10)[3], 255);
        assert!(page.point(PAPER + 6, 100)[3] > page.point(PAPER + 40, 100)[3]);
    }
}
