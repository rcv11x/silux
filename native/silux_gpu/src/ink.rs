//! What is written over the picture: a page of points, and a pen that fills shapes
//! and letters on it with clean edges. All of it on the processor, and only when
//! something changes: `board.rs` takes it to the card.

use std::collections::HashMap;
use std::sync::LazyLock;

/// Red, green, blue and how much it covers, as a screen has them.
pub type Ink = [f32; 4];
pub type At = [f32; 2];
/// The corners of something closed, or the way of a line.
pub type Line = Vec<At>;

/// What `tools/museum/letters.py` writes.
const LETTERS: &[u8] = include_bytes!("../letters/letters.bin");
const MAGIC: &[u8] = b"SILUX INK 1\0";

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Face {
    Plain = 0,
    Bold = 1,
    Typed = 2,
    TypedBold = 3,
}

struct Letter {
    /// How far the next one is, and its contours, for a letter one high.
    next: f32,
    contours: Vec<Vec<(At, bool)>>,
}

static FACES: LazyLock<Vec<HashMap<char, Letter>>> =
    LazyLock::new(|| read(LETTERS).unwrap_or_default());

fn read(mut raw: &[u8]) -> Option<Vec<HashMap<char, Letter>>> {
    fn some<const N: usize>(raw: &mut &[u8]) -> Option<[u8; N]> {
        let (first, rest) = raw.split_first_chunk::<N>()?;
        *raw = rest;
        Some(*first)
    }
    let number = |raw: &mut &[u8]| Some(u16::from_le_bytes(some(raw)?));
    if some::<{ MAGIC.len() }>(&mut raw)? != *MAGIC {
        return None;
    }
    let (faces, letters) = (number(&mut raw)?, number(&mut raw)?);
    let mut found = Vec::new();
    for _ in 0..faces {
        let unit = f32::from(number(&mut raw)?);
        let mut face = HashMap::new();
        for _ in 0..letters {
            let which = char::from_u32(u32::from_le_bytes(some(&mut raw)?))?;
            let next = f32::from(number(&mut raw)?) / unit;
            let mut contours = Vec::new();
            for _ in 0..number(&mut raw)? {
                let mut contour = Vec::new();
                for _ in 0..number(&mut raw)? {
                    let [a, b, c, d, on] = some::<5>(&mut raw)?;
                    let (x, y) = (i16::from_le_bytes([a, b]), i16::from_le_bytes([c, d]));
                    contour.push(([f32::from(x) / unit, f32::from(y) / unit], on != 0));
                }
                contours.push(contour);
            }
            face.insert(which, Letter { next, contours });
        }
        found.push(face);
    }
    raw.is_empty().then_some(found)
}

fn between(a: At, b: At, share: f32) -> At {
    [a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share]
}

/// A contour with its curves cut into straight pieces: what isn't on the line pulls
/// it, and between two of those there is one that is.
fn straight(contour: &[(At, bool)], place: impl Fn(At) -> At, pieces: usize) -> Line {
    let many = contour.len();
    let Some(start) = contour.iter().position(|(_, on)| *on) else {
        return Vec::new();
    };
    let point = |k: usize| contour[(start + k) % many];
    let mut line = vec![place(point(0).0)];
    let mut from = point(0).0;
    for k in 1..=many {
        let (at, on) = point(k);
        if on {
            if point(k - 1).1 {
                line.push(place(at));
            }
            from = at;
            continue;
        }
        let (next, next_on) = point(k + 1);
        let to = if next_on {
            next
        } else {
            between(at, next, 0.5)
        };
        for piece in 1..=pieces {
            let share = piece as f32 / pieces as f32;
            let (a, b) = (between(from, at, share), between(at, to, share));
            line.push(place(between(a, b, share)));
        }
        from = to;
    }
    line
}

/// How wide it is, written that big.
pub fn width(face: Face, size: f32, body: &str) -> f32 {
    let Some(face) = FACES.get(face as usize) else {
        return 0.0;
    };
    let each = body.chars().filter_map(|c| face.get(&c));
    each.map(|letter| letter.next * size).sum()
}

