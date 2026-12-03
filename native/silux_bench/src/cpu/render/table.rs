//! What every unit has to give, and what it counts for.
//!
//! A table is eight bytes of name, the passes and the tiles as two
//! little-endian words of four bytes, and then twelve bytes for every unit,
//! one pass after another: its fingerprint, eight, and its weight, four.
//! `cpu_proto table` makes it, and checks the one built in.
//!
//! The one built in is of the benchmark's scene. Every result carries its
//! key, which is of the file's contents: whatever changes the picture, the
//! work counted or what the work weighs gives another key.

use super::film::Layout;
use super::scene::emblem::{emblem, LOOKS};
use super::scene::Scene;
use crate::common::error::Result;
use crate::common::hash::Fingerprint;

const NAME: &[u8; 8] = b"SILUXTB1";
const BUILT_IN: &[u8] = include_bytes!("table.bin");
/// A unit's bytes: its fingerprint and its weight.
const UNIT: usize = 12;
/// The detail of the scene the table was made with, and the picture's
/// layout.
pub const DETAIL: u32 = 2;
pub const LAYOUT: Layout = Layout::FULL;

/// The scene the built-in table is of.
pub fn scene() -> Result<Scene> {
    let [look] = &LOOKS;
    emblem(look, DETAIL)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Table<'a> {
    passes: u32,
    tiles: u32,
    units: &'a [u8],
}

impl<'a> Table<'a> {
    /// Read a table. `None` if it isn't one, or isn't whole.
    pub fn read(bytes: &'a [u8]) -> Option<Table<'a>> {
        let (name, rest) = bytes.split_first_chunk::<8>()?;
        let (passes, rest) = rest.split_first_chunk::<4>()?;
        let (tiles, units) = rest.split_first_chunk::<4>()?;
        let (passes, tiles) = (u32::from_le_bytes(*passes), u32::from_le_bytes(*tiles));
        let count = u64::from(passes) * u64::from(tiles);
        let whole = units.len() as u64 == count * UNIT as u64;
        (name == NAME && count > 0 && whole).then_some(Table {
            passes,
            tiles,
            units,
        })
    }

    pub fn passes(&self) -> u32 {
        self.passes
    }

    pub fn tiles(&self) -> u32 {
        self.tiles
    }

    /// The bytes of the unit at `index`: `pass * tiles + tile`.
    fn unit(&self, index: u64) -> Option<&'a [u8]> {
        let at = usize::try_from(index).ok()?.checked_mul(UNIT)?;
        self.units.get(at..at.checked_add(UNIT)?)
    }

    pub fn fingerprint(&self, index: u64) -> Option<u64> {
        let print = self.unit(index)?.first_chunk::<8>()?;
        Some(u64::from_le_bytes(*print))
    }

    /// What the unit counts for: its work as one number.
    pub fn weight(&self, index: u64) -> Option<u64> {
        let weight = self.unit(index)?.last_chunk::<4>()?;
        Some(u64::from(u32::from_le_bytes(*weight)))
    }
}

/// The table the module is built with.
pub fn built_in() -> Option<Table<'static>> {
    Table::read(BUILT_IN)
}

/// What a result says it was checked against: eight digits of the built-in
/// table's hash.
pub fn key() -> String {
    key_of(BUILT_IN)
}

fn key_of(bytes: &[u8]) -> String {
    let mut hash = Fingerprint::default();
    // Its length first: the last word may be padded.
    hash.word(bytes.len() as u64);
    for chunk in bytes.chunks(8) {
        let mut word = [0u8; 8];
        for (to, from) in word.iter_mut().zip(chunk) {
            *to = *from;
        }
        hash.word(u64::from_le_bytes(word));
    }
    format!("{:08x}", hash.finish() >> 32)
}

