//! The test: the guard's round, timed picture by picture, and what comes out of it.
//! Here are only the sums and the file they are kept in; `panel.rs` has what is seen
//! of them.
//!
//! There is no score: it needs a computer of reference for each level, and none has
//! been measured yet. What there is, is said as it is.

use std::collections::VecDeque;
use std::fmt::Write as _;
use std::io::Read;
use std::path::Path;

use crate::gpu::Error;
use crate::hour::Hour;
use crate::museum::{Which, ROOMS};
use crate::sensors::Seen;
use crate::setup::Tuning;

/// Seconds the first picture is held before a round, for the card to wake up.
pub const WAKING: f32 = 4.0;
/// With as many rounds as this the card is warmed up first, as an official test will:
/// with its hardest room again and again, until it hardly gets any hotter.
const LONG: usize = 3;
const WARMING: (f32, f32) = (28.0, 58.0);
const LEAST: f32 = 60.0;
const MOST: f32 = 90.0;
/// How often what is happening is written down.
const EACH: f32 = 0.5;
/// Over this share of the time waiting for the processor, a figure isn't the card's.
const WAITS: f32 = 0.03;

/// One picture: how long after the one before, how long the card worked on it, and
/// which room it was of.
#[derive(Clone, Copy, Debug, Default)]
pub struct Picture {
    pub took: f32,
    pub card: Option<f32>,
    pub room: usize,
    /// How long the processor worked for it, that is all it took but what it waited.
    pub worked: f32,
    /// Whether the card had finished all it had when this one got to it, and it wasn't for
    /// the screen: it is seen as the picture is sent, and nothing is worked out.
    pub starved: bool,
}

/// Half a second of a round.
#[derive(Clone, Copy, Debug)]
pub struct Moment {
    pub lap: usize,
    /// Seconds since the round began, at its end.
    pub at: f32,
    pub room: usize,
    pub fps: f32,
    /// The picture that took longest, in milliseconds.
    pub worst: f32,
    pub seen: Seen,
}

/// What some pictures add up to.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Figures {
    pub pictures: usize,
    pub seconds: f32,
    /// Pictures a second: all of them over all the time, and the slowest hundredth.
    pub mean: f32,
    pub low: f32,
}

impl Figures {
    pub fn of(pictures: impl Iterator<Item = f32>) -> Option<Self> {
        let mut each: Vec<f32> = pictures.collect();
        each.sort_by(f32::total_cmp);
        let seconds: f32 = each.iter().sum();
        // What only a hundredth of them takes longer than.
        let slow = each.get((each.len() * 99 / 100).min(each.len().checked_sub(1)?))?;
        (seconds > 0.0).then(|| Self {
            pictures: each.len(),
            seconds,
            mean: each.len() as f32 / seconds,
            low: 1.0 / slow,
        })
    }
}

/// What the corner tells while it goes on, in a test or not.
#[derive(Clone, Debug)]
pub struct Tally {
    /// How each whole second went, in pictures a second, the last one last: two halves that
    /// go together, so there is one more every half a second. And how many of them are
    /// looked back at; without it, all.
    seconds: VecDeque<f32>,
    span: Option<usize>,
    /// How the last half of a second went, to know the next second.
    last: Option<f32>,
    /// How long the processor worked for a picture in the last half a second, in seconds,
    /// if the kernel says it.
    pub worked: Option<f32>,
    /// Pictures there have been in the half that goes on.
    so_far: u32,
    /// How many halves of a second are still left out.
    unsettled: u32,
}

impl Tally {
    /// Walking about, what there was a while ago says nothing of where one is: only the last
    /// half a minute counts. The first ones aren't of what is seen, but of the card waking up
    /// and of its programs being made ready.
    pub fn of_a_visit() -> Self {
        Self {
            seconds: VecDeque::new(),
            // As many as fit in thirty seconds, each beginning half a second after another.
            span: Some(59),
            last: None,
            worked: None,
            so_far: 0,
            unsettled: 6,
        }
    }

    /// All of the round counts, from its first whole half of a second: what comes before is
    /// the card waking up, and it is over by then.
    pub fn of_a_round() -> Self {
        Self {
            span: None,
            unsettled: 1,
            ..Self::of_a_visit()
        }
    }

    pub fn is_settled(&self) -> bool {
        self.unsettled == 0
    }

    /// Something that isn't of the scene is about to hold it back: a change of window, a
    /// photo that is kept, or that nobody is looking.
    pub fn unsettle(&mut self) {
        (self.so_far, self.last) = (0, None);
        self.unsettled = self.unsettled.max(2);
    }

    /// One more picture.
    pub fn count(&mut self) {
        self.so_far += 1;
    }

