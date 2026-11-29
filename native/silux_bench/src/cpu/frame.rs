//! The picture as whoever watches a run sees it: memory shared with them,
//! where each thread paints a tile when it finishes a unit of it.
//!
//! Four bytes a pixel, blue, green, red and 255, row after row: what Qt
//! calls RGB32 on a little-endian machine. Nobody copies or sends pixels;
//! the other side maps the same memory and only reads it.

use std::os::fd::RawFd;
use std::sync::{Mutex, PoisonError};

use crate::common::error::{errno, Error, Result};
use crate::cpu::render::film::{to_screen, Layout};

pub struct Frame {
    map: *mut u8,
    len: usize,
    layout: Layout,
    state: Mutex<State>,
}

/// What every unit so far adds up to: the sum of each pixel's samples, and
/// how many samples each tile has had.
struct State {
    sums: Vec<f32>,
    samples: Vec<u32>,
}

// SAFETY: the mapping is only written through `paint`, which holds the
// state's lock while it does, so no two threads of this process write it at
// once. Whoever maps it elsewhere only reads, and reading a pixel half
// painted shows the old colour or the new in each byte, nothing else.
unsafe impl Send for Frame {}
// SAFETY: as above.
unsafe impl Sync for Frame {}

impl Frame {
    /// Map the file behind `fd`, which has to hold the whole picture: four
    /// bytes for each pixel of `layout`. The descriptor stays the caller's.
    pub fn map(fd: RawFd, layout: Layout) -> Result<Frame> {
        let pixels = layout.width as usize * layout.height as usize;
        let len = pixels.checked_mul(4).ok_or(Error::BadSetting("frame"))?;
        if len == 0 {
            return Err(Error::BadSetting("frame"));
        }
        // SAFETY: `stat` is plain data the call fills in, and `fd` is only a
        // number to it: a bad one makes it fail.
        let size = unsafe {
            let mut stat: libc::stat = std::mem::zeroed();
            if libc::fstat(fd, &mut stat) != 0 {
                return Err(Error::Io {
                    call: "fstat",
                    errno: errno(),
                });
            }
            stat.st_size
        };
        // A mapping past the end of its file kills whoever touches it.
        if usize::try_from(size).ok().is_none_or(|size| size < len) {
            return Err(Error::BadSetting("frame"));
        }
        // SAFETY: a new shared mapping of a file we were handed, at an
        // address the kernel picks: it overlaps nothing of ours.
        let map = unsafe {
            libc::mmap(
                std::ptr::null_mut(),
                len,
                libc::PROT_READ | libc::PROT_WRITE,
                libc::MAP_SHARED,
                fd,
                0,
            )
        };
        if map == libc::MAP_FAILED {
            return Err(Error::Io {
                call: "mmap",
                errno: errno(),
            });
        }
        Ok(Frame {
            map: map.cast(),
            len,
            layout,
            state: Mutex::new(State {
                sums: vec![0.0; pixels * 3],
                samples: vec![0; layout.tiles() as usize],
            }),
        })
    }

    /// Add a unit to the picture and paint its tile: `sums` are the unit's,
    /// three floats a pixel, and `samples` how many it took of each pixel.
    pub fn paint(&self, tile: u32, sums: &[f32], samples: u32) {
        let Some((left, top, width, height)) = self.layout.rect(tile) else {
            return;
        };
        let mut state = self.state.lock().unwrap_or_else(PoisonError::into_inner);
        let State {
            sums: all,
            samples: taken,
        } = &mut *state;
        let Some(taken) = taken.get_mut(tile as usize) else {
            return;
        };
        *taken = taken.saturating_add(samples);
        // SAFETY: `map` is `len` bytes mapped for writing until this frame is
        // dropped, and the lock held here keeps every other writer out.
        let bytes = unsafe { std::slice::from_raw_parts_mut(self.map, self.len) };
        let row_floats = width as usize * 3;
        let across = self.layout.width as usize;
        for (row, unit_row) in (top..top + height).zip(sums.chunks_exact(row_floats)) {
            let first = row as usize * across + left as usize;
            let (Some(kept), Some(shown)) = (
                all.get_mut(first * 3..first * 3 + row_floats),
                bytes.get_mut(first * 4..(first + width as usize) * 4),
            ) else {
                return;
            };
            for (sum, more) in kept.iter_mut().zip(unit_row) {
                *sum += more;
            }
            for (pixel, sum) in shown.chunks_exact_mut(4).zip(kept.chunks_exact(3)) {
                if let ([blue, green, red, opaque], [r, g, b]) = (pixel, sum) {
                    *red = to_screen(*r, *taken);
                    *green = to_screen(*g, *taken);
                    *blue = to_screen(*b, *taken);
                    *opaque = 255;
                }
            }
        }
    }
}