#[derive(Clone)]
pub struct Page {
    pub wide: usize,
    pub high: usize,
    /// What covers is already in each colour, as blending wants it.
    points: Vec<[u8; 4]>,
}

impl Page {
    pub fn new(wide: usize, high: usize) -> Self {
        Self {
            wide,
            high,
            points: vec![[0; 4]; wide * high],
        }
    }

    /// One that already has something painted, as many points as it says.
    pub fn over_that(wide: usize, high: usize, mut points: Vec<[u8; 4]>) -> Self {
        points.resize(wide * high, [0, 0, 0, 255]);
        Self { wide, high, points }
    }

    pub fn bytes(&self) -> &[u8] {
        bytemuck::cast_slice(&self.points)
    }

    fn over(&mut self, n: usize, ink: Ink, cover: f32) {
        let Some(point) = self.points.get_mut(n) else {
            return;
        };
        let much = (ink[3] * cover).clamp(0.0, 1.0);
        for (k, under) in point.iter_mut().enumerate() {
            let own = if k < 3 { ink[k] * much } else { much };
            let found = f32::from(*under) / 255.0 * (1.0 - much) + own;
            *under = (found * 255.0 + 0.5).clamp(0.0, 255.0) as u8;
        }
    }

    /// Fills what is inside of these, all together: a contour that goes the other
    /// way round is a hole.
    pub fn fill(&mut self, lines: &[Line], ink: Ink) {
        self.fill_by(lines, |_, _| ink);
    }

    /// The same, with an ink for each place.
    pub fn fill_by(&mut self, lines: &[Line], ink: impl Fn(f32, f32) -> Ink) {
        let (mut low, mut high) = ([f32::INFINITY; 2], [f32::NEG_INFINITY; 2]);
        for at in lines.iter().flatten() {
            for k in 0..2 {
                (low[k], high[k]) = (low[k].min(at[k]), high[k].max(at[k]));
            }
        }
        let edge = |value: f32, most: usize| value.clamp(0.0, most as f32) as usize;
        let (left, top) = (
            edge(low[0].floor(), self.wide),
            edge(low[1].floor(), self.high),
        );
        let (right, end) = (
            edge(high[0].ceil(), self.wide),
            edge(high[1].ceil(), self.high),
        );
        if left >= right || top >= end {
            return;
        }
        let (wide, tall) = (right - left, end - top);
        // How much more each point is covered than the one on its left. One more to
        // each row, for what falls out of it.
        let mut more = vec![0f32; (wide + 1) * tall];
        for line in lines {
            for (n, from) in line.iter().enumerate() {
                let to = line[(n + 1) % line.len()];
                let own = |at: At| [at[0] - left as f32, at[1] - top as f32];
                side(&mut more, (wide, tall), own(*from), own(to));
            }
        }
        for y in 0..tall {
            let mut covered = 0.0;
            for x in 0..wide {
                covered += more[y * (wide + 1) + x];
                let much = covered.abs().min(1.0);
                if much > 0.002 {
                    let at = (left + x, top + y);
                    let ink = ink(at.0 as f32 + 0.5, at.1 as f32 + 0.5);
                    self.over(at.1 * self.wide + at.0, ink, much);
                }
            }
        }
    }

    /// A line, so wide, with round ends and corners.
    pub fn stroke(&mut self, line: &[At], wide: f32, ink: Ink) {
        let half = wide / 2.0;
        let mut all = Vec::new();
        for pair in line.windows(2) {
            let [a, b] = [pair[0], pair[1]];
            let (x, y) = (b[0] - a[0], b[1] - a[1]);
            let long = x.hypot(y);
            if long < 1e-4 {
                continue;
            }
            let (x, y) = (-y / long * half, x / long * half);
            all.push(vec![
                [a[0] + x, a[1] + y],
                [a[0] - x, a[1] - y],
                [b[0] - x, b[1] - y],
                [b[0] + x, b[1] + y],
            ]);
        }
        if half > 0.6 {
            all.extend(line.iter().map(|at| round(*at, half)));
        }
        self.fill(&all, ink);
    }

