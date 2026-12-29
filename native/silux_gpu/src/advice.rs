//! What to tell whoever opens it about their own card: which level suits it, which ones it may
//! be short for and, if something goes wrong, what it is and what to do about it. Only words and
//! sums: `menu.rs` shows them, and `--about` and `--gauge` find out what they are about.

use crate::levels::Level;

/// A card, as `--about` tells it.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Card {
    pub bus: Option<String>,
    pub name: String,
    pub driver: String,
    /// Bytes of its own memory or, if it is part of the processor, of what it may take of the
    /// computer's.
    pub memory: u64,
    pub integrated: bool,
    pub rays: bool,
    /// What it is asked for and it doesn't have, if anything.
    pub lacks: Vec<String>,
}

/// Milliseconds it takes to draw the first display case, that every card can: see `--gauge`.
pub type Speed = Option<f32>;

/// Without rays and with them, if it traces them.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Gauge {
    pub plain: Speed,
    pub traced: Speed,
}

/// What the card this is made on takes for the same, and the pictures a second it gives in each
/// level, as a mean of the whole round: with a rule of three, about what another will.
const HERE: (f32, f32) = (7.3, 7.2);
const GIVES: [(&str, f32); 4] = [
    ("light", 185.0),
    ("normal", 107.0),
    ("normal-rays", 72.0),
    ("extreme", 37.0),
];
/// Pictures a second, as a mean, under which it isn't recommended; and under which it is warned
/// that it will go slowly.
const GOOD: f32 = 55.0;
const SLOW: f32 = 28.0;
/// The best is only for a card that has it easy.
const EASY: f32 = 75.0;
/// What the desktop and the rest of the programs have of a card's memory, more or less.
const OTHERS: u64 = 700 << 20;

pub const NO_CARD: &str = "No hay ninguna gráfica compatible. Hace falta una con Vulkan 1.3 y su controlador al día: AMD desde 2012 (GCN), NVIDIA desde 2014 (GTX 900) o Intel desde 2020 (Xe).";
const NO_VULKAN: &str = "Falta Vulkan, lo que usan los programas para hablar con la gráfica. Instala el paquete «vulkan-icd-loader» (Arch), «libvulkan1» (Debian, Ubuntu y Mint) o «vulkan-loader» (Fedora) y vuelve a abrirlo.";
const NO_ROOM: &str = "No ha cabido en la memoria de tu gráfica. Cierra otros programas que la usen o prueba una calidad más baja.";
const LOST: &str = "La gráfica ha dejado de responder y el sistema la ha reiniciado. Cierra lo que la esté usando y prueba una calidad más baja; si se repite, cuéntamelo.";
const FELL: &str = "El museo se ha cerrado de golpe. Suele ser cosa del controlador de la gráfica: ponlo al día y prueba otra calidad. Si se repite, cuéntame qué gráfica tienes.";
const NO_WINDOW: &str = "No se ha podido abrir la ventana del museo. Ábrelo desde el escritorio y no desde una sesión remota.";
const NO_FOCUS: &str = "La prueba se ha parado porque otra ventana se ha puesto delante, y así no vale. Cierra los avisos y vuelve a empezar.";
const NO_RAYS: &str = "Tu gráfica no hace trazado de rayos con este controlador.";

/// All that is said here, for it to be checked that it can be written.
#[cfg(test)]
pub const SAID: [&str; 8] = [
    NO_CARD, NO_VULKAN, NO_ROOM, LOST, FELL, NO_WINDOW, NO_FOCUS, NO_RAYS,
];

/// How much that is, as it is told of a card: whole, unless it is little.
pub fn gigabytes(bytes: u64) -> String {
    let much = bytes as f64 / f64::from(1 << 30);
    if much >= 7.5 {
        format!("{much:.0}")
    } else {
        format!("{much:.1}").replace('.', ",").replace(",0", "")
    }
}

/// A line to each card, its parts between tabs.
pub fn told(card: &Card) -> String {
    let yes = |is: bool| if is { "1" } else { "0" };
    [
        "card",
        card.bus.as_deref().unwrap_or_default(),
        &card.name.replace(['\t', '\n'], " "),
        &card.driver.replace(['\t', '\n'], " "),
        &card.memory.to_string(),
        yes(card.integrated),
        yes(card.rays),
        &card.lacks.join(","),
    ]
    .join("\t")
}

