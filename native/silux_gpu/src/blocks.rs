//! Rooms that are never seen at the same time, sharing the same room on the card. What there is
//! of each of the two groups waits in the computer's own memory, and while neither is seen one
//! takes the place of the other, a piece of the same size in every picture: on every card it
//! weighs the same on the same pictures, and no file is opened while it goes on.
//!
//! The corners of both begin at the same place of the scene's buffers, and so do their
//! triangles; the trees rays go down by are kept too, as Vulkan writes them, and not made again.
//! Nothing draws nor lists what isn't there: see `Blocks::is_there`.

use std::ops::Range;
use std::path::Path;
use std::sync::atomic::{AtomicU8, Ordering::Relaxed};
use std::sync::{Mutex, OnceLock, PoisonError};

use ash::vk;
use glam::Vec3;
use gpu_allocator::MemoryLocation;

use crate::bounds::Bounds;
use crate::gpu::{Error, Gpu};
use crate::memory::{copy_in, Buffer, Memory};
use crate::scene::POINT;
use crate::screen::AHEAD;

/// The rooms of each group, by the names of their files. The others are of neither: the spiral
/// stairs, the gallery and the entrance are seen through panes and doors from half the museum.
const GROUPS: [&[&str]; 2] = [&["baths"], &["servers"]];
/// How much is copied in each picture, in bytes.
const EACH: u64 = 6 << 20;

/// The box the first of them is wanted from, in metres: from inside it the second isn't seen, and
/// from its edge to where the second is, there is time for it to come. It goes further than one
/// sees the first from: the light that rays bring from there does too.
const FIRST: Bounds = Bounds {
    low: Vec3::new(-8.0, -30.0, 0.0),
    high: Vec3::new(60.0, -1.25, 4.0),
};

/// Which of them is wanted from there.
pub fn wanted_from(eye: Vec3) -> u8 {
    let within = eye.clamp(FIRST.low, FIRST.high) == eye;
    if within {
        1
    } else {
        2
    }
}

/// Which group a room is of, from one: nought, it is always there.
pub fn group_of(room: &Path) -> u8 {
    let name = room.file_stem().and_then(|name| name.to_str());
    let has = |group: &&[&str]| name.is_some_and(|name| group.contains(&name));
    GROUPS.iter().position(has).map_or(0, |n| n as u8 + 1)
}

/// A piece of what waits: where it is there, and what buffer it goes to and where in it.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Piece {
    from: u64,
    to: vk::Buffer,
    at: u64,
    size: u64,
}

/// A tree that waits: where it is, and which one it will be again.
#[derive(Clone, Copy)]
pub struct Tree {
    pub from: u64,
    pub size: u64,
    pub handle: vk::AccelerationStructureKHR,
}

/// What there is of a group: its shapes, its corners and its triangles as they go in the card,
/// and its trees, if there are rays.
pub struct Group {
    /// Which of the scene's shapes.
    pub shapes: Range<usize>,
    waits: Buffer,
    pieces: Vec<Piece>,
    trees: OnceLock<(Buffer, u64, Vec<Tree>)>,
}

/// Where the group that isn't there can be drawn from: its corners, what else they carry and
/// its triangles, all in the same buffer, and which would be the first corner and the first of
/// the order if it were in its place.
pub struct Waiting {
    pub all: vk::Buffer,
    pub at: [u64; 3],
    pub corner: u32,
    pub first: u32,
}

/// Where things are: that group and nothing else, or on its way, so many bytes and trees of it.
#[derive(Clone, Copy, Debug, PartialEq)]
enum State {
    There(u8),
    /// How many pictures ago the last one stopped being drawn: the card may still be at it.
    Leaves(u8, usize),
    Comes(u8, u64, usize),
}

impl State {
    /// How things are in the next picture, if that one is wanted.
    fn next(self, wanted: u8) -> Self {
        match self {
            Self::There(group) if group == wanted => self,
            Self::There(_) => Self::Leaves(wanted, 1),
            // Nothing has been written over it yet: it is there again.
            Self::Leaves(group, _) if group != wanted => Self::There(wanted),
            // The pictures before this one have to be over: they still read it.
            Self::Leaves(group, since) if since < AHEAD => Self::Leaves(group, since + 1),
            Self::Leaves(group, _) => Self::Comes(group, 0, 0),
            // On its way, nobody reads either: the other can begin at once.
            Self::Comes(group, ..) if group != wanted => Self::Comes(wanted, 0, 0),
            Self::Comes(..) => self,
        }
    }
}