    /// A box with round corners, from its top left one.
    pub fn plate(&mut self, at: At, size: At, corner: f32, ink: Ink) {
        self.fill(&[rounded(at, size, corner)], ink);
    }

    /// Writes it from there, standing on that height, and says where it ends.
    pub fn write(&mut self, (face, size): (Face, f32), at: At, body: &str, ink: Ink) -> f32 {
        let Some(letters) = FACES.get(face as usize) else {
            return at[0];
        };
        let pieces = if size > 40.0 { 8 } else { 4 };
        let mut x = at[0];
        for letter in body.chars().filter_map(|c| letters.get(&c)) {
            let place = |p: At| [x + p[0] * size, at[1] - p[1] * size];
            let lines: Vec<_> = letter
                .contours
                .iter()
                .map(|contour| straight(contour, place, pieces))
                .collect();
            self.fill(&lines, ink);
            x += letter.next * size;
        }
        x
    }

    /// The same, ending there; and with its middle there.
    pub fn write_to(&mut self, how: (Face, f32), at: At, body: &str, ink: Ink) {
        self.write(how, [at[0] - width(how.0, how.1, body), at[1]], body, ink);
    }

    pub fn write_round(&mut self, how: (Face, f32), at: At, body: &str, ink: Ink) {
        let half = width(how.0, how.1, body) / 2.0;
        self.write(how, [at[0] - half, at[1]], body, ink);
    }

    /// Darkens a little what is behind all that is written in that part, for it to be read
    /// over anything: nothing with an edge, only less light round the letters. `soft`, how
    /// far it gets.
    pub fn shade(&mut self, [left, top]: [usize; 2], [wide, high]: [usize; 2], soft: f32) {
        let (wide, high) = (
            wide.min(self.wide.saturating_sub(left)),
            high.min(self.high.saturating_sub(top)),
        );
        if wide == 0 || high == 0 {
            return;
        }
        let at = |n: usize| (top + n / wide) * self.wide + left + n % wide;
        let own: Vec<f32> = (0..wide * high)
            .map(|n| f32::from(self.points[at(n)][3]) / 255.0)
            .collect();
        // One close to the letters and another further and fainter.
        let near = blurred(&own, wide, (soft * 0.5).ceil() as usize);
        let far = blurred(&own, wide, soft.ceil() as usize);
        // A letter is mostly air: a stroke of it, spread, hardly weighs anything, and has to
        // be read over a white wall as well. The more there is, the less more of it adds.
        let grown = |much: f32, by: f32| 1.0 - (-by * much).exp();
        for n in 0..wide * high {
            let (near, far) = (grown(near[n], 11.0), grown(far[n], 3.5));
            let much = 1.0 - (1.0 - 0.82 * near) * (1.0 - 0.60 * far);
            let covers = own[n] + much * (1.0 - own[n]);
            let point = (top + n / wide) * self.wide + left + n % wide;
            self.points[point][3] = (covers * 255.0 + 0.5) as u8;
        }
    }

    #[cfg(test)]
    pub fn point(&self, x: usize, y: usize) -> [u8; 4] {
        self.points[y * self.wide + x]
    }
}

/// Each number, mixed with those `reach` places round it, three times each way: as good as
/// a bell. Out of it there is nothing.
fn blurred(own: &[f32], wide: usize, reach: usize) -> Vec<f32> {
    let high = own.len() / wide.max(1);
    let mut now = own.to_vec();
    let share = 1.0 / (2 * reach + 1) as f32;
    // A third of it each time.
    let line = |now: &mut Vec<f32>, start: usize, step: usize, many: usize| {
        let old: Vec<f32> = (0..many).map(|k| now[start + k * step]).collect();
        let mut sum: f32 = old.iter().take(reach).sum();
        for k in 0..many {
            sum += old.get(k + reach).copied().unwrap_or(0.0);
            now[start + k * step] = sum.max(0.0) * share;
            sum -= if k >= reach { old[k - reach] } else { 0.0 };
        }
    };
    for _ in 0..3 {
        for y in 0..high {
            line(&mut now, y * wide, 1, wide);
        }
        for x in 0..wide {
            line(&mut now, x, wide, high);
        }
    }
    now
}

