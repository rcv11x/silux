//! The museum behind the menu: a picture that comes in its folder, very dark, for what is written
//! over it to be read as if it weren't there. Without it, the menu is on plain dark.

use std::fs::File;
use std::io::BufReader;
use std::path::Path;

/// Red, green and blue, from nought to one, where there is no picture.
pub const NIGHT: [f32; 3] = [0.052, 0.047, 0.042];
/// How much of the picture's light is left, and the most any of it may have: what is written over
/// it is as clear over its lamps as over its shadows.
const LEFT: f32 = 0.42;
pub const MOST: f32 = 0.20;

#[derive(Default)]
pub struct Backdrop {
    size: (usize, usize),
    points: Vec<[u8; 3]>,
    /// As it was last laid, and how big: it only changes with the window.
    laid: ((usize, usize), Vec<[u8; 4]>),
}

/// How bright that is seen: straight while it is dark, and never past `MOST`.
fn darker(value: f32) -> f32 {
    MOST * (1.0 - (-value * LEFT / MOST).exp())
}

impl Backdrop {
    pub fn read(path: &Path) -> Self {
        Self::found(path).unwrap_or_default()
    }

    fn found(path: &Path) -> Option<Self> {
        let mut read = png::Decoder::new(BufReader::new(File::open(path).ok()?))
            .read_info()
            .ok()?;
        let mut all = vec![0; read.output_buffer_size()?];
        let about = read.next_frame(&mut all).ok()?;
        let plain =
            about.color_type == png::ColorType::Rgb && about.bit_depth == png::BitDepth::Eight;
        plain.then(|| Self {
            size: (about.width as usize, about.height as usize),
            points: all.as_chunks::<3>().0.to_vec(),
            laid: Default::default(),
        })
    }

    /// All of a window that big: the picture fills it, and what doesn't go in is left out.
    pub fn laid(&mut self, size: (usize, usize)) -> Vec<[u8; 4]> {
        if self.laid.0 != size {
            self.laid = (size, self.lay(size));
        }
        self.laid.1.clone()
    }

    fn lay(&self, (wide, high): (usize, usize)) -> Vec<[u8; 4]> {
        let said = |value: f32| (value * 255.0 + 0.5) as u8;
        let [r, g, b] = NIGHT.map(said);
        if self.size.0 < 2 || self.size.1 < 2 || self.points.len() < self.size.0 * self.size.1 {
            return vec![[r, g, b, 255]; wide * high];
        }
        let dark: Vec<u8> = (0..=255u8)
            .map(|v| said(darker(f32::from(v) / 255.0)))
            .collect();
        let (own_wide, own_high) = (self.size.0 as f32, self.size.1 as f32);
        let by = (own_wide / wide as f32).min(own_high / high as f32);
        let from = [
            (own_wide - wide as f32 * by) / 2.0,
            (own_high - high as f32 * by) / 2.0,
        ];
        // The point before a place and how far past it that is.
        let place = |at: usize, from: f32, most: usize| {
            let at = (from + (at as f32 + 0.5) * by - 0.5).clamp(0.0, most as f32 - 1.001);
            (at as usize, at.fract())
        };
        let across: Vec<_> = (0..wide).map(|x| place(x, from[0], self.size.0)).collect();
        let mut made = Vec::with_capacity(wide * high);
        for y in 0..high {
            let (row, down) = place(y, from[1], self.size.1);
            for (x, over) in &across {
                let at = row * self.size.0 + x;
                let corners = [at, at + 1, at + self.size.0, at + self.size.0 + 1];
                let shares = [
                    (1.0 - over) * (1.0 - down),
                    over * (1.0 - down),
                    (1.0 - over) * down,
                    over * down,
                ];
                let mut point = [0, 0, 0, 255];
                for (k, to) in point.iter_mut().take(3).enumerate() {
                    let each = corners.iter().zip(shares);
                    let much: f32 = each.map(|(n, w)| f32::from(self.points[*n][k]) * w).sum();
                    *to = dark[(much + 0.5) as usize & 255];
                }
                made.push(point);
            }
        }
        made
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_fills_the_window_and_is_always_dark() {
        let mut one = Backdrop {
            size: (4, 2),
            points: [[255, 255, 255], [0, 0, 0]].repeat(4),
            laid: Default::default(),
        };
        for size in [(7, 5), (3, 9), (40, 10)] {
            let made = one.laid(size);
            assert_eq!(made.len(), size.0 * size.1);
            let most = made.iter().flat_map(|p| &p[..3]).max().unwrap();
            assert!(f32::from(*most) <= MOST * 255.0 + 1.0);
        }
        // Without one, plain.
        let made = Backdrop::read(Path::new("/nowhere.png")).laid((3, 2));
        assert_eq!(made, vec![[13, 12, 11, 255]; 6]);
    }
}