    /// How the last half a second went, and how long the processor worked in it.
    pub fn went(&mut self, fps: f32, worked: Option<f32>) {
        let many = std::mem::take(&mut self.so_far);
        self.worked = worked.filter(|_| many > 0).map(|long| long / many as f32);
        if !self.is_settled() {
            self.unsettled -= 1;
            self.last = None;
            return;
        }
        // As long each half, so as many pictures as the mean of both.
        if let Some(last) = self.last.replace(fps) {
            self.seconds.push_back((last + fps) / 2.0);
        }
        while self.span.is_some_and(|span| self.seconds.len() > span) {
            self.seconds.pop_front();
        }
    }

    /// The slowest whole second of those that count.
    pub fn slowest(&self) -> Option<f32> {
        self.seconds.iter().copied().reduce(f32::min)
    }
}

/// A room, or all of the round.
#[derive(Clone, Copy, Debug, Default)]
pub struct Part {
    pub figures: Figures,
    /// The slowest half a second and the fastest, in pictures a second.
    pub least: Option<f32>,
    pub most: Option<f32>,
    pub watts: Option<f32>,
    pub hottest: Option<f32>,
    pub megahertz: Option<f32>,
    /// What share of the time the card had nothing to do, whoever was to blame; and, of
    /// that, what it was waiting for the processor.
    pub idle: Option<f32>,
    pub waits: Option<f32>,
    /// How long the processor works for a picture, in seconds: as a mean, and what only a
    /// hundredth of them takes longer than.
    pub worked: Option<(f32, f32)>,
}

fn mean(values: impl Iterator<Item = f32>) -> Option<f32> {
    let (many, sum) = values.fold((0, 0.0), |(many, sum), value| (many + 1, sum + value));
    (many > 0).then(|| sum / many as f32)
}

impl Part {
    fn of(pictures: &[Picture], moments: &[Moment], wanted: Option<usize>) -> Option<Self> {
        let here = |room: usize| wanted.is_none_or(|wanted| wanted == room);
        let pictures: Vec<_> = pictures.iter().filter(|p| here(p.room)).collect();
        let moments: Vec<_> = moments.iter().filter(|m| here(m.room)).collect();
        let rates = || moments.iter().map(|m| m.fps);
        let card = pictures.iter().map(|p| p.card);
        let card: Option<f32> = card.sum();
        // Only the pictures the card was seen waiting for: what else holds it back, as the
        // screen or another program, isn't the processor's fault.
        let starved = pictures.iter().filter(|p| p.starved);
        let starved: Option<f32> = starved
            .map(|p| p.card.map(|card| (p.took - card).max(0.0)))
            .sum();
        let figures = Figures::of(pictures.iter().map(|p| p.took))?;
        let worked = Figures::of(pictures.iter().map(|p| p.worked));
        Some(Self {
            figures,
            least: rates().reduce(f32::min),
            most: rates().reduce(f32::max),
            watts: mean(moments.iter().filter_map(|m| m.seen.watts)),
            hottest: (moments.iter().filter_map(|m| m.seen.degrees)).reduce(f32::max),
            megahertz: mean(moments.iter().filter_map(|m| m.seen.megahertz)),
            idle: card.map(|card| (1.0 - card / figures.seconds).max(0.0)),
            waits: card
                .and(starved)
                // Of none at all the sum is less than nothing: `-0.0`.
                .map(|waited| (waited / figures.seconds).min(1.0) + 0.0),
            worked: worked.map(|worked| (1.0 / worked.mean, 1.0 / worked.low)),
        })
    }

    /// Whether what is measured is the processor, and not the card.
    pub fn is_held_back(&self) -> bool {
        self.waits.is_some_and(|waits| waits > WAITS)
    }

