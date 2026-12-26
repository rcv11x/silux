//! What is written over the picture while it goes on: the figures, in a corner, and which
//! keys there are. Letters and nothing else: no boxes, no lines, one colour for what
//! matters and a soft shade for all of it to be read over anything.
//!
//! What the card or the system doesn't say isn't there at all: neither a dash nor a nought.
//! Silux will send these words already translated; until then they are here.

use std::sync::mpsc::{sync_channel, Receiver, SyncSender};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;

use crate::ink::{width, Face, Ink, Page};
use crate::panel::said;
use crate::sensors::Seen;

const WHITE: Ink = [0.95, 0.94, 0.92, 1.0];
const GREY: Ink = [0.74, 0.73, 0.71, 1.0];
/// A valve's own light, only for the pictures a second.
const LIT: Ink = [1.0, 0.62, 0.27, 1.0];

/// How far from the edges it goes, and how much room there is round each part for its
/// shade. All of this, for a picture of 1080 points high.
const AWAY: f32 = 32.0;
const ROOM: f32 = 16.0;
const SOFT: f32 = 7.0;
/// The figures: how wide the whole of them is, where their numbers end and their units
/// begin, and how high each row is.
const WIDE: f32 = 236.0;
const ENDS: f32 = 160.0;
const UNITS: f32 = 167.0;
const ROW: f32 = 19.0;
const HIGH: f32 = 232.0;
const SHORT: f32 = 62.0;
/// The curve of the last pictures, that the card draws.
const CURVE: f32 = 30.0;

/// How much bigger than for a picture of 1080 points all of it is. A picture is seen as big
/// as the screen, and on a small one, as a Steam Deck's, letters can't be any smaller.
pub fn scale(high: u32, screen: u32) -> f32 {
    let small = (1080.0 / screen.max(1) as f32).clamp(1.0, 1.6);
    high as f32 / 1080.0 * small
}

/// Which keys there are, by what they are pressed on.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Keys {
    /// Of a test, that only listens to two.
    Test,
    Board,
    Pad,
}

type Pair = (&'static str, &'static str);
const TEST: [Pair; 2] = [("F3", "datos"), ("Esc", "cancelar la prueba")];
/// Two columns: how one moves, and what one does.
const BOARD: [[Pair; 7]; 2] = [
    [
        ("W A S D", "andar"),
        ("Mayús", "deprisa"),
        ("C", "agacharse"),
        ("Q", "de puntillas"),
        ("Rueda", "acercar la vista"),
        ("Espacio", "volver a la ronda"),
        ("Esc", "salir"),
    ],
    [
        ("E", "leer una cartela"),
        ("F", "linterna"),
        ("P", "guardar una foto"),
        ("H", "esconderlo todo"),
        ("B", "balanceo al andar"),
        ("F3", "datos"),
        ("F1", "esta ayuda"),
    ],
];
const PAD: [[Pair; 6]; 2] = [
    [
        ("Palancas", "andar y mirar"),
        ("R1", "deprisa"),
        ("B", "agacharse"),
        ("L1", "de puntillas"),
        ("L2", "acercar la vista"),
        ("R3", "volver a la ronda"),
    ],
    [
        ("A", "leer una cartela"),
        ("Y", "linterna"),
        ("Arriba", "guardar una foto"),
        ("Abajo", "esconderlo todo"),
        ("Vista", "datos"),
        ("Menú", "esta ayuda"),
    ],
];
/// How far from a column the next begins, and how wide it is.
const COLUMNS: f32 = 222.0;
const SECOND: f32 = 170.0;

/// Something said for a moment, down in the middle.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Note {
    Read,
    PadReads,
    Kept,
    NotKept,
}

const NOTES: [(Note, Pair); 4] = [
    (Note::Read, ("E", "leer")),
    (Note::PadReads, ("A", "leer")),
    (Note::Kept, ("Foto guardada", "en tu carpeta de imágenes")),
    (
        Note::NotKept,
        ("La foto no se ha guardado", "no se puede escribir ahí"),
    ),
];

