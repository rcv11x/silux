//! What each key asks for, and whether the mouse does anything: that depends on what the
//! window was opened for. A test is the same for everybody, and nothing of what one touches
//! gets to it; to see the museum, one stops the guard's round by walking.

use winit::keyboard::{Key, KeyCode, NamedKey, PhysicalKey};

/// What the window is open for.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    /// The round, timed: a fixed way, and the same light and the same pictures every time.
    Test,
    /// The round with nothing to time, until one walks: from then on, wherever one wants.
    Visit,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Asked {
    /// To leave. A test that isn't over is cancelled, and nothing of it is kept.
    Leave,
    /// The corner with the figures: more of it, less, or none.
    Figures,
    /// One of the keys to walk: ahead, back, to each side and in a hurry.
    Walk(usize),
    /// Back to the round.
    Round,
    /// That the steps move the head, or don't.
    Sways,
    /// One of the two places to look at the first case from.
    Stand(bool),
}

/// What that key asks for, if it does for anything: `is`, what is written on it, and
/// `there`, where it is, that is what matters to walk whatever the keyboard says.
pub fn key(mode: Mode, is: &Key<&str>, there: PhysicalKey) -> Option<Asked> {
    match is {
        Key::Named(NamedKey::Escape) => return Some(Asked::Leave),
        Key::Named(NamedKey::F3) => return Some(Asked::Figures),
        _ if mode == Mode::Test => return None,
        Key::Named(NamedKey::Space) => return Some(Asked::Round),
        Key::Character("b" | "B") => return Some(Asked::Sways),
        Key::Character(which @ ("1" | "2")) => return Some(Asked::Stand(*which == "2")),
        _ => {}
    }
    let PhysicalKey::Code(code) = there else {
        return None;
    };
    let which = match code {
        KeyCode::KeyW | KeyCode::ArrowUp => 0,
        KeyCode::KeyS | KeyCode::ArrowDown => 1,
        KeyCode::KeyA | KeyCode::ArrowLeft => 2,
        KeyCode::KeyD | KeyCode::ArrowRight => 3,
        KeyCode::ShiftLeft | KeyCode::ShiftRight => 4,
        _ => return None,
    };
    Some(Asked::Walk(which))
}

/// Whether the mouse does anything: to look round, to turn or to get nearer.
pub fn mouse(mode: Mode) -> bool {
    mode == Mode::Visit
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Every key one may touch by chance or to see what happens, and what is on it.
    const ALL: [(Key<&str>, KeyCode); 22] = [
        (Key::Character("w"), KeyCode::KeyW),
        (Key::Character("a"), KeyCode::KeyA),
        (Key::Character("s"), KeyCode::KeyS),
        (Key::Character("d"), KeyCode::KeyD),
        (Key::Character("W"), KeyCode::KeyW),
        // The same places on a French keyboard.
        (Key::Character("z"), KeyCode::KeyW),
        (Key::Character("q"), KeyCode::KeyA),
        (Key::Named(NamedKey::ArrowUp), KeyCode::ArrowUp),
        (Key::Named(NamedKey::ArrowDown), KeyCode::ArrowDown),
        (Key::Named(NamedKey::ArrowLeft), KeyCode::ArrowLeft),
        (Key::Named(NamedKey::ArrowRight), KeyCode::ArrowRight),
        (Key::Named(NamedKey::Shift), KeyCode::ShiftLeft),
        (Key::Named(NamedKey::Shift), KeyCode::ShiftRight),
        (Key::Named(NamedKey::Space), KeyCode::Space),
        (Key::Named(NamedKey::Enter), KeyCode::Enter),
        (Key::Named(NamedKey::Tab), KeyCode::Tab),
        (Key::Named(NamedKey::F1), KeyCode::F1),
        (Key::Named(NamedKey::F11), KeyCode::F11),
        (Key::Character("b"), KeyCode::KeyB),
        (Key::Character("1"), KeyCode::Digit1),
        (Key::Character("2"), KeyCode::Digit2),
        (Key::Character("e"), KeyCode::KeyE),
    ];

    fn of(mode: Mode, (is, there): &(Key<&str>, KeyCode)) -> Option<Asked> {
        key(mode, is, PhysicalKey::Code(*there))
    }

    /// In a test nobody walks nor looks round: it can only be left, and its figures seen.
    #[test]
    fn a_test_only_listens_to_two_keys() {
        for each in &ALL {
            assert_eq!(of(Mode::Test, each), None, "{each:?}");
        }
        assert!(!mouse(Mode::Test));
        for mode in [Mode::Test, Mode::Visit] {
            let escape = (Key::Named(NamedKey::Escape), KeyCode::Escape);
            assert_eq!(of(mode, &escape), Some(Asked::Leave));
            assert_eq!(
                of(mode, &(Key::Named(NamedKey::F3), KeyCode::F3)),
                Some(Asked::Figures)
            );
        }
    }

    /// And to see it, any of the four takes one off the round, wherever they are written.
    #[test]
    fn a_visit_goes_where_one_wants() {
        let asks = |n: usize| of(Mode::Visit, &ALL[n]);
        for (n, which) in [
            (0, 0),
            (1, 2),
            (2, 1),
            (3, 3),
            (4, 0),
            (5, 0),
            (6, 2),
            (7, 0),
            (11, 4),
        ] {
            assert_eq!(asks(n), Some(Asked::Walk(which)), "{:?}", ALL[n]);
        }
        assert_eq!(asks(13), Some(Asked::Round));
        assert_eq!(
            (asks(18), asks(19)),
            (Some(Asked::Sways), Some(Asked::Stand(false)))
        );
        assert_eq!((asks(14), asks(21)), (None, None));
        assert!(mouse(Mode::Visit));
    }
}
