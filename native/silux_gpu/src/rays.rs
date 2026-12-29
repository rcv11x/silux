//! What rays are traced through: the triangles of the solid shapes, put in order once for
//! the card to find quickly the one a ray meets, and a list of where each is, made again
//! in every picture because some of them turn. What never moves goes together, by blocks:
//! see `gathered`. The programs that trace them are in `rays.glsl`.

use ash::{khr, vk};
use bytemuck::{Pod, Zeroable};
use glam::Mat4;
use gpu_allocator::MemoryLocation;

use crate::blocks::{Blocks, Tree};
use crate::gpu::{Error, Gpu};
use crate::guard::{self, Guard};
use crate::memory::{Buffer, Memory};
use crate::moves::Moved;
use crate::scene::{Scene, Shape};
use crate::screen::AHEAD;

/// Where each of them starts in its buffer, as Vulkan asks.
const APART: u64 = 256;
/// How much is put in order at once: any more, and it takes up twice as much as
/// it will in the end.
const AT_ONCE: u64 = 192 << 20;

/// What is known of a shape a ray meets: the same as `Met` in `rays.glsl`.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Met {
    first: u32,
    kind: u32,
    flags: u32,
    sheet: u32,
    maps: u32,
    switch: u32,
    turn: [[f32; 3]; 3],
    silver: [f32; 2],
}

/// The list of one of the pictures ahead.
struct List {
    handle: vk::AccelerationStructureKHR,
    room: Buffer,
    /// Each shape's place, as the card reads it.
    places: Buffer,
    scratch: Buffer,
}

/// Some shapes that were made into one thing: which is the first of them, the row of `Met`
/// it has, and what they were made into.
struct Together {
    shape: usize,
    row: u32,
    handle: vk::AccelerationStructureKHR,
    place: u64,
}

/// The guard, that is bent anew in every picture: what each turn has of him, and the row of
/// `Met` that says who he is.
struct Bends {
    row: u32,
    turns: Vec<Bent>,
}

struct Bent {
    handle: vk::AccelerationStructureKHR,
    place: u64,
    room: Buffer,
    scratch: Buffer,
}

pub struct Rays {
    things: Vec<Together>,
    rooms: Vec<Buffer>,
    lists: Vec<List>,
    guard: Option<Bends>,
    pub met: Buffer,
}

fn address(gpu: &Gpu, buffer: &Buffer) -> u64 {
    let asked = vk::BufferDeviceAddressInfo::default().buffer(buffer.handle);
    // SAFETY: the buffer is alive and was made to be asked for its address.
    unsafe { gpu.device.get_buffer_device_address(&asked) }
}

const fn up_to(size: u64, step: u64) -> u64 {
    size.div_ceil(step) * step
}

/// What a ray can meet. The glass is left out: the rays go on through it. So is
/// what writes itself, which would be there before it is written, and what goes in
/// little pieces, that are all over the place.
fn is_met(shape: &Shape) -> bool {
    let whole = !shape.typed() && !shape.flock();
    (shape.solid() || dims(shape)) && shape.count >= 3 && whole
}

/// Of the glass, what no light goes through: a valve's mirror and its mica. Only
/// the torch's rays look at them.
fn dims(shape: &Shape) -> bool {
    shape.silvered() || shape.leaf()
}

/// Which rays meet it.
fn met_by(shape: &Shape) -> u32 {
    match () {
        () if dims(shape) => DIM,
        () if shape.amber() => LETS_BY,
        () if shape.card() => CARD,
        () => SOLID,
    }
}

/// How many triangles are put together at most: what a card takes to put more in order
/// would be more than what is left of its memory.
const MOST: u32 = 2_500_000;

/// What there is of a shape in a block of the museum, by its corners, and what it has in
/// common with the pieces it can go with: which rays meet it, which of the groups that share
/// their place it is of, and the block. Nothing, if it moves.
struct Piece {
    shape: usize,
    first: u32,
    count: u32,
    like: Option<(u32, u8, u32)>,
}

/// What `gathered` has to know of a piece: its number, how many triangles it has and what
/// it has in common with others.
type Loose<K> = (usize, u32, Option<K>);

/// Which pieces go together: all there is in a block. The boxes of the shapes of a room are in
/// one another, and a ray would have to look into them all; and out of the whole of a room, the
/// card can't put in order what is smaller than a finger. From one block it goes to the next.
fn gathered<K: Ord>(mut all: Vec<Loose<K>>) -> Vec<Vec<usize>> {
    all.sort_by(|one, other| one.2.cmp(&other.2));
    let mut found: Vec<Vec<usize>> = Vec::new();
    let mut last: Option<(K, u32)> = None;
    for (n, many, like) in all {
        let Some(like) = like else {
            found.push(vec![n]);
            continue;
        };
        match (&mut last, found.last_mut()) {
            (Some((same, so_far)), Some(group)) if *same == like && *so_far + many <= MOST => {
                *so_far += many;
                group.push(n);
            }
            _ => {
                found.push(vec![n]);
                last = Some((like, many));
            }
        }
    }
    found
}

