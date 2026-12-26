//! What rays are traced through: the triangles of each solid shape, put in order
//! once for the card to find quickly the one a ray meets, and a list of where
//! each shape is, made again in every picture because some of them turn. The
//! programs that trace them are in `rays.glsl`.

use ash::{khr, vk};
use bytemuck::{Pod, Zeroable};
use glam::Mat4;
use gpu_allocator::MemoryLocation;

use crate::gpu::{Error, Gpu};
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

pub struct Rays {
    /// Which shapes there are and what each was made into.
    shapes: Vec<(usize, vk::AccelerationStructureKHR, u64)>,
    rooms: Vec<Buffer>,
    lists: Vec<List>,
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

impl Rays {
    pub fn new(gpu: &Gpu, memory: &mut Memory, scene: &Scene) -> Result<Self, Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let there: Vec<usize> = (0..scene.shapes.len())
            .filter(|n| scene.shapes.get(*n).is_some_and(is_met))
            .collect();
        let (points, order) = (address(gpu, &scene.points), address(gpu, &scene.order));
        let shape_of = |n: usize| scene.shapes.get(n).ok_or("no such shape");
        let triangles = |shape: &Shape| {
            let what = vk::AccelerationStructureGeometryTrianglesDataKHR::default()
                .vertex_format(vk::Format::R32G32B32_SFLOAT)
                .vertex_data(vk::DeviceOrHostAddressConstKHR {
                    device_address: points,
                })
                .vertex_stride(crate::scene::POINT as u64)
                .max_vertex(scene.used.saturating_sub(1))
                .index_type(vk::IndexType::UINT32)
                .index_data(vk::DeviceOrHostAddressConstKHR {
                    device_address: order + shape.first as u64 * 4,
                });
            [vk::AccelerationStructureGeometryKHR::default()
                .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
                .geometry(vk::AccelerationStructureGeometryDataKHR { triangles: what })
                .flags(vk::GeometryFlagsKHR::OPAQUE)]
        };
        let bottom = vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL;
        let mut sizes = Vec::new();
        for n in &there {
            let shape = shape_of(*n)?;
            let what = triangles(shape);
            let asked = building(bottom).geometries(&what);
            let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
            // SAFETY: only a question about how much room it would take.
            unsafe {
                with.get_acceleration_structure_build_sizes(
                    vk::AccelerationStructureBuildTypeKHR::DEVICE,
                    &asked,
                    &[shape.count / 3],
                    &mut size,
                );
            }
            sizes.push((
                up_to(size.acceleration_structure_size, APART),
                up_to(size.build_scratch_size, gpu.scratch_step),
            ));
        }
        let mut made = Self {
            shapes: Vec::new(),
            rooms: Vec::new(),
            lists: Vec::new(),
            met: Self::known(gpu, memory, scene)?,
        };
        // As many as fit in each go, and then only what they turned out to need.
        let mut from = 0;
        while from < there.len() {
            let (mut to, mut room, mut scratch) = (from, 0, 0);
            while let Some((size, needs)) = sizes.get(to) {
                if to > from && room + size > AT_ONCE {
                    break;
                }
                (to, room, scratch) = (to + 1, room + size, scratch + needs);
            }
            let some: Vec<_> = there[from..to].iter().zip(&sizes[from..to]).collect();
            made.put_in_order(gpu, memory, (&some, room, scratch), |n| {
                let shape = shape_of(n)?;
                Ok((triangles(shape), shape.count / 3))
            })?;
            from = to;
        }
        for _ in 0..AHEAD {
            let list = made.list(gpu, memory)?;
            made.lists.push(list);
        }
        Ok(made)
    }

    /// A row for each shape, by its number.
    fn known(gpu: &Gpu, memory: &mut Memory, scene: &Scene) -> Result<Buffer, Error> {
        let all: Vec<_> = scene
            .shapes
            .iter()
            .map(|shape| Met {
                first: shape.first,
                kind: shape.told.kind,
                flags: shape.told.flags,
                sheet: shape.told.sheet,
                maps: shape.told.maps,
                switch: shape.switch,
                turn: shape.told.turn,
                silver: shape.told.silver,
            })
            .collect();
        let usage = vk::BufferUsageFlags::STORAGE_BUFFER;
        memory.filled(gpu, "what rays meet", bytemuck::cast_slice(&all), usage)
    }