/// Something round, going the same way as what `stroke` makes.
pub fn round(at: At, far: f32) -> Line {
    let many = (far * 3.0).clamp(10.0, 48.0) as usize;
    (0..many)
        .map(|k| {
            let angle = std::f32::consts::TAU * k as f32 / many as f32;
            [at[0] + far * angle.cos(), at[1] + far * angle.sin()]
        })
        .collect()
}

pub fn rounded(at: At, size: At, corner: f32) -> Line {
    let corner = corner.min(size[0] / 2.0).min(size[1] / 2.0).max(0.0);
    if corner < 0.5 {
        let (right, end) = (at[0] + size[0], at[1] + size[1]);
        return vec![at, [right, at[1]], [right, end], [at[0], end]];
    }
    let middles = [
        ([at[0] + size[0] - corner, at[1] + corner], -1.0),
        ([at[0] + size[0] - corner, at[1] + size[1] - corner], 0.0),
        ([at[0] + corner, at[1] + size[1] - corner], 1.0),
        ([at[0] + corner, at[1] + corner], 2.0),
    ];
    const PIECES: usize = 8;
    let quarter = std::f32::consts::FRAC_PI_2;
    middles
        .iter()
        .flat_map(|(middle, first)| {
            (0..=PIECES).map(move |k| {
                let angle = (first + k as f32 / PIECES as f32) * quarter;
                [
                    middle[0] + corner * angle.cos(),
                    middle[1] + corner * angle.sin(),
                ]
            })
        })
        .collect()
}