/// What it says at some moment.
#[derive(Clone, Debug)]
pub struct Now {
    /// Pictures a second in the last half a second, and in the fastest and in the slowest
    /// second there has been.
    pub fps: f32,
    pub most: Option<f32>,
    pub second: Option<f32>,
    pub seen: Seen,
    /// Bytes the engine has of the card's memory, and how many it has.
    pub taken: u64,
    pub memory: u64,
    /// Seconds the processor works for a picture.
    pub worked: Option<f32>,
}

/// Part of a page: from where, and how big.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Patch {
    pub from: [i32; 2],
    pub size: [i32; 2],
}

/// How much of the figures is seen: F3 goes from one to the next.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Shown {
    /// The pictures a second, how hot the card is and what it takes.
    Simple,
    All,
    Nothing,
}

impl Shown {
    pub fn next(self) -> Self {
        match self {
            Self::Simple => Self::All,
            Self::All => Self::Nothing,
            Self::Nothing => Self::Simple,
        }
    }
}

/// Where each thing is in its page. All there may be is written there, seen or not, and
/// which is seen is only which part is shown: a key changes nothing but that.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Corner {
    s: f32,
    pub page: (usize, usize),
    pub simple: Patch,
    pub all: Patch,
    keys: [Patch; 3],
    notes: [Patch; NOTES.len()],
}

/// `visits`, whether it is to walk about: a test only has two keys to say, and the smaller
/// its page, the less it takes to carry it to the card.
pub fn corner(s: f32, visits: bool) -> Corner {
    let whole = |v: f32| (v * s).ceil() as i32;
    let patch = |x: f32, y: f32, wide: f32, high: f32| Patch {
        from: [whole(x), whole(y)],
        size: [whole(wide + 2.0 * ROOM), whole(high + 2.0 * ROOM)],
    };
    let with_room = |v: f32| v + 2.0 * ROOM + 2.0;
    let all = patch(0.0, 0.0, WIDE, HIGH);
    let simple = patch(0.0, with_room(HIGH), WIDE, SHORT);
    let under = with_room(HIGH) + with_room(SHORT);
    let test = patch(0.0, under, WIDE, 18.0);
    let (mut keys, mut notes) = ([test; 3], [Patch::default(); NOTES.len()]);
    let mut page = [WIDE, under + 18.0];
    if visits {
        let aside = with_room(WIDE);
        let (wide, rows) = (COLUMNS + SECOND, BOARD[0].len() as f32);
        let long = rows * ROW;
        keys[1] = patch(aside, 0.0, wide, long);
        keys[2] = patch(aside, with_room(long), wide, PAD[0].len() as f32 * ROW);
        let mut y = 2.0 * with_room(long);
        for note in &mut notes {
            *note = patch(aside, y, wide, 18.0);
            y += with_room(18.0);
        }
        page = [aside + wide, y.max(page[1])];
    }
    Corner {
        s,
        page: (
            whole(page[0] + 2.0 * ROOM + 2.0) as usize,
            whole(page[1] + 2.0 * ROOM + 2.0) as usize,
        ),
        simple,
        all,
        keys,
        notes,
    }
}

impl Corner {
    /// How far from the edges of the picture a part goes, counting on its room.
    fn away(&self) -> i32 {
        ((AWAY - ROOM) * self.s).round() as i32
    }

    /// Which part of the page the figures are, and where they go.
    pub fn figures(&self, shown: Shown) -> (Patch, [i32; 2]) {
        let patch = match shown {
            Shown::Simple => self.simple,
            Shown::All => self.all,
            Shown::Nothing => Patch::default(),
        };
        (patch, [self.away(); 2])
    }

    /// The keys, down in the corner of a picture that high.
    pub fn keys(&self, which: Keys, high: u32) -> (Patch, [i32; 2]) {
        let patch = self.keys[which as usize];
        let low = high as i32 - self.away() - patch.size[1];
        (patch, [self.away(), low])
    }

