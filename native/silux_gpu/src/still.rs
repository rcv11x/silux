//! One picture, with no window, to a file: to look at it, and to put it beside
//! the one of reference.

use std::fs::File;
use std::io::BufWriter;
use std::path::Path;

use ash::vk;
use gpu_allocator::MemoryLocation;

use crate::draw::Drawing;
use crate::gpu::{Error, Vulkan};
use crate::memory::{Like, Memory};
use crate::scene::Scene;

pub struct Wanted<'a> {
    pub case: &'a Path,
    pub out: &'a Path,
    /// Along the way from the first picture, 0, to the second, 1.
    pub share: f32,
    pub size: (u32, u32),
    pub bus: Option<&'a str>,
    pub validate: bool,
}

pub fn make(wanted: &Wanted) -> Result<(), Error> {
    let gpu = Vulkan::open(&[], wanted.validate)?.device(wanted.bus, false)?;
    let mut memory = Memory::new(&gpu)?;
    let scene = Scene::load(&gpu, &mut memory, wanted.case)?;
    let size = vk::Extent2D {
        width: wanted.size.0,
        height: wanted.size.1,
    };
    let format = vk::Format::R8G8B8A8_UNORM;
    let mut drawing = Drawing::new(&gpu, &mut memory, &scene, format, size)?;
    let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_SRC;
    let image = memory.image(
        &gpu,
        "shown",
        Like::flat(format, size.width, size.height, usage),
    )?;
    let bytes = size.width as u64 * size.height as u64 * 4;
    let to = vk::BufferUsageFlags::TRANSFER_DST;
    let back = memory.buffer(&gpu, "back", bytes, to, MemoryLocation::GpuToCpu)?;
    let (first, last) = match scene.shots[..] {
        [first, last, ..] => (first, last),
        _ => return Err("the display case has no pictures to go between".into()),
    };
    let view = first.between(&last, wanted.share);
    let mut drawn = Ok(());
    let from = vk::ImageLayout::TRANSFER_SRC_OPTIMAL;
    memory.at_once(&gpu, |commands| {
        let target = (image.handle, image.view);
        drawn = drawing.picture(&gpu, commands, 0, &scene, &view, target, from, "");
        let layers = vk::ImageSubresourceLayers::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .layer_count(1);
        let all = [vk::BufferImageCopy::default()
            .image_subresource(layers)
            .image_extent(vk::Extent3D {
                width: size.width,
                height: size.height,
                depth: 1,
            })];
        let seen = [vk::MemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::COPY)
            .src_access_mask(vk::AccessFlags2::TRANSFER_WRITE)
            .dst_stage_mask(vk::PipelineStageFlags2::HOST)
            .dst_access_mask(vk::AccessFlags2::HOST_READ)];
        let seen = vk::DependencyInfo::default().memory_barriers(&seen);
        // SAFETY: the buffer has room for every point of the image.
        unsafe {
            gpu.device
                .cmd_copy_image_to_buffer(commands, image.handle, from, back.handle, &all);
            gpu.device.cmd_pipeline_barrier2(commands, &seen);
        }
    })?;
    drawn?;
    let points = back
        .room
        .mapped_slice()
        .ok_or("the picture can't be read back")?;
    let points = points
        .get(..bytes as usize)
        .ok_or("the picture came back short")?;
    let file = BufWriter::new(File::create(wanted.out)?);
    let mut png = png::Encoder::new(file, size.width, size.height);
    png.set_color(png::ColorType::Rgba);
    png.set_depth(png::BitDepth::Eight);
    png.write_header()?.write_image_data(points)?;
    let took = drawing.took(&gpu, 0).unwrap_or(0.0);
    println!(
        "{}: {took:.2} ms on {}",
        wanted.out.display(),
        gpu.card.name
    );
    memory.forget_buffer(&gpu, back)?;
    memory.forget_image(&gpu, image)?;
    drawing.close(&gpu, &mut memory)?;
    scene.close(&gpu, &mut memory)?;
    memory.close(&gpu);
    gpu.close();
    Ok(())
}
