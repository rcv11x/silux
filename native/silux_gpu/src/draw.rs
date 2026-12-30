//! Drawing a picture, step by step: the torch's shadows, the scene and the
//! glass over it, the haze, joining it with the pictures before it, the lens,
//! and turning its light into what a screen shows.

use std::cell::Cell;

use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Vec3, Vec4};
use gpu_allocator::MemoryLocation;

use crate::blocks::wanted_from;
use crate::board::Board;
use crate::bounce::{Bounce, LAMPS, SENT};
use crate::bounds::{joined, Bounds};
use crate::cast::{self, Cast};
use crate::ending;
use crate::gpu::{Error, Gpu};
use crate::guard::{self, Guard, Reflected};
use crate::ink::Page;
use crate::lamps;
use crate::levels::Quality;
use crate::memory::{change, copy_in, halves, Buffer, Image, Like, Memory, FILLED};
use crate::mirrors::{Look, Mirrors, KEPT, MOST};
use crate::mishaps;
use crate::moon::Moon;
use crate::moves::Moved;
use crate::museum::{Museum, FINISHES};
use crate::panes::{self, Panes};
use crate::parts::{self, Shown};
use crate::pilots;
use crate::pipeline::{pipeline, working, Plan};
use crate::rays::Rays;
use crate::scene::{Scene, Shape, Shot};
use crate::screen::AHEAD;
use crate::slip;
use crate::teletype;
use crate::trace::Told;
use crate::walls::{hidden, Wall};
use crate::whole;

pub const LIGHT: vk::Format = vk::Format::R16G16B16A16_SFLOAT;
pub const DEPTH: vk::Format = vk::Format::D32_SFLOAT;
const SHEET_MAPS: u32 = 20;
/// What tells the glass that is drawn after the lens's blur, being in focus:
/// see `common.glsl`.
const AFTER: u32 = 256;
/// And what turns, with how much it has.
const TURNS: u32 = 2048;
/// What a picture goes through, each timed on the card.
pub const STEPS: [&str; 16] = [
    "lists", "shadows", "bounce", "mirrored", "scene", "rays", "steadied", "cleaned", "joined",
    "haze", "lens", "gaps", "panes", "edges", "glare", "tones",
];
/// The little cubes of air there are round the eye: see `mote.vert`.
const DUST: u32 = 40 * 40 * 40;
/// How many times half as big what the lens spills gets: see `glare.frag`.
const GLARES: usize = 6;
/// How much each of its sizes covers the one before it.
const SPREADS: f32 = 0.62;
const MARKS: u32 = STEPS.len() as u32 + 1;
/// Nothing nearer than this is seen, in metres.
pub const NEAREST: f32 = 0.02;
pub const BOTH: vk::ShaderStageFlags = vk::ShaderStageFlags::from_raw(
    vk::ShaderStageFlags::VERTEX.as_raw() | vk::ShaderStageFlags::FRAGMENT.as_raw(),
);

/// How many points round the middle of a picture are read to know how far what is there is.
const MIDDLES: usize = 5;

/// The same as `Frame` in `frame.glsl`.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Frame {
    pub seen: Mat4,
    back: Mat4,
    pub now: Mat4,
    before: Mat4,
    lit: Mat4,
    pub eye: Vec4,
    torch_at: Vec4,
    torch_way: Vec4,
    torch_cone: Vec4,
    look: Vec4,
    pub lens: Vec4,
    pub panes: Vec4,
    moon: Mat4,
    moon_way: Vec4,
    moon_light: Vec4,
    rooms: [Vec4; 4],
    mirrors: [Vec4; MOST],
    levels: Vec4,
    lamps: [lamps::Told; lamps::MANY],
    /// How much of all it has each of them gives.
    strong: Vec4,
    drip: Vec4,
    /// The fountain: see `Fountain::told`.
    pool: Vec4,
    falls: Vec4,
    /// Where there is smoke and how it has risen, and the part of the museum that is left
    /// in the dark for a while: see `mishaps.rs`.
    smoke: [[Vec4; 4]; 2],
    dark: Vec4,
    shelf: [Vec4; 2],
    /// The S at the end, and the light of the day: see `ending.rs`.
    heart: [Vec4; 3],
    sky: Vec4,
    /// What the teletype has typed: see `teletype.rs`.
    typed: [[u32; 4]; 11],
    typing: Vec4,
    /// What changes by itself in the rooms that go apart: see `pilots.rs`.
    apart: Vec4,
    /// The S the torch may go through: see `Moved::amber`.
    amber: [Vec4; 2],
    /// How far the eye has gone since the picture before.
    went: Vec4,
    /// The mirror that is drawn without rays: which way it faces and how far along it is, and
    /// from what is drawn of it to where that is.
    mirror: Vec4,
    mirror_back: Mat4,
}

impl Frame {
    /// Whether the lens blurs anything: the same as in `fill.frag`. An eye's doesn't.
    fn blurs(&self) -> bool {
        self.lens.y >= 0.35
    }

    /// Whether any of it may be in focus enough to be drawn after the lens: the
    /// same sum as in `glass.frag`.
    fn is_sharp(&self, bounds: &Bounds) -> bool {
        let (near, far) = bounds.away(&self.now);
        let focus = self.lens.x;
        let nearest = focus.clamp(near, far.max(near)).max(NEAREST);
        (nearest - focus).abs() / nearest * self.lens.y < 6.0
    }
}

/// How far what moves by itself has gone, and what an image of that has where
/// nothing does: more than any picture is wide.
const MOVES: vk::Format = vk::Format::R16G16_SFLOAT;
const STILL: f32 = 99.0;
/// Points to a side of the map of each lamp that changes.
const LAMP_SIDE: u32 = 1024;

/// What a lamp that opens so many degrees sees.
pub fn from_a_lamp(degrees: f32, at: Vec3, to: Vec3) -> Mat4 {
    through(degrees.min(160.0), 1.0, 0.05) * from_to(at, to)
}

/// From one to the next, where there are several: what is seen, and what each
/// of the panes reflects. No card asks for more than 256 bytes of room.
const FRAME: usize = std::mem::size_of::<Frame>().next_multiple_of(256);
/// Which of them is the mirror's, after all of the panes', and how many there are.
const OF_THE_MIRROR: usize = 1 + panes::COUNT;
/// The pane whose place takes what a mirror shows that is seen in another one.
const IN_THE_OTHER: usize = 0;
const FRAMES: usize = OF_THE_MIRROR + 1;

/// The same as `Text` in `show.frag`.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Text {
    exposure: f32,
    /// How many points a line of the curve is wide, and where the curve goes.
    thick: f32,
    curve: [[i32; 2]; 2],
    over: [Written; 3],
}

/// A part of what is written: where it goes, from where on its page, how big it is and
/// how much of it is seen.
#[repr(C)]
#[derive(Clone, Copy, Default, Pod, Zeroable)]
pub struct Written {
    pub at: [i32; 2],
    pub from: [i32; 2],
    pub size: [i32; 2],
    pub share: f32,
}

/// Things that go with the window's size.
struct Targets {
    size: vk::Extent2D,
    /// In several samples to a point, and out of them.
    rough: Image,
    rough_depth: Image,
    picture: Image,
    depth: Image,
    /// Each turn's, joined with those before it.
    settled: Vec<Image>,
    /// At half the size: as it is, and through the lens.
    halved: Image,
    blurry: Image,
    focused: Image,
    /// What the panes reflect, at half the size too, and how far it is.
    panes: Panes,
    panes_depth: Image,
    /// What the lens spills, each half as big as the one before.
    glares: Vec<(Image, vk::Extent2D)>,
    /// What the rays find, if there are, and what the panes reflect, at half the size.
    cast: Option<Cast>,
    glints: Option<Glints>,
    /// And if there aren't, what the mirrors show of the guard.
    reflected: Option<Reflected>,
    /// How far what moves by itself has gone since the picture before.
    moves: Image,
}

/// What the panes reflect: with a ray from one point of every four, what it is and how far; and
/// what each point keeps of it from one picture to the next, in each turn. See `kept.frag`.
struct Glints {
    found: [Image; 2],
    kept: Vec<Image>,
}

struct Pipelines {
    shadow: vk::Pipeline,
    /// For the lamps that change, and for what moves.
    lamp: vk::Pipeline,
    moves: vk::Pipeline,
    /// For what is seen in reflections.
    near: vk::Pipeline,
    /// For the light that bounces: see `bounce.rs`.
    throw: vk::Pipeline,
    gather: vk::Pipeline,
    /// How far everything is, and then what it is like.
    first: vk::Pipeline,
    moon: vk::Pipeline,
    sky: vk::Pipeline,
    case: vk::Pipeline,
    /// The S of the fountain, that is like nothing else: see `amber.glsl`.
    amber: vk::Pipeline,
    /// The same as `case`, over what is under it where it is worn.
    worn: vk::Pipeline,
    /// For what the mirrors see: see `relight.comp`.
    relight: vk::Pipeline,
    /// For the guard: what bends him, what looks round him if there are rays, and what draws
    /// him in a mirror if there aren't. See `guard.rs`.
    bend: vk::Pipeline,
    round_him: Option<vk::Pipeline>,
    guard: Option<vk::Pipeline>,
    /// Glass: the valves and all that is blown, and the panes.
    blown: vk::Pipeline,
    flat: vk::Pipeline,
    /// What is in focus: the panes, and the rest of it over the picture. With rays, what the
    /// panes reflect goes apart, is kept, and then goes over it: see `kept.frag`.
    pane: vk::Pipeline,
    glints: Option<[vk::Pipeline; 3]>,
    over: vk::Pipeline,
    silver: vk::Pipeline,
    mica: vk::Pipeline,
    /// The shadow of these two.
    shade: vk::Pipeline,
    /// The scene in one sample, for the panes: what is solid, the mica, how far
    /// the silver is and the glass.
    turned: [vk::Pipeline; 4],
    /// The silver and the glass of what is in focus, over the picture.
    sharp: [vk::Pipeline; 2],
    join: vk::Pipeline,
    /// The rays, if there are: see `cast.rs`.
    cast: Option<cast::With>,
    air: vk::Pipeline,
    mist: vk::Pipeline,
    settle: vk::Pipeline,
    smear: vk::Pipeline,
    mote: vk::Pipeline,
    /// Going down in size, and back up over what is there.
    glare: [vk::Pipeline; 2],
    halve: vk::Pipeline,
    focus: vk::Pipeline,
    fill: vk::Pipeline,
    show: vk::Pipeline,
}

pub struct Drawing {
    quality: Quality,
    /// What the rays are traced through, if they are.
    rays: Option<Rays>,
    /// Whoever makes the round, if there is a file of him.
    guard: Option<Guard>,
    layout: vk::PipelineLayout,
    sets_layout: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    sets: Vec<vk::DescriptorSet>,
    frames: Vec<Buffer>,
    smooth: vk::Sampler,
    compare: vk::Sampler,
    exact: vk::Sampler,
    /// For what repeats.
    again: vk::Sampler,
    shadow: Image,
    bounce: Bounce,
    moon: Moon,
    /// What each of the lamps that change reaches.
    lamp_maps: Vec<Image>,
    /// What was drawn in each: one that is where it was needs no drawing again.
    lamps_drawn: Cell<[Mat4; lamps::MANY]>,
    /// Where everything that moves is.
    moved: Moved,
    /// How much each of the museum's switched lights is on in this picture.
    levels: [f32; 4],
    /// And of the rooms that go apart, for whoever walks in them: see `pilots.rs`.
    pub apart: Vec4,
    /// The lamps that change, as they are in this picture.
    lamps: [lamps::Told; lamps::MANY],
    strong: Vec4,
    /// See `mishaps.rs`.
    smoke: [[Vec4; 4]; 2],
    dark: Vec4,
    /// See `ending.rs`.
    heart: [Vec4; 3],
    mirrors: Mirrors,
    /// Where each was drawn from, and how many there are: see `frame.glsl`.
    places: [Vec4; MOST],
    targets: Targets,
    pipelines: Pipelines,
    clocks: vk::QueryPool,
    /// Pictures since the last jump, and what the one before was seen through.
    count: u32,
    number: u32,
    before: Mat4,
    /// While the truth of a picture is made, see `flicker.rs`: what the one
    /// before it was seen through, which here isn't the last one drawn, and when
    /// it was.
    truth: Option<(Mat4, f32)>,
    pub showing: Showing,
    /// What is written over the picture, and which parts of it are seen; and the strip
    /// of paper of a test, if this is one.
    written: Board,
    pub over: [Written; 3],
    /// The curve of the last pictures, where it goes, from its corner, and how big it
    /// is: with nought, it isn't seen. `thick`, how many points its line is.
    pub thick: f32,
    pub trace: Told,
    pub curve: [[i32; 2]; 2],
    /// What the teletype types of each room. As it begins, the same always: what is drawn to
    /// be compared can't depend on how fast it was.
    pub went: teletype::Went,
    traces: Vec<Buffer>,
    /// How deep the middle of each picture on its way is, and whether anybody asks: a test
    /// doesn't, that has nothing to focus on.
    middles: Vec<Buffer>,
    pub measures: bool,
    slip: Option<Board>,
}

pub type Place = (u32, u32, Mat4, Showing);

/// What `show.frag` shows: the same numbers as there.
#[derive(Clone, Copy, PartialEq)]
pub enum Showing {
    Picture = 0,
    /// Without the film's grain, that changes on purpose.
    Bare = 1,
    /// How far from here each point was in the one before.
    Moves = 2,
    /// The same but on the floor, where it is of what the floor reflects.
    MovesReflected = 3,
}

/// Reversed and with no end: as fine far away as near.
fn through(degrees_across: f32, aspect: f32, near: f32) -> Mat4 {
    let x = 1.0 / (degrees_across.to_radians() / 2.0).tan();
    Mat4::from_cols(
        Vec4::new(x, 0.0, 0.0, 0.0),
        Vec4::new(0.0, -x * aspect, 0.0, 0.0),
        Vec4::new(0.0, 0.0, 0.0, -1.0),
        Vec4::new(0.0, 0.0, near, 0.0),
    )
}

