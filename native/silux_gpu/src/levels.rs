//! How much is asked of the card: four levels, each with its size, its quality
//! and the most memory it may take, and one more with the size one chooses. What
//! is drawn is always as big as the level says, whatever the screen is: see
//! `canvas.rs`.

use ash::vk;

/// What rays do besides the torch's shadow and what shines, each by itself to find out what
/// it costs and how much it shows. In the order `traces` has in `frame.glsl`.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Traced {
    /// The torch's light that comes back off what it falls on is hidden by what is in its way.
    pub around: bool,
    /// The moon and the lamps that change have shadows as sharp as they are.
    pub lamps: bool,
    /// And what is reflected has them too.
    pub within: bool,
    /// What is duller than a mirror and brighter than a wall reflects what there is, and not
    /// what the mirrors were drawn from.
    pub duller: bool,
}

impl Traced {
    pub const NAMES: [&str; 4] = ["around", "lamps", "within", "duller"];
    pub const ALL: Self = Self {
        around: true,
        lamps: true,
        within: true,
        duller: true,
    };

    fn each(&mut self) -> [&mut bool; 4] {
        [
            &mut self.around,
            &mut self.lamps,
            &mut self.within,
            &mut self.duller,
        ]
    }

    /// The same without those, by their names with commas between.
    pub fn without(mut self, names: &str) -> Result<Self, String> {
        for name in names.split(',').filter(|name| !name.is_empty()) {
            let which = Self::NAMES.iter().position(|known| *known == name);
            let which = which.ok_or_else(|| format!("{name} is none of what rays do"))?;
            *self.each()[which] = false;
        }
        Ok(self)
    }

    /// A bit for each, from the first.
    pub fn bits(mut self) -> i32 {
        let all = self.each().into_iter().enumerate();
        all.map(|(n, on)| i32::from(*on) << n).sum()
    }
}

/// What a level changes of how things are drawn. The scene is the same in all.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Quality {
    /// How many places of each point are looked at, for its edges.
    pub samples: vk::SampleCountFlags,
    /// Points to a side of the shadow maps: the torch's and the moon's.
    pub shadow: u32,
    pub moon: u32,
    /// How many of the biggest sizes of each sheet are left out.
    pub drop: u32,
    /// Reflections and the torch's shadows, traced; and with them, what else.
    pub rays: bool,
    pub traced: Traced,
    /// What the floor reflects, with as many points as the picture and not a quarter.
    pub mirror: bool,
    /// What things are made of, seen from near: see `grain.glsl`. All the levels have it;
    /// without it one finds out what it costs.
    pub grain: bool,
    /// How many times a ray is followed: off a mirror that sees another, more than once.
    pub bounces: u32,
    /// The light the mirrors keep, with as many points as it is drawn with. No level has it:
    /// it is to find out what it would be like where there are no rays.
    pub finer: bool,
}

impl Quality {
    const FULL: Self = Self {
        samples: vk::SampleCountFlags::TYPE_4,
        shadow: 4096,
        // It is drawn once, so all it costs is what it takes up.
        moon: 8192,
        drop: 0,
        rays: false,
        traced: Traced::ALL,
        mirror: false,
        grain: true,
        bounces: 2,
        finer: false,
    };

    /// The same with what rays find by themselves. The torch's map is left with its light in
    /// the haze and on the film of a pane, where half as many points to a side are as good.
    const fn by_rays(self) -> Self {
        Self {
            rays: true,
            shadow: 2048,
            ..self
        }
    }

    /// How many points across the round is seen with, for what can't be told apart from it
    /// to be left out of the card's memory: only the lightest needs to. See `afar.rs`.
    pub fn coarser(&self, wide: u32) -> Option<u32> {
        (wide > 0).then_some(wide)
    }
}