    /// A note, down in the middle of a picture that big.
    pub fn note(&self, which: Note, (wide, high): (u32, u32)) -> (Patch, [i32; 2]) {
        let place = NOTES.iter().position(|(note, _)| *note == which);
        let patch = place.map_or(Patch::default(), |n| self.notes[n]);
        let low = high as i32 - self.away() - patch.size[1];
        (patch, [(wide as i32 - patch.size[0]) / 2, low])
    }

    /// Where the curve goes on the picture, if there is one: `under`, how far down its page
    /// says it is.
    pub fn curve(&self, under: f32) -> [[i32; 2]; 2] {
        let from = [ROOM, ROOM + under].map(|v| (v * self.s).round() as i32 + self.away());
        let size = [WIDE, CURVE].map(|v| (v * self.s).round() as i32);
        [from, size]
    }
}

/// Memory, counted as Silux does (`render.size`): a card of sixteen gigabytes doesn't say
/// it has seventeen. Without any there is nothing to say.
fn gib(bytes: u64) -> Option<f32> {
    (bytes > 0).then(|| bytes as f32 / (1u64 << 30) as f32)
}

/// All of it written, and how far down the curve goes.
pub struct Written {
    pub page: Page,
    pub under: f32,
}

/// The pen, with its place counted from the corner of a part, for a picture of 1080.
struct Pen<'a> {
    page: &'a mut Page,
    from: [f32; 2],
    s: f32,
}

impl Pen<'_> {
    fn at(&self, x: f32, y: f32) -> [f32; 2] {
        [
            self.from[0] + (ROOM + x) * self.s,
            self.from[1] + (ROOM + y) * self.s,
        ]
    }

    fn write(&mut self, (face, size): (Face, f32), [x, y]: [f32; 2], body: &str, ink: Ink) {
        let at = self.at(x, y);
        self.page.write((face, size * self.s), at, body, ink);
    }

    fn write_to(&mut self, (face, size): (Face, f32), [x, y]: [f32; 2], body: &str, ink: Ink) {
        let at = self.at(x, y);
        self.page.write_to((face, size * self.s), at, body, ink);
    }

    /// The pictures a second and, under them, the heat and the watts. How far down it gets.
    fn first(&mut self, now: &Now) -> f32 {
        let big = (Face::Plain, 42.0);
        // As much room as the most there has been, for what goes after not to come and go.
        let figures = |fps: f32| said(Some(fps), 0).chars().count();
        let most = figures(now.most.unwrap_or_default().max(now.fps));
        let ends = width(big.0, big.1, &"8".repeat(most));
        // Its first figure has some air of its own on its left.
        self.write(big, [-3.0, 31.0], &said(Some(now.fps), 0), LIT);
        self.write((Face::Plain, 13.0), [ends + 3.0, 31.0], "FPS", GREY);
        let mut x = 0.0;
        let (value, unit) = ((Face::Plain, 16.0), (Face::Plain, 13.0));
        for (what, how_many, name) in [(now.seen.degrees, 2, "°C"), (now.seen.watts, 3, "W")] {
            let Some(what) = what else {
                continue;
            };
            let body = said(Some(what), 0);
            let slot = width(value.0, value.1, &"8".repeat(how_many));
            let slot = slot.max(width(value.0, value.1, &body));
            self.write_to(value, [x + slot, 57.0], &body, WHITE);
            self.write(unit, [x + slot + 4.0, 57.0], name, GREY);
            x += slot + 4.0 + width(unit.0, unit.1, name) + 18.0;
        }
        if x > 0.0 {
            57.0
        } else {
            31.0
        }
    }

    /// The rest of it, in columns: what each is, how much, and of what.
    fn rest(&mut self, now: &Now, under: f32) {
        let memory =
            gib(now.memory).map_or("GiB".into(), |all| format!("de {} GiB", said(Some(all), 1)));
        let worked = now.worked.map(|worked| worked * 1000.0);
        let rows = [
            ("Peor segundo", now.second, 0, "FPS".to_owned()),
            ("Uso", now.seen.busy, 0, "%".to_owned()),
            ("Frecuencia", now.seen.megahertz, 0, "MHz".to_owned()),
            ("Memoria", gib(now.taken), 1, memory),
            ("Procesador", worked, 1, "ms".to_owned()),
        ];
        let mut y = under + CURVE + 25.0;
        for (name, value, after, unit) in rows {
            let Some(value) = value.filter(|value| value.is_finite()) else {
                continue;
            };
            self.write((Face::Plain, 12.5), [0.0, y], name, GREY);
            let body = said(Some(value), after);
            self.write_to((Face::Plain, 13.5), [ENDS, y], &body, WHITE);
            self.write((Face::Plain, 11.5), [UNITS, y], &unit, GREY);
            y += ROW;
        }
    }

    /// One under another from `x`: the keys, and after the longest of them what each does.
    fn pairs(&mut self, x: f32, pairs: &[Pair]) {
        let how = (Face::Plain, 12.5);
        let keys = pairs.iter().map(|(key, _)| width(how.0, how.1, key));
        let does_at = x + keys.fold(0.0, f32::max) + 14.0;
        for (n, (key, does)) in (0u8..).zip(pairs) {
            let y = 13.0 + f32::from(n) * ROW;
            self.write(how, [x, y], key, WHITE);
            self.write(how, [does_at, y], does, GREY);
        }
    }

    /// A few pairs one after another, all in the same line and round its middle if `middle`.
    fn line(&mut self, pairs: &[Pair], middle: Option<f32>) {
        let how = (Face::Plain, 12.5);
        let wide = |body: &str| width(how.0, how.1, body);
        let all = pairs.iter().map(|(key, does)| wide(key) + 8.0 + wide(does));
        let all = all.sum::<f32>() + 22.0 * (pairs.len() as f32 - 1.0);
        let mut x = middle.map_or(0.0, |middle| (middle - all) / 2.0);
        for (key, does) in pairs {
            self.write(how, [x, 13.0], key, WHITE);
            x += wide(key) + 8.0;
            self.write(how, [x, 13.0], does, GREY);
            x += wide(does) + 22.0;
        }
    }
}