/// Where the eye that sees it so is: all that isn't there goes to somewhere in the picture.
fn eye_of(seen: &Mat4) -> Vec3 {
    let at = seen.inverse() * Vec4::Z;
    at.truncate() / at.w
}

fn from_to(at: Vec3, target: Vec3) -> Mat4 {
    let way = (target - at).normalize_or(Vec3::Y);
    let up = if way.z.abs() > 0.999 {
        Vec3::Y
    } else {
        Vec3::Z
    };
    let z = -way;
    let x = up.cross(z).normalize();
    let y = z.cross(x);
    Mat4::from_cols(
        Vec4::new(x.x, y.x, z.x, 0.0),
        Vec4::new(x.y, y.y, z.y, 0.0),
        Vec4::new(x.z, y.z, z.z, 0.0),
        Vec4::new(-x.dot(at), -y.dot(at), -z.dot(at), 1.0),
    )
}

/// The `n`th of a row of places that fill a square evenly (Halton).
fn spread(mut n: u32, base: u32) -> f32 {
    let (mut share, mut found) = (1.0, 0.0);
    while n > 0 {
        share /= base as f32;
        found += share * (n % base) as f32;
        n /= base;
    }
    found
}

/// Which image goes where in the programs' list.
type Seen = (u32, vk::ImageView);

pub type Moment = (vk::PipelineStageFlags2, vk::AccessFlags2);

pub const DRAWN: Moment = (
    vk::PipelineStageFlags2::COLOR_ATTACHMENT_OUTPUT,
    vk::AccessFlags2::from_raw(
        vk::AccessFlags2::COLOR_ATTACHMENT_WRITE.as_raw()
            | vk::AccessFlags2::COLOR_ATTACHMENT_READ.as_raw(),
    ),
);
pub const READ: Moment = (
    vk::PipelineStageFlags2::from_raw(
        vk::PipelineStageFlags2::FRAGMENT_SHADER.as_raw()
            | vk::PipelineStageFlags2::COMPUTE_SHADER.as_raw(),
    ),
    vk::AccessFlags2::SHADER_SAMPLED_READ,
);
pub const DEEP: Moment = (
    vk::PipelineStageFlags2::from_raw(
        vk::PipelineStageFlags2::EARLY_FRAGMENT_TESTS.as_raw()
            | vk::PipelineStageFlags2::LATE_FRAGMENT_TESTS.as_raw(),
    ),
    vk::AccessFlags2::from_raw(
        vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_READ.as_raw()
            | vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_WRITE.as_raw(),
    ),
);
/// The end of several samples becoming one is written as colour, depth too.
const RESOLVED: Moment = DRAWN;

pub const NEW: vk::ImageLayout = vk::ImageLayout::UNDEFINED;
pub const ON_COLOUR: vk::ImageLayout = vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL;
pub const ON_DEPTH: vk::ImageLayout = vk::ImageLayout::DEPTH_ATTACHMENT_OPTIMAL;
pub const SEEN: vk::ImageLayout = vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL;