    /// As many pictures a second as the processor could get ready, if the card took no time
    /// at all: how far it is from holding it back.
    pub fn at_most(&self) -> Option<f32> {
        self.worked.map(|(mean, _)| 1.0 / mean)
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Stage {
    /// Getting ready, so many seconds.
    Warming(f32),
    /// Which round, from nought, and since when.
    Going(usize, f32),
    /// So many seconds ago.
    Over(f32),
}

pub struct Trial {
    pub laps: usize,
    /// How long a round lasts.
    lasts: f32,
    pub stage: Stage,
    pub pictures: Vec<Picture>,
    /// Which of them each round begins with.
    starts: Vec<usize>,
    pub moments: Vec<Moment>,
    /// When each room was gone into, the first time; and which ones have been, in that order.
    pub entered: [Option<Hour>; ROOMS.len()],
    pub order: Vec<usize>,
    pub began: Option<Hour>,
    /// Whether it was cut because one went to another window.
    pub lost_focus: bool,
    /// Since the last moment was written down: pictures, seconds and the longest.
    since: (usize, f32, f32),
    /// How hot it was a while ago, and since when.
    heat: (Option<f32>, f32),
}

impl Trial {
    pub fn new(laps: usize, lasts: f32) -> Self {
        Self {
            laps: laps.max(1),
            lasts,
            stage: Stage::Warming(0.0),
            // Room for a fast card's: making more halfway would hold a picture back.
            pictures: Vec::with_capacity((lasts * 500.0) as usize * laps.max(1)),
            starts: Vec::with_capacity(laps.max(1)),
            moments: Vec::with_capacity((lasts / EACH) as usize * laps.max(1) + laps),
            entered: [None; ROOMS.len()],
            order: Vec::with_capacity(ROOMS.len()),
            began: None,
            lost_focus: false,
            since: (0, 0.0, 0.0),
            heat: (None, 0.0),
        }
    }

    /// Which moment of the round is seen now.
    pub fn moment(&self) -> f32 {
        match self.stage {
            Stage::Warming(gone) if self.laps >= LONG => WARMING.0 + gone % (WARMING.1 - WARMING.0),
            Stage::Warming(_) => 0.0,
            Stage::Going(_, gone) => gone,
            Stage::Over(_) => self.lasts,
        }
    }

    pub fn is_over(&self) -> bool {
        matches!(self.stage, Stage::Over(_))
    }

    /// The last picture took so long, and it was of that room. Whether what is seen
    /// next has nothing to do with it.
    pub fn go_on(&mut self, picture: Picture, seen: Seen, hour: impl Fn() -> Option<Hour>) -> bool {
        let took = picture.took;
        match self.stage {
            Stage::Warming(gone) => {
                let gone = gone + took;
                self.stage = Stage::Warming(gone);
                if !self.is_warm(gone, seen.degrees) {
                    let long = WARMING.1 - WARMING.0;
                    let again = (gone / long).floor() > ((gone - took) / long).floor();
                    return self.laps >= LONG && again;
                }
                self.began = hour();
                self.stage = Stage::Going(0, 0.0);
                true
            }
            Stage::Going(lap, gone) => {
                let gone = gone + took;
                if self.starts.len() == lap {
                    self.starts.push(self.pictures.len());
                }
                self.pictures.push(picture);
                if !self.order.contains(&picture.room) {
                    self.order.push(picture.room);
                    if let Some(entered) = self.entered.get_mut(picture.room) {
                        *entered = hour();
                    }
                }
                self.since.0 += 1;
                self.since.1 += took;
                self.since.2 = self.since.2.max(took);
                let over = gone >= self.lasts;
                if self.since.1 >= EACH || over {
                    let (many, seconds, worst) = std::mem::take(&mut self.since);
                    // The last bit of a round is too short to say anything.
                    if seconds >= EACH / 2.0 {
                        self.moments.push(Moment {
                            lap,
                            at: gone.min(self.lasts),
                            room: picture.room,
                            fps: many as f32 / seconds,
                            worst: worst * 1000.0,
                            seen,
                        });
                    }
                }
                self.stage = match over {
                    false => Stage::Going(lap, gone),
                    true if lap + 1 < self.laps => Stage::Going(lap + 1, 0.0),
                    true => Stage::Over(0.0),
                };
                over
            }
            Stage::Over(gone) => {
                self.stage = Stage::Over(gone + took);
                false
            }
        }
    }

    /// Another window came to the front. Whether that spoils it: half of its pictures
    /// would be of something else. While it only gets ready, it begins to again, and as
    /// the window opens it always happens once.
    pub fn is_spoilt(&mut self) -> bool {
        match self.stage {
            Stage::Warming(_) => (self.stage, self.heat) = (Stage::Warming(0.0), (None, 0.0)),
            Stage::Going(..) => self.lost_focus = true,
            Stage::Over(_) => {}
        }
        self.lost_focus
    }

    /// Warm enough to begin: awake, or as hot as it is going to get.
    fn is_warm(&mut self, gone: f32, degrees: Option<f32>) -> bool {
        if self.laps < LONG {
            return gone >= WAKING;
        }
        let settled = gone - self.heat.1 >= 15.0 && {
            let rose = degrees.zip(self.heat.0).map(|(now, before)| now - before);
            self.heat = (degrees, gone);
            rose.is_some_and(|rose| rose < 1.0)
        };
        gone >= MOST || (gone >= LEAST && settled)
    }

    /// Of that room or, without it, of everything.
    pub fn part(&self, room: Option<usize>) -> Option<Part> {
        Part::of(&self.pictures, &self.moments, room)
    }

    /// Pictures a second in the slowest whole second of all: two halves of one that go together,
    /// of the same round.
    pub fn worst_second(&self) -> Option<f32> {
        let pairs = self
            .moments
            .windows(2)
            .filter(|two| two[0].lap == two[1].lap);
        let both = pairs.map(|two| 2.0 / (1.0 / two[0].fps + 1.0 / two[1].fps));
        both.reduce(f32::min)
    }

    /// The same for each round by itself.
    pub fn lap(&self, lap: usize) -> Option<Part> {
        let moments: Vec<_> = self
            .moments
            .iter()
            .filter(|m| m.lap == lap)
            .copied()
            .collect();
        Part::of(self.pictures_of(lap), &moments, None)
    }

    fn pictures_of(&self, lap: usize) -> &[Picture] {
        let end = self.starts.get(lap + 1).copied();
        let end = end.unwrap_or(self.pictures.len());
        let all = self.starts.get(lap).map(|start| *start..end);
        all.and_then(|all| self.pictures.get(all))
            .unwrap_or_default()
    }
}

/// What the test was made on and with, for the file.
pub struct About<'a> {
    pub level: &'a str,
    pub size: (u32, u32),
    pub rays: bool,
    pub samples: u32,
    /// Which round it was: the guard's, or the one that goes by the balcony.
    pub round: &'a str,
    pub screen: (u32, u32),
    pub window: bool,
    pub card: &'a str,
    pub vendor: u32,
    pub driver: &'a str,
    pub vulkan: (u32, u32),
    pub triangles: u32,
    /// What the engine takes up of the card's memory, in bytes.
    pub taken: u64,
    pub engine: Option<Print>,
    /// Which scene it is, and each of its files.
    pub scene: Option<&'a Which>,
    pub files: &'a [Option<Print>],
    pub setup: &'a Setup,
}

/// The graphics test's engine version, kept with each result like the processor
/// test's (`silux_bench`'s `cpu::ENGINE_VERSION`): a change that can move its figure, or
/// what is seen, raises it, so results from before and after aren't compared as one. What
/// changes a scene raises that scene's instead (`VERSION` in `pack_museum.py`).
pub const ENGINE_VERSION: u32 = 1;

/// How the computer was while it was made.
#[derive(Clone, Debug, Default)]
pub struct Setup {
    pub tuning: Tuning,
    pub processor: Option<String>,
    /// How busy the card was before there was anything of the test to do, in percent, and
    /// what share of the time it worked for others while it went on.
    pub busy: Option<u32>,
    pub others: Option<f32>,
}

/// What a file is known by: how big it is, and a number all of its bytes go into.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Print {
    pub bytes: u64,
    pub number: u64,
}

