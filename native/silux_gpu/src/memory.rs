//! The card's memory: buffers, images, and sending things to them.

use ash::vk;
use gpu_allocator::vulkan::{
    Allocation, AllocationCreateDesc, AllocationScheme, Allocator, AllocatorCreateDesc,
};
use gpu_allocator::MemoryLocation;

use crate::draw::{NEW, READ, SEEN};
use crate::gpu::{Error, Gpu};
use crate::whole;

pub struct Buffer {
    pub handle: vk::Buffer,
    pub room: Allocation,
}

pub struct Image {
    pub handle: vk::Image,
    pub view: vk::ImageView,
    room: Allocation,
}

pub struct Memory {
    allocator: Allocator,
    pool: vk::CommandPool,
}

/// What an image is like, for the ones the engine makes.
#[derive(Clone, Copy)]
pub struct Like {
    pub format: vk::Format,
    pub size: vk::Extent3D,
    pub levels: u32,
    /// One, or six to each place something is seen all round from.
    pub layers: u32,
    pub samples: vk::SampleCountFlags,
    pub usage: vk::ImageUsageFlags,
    pub aspect: vk::ImageAspectFlags,
}

impl Like {
    pub fn flat(format: vk::Format, width: u32, height: u32, usage: vk::ImageUsageFlags) -> Self {
        Self {
            format,
            size: vk::Extent3D {
                width,
                height,
                depth: 1,
            },
            levels: 1,
            layers: 1,
            samples: vk::SampleCountFlags::TYPE_1,
            usage,
            aspect: vk::ImageAspectFlags::COLOR,
        }
    }
}

const AMD: u32 = 0x1002;

/// How much memory of its own the card has, in bytes; an integrated one, how much of the
/// computer's it may take.
pub fn size(gpu: &Gpu) -> u64 {
    // SAFETY: only a question about a card that is there.
    let memory = unsafe {
        gpu.instance
            .get_physical_device_memory_properties(gpu.card.handle)
    };
    let all = memory.memory_heaps_as_slice().iter();
    let own = all.filter(|heap| heap.flags.contains(vk::MemoryHeapFlags::DEVICE_LOCAL));
    own.map(|heap| heap.size).max().unwrap_or_default()
}

/// Where an image goes. All of the card's own memory, but for one case: on an
/// RX 9070 XT with RADV 26.3.3, while another program computes with ROCm, now
/// and then a block of an image with several samples to a point comes out
/// scrambled (98 pictures in 500; none in 500 beside another one that draws,
/// at the same watts). It only happens in memory the card compresses, and RADV
/// compresses all that the processor can't see. So there it asks for the kind
/// it can see, where there is plenty: a test has to give the same picture
/// whatever else is running.
fn place_for(gpu: &Gpu, like: &Like, needs: &vk::MemoryRequirements) -> MemoryLocation {
    let colour = like.aspect == vk::ImageAspectFlags::COLOR;
    if gpu.card.vendor != AMD || !colour || like.samples == vk::SampleCountFlags::TYPE_1 {
        return MemoryLocation::GpuOnly;
    }
    // SAFETY: only a question about a card that is there.
    let memory = unsafe {
        gpu.instance
            .get_physical_device_memory_properties(gpu.card.handle)
    };
    let seen = vk::MemoryPropertyFlags::DEVICE_LOCAL
        | vk::MemoryPropertyFlags::HOST_VISIBLE
        | vk::MemoryPropertyFlags::HOST_COHERENT;
    let there = memory.memory_types_as_slice().iter().enumerate();
    let fits = there
        .filter(|(n, kind)| {
            needs.memory_type_bits >> n & 1 == 1 && kind.property_flags.contains(seen)
        })
        .filter_map(|(_, kind)| memory.memory_heaps.get(kind.heap_index as usize))
        // Without Resizable BAR there are only 256 MB of it.
        .any(|heap| heap.size / 4 > needs.size);
    if fits {
        MemoryLocation::CpuToGpu
    } else {
        MemoryLocation::GpuOnly
    }
}

impl Memory {
    pub fn new(gpu: &Gpu) -> Result<Self, Error> {
        let allocator = Allocator::new(&AllocatorCreateDesc {
            instance: gpu.instance.clone(),
            device: gpu.device.clone(),
            physical_device: gpu.card.handle,
            debug_settings: Default::default(),
            buffer_device_address: gpu.rays.is_some(),
            allocation_sizes: Default::default(),
        })?;
        let pool = vk::CommandPoolCreateInfo::default().queue_family_index(gpu.family);
        // SAFETY: the device is alive; it is destroyed in `close`.
        let pool = unsafe { gpu.device.create_command_pool(&pool, None)? };
        Ok(Self { allocator, pool })
    }