impl Rays {
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        guard: Option<&Guard>,
    ) -> Result<Self, Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let there = (0..).zip(&scene.shapes).filter(|(_, shape)| is_met(shape));
        let pieces: Vec<Piece> = there
            .flat_map(|(n, shape)| {
                let mut first = shape.first;
                let like = move |block: u32| (met_by(shape), scene.group_of(n), block);
                let blocks = scene.parts.blocks(n, shape).into_iter();
                blocks.map(move |(block, count)| {
                    first += count;
                    Piece {
                        shape: n,
                        first: first - count,
                        count,
                        like: shape.moves.is_none().then(|| like(block)),
                    }
                })
            })
            .collect();
        let there = (0..).zip(&pieces);
        let there = gathered(there.map(|(n, one)| (n, one.count / 3, one.like)).collect());
        let (points, order) = (address(gpu, &scene.points), address(gpu, &scene.order));
        let triangles = |piece: &Piece| {
            let what = vk::AccelerationStructureGeometryTrianglesDataKHR::default()
                .vertex_format(vk::Format::R32G32B32_SFLOAT)
                .vertex_data(vk::DeviceOrHostAddressConstKHR {
                    device_address: points,
                })
                .vertex_stride(crate::scene::POINT as u64)
                .max_vertex(scene.used.saturating_sub(1))
                .index_type(vk::IndexType::UINT32)
                .index_data(vk::DeviceOrHostAddressConstKHR {
                    device_address: order + piece.first as u64 * 4,
                });
            vk::AccelerationStructureGeometryKHR::default()
                .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
                .geometry(vk::AccelerationStructureGeometryDataKHR { triangles: what })
                .flags(vk::GeometryFlagsKHR::OPAQUE)
        };
        let bottom = vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL;
        let (mut plans, mut row) = (Vec::new(), 0);
        for group in &there {
            let some: Vec<_> = group.iter().filter_map(|n| pieces.get(*n)).collect();
            let what: Vec<_> = some.iter().map(|piece| triangles(piece)).collect();
            let many: Vec<u32> = some.iter().map(|piece| piece.count / 3).collect();
            let asked = building(bottom).geometries(&what);
            let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
            // SAFETY: only a question about how much room it would take.
            unsafe {
                with.get_acceleration_structure_build_sizes(
                    vk::AccelerationStructureBuildTypeKHR::DEVICE,
                    &asked,
                    &many,
                    &mut size,
                );
            }
            plans.push(Plan {
                shape: some.first().ok_or("a group of nothing")?.shape,
                row,
                what,
                many,
                size: up_to(size.acceleration_structure_size, APART),
                scratch: up_to(size.build_scratch_size, gpu.scratch_step),
            });
            row += group.len() as u32;
        }
        let rows = there.iter().flatten().filter_map(|n| pieces.get(*n));
        let rows: Vec<&Piece> = rows.collect();
        let mut made = Self {
            things: Vec::new(),
            rooms: Vec::new(),
            lists: Vec::new(),
            guard: None,
            met: Self::known(gpu, memory, scene, &rows)?,
        };
        if let Some(guard) = guard {
            let turns = (0..AHEAD).map(|now| made.room_for(gpu, memory, guard, now));
            made.guard = Some(Bends {
                row: rows.len() as u32,
                turns: turns.collect::<Result<_, _>>()?,
            });
        }
        if let Some(blocks) = &scene.blocks {
            // Of the rooms that share their place, first the ones that wait, each with its own
            // corners there; and the first ones last, for them to be left there.
            let of = |plan: &Plan| scene.group_of(plan.shape);
            let mut kept = Vec::new();
            for which in [2, 1] {
                blocks.bring(gpu, memory, which)?;
                let (own, rest) = plans.into_iter().partition(|plan| of(plan) == which);
                plans = rest;
                kept.push((which, made.written(gpu, memory, own)?));
            }
            made.share(gpu, memory, blocks, kept)?;
        }
        made.all_in_order(gpu, memory, &plans)?;
        for _ in 0..AHEAD {
            let list = made.list(gpu, memory)?;
            made.lists.push(list);
        }
        Ok(made)
    }

    /// A row for each of those shapes, in their order: a ray knows which thing it met and
    /// which of the shapes of the thing.
    fn known(
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        rows: &[&Piece],
    ) -> Result<Buffer, Error> {
        let all: Vec<_> = rows
            .iter()
            .filter_map(|piece| Some((piece, scene.shapes.get(piece.shape)?)))
            .map(|(piece, shape)| Met {
                first: piece.first,
                kind: shape.told.kind,
                flags: shape.told.flags,
                sheet: shape.told.sheet,
                maps: shape.told.maps,
                switch: shape.switch,
                turn: shape.told.turn,
                silver: shape.told.silver,
            })
            // The last row is the guard's, whether he is there or not.
            .chain([Met {
                kind: THE_GUARD,
                ..Met::zeroed()
            }])
            .collect();
        let usage = vk::BufferUsageFlags::STORAGE_BUFFER;
        memory.filled(gpu, "what rays meet", bytemuck::cast_slice(&all), usage)
    }

    /// As many as fit in each go, and then only what they turned out to need.
    fn all_in_order(&mut self, gpu: &Gpu, memory: &mut Memory, all: &[Plan]) -> Result<(), Error> {
        let mut left = all;
        while !left.is_empty() {
            let (mut to, mut room) = (0, 0);
            while let Some(plan) = left.get(to) {
                if to > 0 && room + plan.size > AT_ONCE {
                    break;
                }
                (to, room) = (to + 1, room + plan.size);
            }
            let (some, rest) = left.split_at(to);
            self.put_in_order(gpu, memory, some)?;
            left = rest;
        }
        Ok(())
    }

    /// Makes those, and leaves them written in the computer's own memory and nowhere else: how
    /// big each will be again is in what is written.
    fn written(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        plans: Vec<Plan>,
    ) -> Result<Written, Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let before = (self.things.len(), self.rooms.len());
        self.all_in_order(gpu, memory, &plans)?;
        let (things, rooms) = (
            self.things.split_off(before.0),
            self.rooms.split_off(before.1),
        );
        let handles: Vec<_> = things.iter().map(|thing| thing.handle).collect();
        let kind = vk::QueryType::ACCELERATION_STRUCTURE_SERIALIZATION_SIZE_KHR;
        let sizes = asked_of(gpu, memory, &handles, kind)?;
        let whole: u64 = sizes.iter().map(|size| up_to(*size, APART)).sum();
        let kept = crate::blocks::own(gpu, memory, "rays, waiting", whole + APART)?;
        let start = up_to(address(gpu, &kept), APART);
        let (mut at, mut places) = (0, Vec::new());
        for size in &sizes {
            places.push(at);
            at += up_to(*size, APART);
        }
        memory.at_once(gpu, |commands| {
            for (handle, at) in handles.iter().zip(&places) {
                let what = vk::CopyAccelerationStructureToMemoryInfoKHR::default()
                    .src(*handle)
                    .dst(vk::DeviceOrHostAddressKHR {
                        device_address: start + at,
                    })
                    .mode(vk::CopyAccelerationStructureModeKHR::SERIALIZE);
                // SAFETY: each has as much room as it said it would take.
                unsafe { with.cmd_copy_acceleration_structure_to_memory(commands, &what) };
            }
            let back = [vk::MemoryBarrier2::default()
                .src_stage_mask(BUILT.0)
                .src_access_mask(vk::AccessFlags2::MEMORY_WRITE)
                .dst_stage_mask(vk::PipelineStageFlags2::HOST)
                .dst_access_mask(vk::AccessFlags2::HOST_READ)];
            let back = vk::DependencyInfo::default().memory_barriers(&back);
            // SAFETY: as above.
            unsafe { gpu.device.cmd_pipeline_barrier2(commands, &back) };
        })?;
        let skipped = start - address(gpu, &kept);
        let told = kept.room.mapped_slice().ok_or("this can't be read")?;
        // After whose driver wrote it, how long it is, and then how big it was.
        let whole = |at: &u64| {
            let from = (skipped + at) as usize + 2 * vk::UUID_SIZE + 8;
            let eight = told.get(from..from + 8)?.first_chunk::<8>()?;
            Some(u64::from_le_bytes(*eight))
        };
        let whole: Option<Vec<u64>> = places.iter().map(whole).collect();
        let whole = whole.ok_or("a tree without its size")?;
        for handle in handles {
            // SAFETY: `at_once` has waited, and what is written is all that is needed of it.
            unsafe { with.destroy_acceleration_structure(handle, None) };
        }
        for room in rooms {
            memory.forget_buffer(gpu, room)?;
        }
        let trees = places.into_iter().zip(sizes).zip(whole);
        let trees = trees.zip(things).map(|(((from, size), whole), thing)| {
            let (shape, row) = (thing.shape, thing.row);
            (from, size, whole, (shape, row))
        });
        Ok(Written {
            trees: trees.collect(),
            kept,
            start,
        })
    }

    /// Room for those of one group or of the other, that take the same.
    fn share(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        blocks: &Blocks,
        groups: Vec<(u8, Written)>,
    ) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let all = |one: &Written| one.trees.iter().map(|tree| up_to(tree.2, APART)).sum();
        let most: u64 = groups.iter().map(|(_, one)| all(one)).max().unwrap_or(0);
        let on_card = MemoryLocation::GpuOnly;
        let room = memory.buffer(gpu, "rays, shared", most.max(APART), KEPT, on_card)?;
        for (which, written) in groups {
            let (mut at, mut trees) = (0, Vec::new());
            for (from, size, whole, (shape, row)) in written.trees {
                let plan = vk::AccelerationStructureCreateInfoKHR::default()
                    .buffer(room.handle)
                    .offset(at)
                    .size(whole)
                    .ty(vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL);
                // SAFETY: only one of the two that are there is ever used: see `blocks.rs`.
                let handle = unsafe { with.create_acceleration_structure(&plan, None)? };
                at += up_to(whole, APART);
                trees.push(Tree { from, size, handle });
                let asked = vk::AccelerationStructureDeviceAddressInfoKHR::default()
                    .acceleration_structure(handle);
                self.things.push(Together {
                    shape,
                    row,
                    handle,
                    // SAFETY: only a question.
                    place: unsafe { with.get_acceleration_structure_device_address(&asked) },
                });
            }
            blocks.grown(which, (written.kept, written.start), trees);
        }
        self.rooms.push(room);
        blocks.bring(gpu, memory, 1)
    }

    fn put_in_order(&mut self, gpu: &Gpu, memory: &mut Memory, some: &[Plan]) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let room = some.iter().map(|plan| plan.size).sum();
        let scratch = some.iter().map(|plan| plan.scratch).max().unwrap_or(0);
        let bottom = vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL;
        let rough = memory.buffer(
            gpu,
            "rays, being put in order",
            room,
            KEPT,
            MemoryLocation::GpuOnly,
        )?;
        let work = memory.buffer(
            gpu,
            "rays, scratch",
            scratch + gpu.scratch_step,
            WORK,
            MemoryLocation::GpuOnly,
        )?;
        let on = up_to(address(gpu, &work), gpu.scratch_step);
        let (mut at, mut handles) = (0, Vec::new());
        // Each in a go of its own, and not several at once: some drivers don't always end them
        // alike, and in two rounds a point here and there would differ. See `same.py`.
        for plan in some {
            let room = vk::AccelerationStructureCreateInfoKHR::default()
                .buffer(rough.handle)
                .offset(at)
                .size(plan.size)
                .ty(bottom);
            // SAFETY: that part of the buffer is nobody else's.
            let handle = unsafe { with.create_acceleration_structure(&room, None)? };
            handles.push(handle);
            let asked = [building(bottom)
                .geometries(&plan.what)
                .dst_acceleration_structure(handle)
                .scratch_data(vk::DeviceOrHostAddressKHR { device_address: on })];
            let each = plan.many.iter().map(|many| {
                vk::AccelerationStructureBuildRangeInfoKHR::default().primitive_count(*many)
            });
            let each: Vec<_> = each.collect();
            memory.at_once(gpu, |commands| {
                // SAFETY: `at_once` waits for all of this to end, and all it uses is alive
                // until then.
                unsafe { with.cmd_build_acceleration_structures(commands, &asked, &[&each]) };
            })?;
            at += plan.size;
        }
        let kind = vk::QueryType::ACCELERATION_STRUCTURE_COMPACTED_SIZE_KHR;
        let tight = asked_of(gpu, memory, &handles, kind)?;
        let all = tight.iter().map(|size| up_to(*size, APART)).sum();
        let kept = memory.buffer(gpu, "rays", all, KEPT, MemoryLocation::GpuOnly)?;
        let (mut at, mut fresh) = (0, Vec::new());
        for size in &tight {
            let plan = vk::AccelerationStructureCreateInfoKHR::default()
                .buffer(kept.handle)
                .offset(at)
                .size(*size)
                .ty(bottom);
            // SAFETY: as above.
            fresh.push(unsafe { with.create_acceleration_structure(&plan, None)? });
            at += up_to(*size, APART);
        }
        memory.at_once(gpu, |commands| {
            for (from, to) in handles.iter().zip(&fresh) {
                let copy = vk::CopyAccelerationStructureInfoKHR::default()
                    .src(*from)
                    .dst(*to)
                    .mode(vk::CopyAccelerationStructureModeKHR::COMPACT);
                // SAFETY: both are alive, and the second as big as the first asked.
                unsafe { with.cmd_copy_acceleration_structure(commands, &copy) };
            }
        })?;
        for (plan, handle) in some.iter().zip(fresh) {
            let asked = vk::AccelerationStructureDeviceAddressInfoKHR::default()
                .acceleration_structure(handle);
            self.things.push(Together {
                shape: plan.shape,
                row: plan.row,
                handle,
                // SAFETY: only a question.
                place: unsafe { with.get_acceleration_structure_device_address(&asked) },
            });
        }
        for handle in handles {
            // SAFETY: its copy is what is used from here on.
            unsafe { with.destroy_acceleration_structure(handle, None) };
        }
        memory.forget_buffer(gpu, rough)?;
        memory.forget_buffer(gpu, work)?;
        self.rooms.push(kept);
        Ok(())
    }

    /// Room for the guard as he is in that turn.
    fn room_for(
        &self,
        gpu: &Gpu,
        memory: &mut Memory,
        guard: &Guard,
        now: usize,
    ) -> Result<Bent, Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let what = [of_him(gpu, guard, now)?];
        let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
        // SAFETY: only a question.
        unsafe {
            with.get_acceleration_structure_build_sizes(
                vk::AccelerationStructureBuildTypeKHR::DEVICE,
                &bending(&what),
                &[guard.count / 3],
                &mut size,
            );
        }
        let on_card = MemoryLocation::GpuOnly;
        let whole = size.acceleration_structure_size;
        let room = memory.buffer(gpu, "rays, the guard", whole, KEPT, on_card)?;
        let work = size.build_scratch_size.max(size.update_scratch_size) + gpu.scratch_step;
        let scratch = memory.buffer(gpu, "rays, scratch", work, WORK, on_card)?;
        let plan = vk::AccelerationStructureCreateInfoKHR::default()
            .buffer(room.handle)
            .size(whole)
            .ty(vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL);
        // SAFETY: the buffer is all of it for this.
        let handle = unsafe { with.create_acceleration_structure(&plan, None)? };
        let asked =
            vk::AccelerationStructureDeviceAddressInfoKHR::default().acceleration_structure(handle);
        Ok(Bent {
            handle,
            // SAFETY: only a question.
            place: unsafe { with.get_acceleration_structure_device_address(&asked) },
            room,
            scratch,
        })
    }

    /// Puts the guard's triangles in order as he is in that turn. The first time, standing as
    /// he was made in all of them; from then on his triangles only go where they go, and two
    /// rounds find the same ones.
    pub fn bend(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        (guard, now): (&Guard, usize),
        first: bool,
    ) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let Some(bends) = &self.guard else {
            return Ok(());
        };
        let bent = bends.turns.get(now).ok_or("no such turn")?;
        let what = [of_him(gpu, guard, now)?];
        let on = up_to(address(gpu, &bent.scratch), gpu.scratch_step);
        let mut asked = bending(&what)
            .dst_acceleration_structure(bent.handle)
            .scratch_data(vk::DeviceOrHostAddressKHR { device_address: on });
        if !first {
            asked = asked
                .mode(vk::BuildAccelerationStructureModeKHR::UPDATE)
                .src_acceleration_structure(bent.handle);
        }
        let range =
            [vk::AccelerationStructureBuildRangeInfoKHR::default()
                .primitive_count(guard.count / 3)];
        // SAFETY: the caller is recording these commands, this turn has been waited for and
        // the guard has been bent.
        unsafe { with.cmd_build_acceleration_structures(commands, &[asked], &[&range]) };
        wait(gpu, commands, BUILT, COPIED);
        Ok(())
    }

    /// Room for the list of a picture.
    fn list(&self, gpu: &Gpu, memory: &mut Memory) -> Result<List, Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let many = self.many();
        let top = vk::AccelerationStructureTypeKHR::TOP_LEVEL;
        let what = places_at(0);
        let asked = building(top).geometries(&what);
        let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
        // SAFETY: only a question.
        unsafe {
            with.get_acceleration_structure_build_sizes(
                vk::AccelerationStructureBuildTypeKHR::DEVICE,
                &asked,
                &[many],
                &mut size,
            );
        }
        let each = std::mem::size_of::<vk::AccelerationStructureInstanceKHR>() as u64;
        let read = vk::BufferUsageFlags::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR
            | vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS;
        let on_card = MemoryLocation::GpuOnly;
        let room = memory.buffer(
            gpu,
            "rays, list",
            size.acceleration_structure_size,
            KEPT,
            on_card,
        )?;
        let plan = vk::AccelerationStructureCreateInfoKHR::default()
            .buffer(room.handle)
            .size(size.acceleration_structure_size)
            .ty(top);
        Ok(List {
            // SAFETY: the buffer is all of it for this.
            handle: unsafe { with.create_acceleration_structure(&plan, None)? },
            room,
            places: memory.buffer(
                gpu,
                "rays, places",
                (each * many as u64).max(each) + 16,
                read,
                MemoryLocation::CpuToGpu,
            )?,
            scratch: memory.buffer(
                gpu,
                "rays, scratch",
                size.build_scratch_size + gpu.scratch_step,
                WORK,
                on_card,
            )?,
        })
    }

    /// How many things there are in a list.
    fn many(&self) -> u32 {
        self.things.len() as u32 + u32::from(self.guard.is_some())
    }

    /// The list the programs read in that turn.
    pub fn listed(&self, now: usize) -> Option<vk::AccelerationStructureKHR> {
        self.lists.get(now).map(|list| list.handle)
    }

    /// Where everything is in this picture. It goes before anything that traces.
    pub fn draw(
        &mut self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        (scene, moved): (&Scene, &Moved),
        now: usize,
    ) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let list = self.lists.get_mut(now).ok_or("no such turn")?;
        let start = address(gpu, &list.places);
        let skipped = up_to(start, 16) - start;
        let mut told = vec![0u8; skipped as usize];
        // Of the rooms that share their place, only the ones that are there.
        let there = self.things.iter().filter(|one| scene.is_there(one.shape));
        for thing in there {
            let shape = scene.shapes.get(thing.shape).ok_or("no such shape")?;
            let turned = moved.of(shape).map_or(Mat4::IDENTITY, |(_, is)| is);
            // By rows, and without the last one.
            let rows = turned.transpose().to_cols_array();
            let mut matrix = [0.0; 12];
            matrix.copy_from_slice(rows.get(..12).ok_or("a matrix has sixteen")?);
            let mask = met_by(shape);
            let how = BOTH_SIDES | if mask == DIM { LOOKED_AT } else { WHOLE };
            let each = Placed {
                matrix,
                which: thing.row | mask << 24,
                how: how << 24,
                place: thing.place,
            };
            told.extend_from_slice(bytemuck::bytes_of(&each));
        }
        if let Some(bends) = &self.guard {
            let bent = bends.turns.get(now).ok_or("no such turn")?;
            // His corners already are where they are in the scene.
            let each = Placed {
                matrix: [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0.],
                which: bends.row | HIM << 24,
                how: (BOTH_SIDES | WHOLE) << 24,
                place: bent.place,
            };
            told.extend_from_slice(bytemuck::bytes_of(&each));
        }
        let many = (told.len() - skipped as usize) / std::mem::size_of::<Placed>();
        let many = many as u32;
        crate::memory::copy_in(&mut list.places, &told)?;
        let what = places_at(start + skipped);
        let scratch = up_to(address(gpu, &list.scratch), gpu.scratch_step);
        let asked = [building(vk::AccelerationStructureTypeKHR::TOP_LEVEL)
            .geometries(&what)
            .dst_acceleration_structure(list.handle)
            .scratch_data(vk::DeviceOrHostAddressKHR {
                device_address: scratch,
            })];
        let range = [vk::AccelerationStructureBuildRangeInfoKHR::default().primitive_count(many)];
        // SAFETY: the caller is recording these commands, and this turn's list
        // has been waited for.
        unsafe { with.cmd_build_acceleration_structures(commands, &asked, &[&range]) };
        wait(gpu, commands, BUILT, TRACED);
        Ok(())
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let lists = self.lists.iter().map(|list| list.handle);
        let bent = self.guard.into_iter().flat_map(|bends| bends.turns);
        let bent: Vec<_> = bent.collect();
        let things = self.things.iter().map(|thing| thing.handle);
        for handle in things.chain(lists).chain(bent.iter().map(|one| one.handle)) {
            // SAFETY: only called with the card idle.
            unsafe { with.destroy_acceleration_structure(handle, None) };
        }
        for one in bent {
            memory.forget_buffer(gpu, one.room)?;
            memory.forget_buffer(gpu, one.scratch)?;
        }
        memory.forget_buffer(gpu, self.met)?;
        for room in self.rooms {
            memory.forget_buffer(gpu, room)?;
        }
        for list in self.lists {
            memory.forget_buffer(gpu, list.room)?;
            memory.forget_buffer(gpu, list.places)?;
            memory.forget_buffer(gpu, list.scratch)?;
        }
        Ok(())
    }
}