/// And back. Of one that lacks something nothing can be drawn with, there is nothing to say.
pub fn read(told: &str) -> Vec<Card> {
    let one = |line: &str| {
        let parts: Vec<&str> = line.split('\t').collect();
        let ["card", bus, name, driver, memory, integrated, rays, lacks] = parts[..] else {
            return None;
        };
        Some(Card {
            bus: (!bus.is_empty()).then(|| bus.to_owned()),
            name: name.to_owned(),
            driver: driver.trim().to_owned(),
            memory: memory.parse().ok()?,
            integrated: integrated == "1",
            rays: rays == "1",
            lacks: lacks
                .split(',')
                .filter(|l| !l.is_empty())
                .map(str::to_owned)
                .collect(),
        })
    };
    told.lines()
        .filter_map(one)
        .filter(|card| card.lacks.is_empty())
        .collect()
}

/// What was gauged, if it goes with what is told of the cards: only for a picture of the menu.
pub fn gauge_of(told: &str) -> Option<Gauge> {
    let line = told.lines().find_map(|line| line.strip_prefix("gauge\t"))?;
    let mut parts = line.split('\t').map(|part| part.parse().ok());
    Some(Gauge {
        plain: parts.next()?,
        traced: parts.next().flatten(),
    })
}

/// Why that level can't be asked of that card, if it can't.
pub fn never(card: &Card, level: &Level) -> Option<&'static str> {
    (level.quality.rays && !card.rays).then_some(NO_RAYS)
}

/// The pictures a second it would give there, as a mean, if its speed is known.
fn gives(gauge: Gauge, level: &Level) -> Option<f32> {
    let (_, here) = *GIVES.iter().find(|(name, _)| *name == level.name)?;
    let (took, own) = if level.quality.rays {
        (gauge.traced?, HERE.1)
    } else {
        (gauge.plain?, HERE.0)
    };
    (took > 0.0).then(|| here * own / took)
}

/// Whether all of it goes in its memory, with room for the rest of what there is on.
fn fits(card: &Card, level: &Level) -> bool {
    card.memory >= level.most + OTHERS
}

/// The level that suits it, by its number: the best one it can do well, and the first if it can
/// do none. The last one is for cards that have it easy. Nothing, until its speed is known.
pub fn suits(card: &Card, gauge: Gauge) -> Option<usize> {
    let levels = &crate::levels::LEVELS[..GIVES.len()];
    let good = |(n, level): &(usize, &Level)| {
        let enough = if n + 1 == levels.len() { EASY } else { GOOD };
        never(card, level).is_none()
            && fits(card, level)
            && gives(gauge, level).is_some_and(|fps| fps >= enough)
    };
    let all: Vec<_> = levels.iter().enumerate().collect();
    Some(all.into_iter().rev().find(good).map_or(0, |(n, _)| n))
}

/// What whoever chooses it anyway has to know.
pub fn warns(card: &Card, gauge: Option<Gauge>, level: &Level) -> Option<String> {
    if card.memory < level.most {
        return Some(format!(
            "Puede no caber: pide hasta {} GB de memoria gráfica y la tuya tiene {}.",
            gigabytes(level.most),
            gigabytes(card.memory)
        ));
    }
    if gives(gauge?, level).is_some_and(|fps| fps < SLOW) {
        return Some("Puede ir muy lenta en tu gráfica.".into());
    }
    (!fits(card, level))
        .then(|| "Puede ir justa de memoria: cierra antes los demás programas.".into())
}