impl Print {
    /// Not one to trust a file by, but to tell one museum from another: FNV's, eight
    /// bytes at a time.
    pub fn of(path: &Path) -> Result<Self, Error> {
        let mut from = std::fs::File::open(path)?;
        let mut found = Self {
            bytes: 0,
            number: 0xcbf2_9ce4_8422_2325,
        };
        let mut room = vec![0u8; 1 << 20];
        loop {
            // As much as there is room for, for the bytes to go in the same eights
            // however they are read.
            let mut full = 0;
            while full < room.len() {
                match from.read(&mut room[full..])? {
                    0 => break,
                    some => full += some,
                }
            }
            for eight in room[..full].chunks(8) {
                let mut whole = [0u8; 8];
                whole[..eight.len()].copy_from_slice(eight);
                let mixed = found.number ^ u64::from_le_bytes(whole);
                found.number = mixed.wrapping_mul(0x0000_0100_0000_01b3).rotate_left(23);
            }
            found.bytes += full as u64;
            if full < room.len() {
                return Ok(found);
            }
        }
    }

    fn told(&self) -> String {
        format!("{:016x}", self.number)
    }
}

/// The kernel's own name for itself, without the computer's.
pub fn kernel() -> Option<String> {
    let found = std::fs::read_to_string("/proc/sys/kernel/osrelease").ok()?;
    Some(found.trim().to_owned()).filter(|name| !name.is_empty())
}

/// JSON, written by hand: what isn't known is `null`, and never a nought.
struct Json(String);

impl Json {
    fn text(value: &str) -> String {
        let mut made = String::from("\"");
        for letter in value.chars() {
            match letter {
                '"' => made.push_str("\\\""),
                '\\' => made.push_str("\\\\"),
                letter if (letter as u32) < 32 => {
                    let _ = write!(made, "\\u{:04x}", letter as u32);
                }
                letter => made.push(letter),
            }
        }
        made + "\""
    }

    fn some(value: Option<&str>) -> String {
        value.map_or("null".into(), Self::text)
    }

    /// With so many figures after the point.
    fn number(value: Option<f32>, after: usize) -> String {
        let value = value.filter(|value| value.is_finite());
        value.map_or("null".into(), |value| format!("{value:.after$}"))
    }

    fn whole(value: Option<u64>) -> String {
        value.map_or("null".into(), |value| value.to_string())
    }

    fn put(&mut self, name: &str, value: impl AsRef<str>) {
        let first = self.0.ends_with(['{', '[']);
        let _ = write!(
            self.0,
            "{}{}: {}",
            if first { "" } else { ", " },
            Self::text(name),
            value.as_ref()
        );
    }
}