/// Writes all of it.
pub fn written(now: &Now, s: f32, visits: bool) -> Written {
    let places = corner(s, visits);
    let mut page = Page::new(places.page.0, places.page.1);
    let mut under = 0.0;
    let mut part = |patch: Patch, write: &mut dyn FnMut(&mut Pen)| {
        let from = patch.from.map(|v| v as f32);
        write(&mut Pen {
            page: &mut page,
            from,
            s,
        });
        let [from, size] = [patch.from, patch.size].map(|two| two.map(|v| v.max(0) as usize));
        page.shade(from, size, SOFT * s);
    };
    part(places.simple, &mut |pen| {
        pen.first(now);
    });
    part(places.all, &mut |pen| {
        under = pen.first(now) + 17.0;
        pen.rest(now, under);
    });
    if visits {
        part(places.keys[1], &mut |pen| {
            pen.pairs(0.0, &BOARD[0]);
            pen.pairs(COLUMNS, &BOARD[1]);
        });
        part(places.keys[2], &mut |pen| {
            pen.pairs(0.0, &PAD[0]);
            pen.pairs(COLUMNS, &PAD[1]);
        });
        for (patch, (_, pair)) in places.notes.iter().zip(NOTES) {
            let wide = patch.size[0] as f32 / s - 2.0 * ROOM;
            part(*patch, &mut |pen| pen.line(&[pair], Some(wide)));
        }
    } else {
        part(places.keys[0], &mut |pen| pen.line(&TEST, None));
    }
    Written { page, under }
}

/// What a scribe is asked: what to say, how big and for whom.
type Order = (Now, f32, bool);

