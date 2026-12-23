//! How each kind of thing is drawn, put together for the card.

use ash::vk;

use crate::draw::DEPTH;
use crate::gpu::{Error, Gpu};
use crate::scene::CORNER;

#[derive(Clone, Copy)]
pub struct Plan<'a> {
    pub vertex: &'a [u8],
    pub fragment: Option<&'a [u8]>,
    pub colour: Option<vk::Format>,
    /// The others, for what writes more than one.
    pub more: &'a [vk::Format],
    pub samples: vk::SampleCountFlags,
    /// Whether depth is looked at, and whether it is written.
    pub depth: Option<bool>,
    /// Added over what there is, which it covers as much as it says.
    pub over: bool,
    /// Whether it draws the scene's shapes, or a triangle over everything.
    pub shapes: bool,
    /// Leaves no colour, only how far it is.
    pub unseen: bool,
    /// How much nearer than it is, or further with less than nought: a little
    /// everywhere, and more the more it is seen aslant.
    pub nearer: Option<(f32, f32)>,
}

fn module(gpu: &Gpu, code: &[u8]) -> Result<vk::ShaderModule, Error> {
    let words = ash::util::read_spv(&mut std::io::Cursor::new(code))?;
    let asked = vk::ShaderModuleCreateInfo::default().code(&words);
    // SAFETY: the code comes from `build.rs`, which has just checked it.
    Ok(unsafe { gpu.device.create_shader_module(&asked, None)? })
}

/// One that draws nothing, only works things out.
pub fn working(gpu: &Gpu, layout: vk::PipelineLayout, code: &[u8]) -> Result<vk::Pipeline, Error> {
    let module = module(gpu, code)?;
    let stage = vk::PipelineShaderStageCreateInfo::default()
        .stage(vk::ShaderStageFlags::COMPUTE)
        .module(module)
        .name(c"main");
    let asked = [vk::ComputePipelineCreateInfo::default()
        .stage(stage)
        .layout(layout)];
    // SAFETY: as in `pipeline`.
    unsafe {
        let device = &gpu.device;
        let made = device.create_compute_pipelines(vk::PipelineCache::null(), &asked, None);
        device.destroy_shader_module(module, None);
        made.map_err(|(_, wrong)| wrong)?
            .into_iter()
            .next()
            .ok_or_else(|| "no pipeline".into())
    }
}

pub fn pipeline(gpu: &Gpu, layout: vk::PipelineLayout, plan: &Plan) -> Result<vk::Pipeline, Error> {
    let device = &gpu.device;
    let load = |code: &[u8]| module(gpu, code);
    let vertex = load(plan.vertex)?;
    let fragment = plan.fragment.map(load).transpose()?;
    let stage = |kind, module| {
        vk::PipelineShaderStageCreateInfo::default()
            .stage(kind)
            .module(module)
            .name(c"main")
    };
    let mut stages = vec![stage(vk::ShaderStageFlags::VERTEX, vertex)];
    stages.extend(fragment.map(|module| stage(vk::ShaderStageFlags::FRAGMENT, module)));
    let corners = [vk::VertexInputBindingDescription::default().stride(CORNER)];
    let formats = [
        (vk::Format::R32G32B32_SFLOAT, 0),
        (vk::Format::R16G16B16A16_SNORM, 12),
        (vk::Format::R16G16_UNORM, 20),
        (vk::Format::R8G8B8A8_UNORM, 24),
        (vk::Format::R8G8B8A8_UNORM, 28),
        (vk::Format::R16G16B16A16_SFLOAT, 32),
    ];
    let parts: Vec<_> = (0..)
        .zip(formats)
        .map(|(n, (format, offset))| {
            vk::VertexInputAttributeDescription::default()
                .location(n)
                .format(format)
                .offset(offset)
        })
        .collect();
    let mut input = vk::PipelineVertexInputStateCreateInfo::default();
    if plan.shapes {
        // Only for how far it is, where each corner is will do.
        let parts = if plan.fragment.is_some() && plan.colour.is_some() {
            &parts[..]
        } else {
            &parts[..1]
        };
        input = input
            .vertex_binding_descriptions(&corners)
            .vertex_attribute_descriptions(parts);
    }
    let triangles = vk::PipelineInputAssemblyStateCreateInfo::default()
        .topology(vk::PrimitiveTopology::TRIANGLE_LIST);
    let port = vk::PipelineViewportStateCreateInfo::default()
        .viewport_count(1)
        .scissor_count(1);
    let mut raster = vk::PipelineRasterizationStateCreateInfo::default()
        .polygon_mode(vk::PolygonMode::FILL)
        .line_width(1.0);
    if let Some((everywhere, aslant)) = plan.nearer {
        raster = raster
            .depth_bias_enable(true)
            .depth_bias_constant_factor(everywhere)
            .depth_bias_slope_factor(aslant);
    }
    let samples =
        vk::PipelineMultisampleStateCreateInfo::default().rasterization_samples(plan.samples);
    let depth = vk::PipelineDepthStencilStateCreateInfo::default()
        .depth_test_enable(plan.depth.is_some())
        .depth_write_enable(plan.depth == Some(true))
        .depth_compare_op(vk::CompareOp::GREATER_OR_EQUAL);
    let (one, rest) = (vk::BlendFactor::ONE, vk::BlendFactor::ONE_MINUS_SRC_ALPHA);
    let blend = vk::PipelineColorBlendAttachmentState::default()
        .color_write_mask(if plan.unseen {
            vk::ColorComponentFlags::empty()
        } else {
            vk::ColorComponentFlags::RGBA
        })
        .blend_enable(plan.over)
        .src_color_blend_factor(one)
        .dst_color_blend_factor(rest)
        .src_alpha_blend_factor(one)
        .dst_alpha_blend_factor(rest);
    let colours: Vec<_> = plan.colour.iter().chain(plan.more).copied().collect();
    let blend = vec![blend; colours.len()];
    let blend = vk::PipelineColorBlendStateCreateInfo::default().attachments(&blend);
    let moving = [vk::DynamicState::VIEWPORT, vk::DynamicState::SCISSOR];
    let moving = vk::PipelineDynamicStateCreateInfo::default().dynamic_states(&moving);
    let mut onto = vk::PipelineRenderingCreateInfo::default().color_attachment_formats(&colours);
    if plan.depth.is_some() {
        onto = onto.depth_attachment_format(DEPTH);
    }
    let asked = vk::GraphicsPipelineCreateInfo::default()
        .stages(&stages)
        .vertex_input_state(&input)
        .input_assembly_state(&triangles)
        .viewport_state(&port)
        .rasterization_state(&raster)
        .multisample_state(&samples)
        .depth_stencil_state(&depth)
        .color_blend_state(&blend)
        .dynamic_state(&moving)
        .layout(layout)
        .push_next(&mut onto);
    // SAFETY: everything `asked` points to is alive until the call ends, and
    // the modules aren't needed after it.
    unsafe {
        let made = device.create_graphics_pipelines(vk::PipelineCache::null(), &[asked], None);
        device.destroy_shader_module(vertex, None);
        if let Some(fragment) = fragment {
            device.destroy_shader_module(fragment, None);
        }
        made.map_err(|(_, wrong)| wrong)?
            .into_iter()
            .next()
            .ok_or_else(|| "no pipeline".into())
    }
}