fn told(part: Option<Part>) -> String {
    let Some(part) = part else {
        return "null".into();
    };
    let mut made = Json("{".into());
    let f = part.figures;
    made.put("pictures", f.pictures.to_string());
    made.put("seconds", Json::number(Some(f.seconds), 3));
    made.put("fps_mean", Json::number(Some(f.mean), 2));
    made.put("fps_low_1_percent", Json::number(Some(f.low), 2));
    made.put("fps_min_half_second", Json::number(part.least, 2));
    made.put("fps_max_half_second", Json::number(part.most, 2));
    made.put("ms_mean", Json::number(Some(1000.0 / f.mean), 3));
    made.put("watts_mean", Json::number(part.watts, 1));
    made.put("celsius_max", Json::number(part.hottest, 1));
    made.put("mhz_mean", Json::number(part.megahertz, 0));
    let thousandths = |of: fn((f32, f32)) -> f32| part.worked.map(|both| 1000.0 * of(both));
    made.put("cpu_ms_mean", Json::number(thousandths(|both| both.0), 3));
    made.put(
        "cpu_ms_high_1_percent",
        Json::number(thousandths(|both| both.1), 3),
    );
    made.put("cpu_fps_limit", Json::number(part.at_most(), 1));
    made.put("card_idle", Json::number(part.idle, 4));
    made.put("waiting_for_cpu", Json::number(part.waits, 4));
    made.put("held_back_by_cpu", part.is_held_back().to_string());
    made.0 + "}"
}

/// All of the test, for Silux to read: what it was made with, each figure and the
/// curve, half a second by half a second. Nothing of whose the computer is.
pub fn report(trial: &Trial, about: &About, chart: Option<&str>) -> String {
    let mut made = Json("{".into());
    let print = |print: Option<Print>| {
        let mut made = Json("{".into());
        made.put("bytes", Json::whole(print.map(|p| p.bytes)));
        made.put(
            "fingerprint",
            Json::some(print.map(|p| p.told()).as_deref()),
        );
        made.0
    };
    let size = |(wide, high): (u32, u32)| format!("[{wide}, {high}]");
    made.put("format", Json::text("silux-gpu-test 1"));
    made.put(
        "made",
        Json::some(trial.began.map(|hour| hour.told()).as_deref()),
    );
    // Two results are only set side by side if these three and the level are the same.
    let (name, version) = about.scene.map(|s| (&*s.name, &*s.version)).unzip();
    made.put("scene", Json::some(name));
    made.put("scene_version", Json::some(version));
    made.put("engine_version", ENGINE_VERSION.to_string());
    made.put("level", Json::text(about.level));
    made.put("size", size(about.size));
    made.put("rays", about.rays.to_string());
    made.put("samples", about.samples.to_string());
    made.put("screen", size(about.screen));
    made.put("full_screen", (!about.window).to_string());
    made.put("round", Json::text(about.round));
    made.put("round_seconds", Json::number(Some(trial.lasts), 1));
    made.put("laps", trial.laps.to_string());
    made.put("complete", trial.is_over().to_string());
    made.put("lost_focus", trial.lost_focus.to_string());
    made.put("score", "null");
    made.put("score_note", Json::text("there is no official score yet"));
    made.put("card", Json::text(about.card));
    made.put("vendor", Json::text(&format!("{:04x}", about.vendor)));
    made.put("driver", Json::text(about.driver));
    let (major, minor) = about.vulkan;
    made.put("vulkan", Json::text(&format!("{major}.{minor}")));
    made.put("kernel", Json::some(kernel().as_deref()));
    let setup = about.setup;
    made.put("processor", Json::some(setup.processor.as_deref()));
    made.put("power_limit_watts", Json::number(setup.tuning.limit, 1));
    made.put(
        "power_limit_usual_watts",
        Json::number(setup.tuning.usual, 1),
    );
    let level = setup.tuning.level.as_deref();
    made.put("performance_level", Json::some(level));
    // As the kernel calls each, for whoever knows them to find them.
    let changed = setup.tuning.changed.as_ref().map(|tables| {
        let mut made = Json("{".into());
        for (name, lines) in tables {
            let lines: Vec<_> = lines.iter().map(|line| Json::text(line)).collect();
            made.put(name, format!("[{}]", lines.join(", ")));
        }
        made.0 + "}"
    });
    made.put("clocks_and_voltage", changed.unwrap_or("null".into()));
    let busy = setup.busy.map(u64::from);
    made.put("card_busy_before_percent", Json::whole(busy));
    made.put("other_programs_share", Json::number(setup.others, 4));
    made.put("engine_file", print(about.engine) + "}");
    let files = about.files.iter().map(|file| print(*file) + "}");
    let files: Vec<_> = files.collect();
    made.put("scene_files", format!("[{}]", files.join(", ")));
    made.put("triangles", about.triangles.to_string());
    made.put("vram_engine_bytes", about.taken.to_string());
    let card = trial.moments.iter().find_map(|m| m.seen.memory);
    made.put("vram_card_bytes", Json::whole(card));
    made.put("total", told(trial.part(None)));
    // Those there were, in the order they were gone into: the curve tells them by their place.
    let rooms: Vec<_> = (trial.order.iter().copied())
        .map(|room| {
            let mut made = Json("{".into());
            made.put("part", Json::text(ROOMS[room].key));
            let entered = trial.entered[room].map(|hour| hour.told());
            made.put("entered", Json::some(entered.as_deref()));
            made.put("figures", told(trial.part(Some(room))));
            made.0 + "}"
        })
        .collect();
    // In the museum they are rooms; another scene has parts of its own.
    made.put("parts", format!("[{}]", rooms.join(", ")));
    let laps: Vec<_> = (0..trial.laps).map(|lap| told(trial.lap(lap))).collect();
    made.put("each_lap", format!("[{}]", laps.join(", ")));
    let columns = [
        "lap",
        "second",
        "part",
        "fps",
        "worst_ms",
        "celsius",
        "celsius_hottest",
        "watts",
        "mhz",
        "vram_used_bytes",
    ];
    let place_of = |room: usize| {
        let place = trial.order.iter().position(|one| *one == room);
        place.map(|place| place as u64)
    };
    let columns: Vec<_> = columns.iter().map(|name| Json::text(name)).collect();
    made.put("curve_columns", format!("[{}]", columns.join(", ")));
    let curve: Vec<_> = trial
        .moments
        .iter()
        .map(|m| {
            let seen = m.seen;
            let each = [
                m.lap.to_string(),
                Json::number(Some(m.at), 2),
                Json::whole(place_of(m.room)),
                Json::number(Some(m.fps), 2),
                Json::number(Some(m.worst), 2),
                Json::number(seen.degrees, 0),
                Json::number(seen.hottest, 0),
                Json::number(seen.watts, 0),
                Json::number(seen.megahertz, 0),
                Json::whole(seen.used),
            ];
            format!("  [{}]", each.join(", "))
        })
        .collect();
    made.put("curve", format!("[\n{}\n]", curve.join(",\n")));
    // And every picture of each round, in hundredths of a millisecond: whole numbers take
    // up half as much.
    let pictures: Vec<_> = (0..trial.laps)
        .map(|lap| {
            let each = trial.pictures_of(lap).iter();
            let each: Vec<_> = each.map(|p| format!("{:.0}", p.took * 100_000.0)).collect();
            format!("  [{}]", each.join(","))
        })
        .collect();
    let pictures = format!("[\n{}\n]", pictures.join(",\n"));
    made.put("pictures_hundredths_of_ms", pictures);
    made.put("chart", Json::some(chart));
    made.0 + "}\n"
}