/// Some that wait in the computer's own memory: from where each is written and how long, how big
/// it will be again, and its shape and its row; and where the first of them is for the card.
struct Written {
    trees: Vec<(u64, u64, u64, (usize, u32))>,
    kept: Buffer,
    start: u64,
}

/// What the card says of each of those: how big it would be, tight or written.
fn asked_of(
    gpu: &Gpu,
    memory: &Memory,
    handles: &[vk::AccelerationStructureKHR],
    kind: vk::QueryType,
) -> Result<Vec<u64>, Error> {
    let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
    let pool = vk::QueryPoolCreateInfo::default()
        .query_type(kind)
        .query_count(handles.len() as u32);
    // SAFETY: it is destroyed below, once it has been read.
    let pool = unsafe { gpu.device.create_query_pool(&pool, None)? };
    memory.at_once(gpu, |commands| {
        // SAFETY: as above, and they were made before this.
        unsafe {
            (gpu.device).cmd_reset_query_pool(commands, pool, 0, handles.len() as u32);
            wait(gpu, commands, BUILT, COPIED);
            with.cmd_write_acceleration_structures_properties(commands, handles, kind, pool, 0);
        }
    })?;
    let mut told = vec![0u64; handles.len()];
    let how = vk::QueryResultFlags::TYPE_64 | vk::QueryResultFlags::WAIT;
    // SAFETY: as many numbers as there is room for, already worked out.
    unsafe {
        gpu.device.get_query_pool_results(pool, 0, &mut told, how)?;
        gpu.device.destroy_query_pool(pool, None);
    }
    Ok(told)
}