    #[allow(clippy::type_complexity)]
    fn put_in_order<'a>(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        (some, room, scratch): (&[(&usize, &(u64, u64))], u64, u64),
        what: impl Fn(usize) -> Result<([vk::AccelerationStructureGeometryKHR<'a>; 1], u32), Error>,
    ) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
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
        let mut whats = Vec::new();
        for (n, _) in some {
            whats.push(what(**n)?);
        }
        let (mut at, mut on) = (0, up_to(address(gpu, &work), gpu.scratch_step));
        let (mut handles, mut asked, mut ranges) = (Vec::new(), Vec::new(), Vec::new());
        for ((_, (size, needs)), (geometry, count)) in some.iter().zip(&whats) {
            let plan = vk::AccelerationStructureCreateInfoKHR::default()
                .buffer(rough.handle)
                .offset(at)
                .size(*size)
                .ty(bottom);
            // SAFETY: that part of the buffer is nobody else's.
            let handle = unsafe { with.create_acceleration_structure(&plan, None)? };
            handles.push(handle);
            asked.push(
                building(bottom)
                    .geometries(geometry)
                    .dst_acceleration_structure(handle)
                    .scratch_data(vk::DeviceOrHostAddressKHR { device_address: on }),
            );
            ranges.push([
                vk::AccelerationStructureBuildRangeInfoKHR::default().primitive_count(*count)
            ]);
            (at, on) = (at + size, on + needs);
        }
        let ranges: Vec<&[_]> = ranges.iter().map(|range| &range[..]).collect();
        let kind = vk::QueryType::ACCELERATION_STRUCTURE_COMPACTED_SIZE_KHR;
        let pool = vk::QueryPoolCreateInfo::default()
            .query_type(kind)
            .query_count(handles.len() as u32);
        // SAFETY: it is destroyed below, once it has been read.
        let pool = unsafe { gpu.device.create_query_pool(&pool, None)? };
        memory.at_once(gpu, |commands| {
            // SAFETY: `at_once` waits for all of this to end, and all it uses is
            // alive until then.
            unsafe {
                gpu.device
                    .cmd_reset_query_pool(commands, pool, 0, handles.len() as u32);
                with.cmd_build_acceleration_structures(commands, &asked, &ranges);
                wait(gpu, commands, BUILT, COPIED);
                with.cmd_write_acceleration_structures_properties(
                    commands, &handles, kind, pool, 0,
                );
            }
        })?;
        let mut tight = vec![0u64; handles.len()];
        let how = vk::QueryResultFlags::TYPE_64 | vk::QueryResultFlags::WAIT;
        // SAFETY: as many numbers as there is room for, already worked out.
        unsafe {
            gpu.device
                .get_query_pool_results(pool, 0, &mut tight, how)?;
            gpu.device.destroy_query_pool(pool, None);
        }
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
        for ((n, _), handle) in some.iter().zip(&fresh) {
            let asked = vk::AccelerationStructureDeviceAddressInfoKHR::default()
                .acceleration_structure(*handle);
            // SAFETY: only a question.
            let place = unsafe { with.get_acceleration_structure_device_address(&asked) };
            self.shapes.push((**n, *handle, place));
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

    /// Room for the list of a picture.
    fn list(&self, gpu: &Gpu, memory: &mut Memory) -> Result<List, Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let many = self.shapes.len() as u32;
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
        for (n, _, place) in &self.shapes {
            let shape = scene.shapes.get(*n).ok_or("no such shape")?;
            let turned = moved.of(shape).map_or(Mat4::IDENTITY, |(_, is)| is);
            // By rows, and without the last one.
            let rows = turned.transpose().to_cols_array();
            let mut matrix = [0.0; 12];
            matrix.copy_from_slice(rows.get(..12).ok_or("a matrix has sixteen")?);
            let (mask, how) = if dims(shape) {
                (DIM, BOTH_SIDES | LOOKED_AT)
            } else {
                let solid = if shape.card() { CARD } else { SOLID };
                (solid, BOTH_SIDES | WHOLE)
            };
            let each = Placed {
                matrix,
                which: *n as u32 | mask << 24,
                how: how << 24,
                place: *place,
            };
            told.extend_from_slice(bytemuck::bytes_of(&each));
        }
        crate::memory::copy_in(&mut list.places, &told)?;
        let what = places_at(start + skipped);
        let scratch = up_to(address(gpu, &list.scratch), gpu.scratch_step);
        let asked = [building(vk::AccelerationStructureTypeKHR::TOP_LEVEL)
            .geometries(&what)
            .dst_acceleration_structure(list.handle)
            .scratch_data(vk::DeviceOrHostAddressKHR {
                device_address: scratch,
            })];
        let range = [vk::AccelerationStructureBuildRangeInfoKHR::default()
            .primitive_count(self.shapes.len() as u32)];
        // SAFETY: the caller is recording these commands, and this turn's list
        // has been waited for.
        unsafe { with.cmd_build_acceleration_structures(commands, &asked, &[&range]) };
        wait(gpu, commands, BUILT, TRACED);
        Ok(())
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        let with = gpu.rays.as_ref().ok_or("this card traces no rays")?;
        let lists = self.lists.iter().map(|list| list.handle);
        for handle in self
            .shapes
            .iter()
            .map(|(_, handle, _)| *handle)
            .chain(lists)
        {
            // SAFETY: only called with the card idle.
            unsafe { with.destroy_acceleration_structure(handle, None) };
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

/// `VkAccelerationStructureInstanceKHR`, in plain numbers.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Placed {
    matrix: [f32; 12],
    /// The shape's number and, in its last byte, what can meet it.
    which: u32,
    how: u32,
    place: u64,
}

/// Which rays can meet it: the same as in `rays.glsl`.
const SOLID: u32 = 1;
const DIM: u32 = 2;
const CARD: u32 = 4;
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
    vk::PipelineStageFlags2::FRAGMENT_SHADER,
    vk::AccessFlags2::ACCELERATION_STRUCTURE_READ_KHR,
);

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
    let fast = vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_TRACE;
    let flags = if kind == vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL {
        fast | vk::BuildAccelerationStructureFlagsKHR::ALLOW_COMPACTION
    } else {
        fast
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

    #[test]
    fn sizes_go_up_to_the_next_step() {
        assert_eq!([0, 1, 256, 257].map(|n| up_to(n, 256)), [0, 256, 256, 512]);
    }
}