#[cfg(test)]
mod tests {
    use super::*;

    const HOUR: Hour = Hour {
        year: 2026,
        month: 12,
        day: 26,
        hour: 9,
        minute: 0,
        second: 0,
        ahead: 60,
    };

    fn hot(degrees: f32) -> Seen {
        Seen {
            degrees: Some(degrees),
            watts: Some(300.0),
            ..Seen::default()
        }
    }

    /// Goes through all of it, each picture taking what `took` says of its moment.
    fn gone_through(laps: usize, took: impl Fn(f32) -> f32) -> Trial {
        let mut trial = Trial::new(laps, 20.0);
        for _ in 0..200_000 {
            if trial.is_over() {
                break;
            }
            let took = took(trial.moment());
            let picture = Picture {
                took,
                card: Some(took * 0.99),
                room: (trial.moment() / 5.0) as usize % 4,
                worked: took * 0.25,
                starved: false,
            };
            trial.go_on(picture, hot(60.0), || Some(HOUR));
        }
        trial
    }

    /// What it takes to begin, or to come back from another window, isn't its slowest
    /// moment.
    #[test]
    fn waking_up_does_not_count() {
        let mut tally = Tally::of_a_visit();
        for took in [0.25, 0.25, 0.1, 0.02, 0.01, 0.01] {
            assert!(!tally.is_settled());
            half(&mut tally, took);
        }
        assert!(tally.is_settled() && tally.slowest().is_none());
        half(&mut tally, 0.01);
        tally.unsettle();
        [0.25, 0.02].iter().for_each(|took| half(&mut tally, *took));
        // Its halves are two that go together, and never one of before and one of after.
        half(&mut tally, 0.0125);
        assert_eq!(tally.slowest(), None);
        half(&mut tally, 0.02);
        half(&mut tally, 0.01);
        assert_eq!(tally.slowest(), Some(65.0));
        assert!(tally
            .worked
            .is_some_and(|worked| (worked - 0.0025).abs() < 1e-6));
        // Nor is it said if the kernel doesn't.
        tally.went(100.0, None);
        assert_eq!(tally.worked, None);
    }

    /// Half a second of pictures that take that long.
    fn half(tally: &mut Tally, took: f32) {
        (0..8).for_each(|_| tally.count());
        tally.went(1.0 / took, Some(2.0 * took));
    }

