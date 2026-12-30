//! What to tell whoever opens it about their own card: which level suits it, which ones it may
//! be short for and, if something goes wrong, what it is and what to do about it. Only words and
//! sums: `menu.rs` shows them, and `--about` and `--gauge` find out what they are about.

use std::os::unix::process::ExitStatusExt;
use std::process::ExitStatus;

use crate::gpu::Error;
use crate::levels::Level;

/// Which one this is, for whoever tries it to say it: the day it was made, as Silux's own.
pub const VERSION: &str = "2026.12.30";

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
    /// Whether its driver says it traces them and it has nothing of its own to do it with.
    pub emulates: bool,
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
    ("light", 180.0),
    ("normal", 106.0),
    ("normal-rays", 73.0),
    ("extreme", 37.0),
];
/// And what it takes up of its memory in each, that is less than the level may: `Level::most`.
const TAKES: [(&str, u64); 4] = [
    ("light", 2_590_000_000),
    ("normal", 4_070_000_000),
    ("normal-rays", 6_600_000_000),
    ("extreme", 7_950_000_000),
];
/// Pictures a second, as a mean, under which it isn't recommended; and under which it is warned
/// that it will go slowly.
const GOOD: f32 = 55.0;
const SLOW: f32 = 28.0;
/// The best is only for a card that has it easy.
const EASY: f32 = 75.0;
/// What the desktop and the rest of the programs have of a card's memory, more or less.
const OTHERS: u64 = 700 << 20;

pub const NO_CARD: &str = "No encuentro ninguna gráfica con Vulkan 1.3. Lo tienen casi todas las de AMD, Intel y NVIDIA desde 2016. Si la tuya es más nueva, falta su controlador o es antiguo: instala o actualiza «mesa-vulkan-drivers» (AMD e Intel) o el controlador de NVIDIA.";
const NO_DRIVER: &str = "Falta el controlador de Vulkan de tu gráfica. Para AMD e Intel es «mesa-vulkan-drivers» (Debian, Ubuntu, Mint y Fedora) o «vulkan-radeon» y «vulkan-intel» (Arch); para NVIDIA, su propio controlador. Instálalo y vuelve a abrirlo.";
const NO_VULKAN: &str = "Falta Vulkan, lo que usan los programas para hablar con la gráfica. Instala el paquete «vulkan-icd-loader» (Arch), «libvulkan1» (Debian, Ubuntu y Mint) o «vulkan-loader» (Fedora) y vuelve a abrirlo.";
const NO_ROOM: &str = "No ha cabido en la memoria de tu gráfica. Cierra otros programas que la usen o prueba una calidad más baja.";
const LOST: &str = "La gráfica ha dejado de responder y el sistema la ha reiniciado. Cierra lo que la esté usando y prueba una calidad más baja; si se repite, cuéntamelo.";
const FELL: &str = "El museo se ha cerrado de golpe. Suele ser cosa del controlador de la gráfica: ponlo al día y prueba otra calidad. Si se repite, cuéntame qué gráfica tienes.";
const KILLED: &str = "El sistema ha cerrado el museo, casi siempre porque se acaba la memoria RAM: al abrirlo necesita unos 4 GB libres. Cierra otros programas y vuelve a probar.";
const HALF: &str = "Falta algún archivo del museo o está a medias. Vuelve a descomprimirlo todo y ábrelo desde la carpeta que sale.";
/// The card that was asked isn't the one the screen is plugged to, and can't show anything there.
pub const ELSEWHERE: &str =
    "Esta gráfica no puede enseñar nada en esta pantalla: pasa en algunos portátiles con dos.";
const NO_WINDOW: &str = "No se ha podido abrir la ventana del museo. Ábrelo desde el escritorio y no desde una sesión remota.";
const NO_FOCUS: &str = "La prueba se ha parado porque otra ventana se ha puesto delante, y así no vale. Cierra los avisos y vuelve a empezar.";
const NO_RAYS: &str = "Tu gráfica no hace trazado de rayos con este controlador.";
const EMULATES: &str =
    "Irá muy lento: tu gráfica no tiene hardware propio para el trazado de rayos.";
const SLOWLY: &str = "Puede ir muy lento en tu gráfica.";
const TIGHT: &str = "Puede ir justo de memoria: cierra antes los demás programas.";

/// All that is said here, for it to be checked that it can be written.
#[cfg(test)]
pub const SAID: [&str; 15] = [
    NO_CARD, NO_DRIVER, NO_VULKAN, NO_ROOM, LOST, FELL, KILLED, HALF, ELSEWHERE, NO_WINDOW,
    NO_FOCUS, NO_RAYS, EMULATES, SLOWLY, TIGHT,
];