/// What one of them will be made of, before it is.
struct Plan<'a> {
    shape: usize,
    row: u32,
    what: Vec<vk::AccelerationStructureGeometryKHR<'a>>,
    /// How many triangles each of its shapes has.
    many: Vec<u32>,
    size: u64,
    scratch: u64,
}

/// `VkAccelerationStructureInstanceKHR`, in plain numbers.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Placed {
    matrix: [f32; 12],
    /// The row of its first shape and, in its last byte, what can meet it.
    which: u32,
    how: u32,
    place: u64,
}

/// Which rays can meet it: the same as in `rays.glsl`.
const SOLID: u32 = 1;
const DIM: u32 = 2;
const CARD: u32 = 4;
const LETS_BY: u32 = 8;
const HIM: u32 = 16;
/// What kind of thing the guard is: as `traced.glsl` has it.
const THE_GUARD: u32 = 99;
/// Both sides of every triangle are met. Of what is solid none lets a ray through;
/// of the rest, whoever traces it says.
const BOTH_SIDES: u32 = vk::GeometryInstanceFlagsKHR::TRIANGLE_FACING_CULL_DISABLE.as_raw();
const WHOLE: u32 = vk::GeometryInstanceFlagsKHR::FORCE_OPAQUE.as_raw();
const LOOKED_AT: u32 = vk::GeometryInstanceFlagsKHR::FORCE_NO_OPAQUE.as_raw();