    /// Who walks about is told how it goes where they are; a test, how all of it went.
    #[test]
    fn the_slowest_second_of_a_visit_is_of_the_last_half_a_minute() {
        let seen = |mut tally: Tally, halves: usize| {
            (0..6).for_each(|_| half(&mut tally, 0.01));
            [0.05, 0.05].iter().for_each(|took| half(&mut tally, *took));
            (0..halves).for_each(|_| half(&mut tally, 0.01));
            tally.slowest()
        };
        assert_eq!(seen(Tally::of_a_visit(), 40), Some(20.0));
        assert_eq!(seen(Tally::of_a_visit(), 61), Some(100.0));
        assert_eq!(seen(Tally::of_a_round(), 61), Some(20.0));
    }

    #[test]
    fn a_round_is_as_long_as_it_is_however_slow_the_card() {
        for took in [0.002, 0.01, 0.23] {
            let trial = gone_through(1, |_| took);
            let whole = trial.part(None).expect("it has pictures");
            assert!((whole.figures.seconds - 20.0).abs() <= took + 1e-2);
            assert!((whole.figures.mean - 1.0 / took).abs() / whole.figures.mean < 0.01);
            assert!(trial.is_over());
            assert_eq!(trial.order, [0, 1, 2, 3]);
            for (room, hour) in trial.entered.iter().enumerate() {
                assert_eq!(hour.is_some(), trial.order.contains(&room));
            }
        }
    }

    /// A room at half the speed is told apart, and the rest isn't slower for it.
    #[test]
    fn each_room_has_its_own_figures() {
        let slow = |moment: f32| {
            if (5.0..10.0).contains(&moment) {
                0.02
            } else {
                0.01
            }
        };
        let trial = gone_through(2, slow);
        let of = |room| {
            trial
                .part(Some(room))
                .expect("it has pictures")
                .figures
                .mean
        };
        assert!((of(1) - 50.0).abs() < 1.0 && (of(0) - 100.0).abs() < 1.0);
        let whole = trial.part(None).expect("it has pictures");
        // Three quarters at 100 and one at 50, by time and not by pictures.
        assert!((whole.figures.mean - 87.5).abs() < 0.5);
        assert!(whole.least.is_some_and(|least| (least - 50.0).abs() < 1.0));
        assert!(whole.most.is_some_and(|most| (most - 100.0).abs() < 1.0));
        let laps = [0, 1].map(|lap| trial.lap(lap).expect("it has pictures").figures.mean);
        assert!((laps[0] - laps[1]).abs() < 1.0);
    }

    #[test]
    fn the_slowest_hundredth_is_what_a_hundredth_takes_longer_than() {
        let each = (0..1000).map(|n| if n % 50 == 0 { 0.1 } else { 0.01 });
        let found = Figures::of(each).expect("there are some");
        assert_eq!(found.low, 10.0);
        let one = Figures::of((0..1000).map(|n| if n == 7 { 0.5 } else { 0.01 }));
        assert!((one.expect("there are some").low - 100.0).abs() < 0.01);
        assert_eq!(Figures::of(std::iter::empty()), None);
    }

    /// With three rounds it warms up at least a minute, and never more than a minute
    /// and a half, though it goes on getting hotter.
    #[test]
    fn it_warms_up_until_it_hardly_gets_hotter() {
        let warmed = |rises: f32| {
            let mut trial = Trial::new(3, 20.0);
            let mut gone = 0.0;
            while matches!(trial.stage, Stage::Warming(_)) {
                assert!((WARMING.0..WARMING.1).contains(&trial.moment()));
                gone += 0.1;
                let picture = Picture {
                    took: 0.1,
                    room: 1,
                    ..Picture::default()
                };
                trial.go_on(picture, hot(50.0 + rises * gone), || None);
            }
            gone
        };
        assert!((60.0..76.0).contains(&warmed(0.0)));
        assert!((89.0..91.0).contains(&warmed(0.5)));
    }

    /// As the window opens it loses the focus for a moment, and that is nobody leaving.
    #[test]
    fn another_window_only_spoils_what_counts() {
        let picture = |took| Picture {
            took,
            ..Picture::default()
        };
        let mut trial = Trial::new(1, 20.0);
        trial.go_on(picture(3.0), hot(60.0), || Some(HOUR));
        assert!(!trial.is_spoilt() && trial.stage == Stage::Warming(0.0));
        trial.go_on(picture(5.0), hot(60.0), || Some(HOUR));
        assert_eq!(trial.stage, Stage::Going(0, 0.0));
        assert!(trial.is_spoilt() && trial.lost_focus);
        assert!(!gone_through(1, |_| 0.01).is_spoilt());
    }

