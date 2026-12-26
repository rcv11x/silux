//! The teletype of the room of the tapes, that types what is being measured: how each room
//! went, in pictures a second, as the guard comes by. Here is what its paper says at every
//! moment; `case.frag` draws the letters, so nothing is worked out for it in a picture.
//!
//! What it says never changes how much there is to draw: every line is as long.

use crate::museum::ROOMS;

/// How many letters to a line, and how many lines are kept: the others are past the bar.
const WIDE: usize = 22;
const LINES: usize = 8;
/// Those of `case.frag`, in its order: a place in it is what a letter is told by.
const LETTERS: &str = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZÁ.-:,";
/// How many it types a second, and how long the paper takes to go up a line.
const PACE: f32 = 13.0;
const FEEDS: f32 = 0.22;
/// When each line is begun, in seconds of the round. The last ones, as the guard goes by.
const BEGINS: [f32; 6] = [2.0, 10.0, 38.0, 62.6, 64.9, 67.2];

/// How fast each room went, if it has been gone through and there is anything to time.
pub type Went = [Option<f32>; ROOMS.len()];

/// For what is compared picture by picture, that has to come out the same every time.
pub const ALWAYS: Went = [Some(120.0), Some(80.0), Some(110.0), None];

/// What the shader is told: the letters, four to a number, and how many lines have gone up.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Typed {
    pub letters: [[u32; 4]; 11],
    pub up: f32,
}

/// A room and how it went, with dots in between to fill the line; or that all is well, when
/// nothing is timed.
fn row(name: &str, fps: Option<f32>, timed: bool) -> String {
    let end = match (fps, timed) {
        (Some(fps), true) => format!("{:.0} FPS", fps.clamp(0.0, 9999.0)),
        (None, true) => "- FPS".to_owned(),
        _ => "EN ORDEN".to_owned(),
    };
    let dots = WIDE - name.chars().count() - end.chars().count() - 2;
    format!("{name} {} {end}", ".".repeat(dots))
}

fn lines(went: &Went) -> [String; 6] {
    let timed = went.iter().any(Option::is_some);
    [
        "SLX - RONDA DE NOCHE".to_owned(),
        row("MESA", went[0], timed),
        row("LAS VÁLVULAS", went[1], timed),
        row("LAS CINTAS", went[2], timed),
        "TODO EN ORDEN - ALL OK".to_owned(),
        "BUENAS NOCHES, GUARDIA".to_owned(),
    ]
}

/// When a room's figure is typed: from then on it is what it says, whatever comes after.
pub fn is_typed(room: usize, moment: f32) -> bool {
    BEGINS.get(room + 1).is_some_and(|begins| moment >= *begins)
}

pub fn typed(went: &Went, moment: f32) -> Typed {
    let mut found = Typed::default();
    let mut rows = [[0u8; WIDE]; LINES];
    let eased = |share: f32| {
        let share = share.clamp(0.0, 1.0);
        share * share * (3.0 - 2.0 * share)
    };
    for (n, (line, begins)) in lines(went).iter().zip(BEGINS).enumerate() {
        let gone = moment - begins;
        // First the paper goes up, and then it types.
        found.up += eased((gone + FEEDS) / FEEDS);
        let many = (gone * PACE).clamp(0.0, WIDE as f32) as usize;
        for (place, letter) in rows[n].iter_mut().zip(line.chars().take(many)) {
            let which = LETTERS.chars().position(|one| one == letter);
            *place = which.unwrap_or(0) as u8;
        }
    }
    let all = rows.as_flattened();
    for (n, letter) in all.iter().enumerate() {
        found.letters[n / 16][n % 16 / 4] |= u32::from(*letter) << (n % 4 * 8);
    }
    found
}

#[cfg(test)]
mod tests {
    use super::*;

    /// What there is in a line, out of what the shader is told.
    fn read(typed: &Typed, line: usize) -> String {
        (0..WIDE)
            .map(|k| {
                let n = line * WIDE + k;
                let which = typed.letters[n / 16][n % 16 / 4] >> (n % 4 * 8) & 0xff;
                LETTERS.chars().nth(which as usize).expect("a letter")
            })
            .collect()
    }

    #[test]
    fn it_types_how_each_room_went() {
        let typed = typed(&ALWAYS, 100.0);
        assert_eq!(read(&typed, 1), "MESA ......... 120 FPS");
        assert_eq!(read(&typed, 2), "LAS VÁLVULAS .. 80 FPS");
        assert_eq!(read(&typed, 3), "LAS CINTAS ... 110 FPS");
        assert_eq!(typed.up, 6.0);
        // With nothing timed there is no figure to give.
        let quiet = super::typed(&[None; ROOMS.len()], 100.0);
        assert_eq!(read(&quiet, 1), "MESA ........ EN ORDEN");
        assert_eq!(read(&quiet, 2), "LAS VÁLVULAS  EN ORDEN");
    }

    /// Every line fits, every letter can be typed, and all are as long.
    #[test]
    fn whatever_it_says_fits() {
        for fps in [
            None,
            Some(0.4),
            Some(9.6),
            Some(59.9),
            Some(1234.0),
            Some(1e9),
        ] {
            for went in [[fps; ROOMS.len()], ALWAYS] {
                for line in lines(&went) {
                    let many = line.chars().count();
                    assert!((20..=WIDE).contains(&many), "{line}: {many}");
                    assert!(line.chars().all(|one| LETTERS.contains(one)), "{line}");
                }
            }
        }
        assert_eq!(LETTERS.chars().count(), 42);
        // As many as the shader has.
        assert!(include_str!("../shaders/case.frag").contains("const uvec2 TYPES[42]"));
    }

    /// One letter after another, never two lines at once, and the same every time.
    #[test]
    fn it_types_a_letter_after_another() {
        let mut before = 0;
        for n in 0..112 * 30 {
            let now = typed(&ALWAYS, n as f32 / 30.0);
            assert_eq!(now, typed(&ALWAYS, n as f32 / 30.0));
            let many = (0..6)
                .map(|line| read(&now, line).trim_end().len())
                .sum::<usize>();
            assert!(many >= before && many <= before + 4, "{before} to {many}");
            before = many;
        }
        for two in BEGINS.windows(2) {
            assert!(two[1] - two[0] > WIDE as f32 / PACE + FEEDS);
        }
        assert!(!is_typed(2, 62.5) && is_typed(2, 62.7) && is_typed(0, 10.0));
    }
}