const KEPT: vk::BufferUsageFlags = vk::BufferUsageFlags::from_raw(
    vk::BufferUsageFlags::ACCELERATION_STRUCTURE_STORAGE_KHR.as_raw()
        | vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS.as_raw(),
);
const WORK: vk::BufferUsageFlags = vk::BufferUsageFlags::from_raw(
    vk::BufferUsageFlags::STORAGE_BUFFER.as_raw()
        | vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS.as_raw(),
);

type Moment = (vk::PipelineStageFlags2, vk::AccessFlags2);
const BUILT: Moment = (
    vk::PipelineStageFlags2::ACCELERATION_STRUCTURE_BUILD_KHR,
    vk::AccessFlags2::ACCELERATION_STRUCTURE_WRITE_KHR,
);
const COPIED: Moment = (
    vk::PipelineStageFlags2::ACCELERATION_STRUCTURE_BUILD_KHR,
    vk::AccessFlags2::ACCELERATION_STRUCTURE_READ_KHR,
);
const TRACED: Moment = (
    vk::PipelineStageFlags2::from_raw(
        vk::PipelineStageFlags2::FRAGMENT_SHADER.as_raw()
            | vk::PipelineStageFlags2::COMPUTE_SHADER.as_raw(),
    ),
    vk::AccessFlags2::ACCELERATION_STRUCTURE_READ_KHR,
);

