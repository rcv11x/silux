//! The fingerprint every unit has to give.
//!
//! A table is eight bytes of name, the passes and the tiles as two
//! little-endian words of four bytes, and then a fingerprint of eight bytes
//! for every unit, one pass after another. `cpu_proto table` makes it.
//!
//! The one built in is provisional: it is the prototype's scene, until the
//! benchmark's is chosen.

use super::film::Layout;

const NAME: &[u8; 8] = b"SILUXTB0";
const BUILT_IN: &[u8] = include_bytes!("table-provisional.bin");
/// What a result says it was checked against.
pub const KEY: &str = "provisional";
/// The detail of the prototype's scene the table was made with, and the
/// picture's layout.
pub const DETAIL: u32 = 2;
pub const LAYOUT: Layout = Layout::FULL;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Table<'a> {
    passes: u32,
    tiles: u32,
    prints: &'a [u8],
}

impl<'a> Table<'a> {
    /// Read a table. `None` if it isn't one, or isn't whole.
    pub fn read(bytes: &'a [u8]) -> Option<Table<'a>> {
        let (name, rest) = bytes.split_first_chunk::<8>()?;
        let (passes, rest) = rest.split_first_chunk::<4>()?;
        let (tiles, prints) = rest.split_first_chunk::<4>()?;
        let (passes, tiles) = (u32::from_le_bytes(*passes), u32::from_le_bytes(*tiles));
        let units = u64::from(passes) * u64::from(tiles);
        (name == NAME && units > 0 && prints.len() as u64 == units * 8).then_some(Table {
            passes,
            tiles,
            prints,
        })
    }

    pub fn passes(&self) -> u32 {
        self.passes
    }

    pub fn tiles(&self) -> u32 {
        self.tiles
    }

    /// The fingerprint of the unit at `index`: `pass * tiles + tile`.
    pub fn fingerprint(&self, index: u64) -> Option<u64> {
        let at = usize::try_from(index).ok()?.checked_mul(8)?;
        let print = self.prints.get(at..)?.first_chunk::<8>()?;
        Some(u64::from_le_bytes(*print))
    }
}

/// The table the module is built with.
pub fn built_in() -> Option<Table<'static>> {
    Table::read(BUILT_IN)
}

/// A table's bytes, from the fingerprints of `passes` passes of `tiles`
/// tiles in the table's order.
pub fn write(passes: u32, tiles: u32, prints: impl IntoIterator<Item = u64>) -> Vec<u8> {
    let mut bytes = NAME.to_vec();
    bytes.extend(passes.to_le_bytes());
    bytes.extend(tiles.to_le_bytes());
    for print in prints {
        bytes.extend(print.to_le_bytes());
    }
    bytes
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cpu::render::film::{fingerprint, render_unit, Unit};
    use crate::cpu::render::scene::prototype;
    use crate::cpu::render::trace::Scratch;
    use crate::cpu::render::Kernel;

    /// Units from the first passes, which are short, and one of a whole
    /// pass, with every tier this processor runs: the table was made on
    /// another day, perhaps by another machine.
    #[test]
    fn the_built_in_table_has_what_every_tier_renders_here() {
        let table = built_in().unwrap();
        assert_eq!(table.tiles(), LAYOUT.tiles());
        assert!(table.passes() >= 8, "{}", table.passes());
        let scene = prototype(DETAIL).unwrap();
        let mut scratch = Scratch::default();
        let units = [(0, 0), (0, 575), (1, 287), (2, 300), (3, 17), (9, 310)];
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
                assert_eq!(
                    table.fingerprint(index),
                    Some(fingerprint(&sums, &counters)),
                    "{} {pass} {tile}",
                    kernel.key()
                );
            }
        }
    }

    #[test]
    fn a_table_reads_back_what_was_written() {
        let prints: Vec<u64> = (0..6).map(|unit| 0xABCD_0000_0000_0000 | unit).collect();
        let bytes = write(2, 3, prints.iter().copied());
        let table = Table::read(&bytes).unwrap();
        assert_eq!((table.passes(), table.tiles()), (2, 3));
        for (index, print) in prints.iter().enumerate() {
            assert_eq!(table.fingerprint(index as u64), Some(*print));
        }
        assert_eq!(table.fingerprint(6), None);
        assert_eq!(table.fingerprint(u64::MAX), None);
    }

    #[test]
    fn what_is_cut_short_or_isnt_a_table_reads_as_none() {
        let bytes = write(2, 3, 0..6);
        assert!(Table::read(&bytes).is_some());
        assert_eq!(Table::read(&bytes[..bytes.len() - 1]), None);
        assert_eq!(Table::read(&bytes[..10]), None);
        assert_eq!(Table::read(&write(2, 3, 0..7)), None);
        assert_eq!(Table::read(&write(0, 3, 0..0)), None);
        let mut renamed = bytes.clone();
        renamed[0] ^= 1;
        assert_eq!(Table::read(&renamed), None);
    }
}