    pub fn buffer(
        &mut self,
        gpu: &Gpu,
        name: &str,
        size: u64,
        usage: vk::BufferUsageFlags,
        location: MemoryLocation,
    ) -> Result<Buffer, Error> {
        let asked = vk::BufferCreateInfo::default().size(size).usage(usage);
        // SAFETY: made and bound once, before anybody uses it.
        unsafe {
            let handle = gpu.device.create_buffer(&asked, None)?;
            let room = self.allocator.allocate(&AllocationCreateDesc {
                name,
                requirements: gpu.device.get_buffer_memory_requirements(handle),
                location,
                linear: true,
                allocation_scheme: AllocationScheme::GpuAllocatorManaged,
            })?;
            gpu.device
                .bind_buffer_memory(handle, room.memory(), room.offset())?;
            Ok(Buffer { handle, room })
        }
    }

    pub fn image(&mut self, gpu: &Gpu, name: &str, like: Like) -> Result<Image, Error> {
        let deep = like.size.depth > 1;
        let round = like.layers >= 6;
        let asked = vk::ImageCreateInfo::default()
            .flags(if round {
                vk::ImageCreateFlags::CUBE_COMPATIBLE
            } else {
                vk::ImageCreateFlags::empty()
            })
            .image_type(if deep {
                vk::ImageType::TYPE_3D
            } else {
                vk::ImageType::TYPE_2D
            })
            .format(like.format)
            .extent(like.size)
            .mip_levels(like.levels)
            .array_layers(like.layers)
            .samples(like.samples)
            .tiling(vk::ImageTiling::OPTIMAL)
            .usage(like.usage);
        // SAFETY: made and bound once, before anybody uses it.
        unsafe {
            let handle = gpu.device.create_image(&asked, None)?;
            let requirements = gpu.device.get_image_memory_requirements(handle);
            let room = self.allocator.allocate(&AllocationCreateDesc {
                name,
                requirements,
                location: place_for(gpu, &like, &requirements),
                linear: false,
                allocation_scheme: AllocationScheme::GpuAllocatorManaged,
            })?;
            gpu.device
                .bind_image_memory(handle, room.memory(), room.offset())?;
            let kind = if deep {
                vk::ImageViewType::TYPE_3D
            } else if round {
                vk::ImageViewType::CUBE_ARRAY
            } else {
                vk::ImageViewType::TYPE_2D
            };
            let view = vk::ImageViewCreateInfo::default()
                .image(handle)
                .view_type(kind)
                .format(like.format)
                .subresource_range(whole(like.aspect));
            let view = gpu.device.create_image_view(&view, None)?;
            Ok(Image { handle, view, room })
        }
    }