    #[test]
    fn what_waits_for_the_processor_is_marked() {
        let made = |card, starved| {
            let picture = Picture {
                took: 0.01,
                card,
                worked: 0.004,
                starved,
                ..Picture::default()
            };
            Part::of(&[picture; 9], &[], None).expect("there are some")
        };
        let held = made(Some(0.005), true);
        assert!(held.is_held_back() && held.waits.is_some_and(|w| (w - 0.5).abs() < 1e-3));
        assert!(!made(Some(0.0099), true).is_held_back());
        // Half of the time with nothing to do, but not for the processor: it is told apart,
        // and nobody is accused.
        let other = made(Some(0.005), false);
        assert!(!other.is_held_back() && other.waits == Some(0.0));
        assert!(other.idle.is_some_and(|idle| (idle - 0.5).abs() < 1e-3));
        // A card that doesn't say how long it works isn't accused of anything.
        let silent = made(None, true);
        assert_eq!((silent.waits, silent.is_held_back()), (None, false));
        // It gets four pictures ready in what the others take for one and a bit.
        assert!(held
            .at_most()
            .is_some_and(|most| (most - 250.0).abs() < 0.5));
    }

    /// Some rooms can be held back and others not: only the pictures of each count for it.
    #[test]
    fn each_room_waits_for_itself() {
        let picture = |room, starved| Picture {
            took: 0.01,
            card: Some(if starved { 0.006 } else { 0.0098 }),
            room,
            worked: 0.002,
            starved,
        };
        let all: Vec<_> = (0..400).map(|n| picture(n / 100, n / 100 == 2)).collect();
        let held = |room| Part::of(&all, &[], room).is_some_and(|part| part.is_held_back());
        assert_eq!(
            [0, 1, 2, 3].map(|n| held(Some(n))),
            [false, false, true, false]
        );
        // A quarter of the round at four tenths: a tenth of all of it.
        assert!(held(None));
    }

    #[test]
    fn the_file_says_what_there_is_and_null_what_there_is_not() {
        let trial = gone_through(1, |_| 0.01);
        let about = About {
            level: "normal",
            size: (2560, 1440),
            rays: false,
            samples: 4,
            round: "guard",
            screen: (2560, 1440),
            window: false,
            card: "A \"card\"",
            vendor: 0x1002,
            driver: "one",
            vulkan: (1, 4),
            triangles: 12,
            taken: 1 << 31,
            engine: Some(Print {
                bytes: 5,
                number: 255,
            }),
            scene: Some(&Which {
                name: "museum".into(),
                version: "0.1".into(),
            }),
            files: &[None, None],
            setup: &Setup {
                tuning: Tuning {
                    limit: Some(340.0),
                    changed: Some([("OD_VDDGFX_OFFSET".into(), vec!["-75mV".into()])].into()),
                    ..Tuning::default()
                },
                ..Setup::default()
            },
        };
        let made = report(&trial, &about, None);
        for part in [
            "\"card\": \"A \\\"card\\\"\"",
            "\"score\": null",
            "\"fingerprint\": \"00000000000000ff\"}",
            "\"scene_files\": [{\"bytes\": null, \"fingerprint\": null}, {",
            "\"scene\": \"museum\", \"scene_version\": \"0.1\", \"engine_version\": 1",
            "\"complete\": true, \"lost_focus\": false",
            "\"round\": \"guard\", \"round_seconds\": ",
            "\"power_limit_watts\": 340.0, \"power_limit_usual_watts\": null",
            "\"clocks_and_voltage\": {\"OD_VDDGFX_OFFSET\": [\"-75mV\"]}",
            "\"other_programs_share\": null",
            "\"mhz_mean\": null",
            "\"cpu_ms_mean\": 2.500, \"cpu_ms_high_1_percent\": 2.500, \"cpu_fps_limit\": 400.0",
            "\"waiting_for_cpu\": 0.0000, \"held_back_by_cpu\": false",
            "\"chart\": null",
            "\"made\": \"2026-12-26T09:00:00+01:00\"",
        ] {
            assert!(made.contains(part), "{part} isn't in {made}");
        }
        // Every bracket that opens, closes.
        for (open, close) in [('{', '}'), ('[', ']')] {
            let many = |which| made.chars().filter(|c| *c == which).count();
            assert_eq!(many(open), many(close));
        }
        assert!(!made.contains("NaN") && !made.contains("inf") && !made.contains("{,"));
    }

    #[test]
    fn a_file_is_known_by_all_of_its_bytes() {
        let path = std::env::temp_dir().join(format!("silux-print-{}", std::process::id()));
        let mut data = vec![7u8; (1 << 20) + 13];
        std::fs::write(&path, &data).expect("it can be written");
        let one = Print::of(&path).expect("it can be read");
        assert_eq!(one.bytes, data.len() as u64);
        *data.last_mut().expect("it isn't empty") = 8;
        std::fs::write(&path, &data).expect("it can be written");
        assert_ne!(Print::of(&path).expect("it can be read").number, one.number);
        std::fs::remove_file(path).expect("it was made here");
    }
}