/// Writes it on a thread of its own, seen or not: a millisecond of letters would be one more
/// for the picture it fell on.
pub struct Scribe {
    to: Option<SyncSender<Order>>,
    done: Arc<Mutex<Option<Written>>>,
    thread: Option<JoinHandle<()>>,
}

impl Default for Scribe {
    fn default() -> Self {
        let (to, from): (_, Receiver<Order>) = sync_channel(1);
        let done = Arc::new(Mutex::new(None));
        let into = done.clone();
        let thread = std::thread::spawn(move || {
            for (now, s, visits) in from {
                let page = written(&now, s, visits);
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
    pub fn ask(&self, now: Now, s: f32, visits: bool) {
        if let Some(to) = &self.to {
            let _ = to.try_send((now, s, visits));
        }
    }

    pub fn done(&self) -> Option<Written> {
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

    fn now() -> Now {
        Now {
            fps: 143.0,
            most: Some(168.0),
            second: Some(98.0),
            seen: Seen {
                busy: Some(97.0),
                degrees: Some(62.0),
                watts: Some(304.0),
                megahertz: Some(2950.0),
                ..Seen::default()
            },
            taken: 3_630_000_000,
            memory: 17_095_983_104,
            worked: Some(0.0018),
        }
    }

    /// What isn't covered at all in a part, by its rows: where there is something written.
    fn rows(page: &Page, patch: Patch) -> Vec<bool> {
        let [from, size] = [patch.from, patch.size].map(|two| two.map(|v| v as usize));
        let row = |y: usize| {
            let mut row = (0..size[0]).map(|x| page.point(from[0] + x, y));
            // Ink and not its shade: that has no colour.
            row.any(|point| point[..3].iter().any(|c| *c > 90))
        };
        (from[1]..from[1] + size[1]).map(row).collect()
    }

    /// How many lines are written in it.
    fn lines(page: &Page, patch: Patch) -> usize {
        let rows = rows(page, patch);
        rows.windows(2).filter(|two| !two[0] && two[1]).count()
    }

    #[test]
    fn three_ways_to_see_it_and_the_first_is_the_simple_one() {
        let first = Shown::Simple;
        let all = [first, first.next(), first.next().next()];
        assert_eq!(all, [Shown::Simple, Shown::All, Shown::Nothing]);
        assert_eq!(all[2].next(), first);
        let places = corner(1.0, true);
        assert_eq!(places.figures(Shown::Nothing).0, Patch::default());
    }

    /// Whatever the figures, the letters of those that stay the same don't move a point.
    /// Their shade can: some of it is of what is beside them.
    #[test]
    fn the_figures_do_not_dance() {
        let one = written(&now(), 1.0, false);
        let mut other = now();
        (other.fps, other.seen.watts, other.second) = (98.0, Some(61.0), Some(77.0));
        let other = written(&other, 1.0, false);
        assert_eq!(one.under, other.under);
        let same = |x: std::ops::Range<usize>, y: std::ops::Range<usize>| {
            y.clone().all(|y| {
                x.clone()
                    .all(|x| one.page.point(x, y)[..3] == other.page.point(x, y)[..3])
            })
        };
        // The heat; the names of the rows; and their units.
        assert!(same(16..50, 62..76) && same(16..110, 130..240) && same(182..260, 130..240));
        assert!(!same(16..140, 16..50));
    }

    /// What isn't known isn't there, nor is there a hole where it would be.
    #[test]
    fn what_is_not_known_is_not_said() {
        let places = corner(1.0, false);
        let all = written(&now(), 1.0, false);
        // The pictures a second, the heat and the watts, and five rows.
        assert_eq!(lines(&all.page, places.all), 7);
        assert_eq!(lines(&all.page, places.simple), 2);
        let mut mute = now();
        (mute.seen, mute.second) = (Seen::default(), None);
        let some = written(&mute, 1.0, false);
        assert_eq!(lines(&some.page, places.all), 3);
        assert_eq!(lines(&some.page, places.simple), 1);
        assert!(some.under < all.under);
        (mute.taken, mute.worked) = (0, None);
        let none = written(&mute, 1.0, false);
        assert_eq!(lines(&none.page, places.all), 1);
    }

    /// What an RX 9070 XT says it has, as Silux tells it.
    #[test]
    fn a_card_of_sixteen_does_not_say_seventeen() {
        assert_eq!(said(gib(17_095_983_104), 1), "15,9");
        assert_eq!(gib(0), None);
    }

    /// Only one thing is orange, and it is the pictures a second.
    #[test]
    fn the_orange_is_for_one_thing() {
        let places = corner(2.0, true);
        let page = written(&now(), 2.0, true).page;
        let orange = |patch: Patch, y: usize| {
            let [x, from] = patch.from.map(|v| v as usize);
            (x..x + patch.size[0] as usize).any(|x| {
                let point = page.point(x, from + y);
                point[0] > 200 && point[2] < 110
            })
        };
        assert!((40..90).any(|y| orange(places.all, y)));
        assert!(!(100..places.all.size[1] as usize).any(|y| orange(places.all, y)));
        assert!(!(0..places.keys[1].size[1] as usize).any(|y| orange(places.keys[1], y)));
    }

    /// Everything fits in its part, with some room round it, and no part is over another,
    /// whatever the size.
    #[test]
    fn each_part_has_its_own_place() {
        for (high, screen) in [
            (720, 720),
            (800, 800),
            (1080, 800),
            (1440, 1440),
            (2160, 2160),
        ] {
            let s = scale(high, screen);
            for visits in [false, true] {
                let places = corner(s, visits);
                let mut all = vec![places.simple, places.all, places.keys[0]];
                if visits {
                    all.truncate(2);
                    all.extend(&places.keys[1..]);
                    all.extend(places.notes);
                }
                let page = written(&now(), s, visits).page;
                assert_eq!((page.wide, page.high), places.page);
                for (n, one) in all.iter().enumerate() {
                    let end = [0, 1].map(|k| one.from[k] + one.size[k]);
                    assert!(end[0] as usize <= page.wide && end[1] as usize <= page.high);
                    for other in &all[n + 1..] {
                        let apart = (0..2).any(|k| {
                            end[k] <= other.from[k] || other.from[k] + other.size[k] <= one.from[k]
                        });
                        assert!(apart, "{one:?} over {other:?}");
                    }
                    // Nothing written gets to its edge: it would be cut.
                    let edge =
                        (one.from[0]..end[0]).flat_map(|x| [(x, one.from[1]), (x, end[1] - 1)]);
                    let sides =
                        (one.from[1]..end[1]).flat_map(|y| [(one.from[0], y), (end[0] - 1, y)]);
                    for (x, y) in edge.chain(sides) {
                        let point = page.point(x as usize, y as usize);
                        assert!(point[..3] == [0; 3] && point[3] < 12, "{one:?} at {x}, {y}");
                    }
                }
                // Small: less than a sixth of the picture across.
                let wide = high * 16 / 9;
                assert!(places.all.size[0] * 5 < wide as i32 || screen < 1080);
            }
        }
    }

    /// As big on a small screen as on any other, whatever the picture is drawn at.
    #[test]
    fn it_is_read_the_same_on_every_screen() {
        // How many points of the screen a letter takes.
        let seen = |high: u32, screen: u32| scale(high, screen) * screen as f32 / high as f32;
        assert!((seen(1080, 1080) - 1.0).abs() < 1e-3);
        for (high, screen) in [(800, 800), (1080, 800), (2160, 800)] {
            assert!((seen(high, screen) - 1.0).abs() < 1e-3);
        }
        // On a big one it grows with it.
        assert!((seen(2160, 2160) - 2.0).abs() < 1e-3 && (seen(1080, 2160) - 2.0).abs() < 1e-3);
    }

    #[test]
    fn the_scribe_leaves_what_it_writes() {
        let scribe = Scribe::default();
        assert!(scribe.done().is_none());
        drop(scribe);
    }
}