    /// Records something, sends it and waits: for loading, never for drawing.
    pub fn at_once(&self, gpu: &Gpu, record: impl FnOnce(vk::CommandBuffer)) -> Result<(), Error> {
        let asked = vk::CommandBufferAllocateInfo::default()
            .command_pool(self.pool)
            .command_buffer_count(1);
        let once = vk::CommandBufferBeginInfo::default()
            .flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT);
        // SAFETY: what `record` uses is alive until the wait at the end.
        unsafe {
            let commands = gpu.device.allocate_command_buffers(&asked)?;
            gpu.device.begin_command_buffer(commands[0], &once)?;
            record(commands[0]);
            gpu.device.end_command_buffer(commands[0])?;
            let sent = [vk::CommandBufferSubmitInfo::default().command_buffer(commands[0])];
            let work = [vk::SubmitInfo2::default().command_buffer_infos(&sent)];
            gpu.device
                .queue_submit2(gpu.queue, &work, vk::Fence::null())?;
            gpu.device.queue_wait_idle(gpu.queue)?;
            gpu.device.free_command_buffers(self.pool, &commands);
        }
        Ok(())
    }

    /// What `draw` leaves on a flat image, four bytes to a point. It is told which way to
    /// leave it, and says which image it was.
    pub fn read_back(
        &mut self,
        gpu: &Gpu,
        like: Like,
        draw: impl FnOnce(vk::CommandBuffer, vk::ImageLayout) -> Result<vk::Image, Error>,
    ) -> Result<Vec<u8>, Error> {
        let from = vk::ImageLayout::TRANSFER_SRC_OPTIMAL;
        let bytes = like.size.width as u64 * like.size.height as u64 * 4;
        let to = vk::BufferUsageFlags::TRANSFER_DST;
        let back = self.buffer(gpu, "back", bytes, to, MemoryLocation::GpuToCpu)?;
        let mut drawn = Err("nothing was drawn".into());
        self.at_once(gpu, |commands| {
            drawn = draw(commands, from);
            let Ok(image) = &drawn else {
                return;
            };
            let all = [vk::BufferImageCopy::default()
                .image_subresource(
                    vk::ImageSubresourceLayers::default()
                        .aspect_mask(vk::ImageAspectFlags::COLOR)
                        .layer_count(1),
                )
                .image_extent(like.size)];
            let seen = [vk::MemoryBarrier2::default()
                .src_stage_mask(vk::PipelineStageFlags2::COPY)
                .src_access_mask(vk::AccessFlags2::TRANSFER_WRITE)
                .dst_stage_mask(vk::PipelineStageFlags2::HOST)
                .dst_access_mask(vk::AccessFlags2::HOST_READ)];
            let seen = vk::DependencyInfo::default().memory_barriers(&seen);
            // SAFETY: the buffer has room for every point of the image, and both are
            // alive until the wait at the end.
            unsafe {
                gpu.device
                    .cmd_copy_image_to_buffer(commands, *image, from, back.handle, &all);
                gpu.device.cmd_pipeline_barrier2(commands, &seen);
            }
        })?;
        let points = back
            .room
            .mapped_slice()
            .and_then(|room| room.get(..bytes as usize));
        let points = points.map(<[u8]>::to_vec);
        self.forget_buffer(gpu, back)?;
        drawn?;
        points.ok_or_else(|| "the picture can't be read back".into())
    }

    /// How much of the card's memory each kind of thing takes up, in bytes, the
    /// most first.
    pub fn taken_up(&self) -> Vec<(String, u64)> {
        let mut found = std::collections::BTreeMap::new();
        for each in self.allocator.generate_report().allocations {
            *found.entry(each.name).or_insert(0) += each.size;
        }
        let mut found: Vec<_> = found.into_iter().collect();
        found.sort_by_key(|(_, size)| std::cmp::Reverse(*size));
        found
    }

    /// A buffer of the card's own, with this in it. If rays are traced, they can
    /// be traced through it, and read it.
    pub fn filled(
        &mut self,
        gpu: &Gpu,
        name: &str,
        data: &[u8],
        usage: vk::BufferUsageFlags,
    ) -> Result<Buffer, Error> {
        let size = data.len() as u64;
        let mut way = self.way(gpu, size)?;
        copy_in(&mut way, data)?;
        let mut to = vk::BufferUsageFlags::TRANSFER_DST;
        if gpu.rays.is_some() {
            to |= vk::BufferUsageFlags::STORAGE_BUFFER
                | vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS
                | vk::BufferUsageFlags::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        }
        let made = self.buffer(gpu, name, size, usage | to, MemoryLocation::GpuOnly)?;
        self.at_once(gpu, |commands| {
            let all = [vk::BufferCopy::default().size(size)];
            // SAFETY: both are as big as the copy.
            unsafe {
                gpu.device
                    .cmd_copy_buffer(commands, way.handle, made.handle, &all)
            };
        })?;
        self.forget_buffer(gpu, way)?;
        Ok(made)
    }

    fn way(&mut self, gpu: &Gpu, size: u64) -> Result<Buffer, Error> {
        let usage = vk::BufferUsageFlags::TRANSFER_SRC;
        self.buffer(gpu, "on its way", size, usage, MemoryLocation::CpuToGpu)
    }

    /// An image of the card's own with these points, each level half the one
    /// before, ready to be read by the programs.
    pub fn painted(
        &mut self,
        gpu: &Gpu,
        name: &str,
        mut like: Like,
        data: &[u8],
    ) -> Result<Image, Error> {
        like.usage |= vk::ImageUsageFlags::SAMPLED
            | vk::ImageUsageFlags::TRANSFER_DST
            | vk::ImageUsageFlags::TRANSFER_SRC;
        let mut way = self.way(gpu, data.len() as u64)?;
        copy_in(&mut way, data)?;
        let made = self.image(gpu, name, like)?;
        self.at_once(gpu, |commands| {
            let to = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
            let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
            let new = (vk::ImageLayout::UNDEFINED, to);
            let all = whole(like.aspect);
            change(gpu, commands, made.handle, all, new, none, FILLED);
            let first = [vk::BufferImageCopy::default()
                .image_subresource(
                    vk::ImageSubresourceLayers::default()
                        .aspect_mask(like.aspect)
                        .layer_count(1),
                )
                .image_extent(like.size)];
            // SAFETY: `way` has every point of the first level.
            unsafe {
                gpu.device
                    .cmd_copy_buffer_to_image(commands, way.handle, made.handle, to, &first)
            };
            halves(gpu, commands, &made, like);
        })?;
        self.forget_buffer(gpu, way)?;
        Ok(made)
    }

    /// The same, with every level already worked out, one after another in
    /// `data`: the card can't make a smaller one out of blocks.
    pub fn laid(
        &mut self,
        gpu: &Gpu,
        name: &str,
        mut like: Like,
        data: &[u8],
    ) -> Result<Image, Error> {
        like.usage |= vk::ImageUsageFlags::SAMPLED | vk::ImageUsageFlags::TRANSFER_DST;
        let mut way = self.way(gpu, data.len() as u64)?;
        copy_in(&mut way, data)?;
        let made = self.image(gpu, name, like)?;
        let mut from = 0;
        let mut levels = Vec::new();
        for level in 0..like.levels {
            let [wide, high] =
                [like.size.width, like.size.height].map(|side| (side >> level).max(1));
            levels.push(
                vk::BufferImageCopy::default()
                    .buffer_offset(from)
                    .image_subresource(
                        vk::ImageSubresourceLayers::default()
                            .aspect_mask(like.aspect)
                            .mip_level(level)
                            .layer_count(1),
                    )
                    .image_extent(vk::Extent3D {
                        width: wide,
                        height: high,
                        depth: 1,
                    }),
            );
            from += in_all(like.format, wide, high) as u64;
        }
        if from > data.len() as u64 {
            return Err(format!("{name} has fewer levels than it says").into());
        }
        self.at_once(gpu, |commands| {
            let to = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
            let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
            let all = whole(like.aspect);
            change(gpu, commands, made.handle, all, (NEW, to), none, FILLED);
            // SAFETY: `way` has every point of every level, as just seen.
            unsafe {
                gpu.device
                    .cmd_copy_buffer_to_image(commands, way.handle, made.handle, to, &levels)
            };
            change(gpu, commands, made.handle, all, (to, SEEN), FILLED, READ);
        })?;
        self.forget_buffer(gpu, way)?;
        Ok(made)
    }

    pub fn forget_buffer(&mut self, gpu: &Gpu, buffer: Buffer) -> Result<(), Error> {
        // SAFETY: only called once the card has finished with it.
        unsafe { gpu.device.destroy_buffer(buffer.handle, None) };
        Ok(self.allocator.free(buffer.room)?)
    }

    pub fn forget_image(&mut self, gpu: &Gpu, image: Image) -> Result<(), Error> {
        // SAFETY: only called once the card has finished with it.
        unsafe {
            gpu.device.destroy_image_view(image.view, None);
            gpu.device.destroy_image(image.handle, None);
        }
        Ok(self.allocator.free(image.room)?)
    }

    pub fn close(self, gpu: &Gpu) {
        // SAFETY: nothing of it is in use any more.
        unsafe { gpu.device.destroy_command_pool(self.pool, None) };
    }
}