/// The guard's triangles, as he is in that turn.
fn of_him<'a>(
    gpu: &Gpu,
    guard: &Guard,
    now: usize,
) -> Result<vk::AccelerationStructureGeometryKHR<'a>, Error> {
    let bent = guard.bent.get(now).ok_or("no such turn")?;
    let what = vk::AccelerationStructureGeometryTrianglesDataKHR::default()
        .vertex_format(vk::Format::R32G32B32_SFLOAT)
        .vertex_data(vk::DeviceOrHostAddressConstKHR {
            device_address: address(gpu, bent),
        })
        .vertex_stride(guard::BENT)
        .max_vertex(guard.many.saturating_sub(1))
        .index_type(vk::IndexType::UINT32)
        .index_data(vk::DeviceOrHostAddressConstKHR {
            device_address: address(gpu, &guard.order),
        });
    Ok(vk::AccelerationStructureGeometryKHR::default()
        .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
        .geometry(vk::AccelerationStructureGeometryDataKHR { triangles: what })
        .flags(vk::GeometryFlagsKHR::OPAQUE))
}

/// How what bends is put in order: for it to be put right in every picture.
fn bending<'a>(
    what: &'a [vk::AccelerationStructureGeometryKHR<'a>],
) -> vk::AccelerationStructureBuildGeometryInfoKHR<'a> {
    building(vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL)
        .flags(
            vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_BUILD
                | vk::BuildAccelerationStructureFlagsKHR::ALLOW_UPDATE,
        )
        .geometries(what)
}

