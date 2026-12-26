//! What each key and each button of a controller asks for, and whether the mouse does
//! anything: that depends on what the window was opened for. A test is the same for
//! everybody, and nothing of what one touches gets to it; to see the museum, one stops the
//! guard's round by walking.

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
    /// The corner with the figures: less of it, more, or none.
    Figures,
    /// One of the keys to walk: ahead, back, to each side and in a hurry.
    Walk(usize),
    /// To go on tiptoe and lean over a case, while it is held.
    Stretch,
    /// To crouch, or to stand up again.
    Crouch,
    /// The torch, on or off.
    Torch,
    /// To read the card in front, or to come back from it.
    Read,
    /// To see the picture and nothing else; and to keep it.
    Hide,
    Photo,
    /// Which keys there are.
    Help,
    /// Back to the round.
    Round,
    /// That the steps move the head, or don't.
    Sways,
    /// One of the two places to look at the first case from.
    Stand(bool),
}

impl Asked {
    /// Whether it matters when it is let go, too.
    pub fn is_held(self) -> bool {
        matches!(self, Self::Walk(_) | Self::Stretch)
    }
}

/// What that key asks for, if it does for anything: `is`, what is written on it, and
/// `there`, where it is, that is what matters to walk whatever the keyboard says.
pub fn key(mode: Mode, is: &Key<&str>, there: PhysicalKey) -> Option<Asked> {
    match is {
        Key::Named(NamedKey::Escape) => return Some(Asked::Leave),
        Key::Named(NamedKey::F3) => return Some(Asked::Figures),
        _ if mode == Mode::Test => return None,
        Key::Named(NamedKey::F1) => return Some(Asked::Help),
        Key::Named(NamedKey::Space) => return Some(Asked::Round),
        _ => {}
    }
    // Where it is goes first: what walks on one keyboard is a letter on another.
    if let PhysicalKey::Code(code) = there {
        match code {
            KeyCode::KeyW | KeyCode::ArrowUp => return Some(Asked::Walk(0)),
            KeyCode::KeyS | KeyCode::ArrowDown => return Some(Asked::Walk(1)),
            KeyCode::KeyA | KeyCode::ArrowLeft => return Some(Asked::Walk(2)),
            KeyCode::KeyD | KeyCode::ArrowRight => return Some(Asked::Walk(3)),
            KeyCode::ShiftLeft | KeyCode::ShiftRight => return Some(Asked::Walk(4)),
            KeyCode::KeyQ => return Some(Asked::Stretch),
            _ => {}
        }
    }
    let Key::Character(letter) = is else {
        return None;
    };
    Some(match *letter {
        "c" | "C" => Asked::Crouch,
        "f" | "F" => Asked::Torch,
        "e" | "E" => Asked::Read,
        "h" | "H" => Asked::Hide,
        "p" | "P" => Asked::Photo,
        "b" | "B" => Asked::Sways,
        "1" | "2" => Asked::Stand(*letter == "2"),
        _ => return None,
    })
}

/// Whether the mouse does anything: to look round, to turn or to get nearer.
pub fn mouse(mode: Mode) -> bool {
    mode == Mode::Visit
}

/// The buttons of a controller, by where they are and not by the letter each maker gives
/// them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Button {
    South,
    East,
    North,
    West,
    LeftBumper,
    RightBumper,
    Select,
    Start,
    LeftStick,
    RightStick,
    Up,
    Down,
}

/// The same as `key`, for a controller. Its sticks and its trigger are `pad.rs`'s, and a
/// test doesn't ask them anything.
pub fn button(mode: Mode, which: Button) -> Option<Asked> {
    if mode == Mode::Test && which != Button::Select {
        return None;
    }
    Some(match which {
        Button::Select => Asked::Figures,
        Button::South => Asked::Read,
        Button::East => Asked::Crouch,
        Button::North | Button::West => Asked::Torch,
        Button::LeftBumper => Asked::Stretch,
        Button::RightBumper | Button::LeftStick => Asked::Walk(4),
        Button::Start => Asked::Help,
        Button::RightStick => Asked::Round,
        Button::Up => Asked::Photo,
        Button::Down => Asked::Hide,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Every key one may touch by chance or to see what happens, and what is on it.
    const ALL: [(Key<&str>, KeyCode); 28] = [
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
        (Key::Character("c"), KeyCode::KeyC),
        (Key::Character("f"), KeyCode::KeyF),
        (Key::Character("h"), KeyCode::KeyH),
        (Key::Character("p"), KeyCode::KeyP),
        (Key::Character("q"), KeyCode::KeyQ),
        (Key::Character("x"), KeyCode::KeyX),
    ];

    const BUTTONS: [Button; 12] = [
        Button::South,
        Button::East,
        Button::North,
        Button::West,
        Button::LeftBumper,
        Button::RightBumper,
        Button::Select,
        Button::Start,
        Button::LeftStick,
        Button::RightStick,
        Button::Up,
        Button::Down,
    ];

    fn of(mode: Mode, (is, there): &(Key<&str>, KeyCode)) -> Option<Asked> {
        key(mode, is, PhysicalKey::Code(*there))
    }

    /// In a test nobody walks, looks round, gets nearer, puts the torch out nor reads: it
    /// can only be left, and its figures seen.
    #[test]
    fn a_test_only_listens_to_two_keys() {
        for each in &ALL {
            assert_eq!(of(Mode::Test, each), None, "{each:?}");
        }
        assert!(!mouse(Mode::Test));
        for which in BUTTONS {
            let figures = (which == Button::Select).then_some(Asked::Figures);
            assert_eq!(button(Mode::Test, which), figures, "{which:?}");
        }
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
        let others = [
            (13, Asked::Round),
            (16, Asked::Help),
            (18, Asked::Sways),
            (19, Asked::Stand(false)),
            (21, Asked::Read),
            (22, Asked::Crouch),
            (23, Asked::Torch),
            (24, Asked::Hide),
            (25, Asked::Photo),
            (26, Asked::Stretch),
        ];
        for (n, what) in others {
            assert_eq!(asks(n), Some(what), "{:?}", ALL[n]);
        }
        assert_eq!((asks(14), asks(27)), (None, None));
        assert!(mouse(Mode::Visit));
    }

    /// A controller can do all that matters, and what is held on a key is held on it.
    #[test]
    fn a_controller_does_the_same() {
        let all = BUTTONS.map(|which| button(Mode::Visit, which));
        for what in [
            Asked::Read,
            Asked::Crouch,
            Asked::Stretch,
            Asked::Torch,
            Asked::Walk(4),
            Asked::Help,
            Asked::Photo,
            Asked::Hide,
            Asked::Figures,
            Asked::Round,
        ] {
            assert!(all.contains(&Some(what)), "{what:?}");
        }
        // Nobody leaves by chance.
        assert!(!all.contains(&Some(Asked::Leave)));
        let held = [Asked::Walk(4), Asked::Stretch, Asked::Read].map(Asked::is_held);
        assert_eq!(held, [true, true, false]);
    }
}