/// How many bytes one level of an image takes up: sixteen for each four by four points in
/// blocks, and four for each point in the rest.
fn in_all(format: vk::Format, wide: u32, high: u32) -> usize {
    if [vk::Format::BC7_SRGB_BLOCK, vk::Format::BC7_UNORM_BLOCK].contains(&format) {
        (wide.div_ceil(4) * high.div_ceil(4)) as usize * 16
    } else {
        (wide * high) as usize * 4
    }
}

/// And the first `levels` of a square one.
pub fn taken(format: vk::Format, side: u32, levels: u32) -> usize {
    let sides = (0..levels).map(|n| (side >> n).max(1));
    sides.map(|side| in_all(format, side, side)).sum()
}

pub fn copy_in(buffer: &mut Buffer, data: &[u8]) -> Result<(), Error> {
    let room = buffer
        .room
        .mapped_slice_mut()
        .ok_or("this memory can't be written from here")?;
    room.get_mut(..data.len())
        .ok_or("it doesn't fit")?
        .copy_from_slice(data);
    Ok(())
}

type Layouts = (vk::ImageLayout, vk::ImageLayout);
type Moment = (vk::PipelineStageFlags2, vk::AccessFlags2);

/// How `halves` finds an image: each level about to be copied into.
pub const FILLED: Moment = (
    vk::PipelineStageFlags2::from_raw(
        vk::PipelineStageFlags2::COPY.as_raw() | vk::PipelineStageFlags2::BLIT.as_raw(),
    ),
    vk::AccessFlags2::TRANSFER_WRITE,
);