pub struct Blocks {
    groups: [Group; 2],
    state: Mutex<State>,
    /// Which one is there, all of it, for what looks for what is seen to ask in every thread:
    /// nought, neither.
    there: AtomicU8,
    wanted: AtomicU8,
    /// To know when each would be seen, there or not, and which have been: a bit to each. Only
    /// for whoever chooses when they change.
    pub watches: bool,
    seen: AtomicU8,
}

/// The three kinds of things a scene is made of, in the order they wait in.
pub struct Kinds<'a> {
    pub to: vk::Buffer,
    pub at: u64,
    pub data: &'a [u8],
}

impl Group {
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        shapes: Range<usize>,
        kinds: [Kinds; 3],
    ) -> Result<Self, Error> {
        let (mut all, mut pieces) = (Vec::new(), Vec::new());
        for kind in kinds {
            pieces.push(Piece {
                from: all.len() as u64,
                to: kind.to,
                at: kind.at,
                size: kind.data.len() as u64,
            });
            all.extend_from_slice(kind.data);
        }
        let mut waits = own(gpu, memory, "a block", all.len() as u64)?;
        copy_in(&mut waits, &all)?;
        Ok(Self {
            shapes,
            waits,
            pieces,
            trees: OnceLock::new(),
        })
    }

    fn size(&self) -> u64 {
        self.pieces.iter().map(|piece| piece.size).sum()
    }
}

/// Room in the computer's own memory, and not in what of the card's it can write to: it would
/// take up what this is to save.
pub fn own(gpu: &Gpu, memory: &mut Memory, name: &str, size: u64) -> Result<Buffer, Error> {
    // What is drawn only once is drawn from here: see `Scene::draw_all`.
    let mut usage = vk::BufferUsageFlags::TRANSFER_SRC
        | vk::BufferUsageFlags::TRANSFER_DST
        | vk::BufferUsageFlags::VERTEX_BUFFER
        | vk::BufferUsageFlags::INDEX_BUFFER;
    if gpu.rays.is_some() {
        usage |= vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS;
    }
    memory.buffer(gpu, name, size, usage, MemoryLocation::GpuToCpu)
}

/// What of those pieces there is from so many bytes on, as far as so many more.
fn some_of(pieces: &[Piece], from: u64, most: u64) -> Vec<Piece> {
    let (mut found, mut begins) = (Vec::new(), 0);
    for piece in pieces {
        let (low, high) = (from.max(begins), (from + most).min(begins + piece.size));
        if low < high {
            found.push(Piece {
                from: piece.from + low - begins,
                at: piece.at + low - begins,
                size: high - low,
                ..*piece
            });
        }
        begins += piece.size;
    }
    found
}

impl Blocks {
    /// With the first of them there.
    pub fn new(groups: [Group; 2]) -> Self {
        Self {
            groups,
            state: Mutex::new(State::There(1)),
            there: AtomicU8::new(1),
            wanted: AtomicU8::new(1),
            watches: false,
            seen: AtomicU8::new(0),
        }
    }

    fn put(&self, state: State) {
        *self.state.lock().unwrap_or_else(PoisonError::into_inner) = state;
        let there = if let State::There(group) = state {
            group
        } else {
            0
        };
        self.there.store(there, Relaxed);
    }

    /// Which group a shape is of.
    pub fn of(&self, shape: usize) -> u8 {
        let has = |group: &Group| group.shapes.contains(&shape);
        self.groups.iter().position(has).map_or(0, |n| n as u8 + 1)
    }

    /// Whether that shape can be drawn now.
    pub fn is_there(&self, shape: usize) -> bool {
        match self.of(shape) {
            0 => true,
            group => self.there.load(Relaxed) == group,
        }
    }

    /// Takes note of a shape that would be seen, there or not, and says whether it is.
    pub fn notice(&self, shape: usize) -> bool {
        self.seen.fetch_or(1 << self.of(shape), Relaxed);
        self.is_there(shape)
    }

    /// Which groups have been seen since the last time it was asked, and which one was there.
    pub fn noticed(&self) -> ([bool; 2], u8) {
        let seen = self.seen.swap(0, Relaxed);
        ([seen & 2 != 0, seen & 4 != 0], self.there.load(Relaxed))
    }

    /// Asks for one: it begins to come with the next picture.
    pub fn want(&self, group: u8) {
        self.wanted.store(group, Relaxed);
    }