impl Default for Quality {
    fn default() -> Self {
        Self::FULL
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Level {
    /// How it is asked for.
    pub name: &'static str,
    /// Nought by nought, the one that is chosen or the window's.
    pub size: (u32, u32),
    pub quality: Quality,
    /// The most of the card's memory it may take, in bytes.
    pub most: u64,
}

impl Level {
    /// Whether what it has taken of the card's memory is what it may; if not,
    /// what to say.
    pub fn fits(&self, taken: u64) -> Result<(), String> {
        let gib = |size: u64| size as f64 / GIB as f64;
        if taken <= self.most {
            return Ok(());
        }
        Err(format!(
            "{} takes {:.2} GiB of the card's memory, and it may take {:.2}",
            self.name,
            gib(taken),
            gib(self.most)
        ))
    }
}

const GIB: u64 = 1 << 30;

const LIGHT: Quality = Quality {
    samples: vk::SampleCountFlags::TYPE_2,
    shadow: 2048,
    moon: 2048,
    drop: 1,
    rays: false,
    traced: Traced::ALL,
    mirror: false,
    grain: true,
    bounces: 1,
    finer: false,
};

pub const LEVELS: [Level; 6] = [
    Level {
        name: "light",
        size: (1920, 1080),
        quality: LIGHT,
        most: GIB * 5 / 2,
    },
    Level {
        name: "normal",
        size: (2560, 1440),
        quality: Quality::FULL,
        most: GIB * 4,
    },
    Level {
        name: "normal-rays",
        size: (2560, 1440),
        quality: Quality::FULL.by_rays(),
        most: GIB * 7,
    },
    Level {
        name: "extreme",
        size: (3840, 2160),
        quality: Quality {
            // Its points are half as big, and each is joined with those of the pictures before
            // it: with four, what is thin dances as much, and a seventh of the time went there.
            samples: vk::SampleCountFlags::TYPE_2,
            bounces: 3,
            ..Quality::FULL.by_rays()
        },
        most: GIB * 11,
    },
    Level {
        name: "custom",
        size: (0, 0),
        quality: Quality::FULL,
        most: u64::MAX,
    },
    // As light as the first, and of any size: to find out what a small card can do.
    Level {
        name: "custom-light",
        size: (0, 0),
        quality: LIGHT,
        most: u64::MAX,
    },
];

/// The level with that name; `size` and `rays` only change those that are made to
/// measure: a figure of the others has to mean the same everywhere.
pub fn chosen(name: &str, size: Option<(u32, u32)>, rays: bool) -> Result<Level, String> {
    let names = || LEVELS.map(|level| level.name).join(", ");
    let mut found = *LEVELS
        .iter()
        .find(|level| level.name == name)
        .ok_or_else(|| format!("there is no level {name}: they are {}", names()))?;
    if name.starts_with("custom") {
        found.size = size.unwrap_or_default();
        if rays {
            found.quality = found.quality.by_rays();
        }
    } else if size.is_some_and(|size| size != found.size) || (rays && !found.quality.rays) {
        return Err(format!(
            "{name} has its own size and its own quality: --level custom takes others"
        ));
    }
    Ok(found)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_level_says_when_it_takes_more_than_it_may() {
        let [light, .., custom, _] = LEVELS;
        assert_eq!(light.fits(GIB * 5 / 2), Ok(()));
        let said = light.fits(GIB * 3).err().unwrap_or_default();
        assert!(said.contains("light takes 3.00 GiB") && said.contains("2.50"));
        assert_eq!(custom.fits(40 * GIB), Ok(()));
    }

    #[test]
    fn only_the_custom_one_can_be_changed() {
        let four_k = Some((3840, 2160));
        let made = chosen("custom", four_k, true).unwrap_or(LEVELS[0]);
        assert_eq!((made.size, made.quality.rays), ((3840, 2160), true));
        // A picture made to measure is as the level with rays shows it.
        assert_eq!(made.quality, LEVELS[2].quality);
        assert_eq!(
            chosen("custom", four_k, false).unwrap().quality,
            LEVELS[1].quality
        );
        let small = chosen("custom-light", Some((1280, 800)), false).unwrap_or(LEVELS[1]);
        assert_eq!((small.size, small.quality), ((1280, 800), LIGHT));
        assert_eq!(chosen("extreme", four_k, true), Ok(LEVELS[3]));
        assert!(chosen("light", four_k, false).is_err());
        assert!(chosen("normal", None, true).is_err());
        assert!(chosen("ultra", None, false).is_err());
    }

    /// Each of what rays do can be left out by itself, and only by its name.
    #[test]
    fn what_rays_do_can_be_left_out_one_by_one() {
        assert_eq!(Traced::ALL.bits(), 0b1111);
        for (n, name) in Traced::NAMES.iter().enumerate() {
            let left = Traced::ALL.without(name).unwrap_or_default();
            assert_eq!(left.bits(), 0b1111 & !(1 << n), "{name}");
        }
        assert_eq!(
            Traced::ALL.without("around,duller").map(Traced::bits),
            Ok(0b0110)
        );
        assert_eq!(Traced::ALL.without(""), Ok(Traced::ALL));
        assert!(Traced::ALL.without("fog").is_err());
    }
}