impl Drawing {
    pub fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        shown_as: vk::Format,
        (size, quality): (vk::Extent2D, Quality),
    ) -> Result<Self, Error> {
        let device = &gpu.device;
        let sampled = vk::DescriptorType::SAMPLED_IMAGE;
        // Their places go in order, but for the last ones: those for the rays are
        // left free where there are none.
        let mut kinds = vec![
            (vk::DescriptorType::UNIFORM_BUFFER_DYNAMIC, 1),
            (vk::DescriptorType::SAMPLER, 1),
            (vk::DescriptorType::SAMPLER, 1),
        ];
        kinds.extend([(sampled, 1); 11]);
        kinds[6].1 = SHEET_MAPS;
        kinds.push((vk::DescriptorType::SAMPLER, 1));
        kinds.push((sampled, 1));
        kinds.push((vk::DescriptorType::UNIFORM_BUFFER, 1));
        kinds.extend([(sampled, 1); 4]);
        kinds.push((vk::DescriptorType::STORAGE_IMAGE, 1));
        kinds.push((sampled, 1));
        kinds.push((sampled, panes::COUNT as u32));
        kinds.extend([(sampled, 1); 2]);
        kinds.push((vk::DescriptorType::SAMPLER, 1));
        kinds.push((sampled, 2 * FINISHES as u32));
        kinds.push((sampled, GLARES as u32));
        if quality.rays {
            kinds.push((vk::DescriptorType::ACCELERATION_STRUCTURE_KHR, 1));
            kinds.extend([(vk::DescriptorType::STORAGE_BUFFER, 1); 4]);
            // What the scene leaves by samples, and then by pairs: see `cast.glsl`.
            kinds.extend([(sampled, 1); 4]);
            kinds.extend([4, 3, 3, 3].map(|many| (sampled, many)));
        }
        let places: Vec<u32> = (0..kinds.len() as u32).chain(42..64).collect();
        kinds.push((vk::DescriptorType::STORAGE_BUFFER, 1));
        kinds.push((sampled, 1));
        kinds.push((sampled, lamps::MANY as u32));
        kinds.push((sampled, 1));
        kinds.push((vk::DescriptorType::STORAGE_BUFFER, 1));
        // The guard: see `guard.glsl`. Where there is none, nothing is in these places.
        // And, with rays, what is left of the light that bounces for them to finish, what the
        // panes reflect, what `blurred.comp` and `calm.comp` write to, and how far what the panes
        // reflect is; without rays, how far what a mirror shows is; and what is kept of what the
        // panes reflect, of the picture before and of this one.
        let of_him = kinds.len()..kinds.len() + 17;
        kinds.extend([(vk::DescriptorType::STORAGE_BUFFER, 1); 4]);
        kinds.push((sampled, guard::MAPS as u32));
        kinds.push((sampled, 1));
        kinds.extend([(vk::DescriptorType::STORAGE_BUFFER, 1); 2]);
        kinds.extend([(sampled, 1); 2]);
        kinds.extend([(vk::DescriptorType::STORAGE_IMAGE, 1); 3]);
        kinds.extend([(sampled, 1); 4]);
        let bindings: Vec<_> = places
            .into_iter()
            .zip(&kinds)
            .map(|(n, (kind, count))| {
                vk::DescriptorSetLayoutBinding::default()
                    .binding(n)
                    .descriptor_type(*kind)
                    .descriptor_count(*count)
                    .stage_flags(BOTH | vk::ShaderStageFlags::COMPUTE)
            })
            .collect();
        // The sheets that aren't painted yet have nothing in their place.
        let mut how = vec![vk::DescriptorBindingFlags::empty(); kinds.len()];
        for some in [6, 27, 28].into_iter().chain(of_him) {
            how[some] = vk::DescriptorBindingFlags::PARTIALLY_BOUND;
        }
        let mut how = vk::DescriptorSetLayoutBindingFlagsCreateInfo::default().binding_flags(&how);
        let asked = vk::DescriptorSetLayoutCreateInfo::default()
            .bindings(&bindings)
            .push_next(&mut how);
        let sizes: Vec<_> = kinds
            .iter()
            .map(|(kind, count)| {
                vk::DescriptorPoolSize::default()
                    .ty(*kind)
                    .descriptor_count(count * AHEAD as u32)
            })
            .collect();
        let pushed = [vk::PushConstantRange::default().stage_flags(BOTH).size(128)];
        let edge = vk::SamplerAddressMode::CLAMP_TO_EDGE;
        let filter = vk::SamplerCreateInfo::default()
            .mag_filter(vk::Filter::LINEAR)
            .min_filter(vk::Filter::LINEAR)
            .mipmap_mode(vk::SamplerMipmapMode::LINEAR)
            .address_mode_u(edge)
            .address_mode_v(edge)
            .address_mode_w(edge)
            .max_lod(vk::LOD_CLAMP_NONE);
        // SAFETY: the device is alive; all of it is destroyed in `close`.
        let (sets_layout, layout, pool, smooth, compare, exact, again, clocks) = unsafe {
            let sets_layout = device.create_descriptor_set_layout(&asked, None)?;
            let layouts = [sets_layout];
            let layout = vk::PipelineLayoutCreateInfo::default()
                .set_layouts(&layouts)
                .push_constant_ranges(&pushed);
            let pool = vk::DescriptorPoolCreateInfo::default()
                .max_sets(AHEAD as u32)
                .pool_sizes(&sizes);
            let fine = filter.anisotropy_enable(true).max_anisotropy(16.0);
            let on = vk::SamplerAddressMode::REPEAT;
            let repeated = fine.address_mode_u(on).address_mode_v(on);
            let closer = filter
                .compare_enable(true)
                .compare_op(vk::CompareOp::GREATER_OR_EQUAL);
            let nearest = filter
                .mag_filter(vk::Filter::NEAREST)
                .min_filter(vk::Filter::NEAREST)
                .mipmap_mode(vk::SamplerMipmapMode::NEAREST);
            let clocks = vk::QueryPoolCreateInfo::default()
                .query_type(vk::QueryType::TIMESTAMP)
                .query_count(MARKS * AHEAD as u32);
            let clocks = device.create_query_pool(&clocks, None)?;
            device.reset_query_pool(clocks, 0, MARKS * AHEAD as u32);
            (
                sets_layout,
                device.create_pipeline_layout(&layout, None)?,
                device.create_descriptor_pool(&pool, None)?,
                device.create_sampler(&fine, None)?,
                device.create_sampler(&closer, None)?,
                device.create_sampler(&nearest, None)?,
                device.create_sampler(&repeated, None)?,
                clocks,
            )
        };
        let layouts = [sets_layout; AHEAD];
        let asked = vk::DescriptorSetAllocateInfo::default()
            .descriptor_pool(pool)
            .set_layouts(&layouts);
        // SAFETY: the pool was made for exactly these.
        let sets = unsafe { device.allocate_descriptor_sets(&asked)? };
        let frames = (0..AHEAD)
            .map(|_| {
                let size = (FRAME * FRAMES) as u64;
                let usage = vk::BufferUsageFlags::UNIFORM_BUFFER;
                memory.buffer(gpu, "frame", size, usage, MemoryLocation::CpuToGpu)
            })
            .collect::<Result<Vec<_>, _>>()?;
        let mut like = Like::flat(
            DEPTH,
            quality.shadow,
            quality.shadow,
            vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT | vk::ImageUsageFlags::SAMPLED,
        );
        like.aspect = vk::ImageAspectFlags::DEPTH;
        let shadow = memory.image(gpu, "shadow", like)?;
        let guard = match &scene.guard {
            Some(path) => Guard::load(gpu, memory, path, (quality.drop, &scene.shapes))?,
            None => None,
        };
        let targets = Targets::new(gpu, memory, size, (quality, guard.is_some()))?;
        let ends = scene.museum.as_ref().is_some_and(|museum| museum.ends);
        let how = (quality, ends, guard.is_some());
        let pipelines = Pipelines::new(gpu, layout, shown_as, how)?;
        let rays = if quality.rays {
            Some(Rays::new(gpu, memory, scene, guard.as_ref())?)
        } else {
            None
        };
        let bounce = Bounce::new(gpu, memory)?;
        let mirrors = Mirrors::new(gpu, memory, scene.mirrors.len(), quality.finer)?;
        let mut places = [Vec4::ZERO; MOST];
        let near = scene.mirrors.len().saturating_sub(scene.far);
        if near < 2 && scene.museum.is_some() {
            return Err("the first case has too few mirrors to go in the museum".into());
        }
        for (n, (place, at)) in places.iter_mut().zip(&scene.mirrors).enumerate() {
            let told = match (n, &scene.museum) {
                (0, _) => near,
                (1, _) => scene.far,
                (_, Some(museum)) if n >= near => museum.room(*at),
                _ => 0,
            };
            *place = at.extend(told as f32);
        }
        let moon = Moon::new(gpu, memory, scene, quality.moon)?;
        like.size.width = LAMP_SIDE;
        like.size.height = LAMP_SIDE;
        let lamp_maps = (0..lamps::MANY)
            .map(|_| memory.image(gpu, "what a lamp reaches", like))
            .collect::<Result<Vec<_>, _>>()?;
        // Those of a lamp that is off are never drawn, but they are there.
        memory.at_once(gpu, |commands| {
            let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
            let all = whole(vk::ImageAspectFlags::DEPTH);
            for map in &lamp_maps {
                change(gpu, commands, map.handle, all, (NEW, SEEN), none, READ);
            }
        })?;
        let moved = Moved::new(gpu, memory, scene)?;
        // The figures' colours are already those of a screen; the paper's, not.
        let written = Board::new(gpu, memory, (vk::Format::R8G8B8A8_UNORM, 1), (1, 1))?;
        let paper = (vk::Format::R8G8B8A8_SRGB, 6);
        let slip = (!scene.slip.is_empty())
            .then(|| Board::new(gpu, memory, paper, slip::PAGE))
            .transpose()?;
        let traces = (0..AHEAD)
            .map(|_| {
                let size = std::mem::size_of::<Told>() as u64;
                let usage = vk::BufferUsageFlags::STORAGE_BUFFER;
                memory.buffer(gpu, "the curve", size, usage, MemoryLocation::CpuToGpu)
            })
            .collect::<Result<Vec<_>, _>>()?;
        let middles = (0..AHEAD)
            .map(|_| {
                let (size, usage) = (MIDDLES as u64 * 4, vk::BufferUsageFlags::TRANSFER_DST);
                memory.buffer(gpu, "the middle", size, usage, MemoryLocation::GpuToCpu)
            })
            .collect::<Result<Vec<_>, _>>()?;
        let mut made = Self {
            written,
            middles,
            measures: false,
            over: [Written::default(); 3],
            trace: Told::zeroed(),
            thick: 1.0,
            went: teletype::ALWAYS,
            curve: [[0; 2]; 2],
            traces,
            slip,
            lamp_maps,
            lamps_drawn: Cell::new([Mat4::ZERO; lamps::MANY]),
            moved,
            quality,
            rays,
            guard,
            layout,
            sets_layout,
            pool,
            sets,
            frames,
            smooth,
            compare,
            exact,
            again,
            shadow,
            bounce,
            moon,
            levels: [1.0; 4],
            apart: Vec4::new(1.0, 1.0, 0.0, 0.0),
            lamps: bytemuck::Zeroable::zeroed(),
            strong: Vec4::ZERO,
            smoke: [[Vec4::ZERO; 4]; 2],
            dark: Vec4::ONE,
            heart: [Vec4::ZERO; 3],
            mirrors,
            places,
            targets,
            pipelines,
            clocks,
            count: 0,
            number: 0,
            before: Mat4::IDENTITY,
            truth: None,
            showing: Showing::Picture,
        };
        made.describe(gpu, scene);
        let (with, set) = (made.pipelines.near, *made.sets.first().ok_or("no turns")?);
        // Nothing has been drawn yet, but the moon is where it will be.
        let any = scene.shots.first().ok_or("no pictures")?;
        let frame = made.told(any);
        made.start_again();
        let first = made.frames.first_mut().ok_or("no turns")?;
        copy_in(first, bytemuck::bytes_of(&frame))?;
        made.moon
            .draw(gpu, memory, scene, (made.pipelines.moon, layout, set))?;
        made.mirrors.draw(gpu, memory, scene, (with, layout, set))?;
        made.stand_him(gpu, memory)?;
        Ok(made)
    }

    /// The guard as he was made, for the rays to have him in the same order in every turn.
    fn stand_him(&mut self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        let Some(guard) = &mut self.guard else {
            return Ok(());
        };
        (0..AHEAD).try_for_each(|now| guard.tell_as_made(now))?;
        let (Some(guard), Some(rays)) = (&self.guard, &self.rays) else {
            return Ok(());
        };
        let work = vk::PipelineBindPoint::COMPUTE;
        // Each turn in a go of its own: see `Rays::put_in_order`.
        for (now, set) in self.sets.iter().enumerate() {
            let mut bent = Ok(());
            memory.at_once(gpu, |commands| {
                // SAFETY: `at_once` waits for all of this, and what it reads is alive.
                unsafe {
                    let (device, set) = (&gpu.device, [*set]);
                    device.cmd_bind_descriptor_sets(commands, work, self.layout, 0, &set, &[0]);
                }
                guard.bend(gpu, commands, self.pipelines.bend);
                bent = rays.bend(gpu, commands, (guard, now), true);
            })?;
            bent?;
        }
        Ok(())
    }

    /// Says where everything the programs read is.
    fn describe(&self, gpu: &Gpu, scene: &Scene) {
        let image = |view| {
            [vk::DescriptorImageInfo::default()
                .image_view(view)
                .image_layout(SEEN)]
        };
        let t = &self.targets;
        for (now, (set, frame)) in self.sets.iter().zip(&self.frames).enumerate() {
            let write = |n| {
                vk::WriteDescriptorSet::default()
                    .dst_set(*set)
                    .dst_binding(n)
            };
            let frame = [vk::DescriptorBufferInfo::default()
                .buffer(frame.handle)
                .range(std::mem::size_of::<Frame>() as u64)];
            let smooth = [vk::DescriptorImageInfo::default().sampler(self.smooth)];
            let compare = [vk::DescriptorImageInfo::default().sampler(self.compare)];
            let exact = [vk::DescriptorImageInfo::default().sampler(self.exact)];
            let again = [vk::DescriptorImageInfo::default().sampler(self.again)];
            let mut views: Vec<Seen> = vec![
                (3, self.shadow.view),
                (4, scene.tones.view),
                (5, t.picture.view),
                (7, t.depth.view),
                (10, t.focused.view),
                (11, t.blurry.view),
                (12, self.mirrors.kept[0].view),
                (13, self.mirrors.depth.view),
                (15, self.bounce.thrown.view),
                (17, t.rough.view),
                (18, t.halved.view),
                (19, self.mirrors.kept[1].view),
                (20, self.mirrors.kept[2].view),
                (22, self.mirrors.relit.view),
                (24, self.moon.map.view),
                (25, t.panes_depth.view),
                (43, t.moves.view),
                (45, self.written.image.view),
            ];
            let to_relight = [vk::DescriptorImageInfo::default()
                .image_view(self.mirrors.to_relight)
                .image_layout(vk::ImageLayout::GENERAL)];
            let written = t.cast.as_ref().map(|cast| {
                cast::WRITTEN.map(|which| {
                    [vk::DescriptorImageInfo::default()
                        .image_view(cast.found[which].view)
                        .image_layout(vk::ImageLayout::GENERAL)]
                })
            });
            // With two turns, the past of one is what the other settled.
            views.extend(t.settled.get(now).map(|image| (9, image.view)));
            views.extend(
                t.settled
                    .get((now + 1) % AHEAD)
                    .map(|image| (8, image.view)),
            );
            let views: Vec<_> = views
                .into_iter()
                .map(|(n, view)| (n, 0, image(view)))
                .collect();
            let sheets = scene.sheets.iter().zip(0..SHEET_MAPS);
            let sheets: Vec<_> = sheets
                .filter_map(|(sheet, n)| Some((6, n, image(sheet.as_ref()?.view))))
                .chain(self.slip.iter().map(|slip| {
                    // Of its four maps, its colour.
                    let which = scene.sheets.len() as u32 + 1;
                    (6, which.min(SHEET_MAPS - 1), image(slip.image.view))
                }))
                .chain(
                    (0..)
                        .zip(&t.panes.images)
                        .map(|(n, seen)| (23, n, image(seen.view))),
                )
                .chain(
                    (0..)
                        .zip(&scene.finishes)
                        .map(|(n, sheet)| (27, n, image(sheet.view))),
                )
                .chain(
                    (0..)
                        .zip(&t.glares)
                        .map(|(n, (glare, _))| (28, n, image(glare.view))),
                )
                .chain(
                    (0..)
                        .zip(&self.lamp_maps)
                        .map(|(n, map)| (44, n, image(map.view))),
                )
                .chain(t.cast.iter().flat_map(|cast| {
                    let [torch, shine, bounced, faces] = &cast.samples;
                    let samples = [(34, torch), (35, shine), (36, faces), (55, bounced)];
                    let samples = samples.into_iter().chain([(37, &t.rough_depth)]);
                    let samples = samples.map(|(n, seen)| (n, 0, seen));
                    let past = &cast.steady[(now + 1) % AHEAD];
                    let sets: [&[Image]; 4] = [&cast.found, past, &cast.steady[now], &cast.clean];
                    let sets = (38..).zip(sets).flat_map(|(n, set)| {
                        let each = (0..).zip(set);
                        each.map(move |(which, seen)| (n, which, seen))
                    });
                    let all = samples.chain(sets);
                    all.map(|(n, which, seen)| (n, which, image(seen.view)))
                }))
                .chain(self.guard.iter().flat_map(|guard| {
                    let maps = (0..).zip(&guard.maps);
                    maps.map(|(n, map)| (51, n, image(map.view)))
                }))
                .chain(t.reflected.iter().flat_map(|seen| {
                    let both = [(52, &seen.light), (61, &seen.depth)];
                    both.map(|(n, seen)| (n, 0, image(seen.view)))
                }))
                .chain(t.glints.iter().flat_map(|seen| {
                    let kept = [&seen.kept[(now + 1) % AHEAD], &seen.kept[now]];
                    let places = [56, 60, 62, 63].into_iter();
                    let places = places.zip(seen.found.iter().chain(kept));
                    places.map(|(n, seen)| (n, 0, image(seen.view)))
                }))
                .collect();
            let sampler = vk::DescriptorType::SAMPLER;
            let lamps = [vk::DescriptorBufferInfo::default()
                .buffer(self.bounce.told.handle)
                .range(vk::WHOLE_SIZE)];
            let mut all = vec![
                write(16)
                    .descriptor_type(vk::DescriptorType::UNIFORM_BUFFER)
                    .buffer_info(&lamps),
                write(0)
                    .descriptor_type(vk::DescriptorType::UNIFORM_BUFFER_DYNAMIC)
                    .buffer_info(&frame),
                write(1).descriptor_type(sampler).image_info(&smooth),
                write(2).descriptor_type(sampler).image_info(&compare),
                write(14).descriptor_type(sampler).image_info(&exact),
                write(26).descriptor_type(sampler).image_info(&again),
                write(21)
                    .descriptor_type(vk::DescriptorType::STORAGE_IMAGE)
                    .image_info(&to_relight),
            ];
            all.extend((57..).zip(written.iter().flatten()).map(|(n, image)| {
                write(n)
                    .descriptor_type(vk::DescriptorType::STORAGE_IMAGE)
                    .image_info(image)
            }));
            all.extend(views.iter().chain(&sheets).map(|(n, element, image)| {
                write(*n)
                    .dst_array_element(*element)
                    .descriptor_type(vk::DescriptorType::SAMPLED_IMAGE)
                    .image_info(image)
            }));
            let moved: Vec<_> = (self.moved.places.get(now).iter())
                .map(|buffer| {
                    vk::DescriptorBufferInfo::default()
                        .buffer(buffer.handle)
                        .range(vk::WHOLE_SIZE)
                })
                .collect();
            all.push(
                write(42)
                    .descriptor_type(vk::DescriptorType::STORAGE_BUFFER)
                    .buffer_info(&moved),
            );
            let trace: Vec<_> = (self.traces.get(now).iter())
                .map(|buffer| {
                    vk::DescriptorBufferInfo::default()
                        .buffer(buffer.handle)
                        .range(vk::WHOLE_SIZE)
                })
                .collect();
            all.push(
                write(46)
                    .descriptor_type(vk::DescriptorType::STORAGE_BUFFER)
                    .buffer_info(&trace),
            );
            let list = self.rays.as_ref().and_then(|rays| rays.listed(now));
            let lists: Vec<_> = list.into_iter().collect();
            let mut listed = vk::WriteDescriptorSetAccelerationStructureKHR::default()
                .acceleration_structures(&lists);
            let read = self.rays.as_ref().map(|rays| {
                [&rays.met, &scene.points, &scene.corners, &scene.order].map(|buffer| {
                    [vk::DescriptorBufferInfo::default()
                        .buffer(buffer.handle)
                        .range(vk::WHOLE_SIZE)]
                })
            });
            if let Some(read) = &read {
                all.push(
                    write(29)
                        .descriptor_type(vk::DescriptorType::ACCELERATION_STRUCTURE_KHR)
                        .descriptor_count(1)
                        .push_next(&mut listed),
                );
                all.extend((30..).zip(read).map(|(n, buffer)| {
                    write(n)
                        .descriptor_type(vk::DescriptorType::STORAGE_BUFFER)
                        .buffer_info(buffer)
                }));
            }
            // With two turns, the light there was round him in the one before is in the other.
            let of_him = self.guard.as_ref().map(|guard| {
                let before = (now + 1) % AHEAD;
                let buffers = [
                    (47, &guard.corners),
                    (48, &guard.bent[now]),
                    (49, &guard.order),
                    (50, &guard.told[now]),
                    (53, &guard.light[now]),
                    (54, &guard.light[before]),
                ];
                buffers.map(|(n, buffer)| {
                    let info = vk::DescriptorBufferInfo::default()
                        .buffer(buffer.handle)
                        .range(vk::WHOLE_SIZE);
                    (n, [info])
                })
            });
            all.extend(of_him.iter().flatten().map(|(n, buffer)| {
                write(*n)
                    .descriptor_type(vk::DescriptorType::STORAGE_BUFFER)
                    .buffer_info(buffer)
            }));
            // SAFETY: only called with the card idle, with things that are alive.
            unsafe { gpu.device.update_descriptor_sets(&all, &[]) };
        }
    }

    /// The window has another size. The card has to be idle.
    pub fn resize(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        size: vk::Extent2D,
    ) -> Result<(), Error> {
        if size.width == self.targets.size.width && size.height == self.targets.size.height {
            return Ok(());
        }
        let fresh = Targets::new(gpu, memory, size, (self.quality, self.guard.is_some()))?;
        let old = std::mem::replace(&mut self.targets, fresh);
        old.close(gpu, memory)?;
        self.count = 0;
        self.describe(gpu, scene);
        Ok(())
    }

    /// Makes room for something as big as this to be written over the picture. The card
    /// has to be idle.
    pub fn hang(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        scene: &Scene,
        size: (usize, usize),
    ) -> Result<(), Error> {
        let fresh = Board::new(gpu, memory, (vk::Format::R8G8B8A8_UNORM, 1), size)?;
        let old = std::mem::replace(&mut self.written, fresh);
        old.close(gpu, memory)?;
        self.describe(gpu, scene);
        Ok(())
    }

    /// What the picture of this turn will have written over it, as big as `hang` made
    /// room for; and what the strip of paper says. Only with that turn waited for.
    pub fn write(&mut self, now: usize, page: &Page) -> Result<(), Error> {
        self.written.write(now, page)
    }

    pub fn print(&mut self, now: usize, page: &Page) -> Result<(), Error> {
        let slip = self.slip.as_mut().ok_or("there is no paper to print on")?;
        slip.write(now, page)
    }

    /// What was drawn until now has nothing to do with what comes next.
    pub fn cut(&mut self) {
        self.count = 0;
    }

    /// Whether nothing has been drawn yet, or as if it hadn't.
    pub fn begins(&self) -> bool {
        self.count == 0
    }

    /// As when nothing had been drawn yet: from here on, the same views give
    /// the same pictures.
    pub fn start_again(&mut self) {
        (self.count, self.number, self.before) = (0, 0, Mat4::IDENTITY);
        self.truth = None;
        self.moved.start_again();
    }

    /// From here on the same view, drawn again and again, is evened out as it
    /// is: every picture counts the same and nothing is let go of. `before`, what
    /// was seen just before it, for the shutter.
    pub fn look_for_truth(&mut self, before: &Shot) {
        self.start_again();
        self.truth = Some((self.through(before), before.time));
    }

    /// Where it is among the pictures that go one after another, to draw something
    /// else and come back with `go_on`. That has to be in the turn after the last
    /// one: the image it spoils there is the one the next picture will write.
    pub fn place(&self) -> Place {
        (self.count, self.number, self.before, self.showing)
    }

    pub fn go_on(&mut self, place: Place) {
        self.truth = None;
        (self.count, self.number, self.before, self.showing) = place;
    }

    /// From the scene to the picture.
    fn through(&self, view: &Shot) -> Mat4 {
        let size = self.targets.size;
        let across = 2.0 * (18.0 / view.lens).atan().to_degrees();
        // Whoever walks leans a little to one side and to the other.
        let leaning = Mat4::from_rotation_z(-view.roll);
        let aspect = size.width as f32 / size.height as f32;
        through(across, aspect, NEAREST) * leaning * from_to(view.at, view.target)
    }

    /// How long the card took with each of the `STEPS` of the last picture made
    /// in this turn, in milliseconds. Its fence has been waited for.
    pub fn steps(&self, gpu: &Gpu, now: usize) -> Option<[f32; STEPS.len()]> {
        let mut ticks = [0u64; MARKS as usize];
        let kind = vk::QueryResultFlags::TYPE_64;
        // SAFETY: as many numbers are asked for as there is room for.
        unsafe {
            gpu.device
                .get_query_pool_results(self.clocks, MARKS * now as u32, &mut ticks, kind)
                .ok()?
        };
        let mut found = [0.0; STEPS.len()];
        for (step, pair) in found.iter_mut().zip(ticks.windows(2)) {
            *step = (pair[1].wrapping_sub(pair[0]) & gpu.clock) as f32 * gpu.tick / 1e6;
        }
        Some(found)
    }

    /// The same, all of them together.
    pub fn took(&self, gpu: &Gpu, now: usize) -> Option<f32> {
        Some(self.steps(gpu, now)?.iter().sum())
    }

    /// What the programs are told of this picture.
    fn told(&mut self, view: &Shot) -> Frame {
        let size = self.targets.size;
        let (wide, high) = (size.width as f32, size.height as f32);
        let cone = |(degrees, soft): (f32, f32)| {
            let half = (degrees.to_radians() / 2.0).cos();
            (half, 1.0 / ((1.0 - half) * soft).max(1e-5))
        };
        let (spot, spill) = (cone(view.spot), cone(view.spill));
        let strength = view.watts / (4.0 * std::f32::consts::PI);
        let now = self.through(view);
        let turn = if self.truth.is_some() {
            self.number + 1
        } else {
            self.number % 16 + 1
        };
        let moved = Vec3::new(
            (2.0 * spread(turn, 2) - 1.0) / wide,
            (2.0 * spread(turn, 3) - 1.0) / high,
            0.0,
        );
        let seen = Mat4::from_translation(moved) * now;
        // How wide a point at infinity gets, in points: the lens's own sum.
        let focus = view.focus.distance(view.at).max(0.05);
        let lens = view.lens / 1000.0;
        let disc = lens * lens / (view.stop * (focus - lens).max(0.01)) / 0.036 * wide / 2.0;
        let veil = Museum::veil(view.time);
        let typed = teletype::typed(&self.went, view.time);
        let before = match self.truth {
            Some((before, _)) => before,
            None if self.count == 0 => now,
            None => self.before,
        };
        let frame = Frame {
            seen,
            back: seen.inverse(),
            now,
            before,
            lit: through(view.spill.0 + 3.0, 1.0, 0.15) * from_to(view.torch_at, view.torch_to),
            eye: view.at.extend(1.0),
            torch_at: view.torch_at.extend(strength),
            torch_way: (view.torch_to - view.torch_at)
                .normalize_or(Vec3::Y)
                .extend(view.share),
            torch_cone: Vec4::new(spot.0, spot.1, spill.0, spill.1),
            look: Vec4::new(
                view.exposure.exp2(),
                match self.truth {
                    Some(_) => -1.0 - self.count as f32,
                    None => self.count as f32,
                },
                self.quality.shadow as f32,
                view.air,
            ),
            lens: Vec4::new(focus, disc, self.number as f32, NEAREST),
            panes: Vec4::Z * self.showing as u8 as f32,
            moon: self.moon.through,
            moon_way: self.moon.way * Vec4::ONE.with_w(1.0 - veil),
            moon_light: (self.moon.light * (1.0 - veil)).with_w(view.time),
            rooms: self.moon.rooms,
            mirrors: self.places,
            levels: Vec4::from_array(self.levels).with_x(self.moon.now - self.moon.started),
            lamps: self.lamps,
            strong: self.strong,
            drip: self.moon.drip,
            pool: self.moon.pool,
            falls: self.moon.falls,
            smoke: self.smoke,
            dark: self.dark,
            shelf: mishaps::shelf(view.time),
            heart: self.heart,
            sky: ending::sky(view.dawn),
            typed: typed.letters,
            typing: Vec4::X * typed.up + Vec4::Y * ending::broke(view.time, self.heart[2].w),
            apart: self.apart,
            amber: [Vec4::ZERO; 2],
            went: (view.at - eye_of(&before)).extend(0.0),
            mirror: Vec4::ZERO,
            mirror_back: Mat4::IDENTITY,
        };
        self.before = now;
        self.count += 1;
        self.number = self.number.wrapping_add(1);
        frame
    }

    /// Records a whole picture on `image`, which is left as `shown`. `now` is
    /// the turn, and turns have to follow one another.
    #[allow(clippy::too_many_arguments)]
    pub fn picture(
        &mut self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        now: usize,
        scene: &Scene,
        view: &Shot,
        image: (vk::Image, vk::ImageView),
        shown: vk::ImageLayout,
    ) -> Result<(), Error> {
        let trace = self.traces.get_mut(now).ok_or("no such turn")?;
        copy_in(trace, bytemuck::bytes_of(&self.trace))?;
        self.written.take(gpu, commands);
        if let Some(slip) = &mut self.slip {
            slip.take(gpu, commands);
        }
        if let Some(museum) = &scene.museum {
            self.levels = std::array::from_fn(|n| museum.level(n as u32, view.time, view.ends));
            let started = self.moon.started;
            for ((n, lamp), told) in (0..).zip(&museum.lamps).zip(&mut self.lamps) {
                *told = lamp.told(&museum.tracks, &museum.sparks, view.time, started);
                self.strong[n] = lamp.strong(&museum.sparks, view.time, started);
            }
            if view.ends {
                ending::lamps(view.time, view.dawn, &mut self.lamps);
                self.heart = ending::heart(view.time);
                self.strong = Vec4::ZERO;
            } else {
                // Until its end, the S is as always.
                let always = if museum.ends {
                    ending::ALWAYS
                } else {
                    Vec3::ZERO
                };
                self.heart = [Vec4::ZERO, always.extend(0.0), Vec4::ZERO];
                mishaps::lamps(view.time, &mut self.lamps, &mut self.strong);
                self.smoke = mishaps::smoke(view.time, view.at);
                self.dark = mishaps::dark(view.time);
            }
        }
        // Where everything was in the picture before, for what moves by itself to
        // be followed.
        self.moon.was = match self.truth {
            Some((_, before)) => before,
            None if self.count == 0 => view.time,
            None => self.moon.now,
        };
        self.moon.now = view.time;
        let moments = [self.moon.taken, self.moon.now, self.moon.was];
        self.moved.tell(now, scene, moments, view)?;
        let mut frame = self.told(view);
        frame.amber = self.moved.amber(&scene.shapes, view.torch_at);
        let panes = &self.targets.panes;
        let ground = scene.museum.as_ref().map(Museum::ground);
        // Rays find by themselves what the panes and the water reflect. Not what
        // the floor does: it is so rough that this way has no noise.
        let first = if self.rays.is_some() && scene.museum.is_some() {
            panes::WATER + 1
        } else {
            0
        };
        let seen: Vec<_> = (first..panes::COUNT)
            .filter_map(|n| Some((n, panes::seen_in(n, &frame, panes.size_of(n), ground)?)))
            .collect();
        // After a bit for each of them, what else the level says: see `frame.glsl`.
        let plain = i32::from(!self.quality.grain) << panes::COUNT;
        let bounces = (self.quality.bounces as i32) << (panes::COUNT + 1);
        let himself = i32::from(self.guard.is_some()) << (panes::COUNT + 4);
        let drawn = seen.iter().map(|(n, _)| 1 << n).sum::<i32>();
        let traced = if self.quality.rays {
            self.quality.traced.bits() << (panes::COUNT + 5)
        } else {
            0
        };
        // All of it is under 2²⁴: a number with a point has room for it, whole.
        frame.panes.x = (drawn + plain + bounces + himself + traced) as f32;
        if let Some(guard) = &mut self.guard {
            guard.tell(now, view)?;
        }
        let walls = scene.museum.as_ref().map(|museum| museum.walls.as_slice());
        let walls = walls.unwrap_or_default();
        // Without rays, what a mirror shows is drawn as well: of those that are seen, the one
        // that takes up the most.
        let mirrors = (self.guard.iter()).filter(|_| self.targets.reflected.is_some());
        let glass = mirrors
            .flat_map(|guard| guard.mirrors().enumerate())
            .filter(|(_, (low, high))| {
                let bounds = Bounds {
                    low: *low,
                    high: *high,
                };
                !hidden(walls, frame.eye.truncate(), None, &bounds)
            })
            .filter_map(|(n, on)| Some((n, panes::in_a_mirror(&frame, self.targets.size, on)?)))
            .max_by_key(|(_, glass)| glass.part.extent.width * glass.part.extent.height);
        let (mut seen, mut glass) = (seen, glass);
        if let Some((_, glass)) = &glass {
            (frame.mirror, frame.mirror_back) = (glass.plane(), glass.told.seen.inverse());
        }
        // And in it, another that is before it. What that one shows goes where the first pane of
        // the case has what it reflects: from in front of a mirror the case is out of sight.
        let mut other = None;
        if let (Some(guard), Some((which, glass))) = (&self.guard, &mut glass) {
            let from = Frame {
                now: glass.told.seen,
                ..glass.told
            };
            let size = self.targets.panes.size_of(IN_THE_OTHER);
            other = (guard.mirrors().enumerate())
                .filter(|(n, _)| n != which && seen.iter().all(|(pane, _)| *pane != IN_THE_OTHER))
                .filter(|(_, (low, high))| {
                    let middle = 0.5 * (low[glass.axis] + high[glass.axis]);
                    (middle - glass.level) * glass.faces > 0.05
                })
                .filter_map(|(_, on)| panes::in_a_mirror(&from, size, on))
                .max_by_key(|glass| glass.part.extent.width * glass.part.extent.height);
            if let Some(other) = &mut other {
                glass.told.mirror = other.plane();
                other.told.now = glass.told.now;
                seen.push((IN_THE_OTHER, (other.told, other.part)));
            }
        }
        let mut told = vec![0u8; FRAME * FRAMES];
        let all = seen.iter().map(|(n, (frame, _))| (n + 1, frame));
        let of_mirror = glass.iter().map(|(_, glass)| (OF_THE_MIRROR, &glass.told));
        for (n, frame) in all.chain(of_mirror).chain([(0, &frame)]) {
            let room = told.get_mut(n * FRAME..).ok_or("no room")?;
            let bytes = bytemuck::bytes_of(frame);
            room.get_mut(..bytes.len())
                .ok_or("no room")?
                .copy_from_slice(bytes);
        }
        let room = self.frames.get_mut(now).ok_or("no such turn")?;
        copy_in(room, &told)?;
        let device = &gpu.device;
        // SAFETY: the caller is recording these commands, and what this turn
        // timed has been read.
        unsafe {
            device.reset_query_pool(self.clocks, MARKS * now as u32, MARKS);
            let top = vk::PipelineStageFlags2::TOP_OF_PIPE;
            device.cmd_write_timestamp2(commands, top, self.clocks, MARKS * now as u32);
        }
        let set = [*self.sets.get(now).ok_or("no such turn")?];
        let graphics = vk::PipelineBindPoint::GRAPHICS;
        for what in [graphics, vk::PipelineBindPoint::COMPUTE] {
            // SAFETY: the caller is recording these commands, with things that are
            // alive until they have been carried out.
            unsafe {
                device.cmd_bind_descriptor_sets(commands, what, self.layout, 0, &set, &[0]);
            }
        }
        // Before anything reads what is there: from here on it is the same all along.
        if let Some(blocks) = &scene.blocks {
            blocks.want(wanted_from(view.at));
            blocks.go_on(gpu, commands);
        }
        // The guard first: he is one of the things rays meet.
        if let Some(guard) = &self.guard {
            guard.bend(gpu, commands, self.pipelines.bend);
            if let Some(rays) = &self.rays {
                rays.bend(gpu, commands, (guard, now), false)?;
            }
        }
        if let Some(rays) = &mut self.rays {
            rays.draw(gpu, commands, (scene, &self.moved), now)?;
        }
        let (t, p) = (&self.targets, &self.pipelines);
        if let (Some(guard), Some(with)) = (&self.guard, p.round_him) {
            guard.look_round(gpu, commands, with);
        }
        let settled = t.settled.get(now).ok_or("no such turn")?;
        // SAFETY: as above.
        unsafe {
            let corners = [scene.points.handle, scene.corners.handle];
            device.cmd_bind_vertex_buffers(commands, 0, &corners, &[0, 0]);
            device.cmd_bind_index_buffer(commands, scene.order.handle, 0, vk::IndexType::UINT32);
        }
        // The end of each of the `STEPS`, in their order.
        let step = Cell::new(0);
        let mark = || {
            step.set(step.get() + 1);
            let end = vk::PipelineStageFlags2::BOTTOM_OF_PIPE;
            let which = MARKS * now as u32 + step.get();
            // SAFETY: as above, and each is written once a picture.
            unsafe { device.cmd_write_timestamp2(commands, end, self.clocks, which) };
        };
        mark();
        // Only what can be seen, from the torch, from behind each pane and from
        // the eye, and what is nearest first: it hides the rest. Nor what is behind a wall:
        // `from` is where one looks from, and over which floor or water, if it is from under.
        let ends = view.ends;
        let broken = ends.then(|| ending::is_broken(view.time));
        // Of a mirror, only the walls that are before it.
        let before = |glass: Option<&panes::Glass>| -> Vec<Wall> {
            let kept = |glass: &panes::Glass, wall: &Wall| {
                wall.before(glass.axis, glass.level, glass.faces)
            };
            glass.map_or_else(Vec::new, |glass| {
                walls.iter().filter_map(|wall| kept(glass, wall)).collect()
            })
        };
        let before_it = before(glass.as_ref().map(|(_, glass)| glass));
        let before_other = before(other.as_ref());
        let (shapes, parts) = (&scene.shapes, &scene.parts);
        let watched = scene.blocks.as_ref().filter(|blocks| blocks.watches);
        type From = (Vec4, Option<f32>);
        let seen_by = move |walls: &[Wall], through: &Mat4, from: From, loose: f32| -> Vec<Shown> {
            let look = parts::Look {
                through,
                walls,
                from: from.0.truncate(),
                over: from.1,
                loose,
            };
            let mut there: Vec<_> = (0..)
                .zip(shapes)
                .filter(|(n, _)| watched.is_some() || scene.is_there(*n))
                .filter(|(_, shape)| shape.is_there(broken) && shape.bounds.is_seen(through))
                .filter(|(_, shape)| !hidden(walls, look.from, look.over, &shape.bounds))
                .filter_map(|(n, shape)| Some((n, parts.seen(n, shape, &look)?)))
                .filter(|(n, _)| watched.is_none_or(|blocks| blocks.notice(*n)))
                .map(|(_, shown)| shown)
                .map(|shown| (shown.bounds.away(through).0, shown))
                .collect();
            there.sort_by(|one, other| one.0.total_cmp(&other.0));
            there.into_iter().map(|(_, shown)| shown).collect()
        };
        let there = move |through: &Mat4, from: From, loose| seen_by(walls, through, from, loose);
        // All of them at once, each in a thread: the card waits for the first of them. How big
        // a point of each is, a metre away, is as much as it can be off.
        let a_point =
            |told: &Frame, wide: u32| 2.0 / (told.seen.row(0).truncate().length() * wide as f32);
        let turned = seen.iter().map(|(n, (turned, _))| {
            // The case's panes are looked at from behind them, and there is nothing under.
            let over = (*n >= panes::WATER).then_some(turned.panes.y);
            let loose = a_point(turned, panes.size_of(*n).width);
            let walls = match &other {
                Some(_) if *n == IN_THE_OTHER => before_other.as_slice(),
                _ => walls,
            };
            (walls, &turned.seen, (turned.eye, over), loose)
        });
        let in_glass = glass.iter().map(|(_, glass)| {
            let loose = a_point(&glass.told, self.targets.size.width);
            let from = (glass.told.eye, None);
            (before_it.as_slice(), &glass.told.seen, from, loose)
        });
        let eye = (walls, &frame.now, (frame.eye, None), 0.0);
        // Where rays find the shades, the torch's map only says where its haze has light.
        let loose = if self.rays.is_some() { 0.01 } else { 0.0 };
        let (mut lit, others) = std::thread::scope(|scope| {
            let others = std::iter::once(eye).chain(turned).chain(in_glass);
            let others: Vec<_> = others
                .map(|(walls, through, from, loose)| {
                    scope.spawn(move || seen_by(walls, through, from, loose))
                })
                .collect();
            let lit = there(&frame.lit, (frame.torch_at, None), loose);
            let others: Result<Vec<_>, _> = others.into_iter().map(|one| one.join()).collect();
            (lit, others)
        });
        let mut others = others.map_err(|_| "what is seen isn't known")?.into_iter();
        let before_the_eye = others.next().unwrap_or_default();
        // The torch goes through the S, and leaves its amber behind: see `through_the_s`.
        lit.retain(|shape| !shape.amber());
        self.shadows(gpu, commands, &self.shadow, &lit, None);
        for (n, (lamp, map)) in (0..).zip(self.lamps.iter().zip(&self.lamp_maps)) {
            // Only of what is on, and where what it lights can be seen.
            let mut drawn = self.lamps_drawn.get();
            // Round the first one there is always a moth, but at the end.
            let same = drawn.get(n as usize) == Some(&lamp.through);
            let there_already = same && (n > 0 || ends);
            if lamp.is_on() && !there_already && lamp.reaches().is_seen(&frame.now) {
                if let Some(drawn) = drawn.get_mut(n as usize) {
                    // What it reaches is the same until it moves.
                    *drawn = lamp.through;
                }
                self.lamps_drawn.set(drawn);
                let near = there(&lamp.through, (lamp.at, None), 0.0);
                let mut near: Vec<_> = near.into_iter().filter(|s| s.of_the_museum()).collect();
                if ends {
                    // What flies would leave its shade behind.
                    near.retain(|shape| !shape.flock() && !ending::is_of_the_s(&shape.bounds));
                }
                self.shadows(gpu, commands, map, &near, Some(n));
            }
        }
        mark();
        // Rays find by themselves what the torch falls on.
        let thrown = self.rays.is_none().then_some(lit.as_slice());
        self.bounce
            .draw(gpu, commands, thrown, self.layout, (p.throw, p.gather));
        // With rays, only what is rough shows what the torch does from there: once every two
        // pictures, from the first, nobody can tell.
        if self.rays.is_none() || self.count % 2 == 1 {
            self.mirrors.relight(gpu, commands, p.relight);
        }
        mark();
        for ((n, (_, part)), mut there) in seen.iter().zip(others.by_ref()) {
            let of_it = other.as_ref().filter(|_| *n == IN_THE_OTHER);
            if let Some(glass) = of_it {
                there.retain(|s| glass.is_before(&s.bounds));
            }
            let room = *n >= panes::WATER || of_it.is_some();
            self.mirrored(gpu, commands, &there, set[0], (*n, *part, room));
        }
        if let (Some(guard), Some(seen), Some(with)) = (&self.guard, &t.reflected, p.guard) {
            let mut before_it = others.next().unwrap_or_default();
            if let Some((_, glass)) = &glass {
                before_it.retain(|s| glass.is_before(&s.bounds));
            }
            let which = glass.as_ref().map(|(n, glass)| (*n, glass.part));
            let bind = |frame: usize| {
                let frame = [(FRAME * frame) as u32];
                // SAFETY: as above, and there is one there.
                unsafe {
                    device.cmd_bind_descriptor_sets(
                        commands,
                        graphics,
                        self.layout,
                        0,
                        &set,
                        &frame,
                    );
                }
            };
            guard.draw(gpu, commands, (with, self.layout), (seen, which), || {
                bind(OF_THE_MIRROR);
                self.turned(gpu, commands, &before_it, |s| !s.flat() && !s.water());
            });
            bind(0);
            // SAFETY: as above. He has an order of his own.
            unsafe {
                let order = scene.order.handle;
                device.cmd_bind_index_buffer(commands, order, 0, vk::IndexType::UINT32);
            }
        }
        mark();
        let there = before_the_eye;
        self.scene(gpu, commands, &there);
        self.followed(gpu, commands, &there);
        mark();
        self.finished(gpu, commands, now, &mark);
        mark();
        // Each step reads what the one before it wrote.
        let (flat, wrote) = (
            whole(vk::ImageAspectFlags::COLOR),
            (READ.0 | DRAWN.0, DRAWN.1),
        );
        let whole_new = vk::AttachmentLoadOp::DONT_CARE;
        let drawn_on = |image: &Image| {
            change(
                gpu,
                commands,
                image.handle,
                flat,
                (NEW, ON_COLOUR),
                wrote,
                DRAWN,
            );
        };
        let read = |image: &Image| {
            change(
                gpu,
                commands,
                image.handle,
                flat,
                (ON_COLOUR, SEEN),
                DRAWN,
                READ,
            );
        };
        if view.air > 0.0 {
            // Worked out where the halved picture will go later.
            drawn_on(&t.halved);
            let onto = (t.halved.view, halved(t.size));
            self.step(gpu, commands, p.air, onto, whole_new, &[]);
            read(&t.halved);
            let over = vk::AttachmentLoadOp::LOAD;
            let onto = (t.picture.view, t.size);
            self.step(gpu, commands, p.mist, onto, over, &[]);
        }
        mark();
        read(&t.picture);
        for (with, image) in [(p.halve, &t.halved), (p.focus, &t.blurry)] {
            drawn_on(image);
            if frame.blurs() {
                let onto = (image.view, halved(t.size));
                self.step(gpu, commands, with, onto, whole_new, &[]);
            }
            read(image);
        }
        mark();
        // The panes go over what the lens has blurred: what is on them is
        // much nearer than what is seen through them.
        drawn_on(&t.focused);
        let onto = (t.focused.view, t.size);
        self.step(gpu, commands, p.fill, onto, whole_new, &[]);
        mark();
        self.sharp_glass(gpu, commands, &there, &frame, now);
        mark();
        read(&t.focused);
        drawn_on(settled);
        let onto = (settled.view, t.size);
        self.step(gpu, commands, p.settle, onto, whole_new, &[]);
        read(settled);
        // As a shutter would leave it, where its light was: the next picture is
        // joined with the sharp one.
        drawn_on(&t.picture);
        let onto = (t.picture.view, t.size);
        self.step(gpu, commands, p.smear, onto, whole_new, &[]);
        if view.air > 0.0 && self.moon.way.w > 0.0 {
            // The dust goes after all that joins and smears, for none to eat it.
            let layouts = (ON_COLOUR, ON_COLOUR);
            change(gpu, commands, t.picture.handle, flat, layouts, DRAWN, DRAWN);
            self.dust(gpu, commands);
        }
        read(&t.picture);
        mark();
        // Each half as big as the one before, and then each over the next.
        let [down, up] = p.glare;
        for (n, (glare, size)) in t.glares.iter().enumerate() {
            drawn_on(glare);
            let told = [(n as i32 - 1).to_ne_bytes(), 0f32.to_ne_bytes()].concat();
            self.step(gpu, commands, down, (glare.view, *size), whole_new, &told);
            read(glare);
        }
        for (n, (glare, size)) in t.glares.iter().enumerate().rev().skip(1) {
            let back = (SEEN, ON_COLOUR);
            change(gpu, commands, glare.handle, flat, back, READ, DRAWN);
            let told = [(n as i32 + 1).to_ne_bytes(), SPREADS.to_ne_bytes()].concat();
            let over = vk::AttachmentLoadOp::LOAD;
            self.step(gpu, commands, up, (glare.view, *size), over, &told);
            read(glare);
        }
        mark();
        // Shown on a screen it waits for its semaphore; copied, for this.
        let start = (DRAWN.0, vk::AccessFlags2::NONE);
        let next = if shown == vk::ImageLayout::TRANSFER_SRC_OPTIMAL {
            // To a file, or onto a screen of another size: see `canvas.rs`.
            (
                vk::PipelineStageFlags2::COPY | vk::PipelineStageFlags2::BLIT,
                vk::AccessFlags2::TRANSFER_READ,
            )
        } else {
            start
        };
        change(gpu, commands, image.0, flat, (NEW, ON_COLOUR), start, DRAWN);
        let text = Text {
            exposure: view.exposure.exp2(),
            thick: self.thick,
            curve: self.curve,
            over: self.over,
        };
        self.step(
            gpu,
            commands,
            p.show,
            (image.1, t.size),
            whole_new,
            bytemuck::bytes_of(&text),
        );
        change(
            gpu,
            commands,
            image.0,
            flat,
            (ON_COLOUR, shown),
            DRAWN,
            next,
        );
        if self.measures {
            self.measure(gpu, commands, now);
        }
        mark();
        Ok(())
    }

    /// Leaves how deep the middle of this picture is where `middle` reads it.
    fn measure(&self, gpu: &Gpu, commands: vk::CommandBuffer, now: usize) {
        let Some(into) = self.middles.get(now) else {
            return;
        };
        let (depth, size) = (self.targets.depth.handle, self.targets.size);
        let deep = whole(vk::ImageAspectFlags::DEPTH);
        let copied = (
            vk::PipelineStageFlags2::COPY,
            vk::AccessFlags2::TRANSFER_READ,
        );
        let (mid, off) = ([size.width / 2, size.height / 2], (size.height / 90).max(1));
        let points: [[i32; 2]; MIDDLES] = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]];
        let parts: [_; MIDDLES] = std::array::from_fn(|n| {
            let at = [0, 1].map(|k| mid[k] as i32 + points[n][k] * off as i32);
            vk::BufferImageCopy::default()
                .buffer_offset(n as u64 * 4)
                .image_subresource(
                    vk::ImageSubresourceLayers::default()
                        .aspect_mask(vk::ImageAspectFlags::DEPTH)
                        .layer_count(1),
                )
                .image_offset(vk::Offset3D {
                    x: at[0].clamp(0, size.width as i32 - 1),
                    y: at[1].clamp(0, size.height as i32 - 1),
                    z: 0,
                })
                .image_extent(vk::Extent3D {
                    width: 1,
                    height: 1,
                    depth: 1,
                })
        });
        let from = vk::ImageLayout::TRANSFER_SRC_OPTIMAL;
        let read = (READ.0, vk::AccessFlags2::NONE);
        change(gpu, commands, depth, deep, (SEEN, from), read, copied);
        let seen = [vk::MemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::COPY)
            .src_access_mask(vk::AccessFlags2::TRANSFER_WRITE)
            .dst_stage_mask(vk::PipelineStageFlags2::HOST)
            .dst_access_mask(vk::AccessFlags2::HOST_READ)];
        let seen = vk::DependencyInfo::default().memory_barriers(&seen);
        // SAFETY: the buffer has room for all of the points, that are inside of the image,
        // and it isn't read until this picture's fence has been waited for.
        unsafe {
            gpu.device
                .cmd_copy_image_to_buffer(commands, depth, from, into.handle, &parts);
            gpu.device.cmd_pipeline_barrier2(commands, &seen);
        }
        change(gpu, commands, depth, deep, (from, SEEN), copied, READ);
    }

    /// How many metres away what was in the middle of the last picture made in this turn
    /// is. Its fence has been waited for.
    pub fn middle(&self, now: usize) -> Option<f32> {
        let raw = self.middles.get(now)?.room.mapped_slice()?;
        let raw = raw.get(..MIDDLES * 4)?.as_chunks::<4>().0.iter();
        // The nearer, the bigger, and nought is infinitely far.
        let mut all: Vec<_> = raw.map(|four| f32::from_le_bytes(*four)).collect();
        all.sort_by(f32::total_cmp);
        let usual = all.get(MIDDLES / 2).copied()?;
        (usual > NEAREST / 60.0).then(|| NEAREST / usual)
    }

    /// Draws these, with `with` and whatever is bound.
    fn shapes<'a, 'b: 'a>(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        with: vk::Pipeline,
        shapes: impl Iterator<Item = &'a Shown<'b>>,
        flags: u32,
    ) {
        let device = &gpu.device;
        // SAFETY: see `picture`; the caller has begun to draw.
        unsafe {
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, with);
            for shape in shapes {
                let mut told = shape.told;
                told.flags |= flags;
                if shape.of_the_museum() && !shape.glass() {
                    let level = self.levels.get(shape.switch as usize).copied();
                    let level = level.or(pilots::level(self.apart, shape.switch));
                    told.silver = match shape.switch {
                        // How bright it is and, over nought, that it says itself what colour:
                        // see `frame.heart`.
                        ending::HOT if self.heart[2].w > 0.0 => [1.0, 1.0],
                        ending::HOT => [1.0, 0.0],
                        _ => [level.unwrap_or(1.0), 0.0],
                    };
                }
                if let Some((slot, turned)) = self.moved.of(shape) {
                    told.flags |= TURNS;
                    if with == self.pipelines.moves {
                        // Its finish has nothing to do there.
                        told.sheet = slot;
                    }
                    let look = Look {
                        told,
                        through: turned.to_cols_array_2d(),
                    };
                    let look = bytemuck::bytes_of(&look);
                    device.cmd_push_constants(commands, self.layout, BOTH, 0, look);
                } else {
                    let told = bytemuck::bytes_of(&told);
                    device.cmd_push_constants(commands, self.layout, BOTH, 0, told);
                }
                for (first, many) in shape.runs(self.moon.now) {
                    device.cmd_draw_indexed(commands, many, 1, first, 0, 0);
                }
            }
        }
    }

    /// What is reflected in something flat, of what it `has`, on what is being drawn.
    fn turned(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        there: &[Shown],
        has: impl Fn(&Shape) -> bool,
    ) {
        let [solid, leaf, silver, glass] = self.pipelines.turned;
        let whiches: [fn(&Shape) -> bool; 3] = [Shape::solid, Shape::leaf, Shape::silvered];
        for (with, which) in [solid, leaf, silver].into_iter().zip(whiches) {
            let inside = there.iter().filter(|s| has(s) && which(s));
            self.shapes(gpu, commands, with, inside, AFTER);
        }
        // The glass, all of it sharp, from the furthest.
        let inside = there.iter().rev().filter(|s| has(s) && s.clear());
        self.shapes(gpu, commands, glass, inside, AFTER);
    }

    /// What the `n`th pane of the case reflects, on the part of the picture it
    /// takes up: all there is in the case, seen from behind it. Or the `room`, in the water, in
    /// the floor and where a mirror is seen in another one.
    fn mirrored(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        there: &[Shown],
        set: vk::DescriptorSet,
        (n, part, room): (usize, vk::Rect2D, bool),
    ) {
        let (device, t) = (&gpu.device, &self.targets);
        let Some(image) = t.panes.images.get(n) else {
            return;
        };
        let turn = |image: &Image, part, layouts, before, after| {
            change(gpu, commands, image.handle, part, layouts, before, after);
        };
        let (flat, deep) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        // The picture before this one, or the pane before, may still be at it.
        let used = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        turn(image, flat, (NEW, ON_COLOUR), used, DRAWN);
        let old = (READ.0 | DEEP.0, DEEP.1);
        turn(&t.panes_depth, deep, (NEW, ON_DEPTH), old, DEEP);
        let on = |view, layout, end| {
            vk::RenderingAttachmentInfo::default()
                .image_view(view)
                .image_layout(layout)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(end)
        };
        let keep = vk::AttachmentStoreOp::STORE;
        let floor = n == panes::FLOOR;
        let onto = if floor {
            t.panes.onto_floor
        } else {
            image.view
        };
        let colours = [on(onto, ON_COLOUR, keep)];
        let depth = on(t.panes_depth.view, ON_DEPTH, keep);
        let pass = vk::RenderingInfo::default()
            .render_area(part)
            .layer_count(1)
            .color_attachments(&colours)
            .depth_attachment(&depth);
        let graphics = vk::PipelineBindPoint::GRAPHICS;
        let frame = (FRAME * (n + 1)) as u32;
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_bind_descriptor_sets(commands, graphics, self.layout, 0, &[set], &[frame]);
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, t.panes.size_of(n));
            device.cmd_set_scissor(commands, 0, &[part]);
            // In the water and the floor, all of the museum but its glass, that
            // is hardly seen there, and the water itself.
            self.turned(gpu, commands, there, |shape| {
                (room && !shape.flat() && !shape.water()) || shape.in_the_case()
            });
            device.cmd_end_rendering(commands);
            device.cmd_bind_descriptor_sets(commands, graphics, self.layout, 0, &[set], &[0]);
        }
        if floor {
            let filled = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
            turn(image, flat, (ON_COLOUR, filled), DRAWN, FILLED);
            halves(gpu, commands, image, t.panes.floor);
        } else {
            turn(image, flat, (ON_COLOUR, SEEN), DRAWN, READ);
        }
        turn(&t.panes_depth, deep, (ON_DEPTH, SEEN), DEEP, READ);
    }

    /// What the torch reaches, or one of the lamps that change.
    fn shadows(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        map: &Image,
        lit: &[Shown],
        lamp: Option<u32>,
    ) {
        let device = &gpu.device;
        let part = whole(vk::ImageAspectFlags::DEPTH);
        let start = (READ.0 | DEEP.0, vk::AccessFlags2::NONE);
        change(
            gpu,
            commands,
            map.handle,
            part,
            (NEW, ON_DEPTH),
            start,
            DEEP,
        );
        let depth = vk::RenderingAttachmentInfo::default()
            .image_view(map.view)
            .image_layout(ON_DEPTH)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .store_op(vk::AttachmentStoreOp::STORE);
        let side = lamp.map_or(self.quality.shadow, |_| LAMP_SIDE);
        let size = vk::Extent2D {
            width: side,
            height: side,
        };
        let pass = vk::RenderingInfo::default()
            .render_area(size.into())
            .layer_count(1)
            .depth_attachment(&depth);
        // SAFETY: see `picture`. A cleared depth is all noughts: infinitely far.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            let solid = lit.iter().filter(|shape| shape.solid());
            if let Some(lamp) = lamp {
                // Which one goes in what no flag gets to.
                self.shapes(gpu, commands, self.pipelines.lamp, solid, lamp << 28);
            } else {
                self.shapes(gpu, commands, self.pipelines.shadow, solid, 0);
                // Of the glass, only what the torch doesn't go through.
                let shades = lit.iter().filter(|s| s.silvered() || s.leaf());
                self.shapes(gpu, commands, self.pipelines.shade, shades, 0);
            }
            device.cmd_end_rendering(commands);
        }
        change(
            gpu,
            commands,
            map.handle,
            part,
            (ON_DEPTH, SEEN),
            DEEP,
            // The dust looks at it before it is even drawn.
            (READ.0 | vk::PipelineStageFlags2::VERTEX_SHADER, READ.1),
        );
    }

    /// The shapes and the glass over them. The light is left still being drawn
    /// on, and the depth to be read.
    fn scene(&self, gpu: &Gpu, commands: vk::CommandBuffer, there: &[Shown]) {
        let (device, t) = (&gpu.device, &self.targets);
        let (flat, part) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        // The picture before this one draws on the same images, and has to
        // have finished with them.
        let sunk = (DEEP.0, vk::AccessFlags2::DEPTH_STENCIL_ATTACHMENT_WRITE);
        let used = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        change(
            gpu,
            commands,
            t.rough.handle,
            flat,
            (NEW, ON_COLOUR),
            used,
            DRAWN,
        );
        change(
            gpu,
            commands,
            t.rough_depth.handle,
            part,
            (NEW, ON_DEPTH),
            sunk,
            DEEP,
        );
        change(
            gpu,
            commands,
            t.depth.handle,
            part,
            (NEW, ON_DEPTH),
            used,
            RESOLVED,
        );
        let more = t.cast.iter().flat_map(|cast| &cast.samples);
        let more: Vec<_> = more.collect();
        for image in &more {
            let layouts = (NEW, ON_COLOUR);
            change(gpu, commands, image.handle, flat, layouts, used, DRAWN);
        }
        let colours: Vec<_> = [&t.rough]
            .into_iter()
            .chain(more.iter().copied())
            .map(|image| {
                vk::RenderingAttachmentInfo::default()
                    .image_view(image.view)
                    .image_layout(ON_COLOUR)
                    .load_op(vk::AttachmentLoadOp::CLEAR)
                    .store_op(vk::AttachmentStoreOp::STORE)
            })
            .collect();
        let depth = vk::RenderingAttachmentInfo::default()
            .image_view(t.rough_depth.view)
            .image_layout(ON_DEPTH)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .store_op(vk::AttachmentStoreOp::STORE)
            .resolve_mode(gpu.nearest)
            .resolve_image_view(t.depth.view)
            .resolve_image_layout(ON_DEPTH);
        let pass = vk::RenderingInfo::default()
            .render_area(t.size.into())
            .layer_count(1)
            .color_attachments(&colours)
            .depth_attachment(&depth);
        let p = &self.pipelines;
        type Which = fn(&Shape) -> bool;
        // Painting is dear, and half of what there is hides behind the rest.
        let solid: [(vk::Pipeline, Which); 3] = [
            (p.first, Shape::solid),
            (p.case, |shape| shape.solid() && !shape.amber()),
            (p.amber, Shape::amber),
        ];
        let others: [(vk::Pipeline, Which); 3] = [
            (p.worn, Shape::worn),
            // The leaves inside the valves, under their glass.
            (p.mica, Shape::leaf),
            // The silvered tops first, by how far they are: through them neither
            // their own far side nor what is behind can be seen.
            (p.silver, Shape::silvered),
        ];
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, t.size);
            let draw = |(with, which): (vk::Pipeline, Which)| {
                let shapes = there.iter().filter(|shape| which(shape));
                self.shapes(gpu, commands, with, shapes, 0);
            };
            solid.into_iter().for_each(draw);
            if self.moon.way.w > 0.0 {
                device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, p.sky);
                device.cmd_draw(commands, 3, 1, 0, 0);
            }
            others.into_iter().for_each(draw);
            // Glass, from the furthest: each one is seen through the next.
            let glass = there.iter().rev().filter(|shape| shape.clear());
            let glass: Vec<_> = glass.collect();
            for alike in glass.chunk_by(|one, other| one.flat() == other.flat()) {
                let is_flat = alike.first().is_some_and(|shape| shape.flat());
                let with = if is_flat { p.flat } else { p.blown };
                self.shapes(gpu, commands, with, alike.iter().copied(), 0);
            }
            device.cmd_end_rendering(commands);
        }
        change(
            gpu,
            commands,
            t.depth.handle,
            part,
            (ON_DEPTH, SEEN),
            RESOLVED,
            READ,
        );
        change(
            gpu,
            commands,
            t.rough.handle,
            flat,
            (ON_COLOUR, SEEN),
            DRAWN,
            READ,
        );
        for image in more {
            let layouts = (ON_COLOUR, SEEN);
            change(gpu, commands, image.handle, flat, layouts, DRAWN, READ);
        }
    }

    /// How far each thing that moves by itself was in the picture before, where it
    /// is what is seen.
    fn followed(&self, gpu: &Gpu, commands: vk::CommandBuffer, there: &[Shown]) {
        let (device, t) = (&gpu.device, &self.targets);
        let flat = whole(vk::ImageAspectFlags::COLOR);
        let used = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        let turn = |layouts, before, after| {
            change(gpu, commands, t.moves.handle, flat, layouts, before, after);
        };
        turn((NEW, ON_COLOUR), used, DRAWN);
        let still = vk::ClearColorValue {
            float32: [STILL; 4],
        };
        let colours = [vk::RenderingAttachmentInfo::default()
            .image_view(t.moves.view)
            .image_layout(ON_COLOUR)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .clear_value(vk::ClearValue { color: still })
            .store_op(vk::AttachmentStoreOp::STORE)];
        let pass = vk::RenderingInfo::default()
            .render_area(t.size.into())
            .layer_count(1)
            .color_attachments(&colours);
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, t.size);
            let moving = there.iter().filter(|s| s.moves.is_some() && s.solid());
            self.shapes(gpu, commands, self.pipelines.moves, moving, 0);
            device.cmd_end_rendering(commands);
        }
        turn((ON_COLOUR, SEEN), DRAWN, READ);
    }

    /// The specks that float in the torch's beam, over the picture's light.
    fn dust(&self, gpu: &Gpu, commands: vk::CommandBuffer) {
        let (device, t) = (&gpu.device, &self.targets);
        let colours = [vk::RenderingAttachmentInfo::default()
            .image_view(t.picture.view)
            .image_layout(ON_COLOUR)
            .load_op(vk::AttachmentLoadOp::LOAD)
            .store_op(vk::AttachmentStoreOp::STORE)];
        let pass = vk::RenderingInfo::default()
            .render_area(t.size.into())
            .layer_count(1)
            .color_attachments(&colours);
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, t.size);
            let with = self.pipelines.mote;
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, with);
            device.cmd_draw(commands, 6, DUST, 0, 0);
            device.cmd_end_rendering(commands);
        }
    }

    /// What was drawn, with what the rays find, made one to a point.
    /// `done` is told after each of the three steps of the rays, there are or not.
    fn finished(&self, gpu: &Gpu, commands: vk::CommandBuffer, now: usize, done: &dyn Fn()) {
        let t = &self.targets;
        let (flat, part) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        let rays = t.cast.as_ref().zip(self.pipelines.cast.as_ref());
        let depths = |layouts, before, after| {
            if rays.is_some() {
                let image = t.rough_depth.handle;
                change(gpu, commands, image, part, layouts, before, after);
            }
        };
        depths((ON_DEPTH, SEEN), DEEP, READ);
        if let Some((cast, with)) = rays {
            cast.draw(gpu, commands, with, now, done);
        } else {
            (0..3).for_each(|_| done());
        }
        let (onto, read) = ((t.picture.view, t.size), (READ.0, vk::AccessFlags2::NONE));
        let turn = (NEW, ON_COLOUR);
        change(gpu, commands, t.picture.handle, flat, turn, read, DRAWN);
        let new = vk::AttachmentLoadOp::DONT_CARE;
        self.step(gpu, commands, self.pipelines.join, onto, new, &[]);
        // What is in focus is drawn over it later: see `sharp_valves`.
        depths((SEEN, ON_DEPTH), READ, DEEP);
        // The haze goes on top of it.
        change(
            gpu,
            commands,
            t.picture.handle,
            flat,
            (ON_COLOUR, ON_COLOUR),
            DRAWN,
            DRAWN,
        );
    }

    /// The glass that is in focus, over what the lens has already blurred: what
    /// is seen through it is often much further than it is.
    fn sharp_glass(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        there: &[Shown],
        frame: &Frame,
        now: usize,
    ) {
        let (device, t) = (&gpu.device, &self.targets);
        let sharp: Vec<_> = there
            .iter()
            .filter(|shape| shape.clear() && frame.is_sharp(&shape.within))
            .collect();
        let blown = sharp.iter().filter(|shape| shape.blown());
        let part = blown
            .filter_map(|shape| shape.within.part(&frame.now, t.size))
            .reduce(joined);
        if let Some(part) = part {
            self.sharp_valves(gpu, commands, &sharp, part);
        }
        let flat = || sharp.iter().copied().filter(|shape| shape.flat());
        let glints = self.pipelines.glints.zip(t.glints.as_ref());
        // In focus or not, what they reflect is as far as it is. With none there is nothing in
        // it, and `settle.frag` has to know. The nearest, the last: it says how far that is.
        let panes: Vec<_> = there.iter().rev().filter(|s| s.like_a_pane()).collect();
        if let Some(([found, kept, _], images)) = &glints {
            self.glints(gpu, commands, [*found, *kept], (images, now), &panes);
        }
        let glints = glints.filter(|_| !panes.is_empty());
        // The panes, right over the picture: their edges are behind the posts.
        change(
            gpu,
            commands,
            t.focused.handle,
            whole(vk::ImageAspectFlags::COLOR),
            (ON_COLOUR, ON_COLOUR),
            DRAWN,
            DRAWN,
        );
        let colours = [vk::RenderingAttachmentInfo::default()
            .image_view(t.focused.view)
            .image_layout(ON_COLOUR)
            .load_op(vk::AttachmentLoadOp::LOAD)
            .store_op(vk::AttachmentStoreOp::STORE)];
        let pass = vk::RenderingInfo::default()
            .render_area(t.size.into())
            .layer_count(1)
            .color_attachments(&colours);
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, t.size);
            self.shapes(gpu, commands, self.pipelines.pane, flat(), AFTER);
            if let Some(([_, _, with], _)) = glints {
                device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, with);
                device.cmd_draw(commands, 3, 1, 0, 0);
            }
            device.cmd_end_rendering(commands);
        }
    }

    /// What those panes reflect, by rays, at half the size of the picture; and then, at all of
    /// it, joined with what each point kept of the pictures before.
    fn glints(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        [with, keep]: [vk::Pipeline; 2],
        (glints, now): (&Glints, usize),
        panes: &[&Shown],
    ) {
        let images = &glints.found;
        let device = &gpu.device;
        let flat = whole(vk::ImageAspectFlags::COLOR);
        let turn = |layouts, before, after| {
            for image in images {
                change(gpu, commands, image.handle, flat, layouts, before, after);
            }
        };
        let used = (READ.0 | DRAWN.0, vk::AccessFlags2::COLOR_ATTACHMENT_WRITE);
        turn((NEW, ON_COLOUR), used, DRAWN);
        let colours = [0, 1].map(|n: usize| {
            vk::RenderingAttachmentInfo::default()
                .image_view(images[n].view)
                .image_layout(ON_COLOUR)
                .load_op(vk::AttachmentLoadOp::CLEAR)
                .store_op(vk::AttachmentStoreOp::STORE)
        });
        let size = halved(self.targets.size);
        let pass = vk::RenderingInfo::default()
            .render_area(size.into())
            .layer_count(1)
            .color_attachments(&colours);
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            self.shapes(gpu, commands, with, panes.iter().copied(), AFTER);
            device.cmd_end_rendering(commands);
        }
        turn((ON_COLOUR, SEEN), DRAWN, READ);
        let Some(kept) = glints.kept.get(now) else {
            return;
        };
        change(
            gpu,
            commands,
            kept.handle,
            flat,
            (NEW, ON_COLOUR),
            used,
            DRAWN,
        );
        let onto = (kept.view, self.targets.size);
        self.step(
            gpu,
            commands,
            keep,
            onto,
            vk::AttachmentLoadOp::DONT_CARE,
            &[],
        );
        change(
            gpu,
            commands,
            kept.handle,
            flat,
            (ON_COLOUR, SEEN),
            DRAWN,
            READ,
        );
    }

    /// What is blown of it, on the part of the picture it takes up: drawn apart,
    /// on nothing, in as many samples as the rest, and then put over it.
    fn sharp_valves(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        sharp: &[&Shown],
        part: vk::Rect2D,
    ) {
        let (device, t) = (&gpu.device, &self.targets);
        let (flat, deep) = (
            whole(vk::ImageAspectFlags::COLOR),
            whole(vk::ImageAspectFlags::DEPTH),
        );
        change(
            gpu,
            commands,
            t.rough.handle,
            flat,
            (NEW, ON_COLOUR),
            (READ.0, vk::AccessFlags2::NONE),
            DRAWN,
        );
        let colours = |load| {
            [vk::RenderingAttachmentInfo::default()
                .image_view(t.rough.view)
                .image_layout(ON_COLOUR)
                .load_op(load)
                .store_op(vk::AttachmentStoreOp::STORE)]
        };
        let deep_on = || {
            change(
                gpu,
                commands,
                t.rough_depth.handle,
                deep,
                (ON_DEPTH, ON_DEPTH),
                DEEP,
                DEEP,
            );
        };
        let read = (READ.0, vk::AccessFlags2::NONE);
        let depths = |layouts, before, after| {
            change(gpu, commands, t.depth.handle, deep, layouts, before, after);
        };
        let turn = |image: &Image, layouts, before, after| {
            change(gpu, commands, image.handle, flat, layouts, before, after);
        };
        let draw = |pass: &vk::RenderingInfo, shapes: &dyn Fn()| {
            // SAFETY: see `picture`.
            unsafe {
                device.cmd_begin_rendering(commands, pass);
                view_all(device, commands, t.size);
                device.cmd_set_scissor(commands, 0, &[part]);
                shapes();
                device.cmd_end_rendering(commands);
            }
        };
        let [mirror, glass] = self.pipelines.sharp;
        // Nothing has touched it since the scene was drawn. With the silver that
        // is in focus on top, it is what tells where each point was before.
        let depth = vk::RenderingAttachmentInfo::default()
            .image_view(t.rough_depth.view)
            .image_layout(ON_DEPTH)
            .load_op(vk::AttachmentLoadOp::LOAD)
            .store_op(vk::AttachmentStoreOp::STORE);
        let joined = depth
            .resolve_mode(gpu.nearest)
            .resolve_image_view(t.depth.view)
            .resolve_image_layout(ON_DEPTH);
        let pass = vk::RenderingInfo::default()
            .render_area(part)
            .layer_count(1);
        deep_on();
        // Out of that part it stays as it was.
        depths((SEEN, ON_DEPTH), read, RESOLVED);
        draw(
            &pass
                .color_attachments(&colours(vk::AttachmentLoadOp::CLEAR))
                .depth_attachment(&joined),
            &|| {
                let silver = sharp.iter().copied().filter(|shape| shape.silvered());
                self.shapes(gpu, commands, mirror, silver, AFTER);
            },
        );
        // Apart, that the glass looks up how deep what is behind it is.
        depths((ON_DEPTH, SEEN), RESOLVED, READ);
        deep_on();
        turn(&t.rough, (ON_COLOUR, ON_COLOUR), DRAWN, DRAWN);
        draw(
            &pass
                .color_attachments(&colours(vk::AttachmentLoadOp::LOAD))
                .depth_attachment(&depth),
            &|| {
                let blown = sharp.iter().copied().rev().filter(|shape| shape.blown());
                self.shapes(gpu, commands, glass, blown, AFTER);
            },
        );
        turn(&t.rough, (ON_COLOUR, SEEN), DRAWN, READ);
        turn(&t.focused, (ON_COLOUR, ON_COLOUR), DRAWN, DRAWN);
        let (onto, over) = ((t.focused.view, t.size), vk::AttachmentLoadOp::LOAD);
        self.step_on(gpu, commands, self.pipelines.over, onto, part, over, &[]);
    }

    /// One program over the whole of `target`.
    fn step(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        with: vk::Pipeline,
        onto: (vk::ImageView, vk::Extent2D),
        load: vk::AttachmentLoadOp,
        told: &[u8],
    ) {
        self.step_on(gpu, commands, with, onto, onto.1.into(), load, told);
    }

    /// The same, only over a part of it.
    #[allow(clippy::too_many_arguments)]
    fn step_on(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        with: vk::Pipeline,
        (target, size): (vk::ImageView, vk::Extent2D),
        part: vk::Rect2D,
        load: vk::AttachmentLoadOp,
        told: &[u8],
    ) {
        let device = &gpu.device;
        let colours = [vk::RenderingAttachmentInfo::default()
            .image_view(target)
            .image_layout(ON_COLOUR)
            .load_op(load)
            .store_op(vk::AttachmentStoreOp::STORE)];
        let pass = vk::RenderingInfo::default()
            .render_area(part)
            .layer_count(1)
            .color_attachments(&colours);
        // SAFETY: see `picture`.
        unsafe {
            device.cmd_begin_rendering(commands, &pass);
            view_all(device, commands, size);
            device.cmd_set_scissor(commands, 0, &[part]);
            device.cmd_bind_pipeline(commands, vk::PipelineBindPoint::GRAPHICS, with);
            if !told.is_empty() {
                device.cmd_push_constants(commands, self.layout, BOTH, 0, told);
            }
            device.cmd_draw(commands, 3, 1, 0, 0);
            device.cmd_end_rendering(commands);
        }
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        let p = self.pipelines;
        // SAFETY: only called with the card idle.
        unsafe {
            let first = [p.shadow, p.moon, p.sky, p.near, p.throw, p.gather, p.first];
            let shapes = [
                p.case, p.amber, p.worn, p.relight, p.blown, p.flat, p.pane, p.over, p.silver,
                p.mica, p.shade, p.join, p.bend,
            ];
            for each in first
                .into_iter()
                .chain(shapes)
                .chain([p.air, p.mist, p.settle, p.smear, p.halve, p.focus])
                .chain([p.fill, p.show, p.mote, p.lamp, p.moves])
                .chain(p.turned)
                .chain(p.glints.into_iter().flatten())
                .chain(p.round_him)
                .chain(p.guard)
                .chain(p.glare)
                .chain(p.sharp)
                .chain(
                    p.cast
                        .map(|c| [c.cast, c.blurred, c.calm, c.steady, c.clean])
                        .into_iter()
                        .flatten(),
                )
            {
                gpu.device.destroy_pipeline(each, None);
            }
            gpu.device.destroy_query_pool(self.clocks, None);
            gpu.device.destroy_sampler(self.smooth, None);
            gpu.device.destroy_sampler(self.compare, None);
            gpu.device.destroy_sampler(self.exact, None);
            gpu.device.destroy_sampler(self.again, None);
            gpu.device.destroy_descriptor_pool(self.pool, None);
            gpu.device.destroy_pipeline_layout(self.layout, None);
            gpu.device
                .destroy_descriptor_set_layout(self.sets_layout, None);
        }
        for frame in self.frames {
            memory.forget_buffer(gpu, frame)?;
        }
        if let Some(rays) = self.rays {
            rays.close(gpu, memory)?;
        }
        if let Some(guard) = self.guard {
            guard.close(gpu, memory)?;
        }
        self.written.close(gpu, memory)?;
        for trace in self.traces.into_iter().chain(self.middles) {
            memory.forget_buffer(gpu, trace)?;
        }
        if let Some(slip) = self.slip {
            slip.close(gpu, memory)?;
        }
        memory.forget_image(gpu, self.shadow)?;
        for map in self.lamp_maps {
            memory.forget_image(gpu, map)?;
        }
        self.moved.close(gpu, memory)?;
        self.bounce.close(gpu, memory)?;
        self.moon.close(gpu, memory)?;
        self.mirrors.close(gpu, memory)?;
        self.targets.close(gpu, memory)
    }
}