    /// The one that isn't there.
    pub fn waiting(&self) -> Option<Waiting> {
        let there = self.there.load(Relaxed);
        let group = self.group(if there == 1 { 2 } else { 1 })?;
        let [points, corners, order] = group.pieces.first_chunk()?;
        Some(Waiting {
            all: group.waits.handle,
            at: [points.from, corners.from, order.from],
            corner: (points.at / u64::from(POINT)) as u32,
            first: (order.at / 4) as u32,
        })
    }

    fn group(&self, group: u8) -> Option<&Group> {
        self.groups.get(usize::from(group).checked_sub(1)?)
    }

    /// All of one at once, while nothing is being drawn. Its trees, only once they are known.
    pub fn bring(&self, gpu: &Gpu, memory: &Memory, which: u8) -> Result<(), Error> {
        let group = self.group(which).ok_or("no such group")?;
        memory.at_once(gpu, |commands| {
            copy(gpu, commands, &group.waits, &group.pieces);
            self.plant(gpu, commands, group, 0, u64::MAX);
        })?;
        self.put(State::There(which));
        self.want(which);
        Ok(())
    }

    /// The one that is wanted from there, whole and now, if it isn't what there is: for a cut,
    /// when what was seen before is no guide to what is seen next. It waits for the card.
    pub fn settle(&self, gpu: &Gpu, memory: &Memory, eye: Vec3) -> Result<(), Error> {
        let wanted = wanted_from(eye);
        if self.there.load(Relaxed) == wanted {
            self.want(wanted);
            return Ok(());
        }
        gpu.wait();
        self.bring(gpu, memory, wanted)
    }

    /// How much of the computer's own memory they take up while they wait, in bytes.
    pub fn waits(&self) -> u64 {
        let all = |group: &Group| {
            let trees = group.trees.get().map_or(0, |(kept, ..)| kept.room.size());
            group.waits.room.size() + trees
        };
        self.groups.iter().map(all).sum()
    }

    /// Goes on with the one that is wanted, at the start of a picture and before anything reads
    /// what there is.
    pub fn go_on(&self, gpu: &Gpu, commands: vk::CommandBuffer) {
        let wanted = self.wanted.load(Relaxed);
        let state = *self.state.lock().unwrap_or_else(PoisonError::into_inner);
        let next = state.next(wanted);
        self.put(next);
        let State::Comes(which, done, trees) = next else {
            return;
        };
        let Some(group) = self.group(which) else {
            return;
        };
        let whole = group.size();
        let next = if done < whole {
            copy(
                gpu,
                commands,
                &group.waits,
                &some_of(&group.pieces, done, EACH),
            );
            State::Comes(which, done + EACH, trees)
        } else {
            let (planted, over) = self.plant(gpu, commands, group, trees, EACH);
            if over {
                State::There(which)
            } else {
                State::Comes(which, done, planted)
            }
        };
        self.put(next);
    }

    /// Some of its trees, from that one on and as many bytes as in a copy: how far it has got,
    /// and whether those were the last.
    fn plant(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        group: &Group,
        from: usize,
        most: u64,
    ) -> (usize, bool) {
        let (Some(with), Some((_, start, trees))) = (&gpu.rays, group.trees.get()) else {
            return (0, true);
        };
        let (mut n, mut room) = (from, most);
        while let Some(tree) = trees.get(n) {
            let what = vk::CopyMemoryToAccelerationStructureInfoKHR::default()
                .src(vk::DeviceOrHostAddressConstKHR {
                    device_address: start + tree.from,
                })
                .dst(tree.handle)
                .mode(vk::CopyAccelerationStructureModeKHR::DESERIALIZE);
            // SAFETY: the caller is recording, what waits is as it was written, and nobody
            // reads the ones that are in its place any more.
            unsafe { with.cmd_copy_memory_to_acceleration_structure(commands, &what) };
            n += 1;
            room = room.saturating_sub(tree.size);
            if room == 0 {
                break;
            }
        }
        // Without `VK_KHR_ray_tracing_maintenance1`, copying them is of the stage that builds them.
        let wait = [vk::MemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::ACCELERATION_STRUCTURE_BUILD_KHR)
            .src_access_mask(vk::AccessFlags2::ACCELERATION_STRUCTURE_WRITE_KHR)
            .dst_stage_mask(vk::PipelineStageFlags2::ALL_COMMANDS)
            .dst_access_mask(
                vk::AccessFlags2::ACCELERATION_STRUCTURE_READ_KHR
                    | vk::AccessFlags2::ACCELERATION_STRUCTURE_WRITE_KHR,
            )];
        let wait = vk::DependencyInfo::default().memory_barriers(&wait);
        // SAFETY: as above.
        unsafe { gpu.device.cmd_pipeline_barrier2(commands, &wait) };
        (n, n >= trees.len())
    }

    /// The trees of one, once they have been written: see `rays.rs`. `start`, where the first is
    /// for the card.
    pub fn grown(&self, which: u8, (kept, start): (Buffer, u64), trees: Vec<Tree>) {
        if let Some(group) = self.group(which) {
            // Only once: the scene is read, and then its trees are made.
            let _ = group.trees.set((kept, start, trees));
        }
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        for group in self.groups {
            memory.forget_buffer(gpu, group.waits)?;
            if let Some((kept, ..)) = group.trees.into_inner() {
                memory.forget_buffer(gpu, kept)?;
            }
        }
        Ok(())
    }
}