impl Drop for Frame {
    fn drop(&mut self) {
        // SAFETY: `map` and `len` are what mmap gave, and nothing of ours
        // points into the mapping once the frame is gone.
        unsafe {
            libc::munmap(self.map.cast(), self.len);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs::File;
    use std::io::{Read, Seek, SeekFrom};
    use std::os::fd::{AsRawFd, FromRawFd};

    const SMALL: Layout = Layout {
        width: 20,
        height: 12,
        tile: 8,
    };

    /// A file in memory with no name, `len` bytes long.
    fn memory_file(len: u64) -> File {
        // SAFETY: the name is a C string that outlives the call, and the
        // descriptor it returns is ours alone.
        let file = unsafe {
            let fd = libc::memfd_create(c"silux-frame-test".as_ptr(), 0);
            assert!(fd >= 0);
            File::from_raw_fd(fd)
        };
        file.set_len(len).unwrap();
        file
    }

    fn contents(file: &mut File) -> Vec<u8> {
        let mut bytes = Vec::new();
        file.seek(SeekFrom::Start(0)).unwrap();
        file.read_to_end(&mut bytes).unwrap();
        bytes
    }

    #[test]
    fn a_painted_tile_is_in_the_shared_file_and_the_rest_is_untouched() {
        let mut file = memory_file(20 * 12 * 4);
        let frame = Frame::map(file.as_raw_fd(), SMALL).unwrap();
        // The second tile of the top row: 8 by 8 from the ninth column.
        let (left, top, width, height) = SMALL.rect(1).unwrap();
        assert_eq!((left, top, width, height), (8, 0, 8, 8));
        // Red 3, green 1, blue 0 over one sample: three quarters, a half
        // and nothing of the light, under a square root.
        let sums: Vec<f32> = (0..width * height).flat_map(|_| [3.0, 1.0, 0.0]).collect();
        frame.paint(1, &sums, 1);
        let bytes = contents(&mut file);
        for (pixel, colour) in bytes.chunks_exact(4).enumerate() {
            let (x, y) = (pixel as u32 % 20, pixel as u32 / 20);
            if (left..left + width).contains(&x) && (top..top + height).contains(&y) {
                assert_eq!(colour, [0, 180, 221, 255], "{x},{y}");
            } else {
                assert_eq!(colour, [0, 0, 0, 0], "{x},{y}");
            }
        }
    }

    #[test]
    fn a_second_unit_of_a_tile_is_averaged_with_the_first() {
        let mut file = memory_file(20 * 12 * 4);
        let frame = Frame::map(file.as_raw_fd(), SMALL).unwrap();
        let (_, _, width, height) = SMALL.rect(0).unwrap();
        let of =
            |value: f32| -> Vec<f32> { (0..width * height).flat_map(|_| [value; 3]).collect() };
        // One sample of 3 and then three more that add up to 1: a light of
        // 1 over the four, which shows as the root of a half.
        frame.paint(0, &of(3.0), 1);
        frame.paint(0, &of(1.0), 3);
        assert_eq!(contents(&mut file)[..4], [180, 180, 180, 255]);
        // Another tile keeps its own count.
        frame.paint(1, &of(3.0), 1);
        let bytes = contents(&mut file);
        assert_eq!(bytes[8 * 4..8 * 4 + 4], [221, 221, 221, 255]);
    }

    #[test]
    fn a_file_too_short_for_the_picture_or_no_file_is_refused() {
        let file = memory_file(20 * 12 * 4 - 1);
        assert_eq!(
            Frame::map(file.as_raw_fd(), SMALL).err(),
            Some(Error::BadSetting("frame"))
        );
        assert!(matches!(
            Frame::map(-1, SMALL),
            Err(Error::Io { call: "fstat", .. })
        ));
        // A tile that isn't there paints nothing, and doesn't panic.
        let file = memory_file(20 * 12 * 4);
        let frame = Frame::map(file.as_raw_fd(), SMALL).unwrap();
        frame.paint(99, &[1.0; 12], 1);
    }
}