macro_rules! shader {
    ($name:literal) => {
        include_bytes!(concat!(env!("OUT_DIR"), "/", $name, ".spv"))
    };
}

impl Pipelines {
    fn new(
        gpu: &Gpu,
        layout: vk::PipelineLayout,
        shown_as: vk::Format,
        (quality, ends, himself): (Quality, bool, bool),
    ) -> Result<Self, Error> {
        let one = vk::SampleCountFlags::TYPE_1;
        let make = |plan: &Plan| pipeline(gpu, layout, plan);
        let [painted, amber, blown, flat, sharp, pane, mica, join]: [&[u8]; 8] = if quality.rays {
            [
                shader!("traced_case.frag"),
                shader!("traced_amber.frag"),
                shader!("traced_blown.frag"),
                shader!("traced_flat.frag"),
                shader!("traced_sharp.frag"),
                shader!("film.frag"),
                shader!("traced_mica.frag"),
                shader!("traced_join.frag"),
            ]
        } else {
            [
                shader!("case.frag"),
                shader!("amber.frag"),
                shader!("blown.frag"),
                shader!("flat.frag"),
                shader!("sharp.frag"),
                shader!("pane.frag"),
                shader!("mica.frag"),
                shader!("join.frag"),
            ]
        };
        let shape = Plan {
            vertex: shader!("case.vert"),
            fragment: Some(painted),
            colour: Some(LIGHT),
            more: &[],
            samples: quality.samples,
            depth: Some(true),
            over: false,
            shapes: true,
            only_where: false,
            ends,
            himself,
            onto: 1,
        };
        // With rays, the scene leaves something more to finish: see `cast.rs`.
        let left = cast::left(gpu);
        let left: &[vk::Format] = if quality.rays { &left } else { &[] };
        let scene = Plan {
            more: left,
            ..shape
        };
        let step = Plan {
            vertex: shader!("show.vert"),
            fragment: None,
            colour: Some(LIGHT),
            more: &[],
            samples: one,
            depth: None,
            over: false,
            shapes: false,
            only_where: false,
            ends,
            himself,
            onto: 1,
        };
        let single = Plan {
            samples: one,
            ..shape
        };
        Ok(Self {
            turned: [
                make(&Plan {
                    fragment: Some(shader!("turned_case.frag")),
                    ..single
                })?,
                make(&Plan {
                    fragment: Some(shader!("mica.frag")),
                    over: true,
                    ..single
                })?,
                make(&Plan {
                    fragment: Some(shader!("silver.frag")),
                    onto: 0,
                    ..single
                })?,
                make(&Plan {
                    fragment: Some(shader!("turned.frag")),
                    depth: Some(false),
                    over: true,
                    ..single
                })?,
            ],
            shadow: make(&Plan {
                vertex: shader!("shadow.vert"),
                fragment: Some(shader!("shadow.frag")),
                colour: None,
                samples: one,
                ..shape
            })?,
            lamp: make(&Plan {
                vertex: shader!("lamp.vert"),
                fragment: None,
                colour: None,
                samples: one,
                ..shape
            })?,
            moves: make(&Plan {
                vertex: shader!("moves.vert"),
                fragment: Some(shader!("moves.frag")),
                colour: Some(MOVES),
                only_where: true,
                depth: None,
                ..single
            })?,
            // As far as can be: only where there is nothing.
            sky: make(&Plan {
                fragment: Some(shader!("sky.frag")),
                samples: quality.samples,
                depth: Some(false),
                more: left,
                ..step
            })?,
            moon: make(&Plan {
                vertex: shader!("moon.vert"),
                fragment: None,
                colour: None,
                samples: one,
                ..shape
            })?,
            first: make(&Plan {
                vertex: shader!("first.vert"),
                fragment: None,
                onto: 0,
                ..scene
            })?,
            throw: if quality.rays {
                make(&Plan {
                    fragment: Some(shader!("seek.frag")),
                    colour: Some(SENT),
                    ..step
                })?
            } else {
                make(&Plan {
                    vertex: shader!("throw.vert"),
                    fragment: Some(shader!("throw.frag")),
                    colour: Some(SENT),
                    samples: one,
                    ..shape
                })?
            },
            gather: make(&Plan {
                fragment: Some(shader!("gather.frag")),
                colour: Some(LAMPS),
                ..step
            })?,
            near: make(&Plan {
                vertex: shader!("near.vert"),
                fragment: Some(shader!("near.frag")),
                more: &KEPT[1..],
                samples: one,
                onto: KEPT.len(),
                ..shape
            })?,
            blown: make(&Plan {
                fragment: Some(blown),
                depth: Some(false),
                over: true,
                onto: 4,
                ..scene
            })?,
            flat: make(&Plan {
                fragment: Some(flat),
                depth: Some(false),
                over: true,
                onto: 4,
                ..scene
            })?,
            sharp: [
                make(&Plan {
                    fragment: Some(shader!("silver.frag")),
                    onto: 0,
                    ..shape
                })?,
                make(&Plan {
                    fragment: Some(sharp),
                    depth: Some(false),
                    over: true,
                    ..shape
                })?,
            ],
            over: make(&Plan {
                fragment: Some(shader!("join.frag")),
                over: true,
                ..step
            })?,
            pane: make(&Plan {
                fragment: Some(pane),
                depth: None,
                over: true,
                ..single
            })?,
            glints: (quality.rays)
                .then(|| -> Result<_, Error> {
                    Ok([
                        make(&Plan {
                            fragment: Some(shader!("traced_pane.frag")),
                            depth: None,
                            over: true,
                            more: &[cast::SHADE],
                            onto: 2,
                            ..single
                        })?,
                        make(&Plan {
                            fragment: Some(shader!("kept.frag")),
                            ..step
                        })?,
                        make(&Plan {
                            fragment: Some(shader!("glints.frag")),
                            over: true,
                            ..step
                        })?,
                    ])
                })
                .transpose()?,
            shade: make(&Plan {
                vertex: shader!("shade.vert"),
                fragment: Some(shader!("shade.frag")),
                colour: None,
                samples: one,
                ..shape
            })?,
            mica: make(&Plan {
                fragment: Some(mica),
                over: true,
                onto: 4,
                ..scene
            })?,
            silver: make(&Plan {
                fragment: Some(shader!("silver.frag")),
                onto: 0,
                ..scene
            })?,
            case: make(&Plan { onto: 5, ..scene })?,
            amber: make(&Plan {
                fragment: Some(amber),
                onto: 5,
                ..scene
            })?,
            // What is printed faces the same way as what it is printed on.
            worn: make(&Plan {
                depth: Some(false),
                over: true,
                onto: 4,
                ..scene
            })?,
            relight: working(gpu, layout, shader!("relight.comp"))?,
            bend: working(gpu, layout, shader!("skin.comp"))?,
            round_him: (quality.rays)
                .then(|| working(gpu, layout, shader!("round_him.comp")))
                .transpose()?,
            guard: (!quality.rays)
                .then(|| {
                    make(&Plan {
                        vertex: shader!("guard.vert"),
                        fragment: Some(shader!("guard.frag")),
                        depth: Some(true),
                        ..step
                    })
                })
                .transpose()?,
            join: make(&Plan {
                fragment: Some(join),
                ..step
            })?,
            cast: if quality.rays {
                let onto = |fragment, more: &[vk::Format]| {
                    make(&Plan {
                        fragment: Some(fragment),
                        more,
                        onto: 1 + more.len(),
                        ..step
                    })
                };
                Some(cast::With {
                    cast: onto(shader!("cast.frag"), &[cast::SHADE, LIGHT, cast::SHADED])?,
                    blurred: working(gpu, layout, shader!("blurred.comp"))?,
                    calm: working(gpu, layout, shader!("calm.comp"))?,
                    steady: onto(shader!("steady.frag"), &[LIGHT, cast::SHADE])?,
                    clean: onto(shader!("clean.frag"), &[cast::SHADED; 2])?,
                })
            } else {
                None
            },
            air: make(&Plan {
                fragment: Some(shader!("air.frag")),
                ..step
            })?,
            mist: make(&Plan {
                fragment: Some(shader!("mist.frag")),
                over: true,
                ..step
            })?,
            settle: make(&Plan {
                fragment: Some(if quality.rays {
                    shader!("traced_settle.frag")
                } else {
                    shader!("settle.frag")
                }),
                ..step
            })?,
            smear: make(&Plan {
                fragment: Some(shader!("smear.frag")),
                ..step
            })?,
            mote: make(&Plan {
                vertex: shader!("mote.vert"),
                fragment: Some(shader!("mote.frag")),
                over: true,
                ..step
            })?,
            glare: [
                make(&Plan {
                    fragment: Some(shader!("glare.frag")),
                    ..step
                })?,
                make(&Plan {
                    fragment: Some(shader!("glare.frag")),
                    over: true,
                    ..step
                })?,
            ],
            halve: make(&Plan {
                fragment: Some(shader!("halve.frag")),
                ..step
            })?,
            focus: make(&Plan {
                fragment: Some(shader!("focus.frag")),
                ..step
            })?,
            fill: make(&Plan {
                fragment: Some(shader!("fill.frag")),
                ..step
            })?,
            show: make(&Plan {
                fragment: Some(shader!("show.frag")),
                colour: Some(shown_as),
                ..step
            })?,
        })
    }
}