fn wait(gpu: &Gpu, commands: vk::CommandBuffer, before: Moment, after: Moment) {
    let barrier = [vk::MemoryBarrier2::default()
        .src_stage_mask(before.0)
        .src_access_mask(before.1)
        .dst_stage_mask(after.0)
        .dst_access_mask(after.1)];
    let all = vk::DependencyInfo::default().memory_barriers(&barrier);
    // SAFETY: the caller is recording these commands.
    unsafe { gpu.device.cmd_pipeline_barrier2(commands, &all) };
}

fn building<'a>(
    kind: vk::AccelerationStructureTypeKHR,
) -> vk::AccelerationStructureBuildGeometryInfoKHR<'a> {
    // What doesn't change is put in the order that is quickest to trace, each thing in a go of
    // its own (see `put_in_order`): several at once, and where a ray meets two things at the
    // same place it was one or the other, and two rounds weren't alike. The list is made again
    // in every picture, with others being drawn, and so it is the plain one. Even so, now and
    // then a few points of a round change by one step, and with the plain order for all of it
    // they do too: that is from something else, not found yet. See `same.py`.
    let flags = if kind == vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL {
        vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_TRACE
            | vk::BuildAccelerationStructureFlagsKHR::ALLOW_COMPACTION
    } else {
        vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_BUILD
    };
    vk::AccelerationStructureBuildGeometryInfoKHR::default()
        .ty(kind)
        .flags(flags)
        .mode(vk::BuildAccelerationStructureModeKHR::BUILD)
}