/// What went wrong, out of what the program wrote and how it ended, for whoever isn't a
/// programmer. With no code, it didn't end by itself.
pub fn why(wrote: &str, code: Option<i32>) -> String {
    let has = |words: &[&str]| words.iter().any(|word| wrote.contains(word));
    let known = if has(&["there is no libvulkan"]) {
        NO_VULKAN
    } else if has(&[
        "no graphics card here reaches",
        "this graphics card lacks",
        "INCOMPATIBLE_DRIVER",
        "FEATURE_NOT_PRESENT",
        "INITIALIZATION_FAILED",
    ]) {
        NO_CARD
    } else if has(&[
        "OUT_OF_DEVICE_MEMORY",
        "OUT_OF_HOST_MEMORY",
        "OUT_OF_POOL_MEMORY",
        "out of memory",
        "Out of memory",
    ]) {
        NO_ROOM
    } else if has(&["DEVICE_LOST"]) {
        LOST
    } else if has(&["another window took the focus"]) {
        NO_FOCUS
    } else if has(&["doesn't trace rays"]) {
        NO_RAYS
    } else if has(&[
        "SURFACE_LOST",
        "NATIVE_WINDOW",
        "WaylandError",
        "XOpenDisplay",
        "neither WAYLAND_DISPLAY",
    ]) {
        NO_WINDOW
    } else if code.is_none() {
        FELL
    } else {
        // Its own last words, with nothing of whose computer it is.
        let home = std::env::var("HOME").unwrap_or_default();
        let last = wrote.lines().rev().find(|line| !line.trim().is_empty());
        let last = last.unwrap_or_default().trim_start_matches("silux_gpu: ");
        let last = if home.len() > 1 {
            last.replace(&home, "~")
        } else {
            last.to_owned()
        };
        return format!("Algo ha fallado al abrir el museo. Cuéntamelo con esta línea: {last}");
    };
    known.to_owned()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::levels::LEVELS;

    const GIB: u64 = 1 << 30;

    fn card(gib: f32, rays: bool) -> Card {
        Card {
            bus: Some("0000:03:00.0".into()),
            name: "Any card".into(),
            driver: "any driver 1.2".into(),
            memory: (gib * GIB as f32) as u64,
            integrated: false,
            rays,
            lacks: Vec::new(),
        }
    }

    /// One that takes so many times what this one does.
    fn slower(times: f32) -> Gauge {
        Gauge {
            plain: Some(HERE.0 * times),
            traced: Some(HERE.1 * times),
        }
    }

    #[test]
    fn what_is_told_of_a_card_is_read_the_same() {
        let one = card(16.0, true);
        assert_eq!(read(&told(&one)), [one]);
        let mut two = card(2.0, false);
        two.bus = None;
        assert_eq!(
            read(&format!("something else\n{}\n", told(&two))),
            [two.clone()]
        );
        // With something missing it can't draw anything.
        two.lacks = vec!["samplerAnisotropy".into()];
        assert!(read(&told(&two)).is_empty());
    }

    #[test]
    fn each_card_gets_what_it_can_do() {
        let suits = |gib, rays, times| suits(&card(gib, rays), slower(times)).unwrap();
        // This one, and one twice as fast with a lot of memory.
        assert_eq!(suits(16.0, true, 1.0), 2);
        assert_eq!(suits(24.0, true, 0.45), 3);
        // As fast, but it doesn't fit, or there are no rays.
        assert_eq!(suits(8.0, true, 0.45), 2);
        assert_eq!(suits(6.0, true, 1.0), 1);
        assert_eq!(suits(16.0, false, 1.0), 1);
        // Slow ones, however much memory they have, and small ones.
        assert_eq!(suits(16.0, true, 3.0), 0);
        assert_eq!(suits(2.0, false, 9.0), 0);
    }

    #[test]
    fn whoever_chooses_more_is_warned() {
        let warns =
            |gib, times, level: usize| warns(&card(gib, true), Some(slower(times)), &LEVELS[level]);
        assert_eq!(warns(16.0, 1.0, 2), None);
        assert!(warns(8.0, 1.0, 3).unwrap().contains("11 GB"));
        assert!(warns(16.0, 6.0, 2).unwrap().contains("lenta"));
        assert!(warns(4.2, 1.0, 1).unwrap().contains("justa"));
        assert_eq!(never(&card(16.0, false), &LEVELS[2]), Some(NO_RAYS));
        assert_eq!(never(&card(16.0, false), &LEVELS[1]), None);
    }

    #[test]
    fn what_goes_wrong_is_said_in_plain_words() {
        for (wrote, code, says) in [
            (
                "silux_gpu: Vulkan isn't installed here: there is no libvulkan.so.1",
                Some(1),
                "libvulkan1",
            ),
            (
                "silux_gpu: no graphics card here reaches Vulkan 1.3",
                Some(1),
                "Vulkan 1.3",
            ),
            ("silux_gpu: ERROR_OUT_OF_DEVICE_MEMORY", Some(1), "memoria"),
            ("silux_gpu: ERROR_DEVICE_LOST", Some(1), "reiniciado"),
            (
                "this measure doesn't count: another window took the focus",
                Some(1),
                "otra ventana",
            ),
            ("", None, "de golpe"),
        ] {
            assert!(why(wrote, code).contains(says), "{wrote}");
        }
        // And what nobody thought of, without whose home it is.
        let home = std::env::var("HOME").unwrap_or("/nowhere".into());
        let said = why(&format!("silux_gpu: {home}/x isn't whole"), Some(1));
        assert!(said.ends_with("~/x isn't whole"), "{said}");
    }

    #[test]
    fn memory_is_said_as_on_its_box() {
        assert_eq!(gigabytes(16 * GIB - GIB / 100), "16");
        assert_eq!(gigabytes(5 * GIB / 2), "2,5");
        assert_eq!(gigabytes(4 * GIB), "4");
    }
}