/// Those pieces to where they go, before anything of this picture reads them.
fn copy(gpu: &Gpu, commands: vk::CommandBuffer, from: &Buffer, pieces: &[Piece]) {
    for piece in pieces {
        let part = [vk::BufferCopy::default()
            .src_offset(piece.from)
            .dst_offset(piece.at)
            .size(piece.size)];
        // SAFETY: the caller is recording, and each piece is within both.
        unsafe { (gpu.device).cmd_copy_buffer(commands, from.handle, piece.to, &part) };
    }
    let wait = [vk::MemoryBarrier2::default()
        .src_stage_mask(vk::PipelineStageFlags2::COPY)
        .src_access_mask(vk::AccessFlags2::TRANSFER_WRITE)
        .dst_stage_mask(vk::PipelineStageFlags2::ALL_COMMANDS)
        // If one turns round before it has come, the other is written over it.
        .dst_access_mask(vk::AccessFlags2::MEMORY_READ | vk::AccessFlags2::MEMORY_WRITE)];
    let wait = vk::DependencyInfo::default().memory_barriers(&wait);
    // SAFETY: as above.
    unsafe { gpu.device.cmd_pipeline_barrier2(commands, &wait) };
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_room_is_of_its_group() {
        let of = |name: &str| group_of(Path::new(name));
        assert_eq!((of("a/baths.room"), of("a/servers.room")), (1, 2));
        assert_eq!((of("a/kitchen.room"), of("a/stairs.room")), (0, 0));
    }

    /// At the mirror, the baths; among the servers and from the courtyard, that sees them through
    /// their door, the servers.
    #[test]
    fn each_is_wanted_from_its_place() {
        assert_eq!(wanted_from(Vec3::new(17.4, -8.3, 1.6)), 1);
        assert_eq!(wanted_from(Vec3::new(27.6, 4.3, 1.3)), 2);
        assert_eq!(wanted_from(Vec3::new(14.3, 3.4, 1.6)), 2);
    }

    /// Nothing is written over what is there until the pictures that read it are over, and
    /// whoever turns round has what they left if it is still whole.
    #[test]
    fn nothing_is_written_over_what_is_still_read() {
        let mut state = State::There(1).next(1);
        assert_eq!(state, State::There(1));
        for _ in 0..AHEAD {
            state = state.next(2);
            assert!(matches!(state, State::Leaves(2, _)));
            assert_eq!(state.next(1), State::There(1));
        }
        state = state.next(2);
        assert_eq!(state, State::Comes(2, 0, 0));
        assert_eq!(State::Comes(2, 64, 3).next(2), State::Comes(2, 64, 3));
        assert_eq!(State::Comes(2, 64, 3).next(1), State::Comes(1, 0, 0));
    }

    /// Whatever the size of each go, all of it gets where it goes, once and in its place.
    #[test]
    fn all_of_it_comes_a_piece_at_a_time() {
        let piece = |from, at, size| Piece {
            from,
            to: vk::Buffer::null(),
            at,
            size,
        };
        let all = [piece(0, 100, 10), piece(10, 900, 25), piece(35, 0, 3)];
        for each in [1, 4, 7, 100] {
            let mut there = std::collections::BTreeMap::new();
            let mut done = 0;
            while done < 38 {
                for one in some_of(&all, done, each) {
                    for n in 0..one.size {
                        assert!(there.insert(one.from + n, one.at + n).is_none());
                    }
                }
                done += each;
            }
            assert_eq!(there.len(), 38);
            assert_eq!((there[&0], there[&9], there[&10]), (100, 109, 900));
            assert_eq!((there[&34], there[&37]), (924, 2));
        }
    }
}