/// Each level of an image half the one before, out of the first, and all of
/// them left for the programs to read. They come ready to be copied into.
pub fn halves(gpu: &Gpu, commands: vk::CommandBuffer, image: &Image, like: Like) {
    let (to, from, seen) = (
        vk::ImageLayout::TRANSFER_DST_OPTIMAL,
        vk::ImageLayout::TRANSFER_SRC_OPTIMAL,
        vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL,
    );
    let copied = (
        vk::PipelineStageFlags2::BLIT,
        vk::AccessFlags2::TRANSFER_READ,
    );
    let used = (
        vk::PipelineStageFlags2::FRAGMENT_SHADER,
        vk::AccessFlags2::SHADER_SAMPLED_READ,
    );
    let all = whole(like.aspect);
    let one = |level| all.base_mip_level(level).level_count(1);
    let turn = |part, layouts, before, after| {
        change(gpu, commands, image.handle, part, layouts, before, after);
    };
    let end = |level: u32| {
        let half = |side: u32| (side >> level).max(1) as i32;
        [
            vk::Offset3D::default(),
            vk::Offset3D {
                x: half(like.size.width),
                y: half(like.size.height),
                z: 1,
            },
        ]
    };
    let layers = vk::ImageSubresourceLayers::default()
        .aspect_mask(like.aspect)
        .layer_count(like.layers);
    for level in 1..like.levels {
        turn(one(level - 1), (to, from), FILLED, copied);
        let step = [vk::ImageBlit::default()
            .src_subresource(layers.mip_level(level - 1))
            .src_offsets(end(level - 1))
            .dst_subresource(layers.mip_level(level))
            .dst_offsets(end(level))];
        let linear = vk::Filter::LINEAR;
        // SAFETY: one level is only read and the other only written.
        unsafe {
            gpu.device.cmd_blit_image(
                commands,
                image.handle,
                from,
                image.handle,
                to,
                &step,
                linear,
            );
        }
    }
    if like.levels > 1 {
        turn(all.level_count(like.levels - 1), (from, seen), copied, used);
    }
    turn(one(like.levels - 1), (to, seen), FILLED, used);
}

/// From one use of an image to the next, waiting for the first to finish.
pub fn change(
    gpu: &Gpu,
    commands: vk::CommandBuffer,
    image: vk::Image,
    part: vk::ImageSubresourceRange,
    layouts: Layouts,
    before: Moment,
    after: Moment,
) {
    let barrier = [vk::ImageMemoryBarrier2::default()
        .image(image)
        .subresource_range(part)
        .old_layout(layouts.0)
        .new_layout(layouts.1)
        .src_stage_mask(before.0)
        .src_access_mask(before.1)
        .dst_stage_mask(after.0)
        .dst_access_mask(after.1)];
    let wait = vk::DependencyInfo::default().image_memory_barriers(&barrier);
    // SAFETY: the image is alive and the layouts are the ones it goes through.
    unsafe { gpu.device.cmd_pipeline_barrier2(commands, &wait) };
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The same sums as `blocks.py`: the smallest levels still take a block.
    #[test]
    fn blocks_take_a_fourth_and_never_less_than_one() {
        let blocks = |side, levels| taken(vk::Format::BC7_SRGB_BLOCK, side, levels);
        assert_eq!(blocks(4096, 1), 4096 * 4096);
        assert_eq!(
            blocks(4096, 1) * 4,
            taken(vk::Format::R8G8B8A8_SRGB, 4096, 1)
        );
        assert_eq!(blocks(8, 4), 64 + 16 + 16 + 16);
        let light = taken(vk::Format::E5B9G9R9_UFLOAT_PACK32, 4, 3);
        assert_eq!(light, 64 + 16 + 4);
    }
}