pub fn halved(size: vk::Extent2D) -> vk::Extent2D {
    vk::Extent2D {
        width: (size.width / 2).max(1),
        height: (size.height / 2).max(1),
    }
}

impl Targets {
    fn new(
        gpu: &Gpu,
        memory: &mut Memory,
        size: vk::Extent2D,
        (quality, himself): (Quality, bool),
    ) -> Result<Self, Error> {
        let (w, h) = (size.width.max(1), size.height.max(1));
        let (colour, read) = (
            vk::ImageUsageFlags::COLOR_ATTACHMENT,
            vk::ImageUsageFlags::SAMPLED,
        );
        let sunk = vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT;
        let mut rough = Like::flat(LIGHT, w, h, colour | read);
        rough.samples = quality.samples;
        // The rays are cast from each sample's place.
        let looked = if quality.rays {
            read
        } else {
            vk::ImageUsageFlags::empty()
        };
        let mut rough_depth = Like::flat(DEPTH, w, h, sunk | looked);
        rough_depth.samples = quality.samples;
        // How far its middle is, is read from here: see `measure`.
        let back = vk::ImageUsageFlags::TRANSFER_SRC;
        let mut depth = Like::flat(DEPTH, w, h, sunk | read | back);
        (rough_depth.aspect, depth.aspect) =
            (vk::ImageAspectFlags::DEPTH, vk::ImageAspectFlags::DEPTH);
        let light = Like::flat(LIGHT, w, h, colour | read);
        let half = halved(size);
        // The panes share one, as big as the floor's, that is the biggest of them.
        let floor = if quality.mirror { size } else { half };
        let mut floor_depth = Like::flat(DEPTH, floor.width, floor.height, sunk | read);
        floor_depth.aspect = vk::ImageAspectFlags::DEPTH;
        let half = Like::flat(LIGHT, half.width, half.height, colour | read);
        let settled = (0..AHEAD)
            .map(|_| memory.image(gpu, "settled", light))
            .collect::<Result<Vec<_>, _>>()?;
        // The first picture finds something, though it won't use it, where the
        // one before it should be.
        let panes_depth = memory.image(gpu, "how far that is", floor_depth)?;
        memory.at_once(gpu, |commands| {
            let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
            for image in &settled {
                let all = whole(vk::ImageAspectFlags::COLOR);
                change(gpu, commands, image.handle, all, (NEW, SEEN), none, READ);
            }
            let all = whole(vk::ImageAspectFlags::DEPTH);
            let image = panes_depth.handle;
            change(gpu, commands, image, all, (NEW, SEEN), none, READ);
        })?;
        let size = vk::Extent2D {
            width: w,
            height: h,
        };
        let cast = if quality.rays {
            Some(Cast::new(gpu, memory, size, quality.samples)?)
        } else {
            None
        };
        let reflected = (himself && !quality.rays)
            .then(|| Reflected::new(gpu, memory, size))
            .transpose()?;
        let glints = (quality.rays)
            .then(|| -> Result<_, Error> {
                let far = Like {
                    format: cast::SHADE,
                    ..half
                };
                let mut kept =
                    || memory.image(gpu, "what is kept of what the panes reflect", light);
                let kept = (0..AHEAD).map(|_| kept()).collect::<Result<Vec<_>, _>>()?;
                // As with `settled`: the first picture finds something there.
                memory.at_once(gpu, |commands| {
                    let none = (vk::PipelineStageFlags2::NONE, vk::AccessFlags2::NONE);
                    let all = whole(vk::ImageAspectFlags::COLOR);
                    for image in &kept {
                        change(gpu, commands, image.handle, all, (NEW, SEEN), none, READ);
                    }
                })?;
                let found = [
                    memory.image(gpu, "what the panes reflect", half)?,
                    memory.image(gpu, "how far what the panes reflect is", far)?,
                ];
                Ok(Glints { found, kept })
            })
            .transpose()?;
        Ok(Self {
            size,
            cast,
            glints,
            reflected,
            rough: memory.image(gpu, "light, in samples", rough)?,
            rough_depth: memory.image(gpu, "depth, in samples", rough_depth)?,
            picture: memory.image(gpu, "light", light)?,
            depth: memory.image(gpu, "depth", depth)?,
            settled,
            halved: memory.image(gpu, "halved", half)?,
            blurry: memory.image(gpu, "blurry", half)?,
            focused: memory.image(gpu, "focused", light)?,
            panes: Panes::new(gpu, memory, size, floor)?,
            moves: memory.image(gpu, "what moves", Like::flat(MOVES, w, h, colour | read))?,
            panes_depth,
            glares: std::iter::successors(Some(halved(size)), |size| Some(halved(*size)))
                .take(GLARES)
                .map(|size| {
                    let like = Like::flat(LIGHT, size.width, size.height, colour | read);
                    Ok((memory.image(gpu, "glare", like)?, size))
                })
                .collect::<Result<Vec<_>, Error>>()?,
        })
    }

    fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        if let Some(cast) = self.cast {
            cast.close(gpu, memory)?;
        }
        if let Some(reflected) = self.reflected {
            reflected.close(gpu, memory)?;
        }
        self.panes.close(gpu, memory)?;
        let through = [self.halved, self.blurry, self.focused, self.panes_depth];
        let all = [self.rough, self.rough_depth, self.picture, self.depth];
        let glints = self.glints.into_iter();
        let glints = glints.flat_map(|glints| glints.found.into_iter().chain(glints.kept));
        for image in through.into_iter().chain([self.moves]).chain(glints) {
            memory.forget_image(gpu, image)?;
        }
        let glares = self.glares.into_iter().map(|(image, _)| image);
        for image in all.into_iter().chain(self.settled).chain(glares) {
            memory.forget_image(gpu, image)?;
        }
        Ok(())
    }
}

pub unsafe fn view_all(device: &ash::Device, commands: vk::CommandBuffer, size: vk::Extent2D) {
    let port = [vk::Viewport {
        width: size.width as f32,
        height: size.height as f32,
        max_depth: 1.0,
        ..Default::default()
    }];
    // SAFETY: the caller is recording these commands.
    unsafe {
        device.cmd_set_viewport(commands, 0, &port);
        device.cmd_set_scissor(commands, 0, &[size.into()]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// How far the eye has gone comes out of how it saw: to less than a hair.
    #[test]
    fn a_view_knows_from_where_it_is() {
        for at in [Vec3::new(17.6, -8.8, 1.62), Vec3::new(-3.0, 22.0, 6.1)] {
            let seen = from_a_lamp(70.0, at, at + Vec3::new(0.7, -1.3, -0.2));
            assert!(eye_of(&seen).distance(at) < 2e-4, "{}", eye_of(&seen));
        }
    }
}