/// Adds one side of a shape: in each row it goes through, how much of the point it
/// is in is on its right, and all of the ones after it.
fn side(more: &mut [f32], (wide, tall): (usize, usize), from: At, to: At) {
    let down = to[1] > from[1];
    let (a, b) = if down { (from, to) } else { (to, from) };
    if b[1] - a[1] < 1e-6 {
        return;
    }
    let way = if down { 1.0 } else { -1.0 };
    let slope = (b[0] - a[0]) / (b[1] - a[1]);
    let most = wide as f32;
    let mut add = |row: usize, x0: f32, x1: f32, much: f32| {
        // Out of the page on the left it covers all of the row; on the right, nothing.
        let (x0, x1) = (x0.clamp(0.0, most), x1.clamp(0.0, most));
        let cell = (x0.min(x1).floor() as usize).min(wide);
        let part = ((x0 + x1) / 2.0 - cell as f32).clamp(0.0, 1.0);
        let start = row * (wide + 1);
        more[start + cell] += much * (1.0 - part);
        if cell < wide {
            more[start + cell + 1] += much * part;
        }
    };
    let first = a[1].max(0.0) as usize;
    for row in first..tall.min(b[1].ceil().max(0.0) as usize) {
        let (y0, y1) = (a[1].max(row as f32), b[1].min(row as f32 + 1.0));
        let at = |y: f32| a[0] + (y - a[1]) * slope;
        let (x0, x1) = (at(y0), at(y1));
        let (low, high) = (x0.min(x1), x0.max(x1));
        let all = way * (y1 - y0);
        if high - low < 1e-6 || high <= 0.0 || low >= most {
            add(row, x0, x1, all);
            continue;
        }
        // From one point to the next, each with its share of the way.
        let mut x = low;
        while x < high {
            let next = (x.floor() + 1.0).min(high);
            add(row, x, next, all * (next - x) / (high - low));
            x = next;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const WHITE: Ink = [1.0; 4];

    #[test]
    fn a_box_covers_what_it_covers() {
        let mut page = Page::new(8, 6);
        page.plate([1.5, 1.0], [3.0, 2.25], 0.0, WHITE);
        let much = |x, y| page.point(x, y)[3];
        assert_eq!(
            [much(0, 1), much(2, 1), much(3, 2), much(6, 2)],
            [0, 255, 255, 0]
        );
        assert!(much(1, 1).abs_diff(128) <= 1 && much(4, 1).abs_diff(128) <= 1);
        assert!(much(2, 3).abs_diff(64) <= 1);
    }

    /// Out of the page on every side, and slanted: nothing is written where it isn't.
    #[test]
    fn what_does_not_fit_is_cut() {
        let mut page = Page::new(10, 10);
        page.fill(
            &[vec![
                [-20.0, -20.0],
                [30.0, -20.0],
                [30.0, 30.0],
                [-20.0, 30.0],
            ]],
            WHITE,
        );
        assert!((0..100).all(|n| page.point(n % 10, n / 10)[3] == 255));
        let mut page = Page::new(10, 10);
        page.fill(&[vec![[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]]], WHITE);
        let all: u32 = (0..100)
            .map(|n| u32::from(page.point(n % 10, n / 10)[3]))
            .sum();
        assert!((all as f32 / 255.0 - 50.0).abs() < 0.5);
    }

    #[test]
    fn a_letter_has_its_hole_and_its_width() {
        let mut page = Page::new(60, 60);
        let end = page.write((Face::Bold, 60.0), [5.0, 50.0], "O", WHITE);
        assert!((end - 5.0 - width(Face::Bold, 60.0, "O")).abs() < 1e-3);
        let middle = (5.0 + (end - 5.0) / 2.0) as usize;
        assert_eq!(page.point(middle, 28)[3], 0);
        assert!((5..middle).any(|x| page.point(x, 28)[3] == 255));
        // The figures of the typed one are all as wide, for them not to dance.
        let each = "0123456789 "
            .chars()
            .map(|c| width(Face::Typed, 10.0, &c.to_string()));
        let each: Vec<_> = each.collect();
        assert!(each.iter().all(|wide| *wide == each[0] && *wide > 0.0));
    }

    /// Every letter of what is said in either language is there.
    #[test]
    fn no_letter_is_missing() {
        for which in FACES.iter() {
            for letter in "áéíóúüñÁÉÍÓÚÜÑ¿¡·—°×%/().,:-+".chars() {
                assert!(which.contains_key(&letter), "«{letter}» is missing");
            }
        }
        assert_eq!(FACES.len(), 4);
    }

    /// The shade has no edge, doesn't touch the colours, and there is none far from the ink
    /// nor out of its part.
    #[test]
    fn the_shade_is_soft_and_only_round_the_letters() {
        let mut page = Page::new(120, 60);
        page.plate([50.0, 25.0], [8.0, 8.0], 0.0, WHITE);
        page.plate([112.0, 2.0], [4.0, 4.0], 0.0, WHITE);
        page.shade([0, 0], [100, 60], 6.0);
        let much = |x: usize| page.point(x, 29)[3];
        assert_eq!(page.point(53, 28), [255; 4]);
        assert!(much(60) > 25 && much(60) < 200, "{}", much(60));
        assert_eq!((much(5), page.point(108, 4)[3]), (0, 0));
        for x in 59..90 {
            assert!(much(x + 1) <= much(x) && much(x) - much(x + 1) < 40, "{x}");
        }
        assert_eq!(page.point(61, 29)[..3], [0; 3]);
        // On its very edge, too.
        Page::new(10, 10).shade([8, 8], [50, 50], 9.0);
        Page::new(10, 10).shade([20, 20], [5, 5], 9.0);
    }

    /// A line over itself is as dark as one.
    #[test]
    fn a_line_does_not_get_darker_where_it_turns() {
        let mut page = Page::new(40, 40);
        page.stroke(
            &[[5.0, 20.0], [30.0, 20.0], [8.0, 22.0]],
            6.0,
            [1.0, 1.0, 1.0, 0.5],
        );
        let most = (0..1600).map(|n| page.point(n % 40, n / 40)[3]).max();
        assert!(most.is_some_and(|most| most.abs_diff(128) <= 1));
        // Nor is there a hole where one piece meets the next, or its round end.
        assert!([(6, 20), (28, 20), (31, 20)]
            .iter()
            .all(|(x, y)| page.point(*x, *y)[3] > 120));
    }
}