/// What went wrong, as it is written for `why` to know it: Vulkan's own failures by their names,
/// that are what is looked for, and not only by what they mean.
pub fn words(wrong: &Error) -> String {
    match wrong.downcast_ref::<ash::vk::Result>() {
        Some(code) => format!("{wrong} ({code:?})"),
        None => wrong.to_string(),
    }
}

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
        yes(card.emulates),
        &card.lacks.join(","),
    ]
    .join("\t")
}

/// And back. Of one that lacks something nothing can be drawn with, there is nothing to say.
pub fn read(told: &str) -> Vec<Card> {
    let one = |line: &str| {
        let parts: Vec<&str> = line.split('\t').collect();
        let ["card", bus, name, driver, memory, integrated, rays, emulates, lacks] = parts[..]
        else {
            return None;
        };
        Some(Card {
            bus: (!bus.is_empty()).then(|| bus.to_owned()),
            name: name.to_owned(),
            driver: driver.trim().to_owned(),
            memory: memory.parse().ok()?,
            integrated: integrated == "1",
            rays: rays == "1",
            emulates: emulates == "1",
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

/// Whether a card of NVIDIA's whose driver says it traces rays has nothing to do it with. It says
/// so from the GTX 1060 on, and only the RTX have hardware for it
/// (https://developer.nvidia.com/vulkan-driver). `meshes`, whether it has their mesh shaders:
/// without them it is older than any RTX, whatever it is called.
pub fn emulates(name: &str, meshes: bool) -> bool {
    !meshes || name.split_whitespace().any(|word| word == "GTX")
}

/// Whether rays are worth asking of it.
pub fn traces(card: &Card) -> bool {
    card.rays && !card.emulates
}

/// Whether it is so much bigger than the card's memory that there is nothing to try. A little
/// over it goes, slowly: the driver leaves some of it in the computer's. Of one inside the
/// processor nobody knows: what it says it has is only a share of that.
fn is_too_big(card: &Card, level: &Level) -> bool {
    !card.integrated && card.memory < takes(level) / 10 * 9
}

/// Why that level can't be asked of that card, if it can't.
pub fn never(card: &Card, level: &Level) -> Option<String> {
    if level.quality.rays && !card.rays {
        return Some(NO_RAYS.into());
    }
    is_too_big(card, level).then(|| {
        format!(
            "No cabe en tu gráfica: tiene {} GB de memoria.",
            gigabytes(card.memory)
        )
    })
}

/// What to say if not even the lightest goes in its memory: then there is nothing to open.
pub fn too_small(card: &Card) -> Option<String> {
    let light = &crate::levels::LEVELS[0];
    is_too_big(card, light).then(|| {
        format!(
            "Tu gráfica tiene {} GB de memoria y el museo necesita al menos {} GB. En ella no se puede abrir.",
            gigabytes(card.memory),
            gigabytes(takes(light))
        )
    })
}

/// How much of the card's memory a level needs, as it is told.
pub fn needs(level: &Level) -> String {
    format!("Necesita {} GB", gigabytes(takes(level)))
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
    card.memory >= takes(level) + OTHERS
}

fn takes(level: &Level) -> u64 {
    let known = TAKES.iter().find(|(name, _)| *name == level.name);
    known.map_or(level.most, |(_, bytes)| *bytes)
}

/// The level that suits it, by its number: the best one it can do well, and the first if it can
/// do none. The last one is for cards that have it easy. Nothing, if its speed isn't known: what
/// hasn't been measured isn't recommended.
pub fn suits(card: &Card, gauge: Gauge) -> Option<usize> {
    gauge.plain?;
    let levels = &crate::levels::LEVELS[..GIVES.len()];
    if never(card, &levels[0]).is_some() {
        return None;
    }
    let good = |(n, level): &(usize, &Level)| {
        let enough = if n + 1 == levels.len() { EASY } else { GOOD };
        never(card, level).is_none()
            && (traces(card) || !level.quality.rays)
            && fits(card, level)
            && gives(gauge, level).is_some_and(|fps| fps >= enough)
    };
    let all: Vec<_> = levels.iter().enumerate().collect();
    Some(all.into_iter().rev().find(good).map_or(0, |(n, _)| n))
}

/// What whoever chooses it anyway has to know.
pub fn warns(card: &Card, gauge: Option<Gauge>, level: &Level) -> Option<String> {
    if level.quality.rays && card.emulates {
        return Some(EMULATES.into());
    }
    if card.memory < takes(level) {
        return Some(format!(
            "Puede no caber: pide unos {} GB de memoria gráfica y la tuya tiene {}.",
            gigabytes(takes(level)),
            gigabytes(card.memory)
        ));
    }
    if gives(gauge?, level).is_some_and(|fps| fps < SLOW) {
        return Some(SLOWLY.into());
    }
    (!fits(card, level)).then(|| TIGHT.into())
}

/// What went wrong, out of what the program wrote and how it ended, for whoever isn't a
/// programmer. If it is known: one that was stopped by a signal didn't end by itself.
pub fn why(wrote: &str, ended: Option<ExitStatus>) -> String {
    const SIGKILL: i32 = 9;
    let has = |words: &[&str]| words.iter().any(|word| wrote.contains(word));
    let signal = ended.and_then(|ended| ended.signal());
    let known = if has(&["there is no libvulkan"]) {
        NO_VULKAN
    } else if has(&["INCOMPATIBLE_DRIVER"]) {
        NO_DRIVER
    } else if has(&[
        "no graphics card here reaches",
        "this graphics card lacks",
        "FEATURE_NOT_PRESENT",
        "EXTENSION_NOT_PRESENT",
        "INITIALIZATION_FAILED",
    ]) {
        NO_CARD
    } else if has(&["can't show anything in this window"]) {
        ELSEWHERE
    } else if has(&["isn't whole", "this round needs"]) {
        HALF
    } else if signal == Some(SIGKILL) || has(&["OUT_OF_HOST_MEMORY", "memory allocation of"]) {
        KILLED
    } else if has(&[
        "OUT_OF_DEVICE_MEMORY",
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
        "no window can be opened here",
    ]) {
        NO_WINDOW
    } else if signal.is_some() {
        FELL
    } else {
        // Its own last words, but for what Rust adds to them.
        let says = |line: &&str| !line.trim().is_empty() && !line.starts_with("note: ");
        let last = wrote.lines().rev().find(says).unwrap_or_default();
        let last = plain_of(last.trim_start_matches("silux_gpu: "));
        return format!("Algo ha fallado al abrir el museo. Cuéntamelo con esta línea: {last}");
    };
    known.to_owned()
}

/// The same with nothing of whose computer it is: neither where it is nor who opened it.
fn plain_of(said: &str) -> String {
    let folder = std::env::current_exe().ok();
    let folder = folder.as_deref().and_then(std::path::Path::parent);
    let folder = folder.map(|folder| folder.to_string_lossy().into_owned());
    let of = |name: &str| std::env::var(name).ok();
    let mut said = said.to_owned();
    for (what, instead) in [
        (folder, "."),
        (of("HOME"), "~"),
        (of("USER"), "…"),
        (of("LOGNAME"), "…"),
    ] {
        // A word that short would be found in others.
        if let Some(what) = what.filter(|what| what.len() > 2) {
            said = said.replace(&what, instead);
        }
    }
    said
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
            emulates: false,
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
        assert_eq!(suits(10.0, true, 0.45), 3);
        assert_eq!(suits(6.0, true, 1.0), 1);
        assert_eq!(suits(16.0, false, 1.0), 1);
        // Slow ones, however much memory they have, and small ones.
        assert_eq!(suits(16.0, true, 3.0), 0);
        assert_eq!(suits(3.0, false, 9.0), 0);
        // One that couldn't be measured is recommended nothing.
        assert_eq!(super::suits(&card(16.0, true), Gauge::default()), None);
    }

    #[test]
    fn whoever_chooses_more_is_warned() {
        let warns =
            |gib, times, level: usize| warns(&card(gib, true), Some(slower(times)), &LEVELS[level]);
        assert_eq!(warns(16.0, 1.0, 2), None);
        assert!(warns(6.0, 1.0, 3).unwrap().contains("7,4 GB"));
        assert!(warns(8.0, 0.4, 3).unwrap().contains("justo"));
        assert!(warns(16.0, 6.0, 2).unwrap().contains("lento"));
        assert!(warns(4.2, 1.0, 1).unwrap().contains("justo"));
        assert_eq!(
            never(&card(16.0, false), &LEVELS[2]).as_deref(),
            Some(NO_RAYS)
        );
        assert_eq!(never(&card(16.0, false), &LEVELS[1]), None);
    }

    /// The driver of a GTX 1080 says it traces rays, and it does it with no hardware for it: it is
    /// warned of before anything is measured, and never recommended, however fast it is.
    #[test]
    fn rays_are_not_recommended_where_there_is_no_hardware_for_them() {
        for (name, meshes, is) in [
            ("NVIDIA GeForce GTX 1080", false, true),
            ("NVIDIA TITAN Xp", false, true),
            ("Quadro P4000", false, true),
            // Newer, with mesh shaders and still without it.
            ("NVIDIA GeForce GTX 1660 SUPER", true, true),
            ("NVIDIA GeForce RTX 3060 Ti", true, false),
            ("NVIDIA GeForce RTX 3080", true, false),
            ("Tesla T4", true, false),
        ] {
            assert_eq!(emulates(name, meshes), is, "{name}");
        }
        let mut old = card(8.0, true);
        old.emulates = true;
        assert_eq!(read(&told(&old)), [old.clone()]);
        assert_eq!(suits(&old, slower(0.2)), Some(1));
        assert_eq!(warns(&old, None, &LEVELS[2]).as_deref(), Some(EMULATES));
        assert_eq!(warns(&old, Some(slower(1.0)), &LEVELS[1]), None);
        // It can be asked for: it is a test, and whoever chooses it knows.
        assert_eq!(never(&old, &LEVELS[2]), None);
    }

    /// With 2 GB not even the lightest goes in: it is said before it is opened.
    #[test]
    fn a_card_with_too_little_memory_is_told_and_not_tried() {
        let small = card(2.0, false);
        assert!(never(&small, &LEVELS[0]).is_some_and(|why| why.contains("2 GB")));
        let said = too_small(&small).unwrap_or_default();
        assert!(said.contains("tiene 2 GB") && said.contains("al menos 2,4"));
        assert_eq!(suits(&small, slower(1.0)), None);
        // One a little short is only warned, and those that were made for it aren't.
        assert_eq!(never(&card(6.0, true), &LEVELS[2]), None);
        assert!(warns(&card(6.0, true), None, &LEVELS[2]).is_some());
        assert_eq!(too_small(&card(3.0, false)), None);
        // What one inside the processor says it has is no limit: it is warned, and let try.
        let mut inside = small.clone();
        inside.integrated = true;
        assert!(too_small(&inside).is_none() && never(&inside, &LEVELS[0]).is_none());
        assert!(warns(&inside, None, &LEVELS[0]).is_some_and(|why| why.contains("no caber")));
        assert_eq!(needs(&LEVELS[1]), "Necesita 3,8 GB");
    }

    #[test]
    fn what_goes_wrong_is_said_in_plain_words() {
        // As a program that ends by itself with that, or that is stopped by a signal.
        let (failed, stopped) = (ExitStatus::from_raw(1 << 8), ExitStatus::from_raw(11));
        // Vulkan's own, as the program really writes them.
        let of = |code: ash::vk::Result| words(&code.into());
        use ash::vk::Result as R;
        for (wrote, ended, says) in [
            (
                "Vulkan isn't installed here: there is no libvulkan.so.1".to_owned(),
                failed,
                "libvulkan1",
            ),
            (of(R::ERROR_INCOMPATIBLE_DRIVER), failed, "vulkan-radeon"),
            (
                "no graphics card here reaches Vulkan 1.3".into(),
                failed,
                "Vulkan 1.3",
            ),
            (of(R::ERROR_OUT_OF_DEVICE_MEMORY), failed, "de tu gráfica"),
            (of(R::ERROR_OUT_OF_HOST_MEMORY), failed, "RAM"),
            (
                words(&gpu_allocator::AllocationError::OutOfMemory.into()),
                failed,
                "de tu gráfica",
            ),
            (of(R::ERROR_DEVICE_LOST), failed, "reiniciado"),
            (of(R::ERROR_SURFACE_LOST_KHR), failed, "ventana"),
            (
                "this measure doesn't count: another window took the focus".into(),
                failed,
                "otra ventana",
            ),
            (
                "museum.bin isn't whole: download it again".into(),
                failed,
                "descomprimirlo",
            ),
            (
                "this round needs servers.room beside museum.bin".into(),
                failed,
                "descomprimirlo",
            ),
            (String::new(), stopped, "de golpe"),
            (String::new(), ExitStatus::from_raw(9), "RAM"),
        ] {
            let said = why(&format!("silux_gpu: {wrote}\n"), Some(ended));
            assert!(said.contains(says), "{wrote}: {said}");
        }
        // And what nobody thought of: the last thing it says and not what Rust adds to it, with
        // nothing of whose home it is.
        let home = std::env::var("HOME").unwrap_or("/nowhere".into());
        let wrote = format!("{home}/x is odd\nnote: run with `RUST_BACKTRACE=1`\n");
        let said = why(&wrote, Some(failed));
        assert!(said.ends_with("~/x is odd"), "{said}");
    }

    #[test]
    fn memory_is_said_as_on_its_box() {
        assert_eq!(gigabytes(16 * GIB - GIB / 100), "16");
        assert_eq!(gigabytes(5 * GIB / 2), "2,5");
        assert_eq!(gigabytes(4 * GIB), "4");
    }
}