/// A table's bytes, from the fingerprint and the weight of every unit of
/// `passes` passes of `tiles` tiles, in the table's order.
pub fn write(passes: u32, tiles: u32, units: impl IntoIterator<Item = (u64, u32)>) -> Vec<u8> {
    let mut bytes = NAME.to_vec();
    bytes.extend(passes.to_le_bytes());
    bytes.extend(tiles.to_le_bytes());
    for (print, weight) in units {
        bytes.extend(print.to_le_bytes());
        bytes.extend(weight.to_le_bytes());
    }
    bytes
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cpu::render::film::{fingerprint, render_unit, Unit};
    use crate::cpu::render::trace::Scratch;
    use crate::cpu::render::Kernel;

    /// Units from the first passes, which are short, some of whole passes
    /// and one of the last, with every tier this processor runs: the table
    /// was made on another day, perhaps by another machine.
    #[test]
    fn the_built_in_table_has_what_every_tier_renders_here() {
        let table = built_in().unwrap();
        assert_eq!(table.tiles(), LAYOUT.tiles());
        assert!(table.passes() >= 10, "{}", table.passes());
        let scene = scene().unwrap();
        let mut scratch = Scratch::default();
        let last = table.passes() - 1;
        let units = [
            (0, 0),
            (0, 575),
            (1, 287),
            (2, 300),
            (3, 17),
            (9, 310),
            (last, 268),
        ];
        for kernel in Kernel::EXACT
            .into_iter()
            .filter(|kernel| kernel.is_available())
        {
            for (pass, tile) in units {
                let mut sums = vec![0.0; LAYOUT.floats(tile).unwrap()];
                let unit = Unit { pass, tile };
                let counters =
                    render_unit(kernel, &scene, LAYOUT, unit, &mut scratch, &mut sums).unwrap();
                let index = u64::from(pass) * u64::from(table.tiles()) + u64::from(tile);
                let what = format!("{} {pass} {tile}", kernel.key());
                assert_eq!(
                    table.fingerprint(index),
                    Some(fingerprint(&sums, &counters)),
                    "{what}"
                );
                assert_eq!(table.weight(index), Some(counters.weight()), "{what}");
            }
        }
    }

    /// Every pixel starts a ray: no unit is free.
    #[test]
    fn every_unit_of_the_built_in_table_weighs_something() {
        let table = built_in().unwrap();
        let units = u64::from(table.passes()) * u64::from(table.tiles());
        assert!((0..units).all(|index| table.weight(index) > Some(0)));
        assert_eq!(table.weight(units), None);
    }

    #[test]
    fn the_key_is_eight_digits_of_the_whole_file() {
        let bytes = write(2, 3, (0..6).map(|unit| (unit, 7)));
        let first = key_of(&bytes);
        assert_eq!(first.len(), 8);
        assert!(first.bytes().all(|digit| digit.is_ascii_hexdigit()));
        assert_eq!(key_of(&bytes), first);
        // A pass count, a fingerprint, a weight, the last byte.
        for at in [8, 16, 24, bytes.len() - 1] {
            let mut other = bytes.clone();
            other[at] ^= 1;
            assert_ne!(key_of(&other), first, "byte {at}");
        }
        // And one that ends in nothing isn't the same without its end.
        let mut longer = bytes.clone();
        longer.push(7);
        assert_ne!(key_of(&longer), first);
        let mut padded = longer.clone();
        padded.push(0);
        assert_ne!(key_of(&padded), key_of(&longer));
        assert_eq!(key().len(), 8);
    }

    #[test]
    fn a_table_reads_back_what_was_written() {
        let units: Vec<(u64, u32)> = (0..6)
            .map(|unit| (0xABCD_0000_0000_0000 | unit, 1000 + unit as u32))
            .collect();
        let bytes = write(2, 3, units.iter().copied());
        let table = Table::read(&bytes).unwrap();
        assert_eq!((table.passes(), table.tiles()), (2, 3));
        for (index, (print, weight)) in units.iter().enumerate() {
            assert_eq!(table.fingerprint(index as u64), Some(*print));
            assert_eq!(table.weight(index as u64), Some(u64::from(*weight)));
        }
        for beyond in [6, u64::MAX] {
            assert_eq!(table.fingerprint(beyond), None);
            assert_eq!(table.weight(beyond), None);
        }
    }

    #[test]
    fn what_is_cut_short_or_isnt_a_table_reads_as_none() {
        let units = |count: u64| (0..count).map(|unit| (unit, 1));
        let bytes = write(2, 3, units(6));
        assert!(Table::read(&bytes).is_some());
        assert_eq!(Table::read(&bytes[..bytes.len() - 1]), None);
        assert_eq!(Table::read(&bytes[..10]), None);
        assert_eq!(Table::read(&write(2, 3, units(7))), None);
        assert_eq!(Table::read(&write(0, 3, units(0))), None);
        let mut renamed = bytes.clone();
        renamed[0] ^= 1;
        assert_eq!(Table::read(&renamed), None);
        // One of fingerprints alone, as they were at first.
        let mut earlier = b"SILUXTB0".to_vec();
        earlier.extend(1u32.to_le_bytes());
        earlier.extend(3u32.to_le_bytes());
        earlier.extend([0u8; 36]);
        assert_eq!(Table::read(&earlier), None);
        earlier[7] = b'1';
        assert!(Table::read(&earlier).is_some());
    }
}