fn places_at<'a>(place: u64) -> [vk::AccelerationStructureGeometryKHR<'a>; 1] {
    let instances = vk::AccelerationStructureGeometryInstancesDataKHR::default().data(
        vk::DeviceOrHostAddressConstKHR {
            device_address: place,
        },
    );
    [vk::AccelerationStructureGeometryKHR::default()
        .geometry_type(vk::GeometryTypeKHR::INSTANCES)
        .geometry(vk::AccelerationStructureGeometryDataKHR { instances })]
}

/// What the card has to have for all this, by the names of its extensions.
pub const NEEDED: [&std::ffi::CStr; 3] = [
    khr::acceleration_structure::NAME,
    khr::ray_query::NAME,
    khr::deferred_host_operations::NAME,
];

#[cfg(test)]
mod tests {
    use super::*;

    /// The card reads them as Vulkan lays them out, byte by byte.
    #[test]
    fn a_place_is_laid_out_as_vulkan_has_it() {
        let theirs = std::mem::size_of::<vk::AccelerationStructureInstanceKHR>();
        assert_eq!(std::mem::size_of::<Placed>(), theirs);
        assert_eq!(std::mem::offset_of!(Placed, which), 48);
        assert_eq!(std::mem::offset_of!(Placed, place), 56);
    }

    /// What stays goes with its like, up to so many; what moves, by itself; and all of them
    /// are there once.
    #[test]
    fn what_stays_goes_together() {
        let all = vec![
            (0, 10, Some("a")),
            (1, 10, None),
            (2, 10, Some("b")),
            (3, 10, Some("a")),
            (4, MOST, Some("a")),
            (5, 10, None),
            (6, 10, Some("b")),
        ];
        let made = gathered(all);
        assert_eq!(made, [vec![1], vec![5], vec![0, 3], vec![4], vec![2, 6]]);
    }

    #[test]
    fn sizes_go_up_to_the_next_step() {
        assert_eq!([0, 1, 256, 257].map(|n| up_to(n, 256)), [0, 256, 256, 512]);
    }
}
