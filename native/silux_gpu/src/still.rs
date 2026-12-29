//! Pictures with no window, to files: to look at them, to put them beside the
//! ones of reference, and to check two things nobody should have to notice.
//! That the same picture comes out the same every time, and that nothing
//! flickers while the camera moves.

use std::fs::File;
use std::io::BufWriter;
use std::path::{Path, PathBuf};

use ash::vk;
use glam::{Vec3, Vec4};
use gpu_allocator::MemoryLocation;

use crate::apart::Apart;
use crate::camera;
use crate::draw::{Drawing, Showing, STEPS};
use crate::flicker::{self, COMING, RATE, ROW};
use crate::gpu::{Error, Gpu, Vulkan};
use crate::levels::Quality;
use crate::memory::{Buffer, Image, Like, Memory};
use crate::museum::{Museum, ROOMS};
use crate::pilots::Inside;
use crate::scene::{How, Scene, Shot};
use crate::screen::AHEAD;
use crate::tour::Tour;

/// Pictures it takes for the edges to settle.
const SETTLING: usize = 64;
/// Pictures in a row that are compared to find what flickers.
const WATCHED: usize = 24;
/// Under this, out of 255, nobody sees a point tremble.
const TREMBLES: i32 = 6;

/// Some of the guard's round, in seconds, and how many pictures of each.
#[derive(Clone, Copy)]
pub struct Round {
    pub from: f32,
    pub to: f32,
    pub rate: f32,
}

pub struct Wanted<'a> {
    pub case: &'a Path,
    pub museum: Option<&'a Path>,
    /// A file or, with `views`, the folder they go to. With `round`, where all
    /// its pictures go, one after another and four bytes to a point: whatever
    /// makes a film of them can be reading it.
    pub out: Option<&'a Path>,
    /// A picture of the round, at that second of it.
    pub moment: Option<f32>,
    pub round: Option<Round>,
    /// Of what is looked at of the round, what flickers: how many times each
    /// picture is drawn to know its truth. `held`, with the guard stopped there.
    pub truth: Option<usize>,
    pub held: bool,
    /// What gets lighter or darker at once in the round, instead. With `out`, without the
    /// film's grain and, after each picture, how far each of its points has gone since the
    /// one before: two numbers of sixteen bits, across and down, as `show.frag` leaves them.
    pub jumps: bool,
    /// Where to write what each step of each of its pictures takes.
    pub times: Option<&'a Path>,
    /// Where to look from, one to a line: see `read_views`. In the museum, as whoever walks
    /// free would see it, with the torch on or, `unlit`, without it. With `round`, a way
    /// through it: see `tour.rs`.
    pub views: Option<&'a Path>,
    pub unlit: bool,
    /// Along the way from the first picture, 0, to the second, 1.
    pub share: f32,
    /// How much of the way it goes from each picture to the next: nought,
    /// standing still.
    pub pace: f32,
    /// How many times to make each picture, all from the start, to compare them.
    pub again: usize,
    /// Metres the camera moves from each picture to the next while what
    /// flickers is looked for. Nought, it isn't.
    pub drift: f32,
    pub size: (u32, u32),
    pub quality: Quality,
    /// Says what takes up the card's memory.
    pub weigh: bool,
    /// Only how long the card takes to draw it, in milliseconds: see `advice.rs`.
    pub gauge: bool,
    /// Only where one can walk to, to that file: across, along, how high one's feet are and
    /// whether one can come back, four numbers to each place.
    pub reached: Option<&'a Path>,
    pub bus: Option<&'a str>,
    pub validate: bool,
    /// Of the prototype of the end, and not of the round.
    pub ending: bool,
    /// With the rooms that are never seen together in the same place of the card, and saying
    /// when each would be seen: see `blocks.rs`.
    pub blocks: bool,
    pub watches: bool,
}

/// Where the pictures are made, and what they are read back with.
struct Easel {
    gpu: Gpu,
    memory: Memory,
    scene: Scene,
    drawing: Drawing,
    image: Image,
    back: Buffer,
    size: vk::Extent2D,
    /// How what changes by itself in the rooms that go apart is, if it is known; or else, as
    /// it is once one has been there for a while.
    told: Option<Vec4>,
}

impl Easel {
    fn new(wanted: &Wanted) -> Result<Self, Error> {
        let quality = wanted.quality;
        let gpu = Vulkan::open(&[], wanted.validate)?.device(wanted.bus, None, quality.rays)?;
        let mut memory = Memory::new(&gpu)?;
        let how = How {
            drop: quality.drop,
            ending: wanted.ending,
            // Looking from anywhere one can look into any room; the round goes into none.
            apart: if wanted.views.is_some() && !wanted.ending {
                Apart::All
            } else {
                Apart::None
            },
            // As a test has it, when it is its round that is looked at, or the other way there is.
            coarser: quality
                .coarser(wanted.size.0)
                .filter(|_| wanted.views.is_none() || wanted.round.is_some()),
            way: wanted.views.filter(|_| wanted.round.is_some()),
            blocks: wanted.blocks,
            ..How::default()
        };
        let mut scene = Scene::load(&gpu, &mut memory, wanted.case, wanted.museum, how)?;
        if let Some(blocks) = &mut scene.blocks {
            blocks.watches = wanted.watches;
        }
        let size = vk::Extent2D {
            width: wanted.size.0,
            height: wanted.size.1,
        };
        let format = vk::Format::R8G8B8A8_UNORM;
        let drawing = Drawing::new(&gpu, &mut memory, &scene, format, (size, quality))?;
        if wanted.weigh {
            weigh(&memory);
        }
        let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::TRANSFER_SRC;
        let like = Like::flat(format, size.width, size.height, usage);
        let image = memory.image(&gpu, "shown", like)?;
        let bytes = size.width as u64 * size.height as u64 * 4;
        let to = vk::BufferUsageFlags::TRANSFER_DST;
        let back = memory.buffer(&gpu, "back", bytes, to, MemoryLocation::GpuToCpu)?;
        Ok(Self {
            gpu,
            memory,
            scene,
            drawing,
            image,
            back,
            size,
            told: None,
        })
    }

    /// The next picture in turn. With `kept`, it can be read afterwards.
    fn draw(&mut self, turn: usize, view: &Shot, kept: bool) -> Result<(), Error> {
        let from = vk::ImageLayout::TRANSFER_SRC_OPTIMAL;
        let target = (self.image.handle, self.image.view);
        let (gpu, drawing, scene) = (&self.gpu, &mut self.drawing, &self.scene);
        // Wherever it begins, with the rooms that are seen from there.
        if let Some(blocks) = scene.blocks.as_ref().filter(|_| drawing.begins()) {
            blocks.settle(gpu, &self.memory, view.at)?;
        }
        // Among the servers, as it is once one has been there for a while.
        let which = scene
            .museum
            .as_ref()
            .map_or(0, |museum| museum.which(view.at));
        let settled = || Inside::settled(which).told(view.time);
        drawing.apart = self.told.unwrap_or_else(settled);
        let mut drawn = Ok(());
        self.memory.at_once(gpu, |commands| {
            drawn = drawing.picture(gpu, commands, turn % AHEAD, scene, view, target, from);
            if !kept {
                return;
            }
            let all = [vk::BufferImageCopy::default()
                .image_subresource(
                    vk::ImageSubresourceLayers::default()
                        .aspect_mask(vk::ImageAspectFlags::COLOR)
                        .layer_count(1),
                )
                .image_extent(self.size.into())];
            let seen = [vk::MemoryBarrier2::default()
                .src_stage_mask(vk::PipelineStageFlags2::COPY)
                .src_access_mask(vk::AccessFlags2::TRANSFER_WRITE)
                .dst_stage_mask(vk::PipelineStageFlags2::HOST)
                .dst_access_mask(vk::AccessFlags2::HOST_READ)];
            let seen = vk::DependencyInfo::default().memory_barriers(&seen);
            // SAFETY: the buffer has room for every point of the image.
            unsafe {
                gpu.device.cmd_copy_image_to_buffer(
                    commands,
                    self.image.handle,
                    from,
                    self.back.handle,
                    &all,
                );
                gpu.device.cmd_pipeline_barrier2(commands, &seen);
            }
        })?;
        drawn
    }

    /// The last picture that was kept, four bytes to a point.
    fn points(&self) -> Result<&[u8], Error> {
        let bytes = self.size.width as usize * self.size.height as usize * 4;
        self.back
            .room
            .mapped_slice()
            .and_then(|room| room.get(..bytes))
            .ok_or_else(|| "the picture can't be read back".into())
    }

    fn save(&self, path: &Path, points: &[u8]) -> Result<(), Error> {
        let file = BufWriter::new(File::create(path)?);
        let mut png = png::Encoder::new(file, self.size.width, self.size.height);
        png.set_color(png::ColorType::Rgba);
        png.set_depth(png::BitDepth::Eight);
        png.write_header()?.write_image_data(points)?;
        Ok(())
    }

    /// One picture from nothing: the ones it is joined with come before it, as
    /// `way` says, by how many are left.
    fn settled(&mut self, way: impl Fn(usize) -> Shot) -> Result<(), Error> {
        self.drawing.start_again();
        for left in (0..SETTLING).rev() {
            self.draw(left + 1, &way(left), left == 0)?;
        }
        Ok(())
    }

    fn close(self) -> Result<(), Error> {
        let Self {
            gpu,
            mut memory,
            scene,
            drawing,
            image,
            back,
            ..
        } = self;
        memory.forget_buffer(&gpu, back)?;
        memory.forget_image(&gpu, image)?;
        drawing.close(&gpu, &mut memory)?;
        scene.close(&gpu, &mut memory)?;
        memory.close(&gpu);
        gpu.close();
        Ok(())
    }
}

/// What there is in the card's memory, by kind, in megabytes.
pub fn weigh(memory: &Memory) {
    let all = memory.taken_up();
    let total: u64 = all.iter().map(|(_, size)| size).sum();
    for (name, size) in all.iter().take(20) {
        eprintln!("{:8.1} MB  {name}", *size as f64 / 1e6);
    }
    eprintln!("{:8.1} MB  in all", total as f64 / 1e6);
}

/// Where to look from: a name, the eye, what it looks at and, if the lens isn't
/// the usual one, its millimetres. The torch goes in the hand, as when one
/// walks about. What follows a `#` is for whoever reads it.
fn read_views(path: &Path, like: &Shot) -> Result<Vec<(String, Shot)>, Error> {
    let mut found = Vec::new();
    for line in std::fs::read_to_string(path)?.lines() {
        let mut words = line
            .split('#')
            .next()
            .unwrap_or_default()
            .split_whitespace();
        let Some(name) = words.next() else {
            continue;
        };
        let numbers = words.map(str::parse).collect::<Result<Vec<f32>, _>>()?;
        let (eye, target, lens) = match numbers[..] {
            [a, b, c, d, e, f] => (Vec3::new(a, b, c), Vec3::new(d, e, f), like.lens),
            [a, b, c, d, e, f, lens] => (Vec3::new(a, b, c), Vec3::new(d, e, f), lens),
            _ => return Err(format!("{name}: six numbers, or seven with the lens").into()),
        };
        let mut view = *like;
        (view.at, view.target, view.lens) = (eye, target, lens);
        camera::in_hand(&mut view);
        found.push((name.to_owned(), view));
    }
    Ok(found)
}

/// How two pictures differ: in how many points, the most by how much, and the
/// box they are all in.
fn compared(a: &[u8], b: &[u8], wide: usize) -> (usize, u8, [usize; 4]) {
    let (mut many, mut most, mut place) = (0, 0, [usize::MAX, usize::MAX, 0, 0]);
    let points = a.as_chunks::<4>().0.iter().zip(b.as_chunks::<4>().0);
    for (n, (a, b)) in points.enumerate() {
        let off = a.iter().zip(b).map(|(a, b)| a.abs_diff(*b)).max();
        let off = off.unwrap_or(0);
        if off > 0 {
            let (x, y) = (n % wide, n / wide);
            (many, most) = (many + 1, most.max(off));
            place = [
                place[0].min(x),
                place[1].min(y),
                place[2].max(x),
                place[3].max(y),
            ];
        }
    }
    (many, most, place)
}

/// What flickers in some pictures in a row: how far each point is from the
/// middle of the one before and the one after. What changes evenly, because
/// the camera moves, isn't counted.
struct Tremor {
    before: Vec<Vec<u8>>,
    most: Vec<u8>,
    sum: Vec<u16>,
}

impl Tremor {
    fn new(points: usize) -> Self {
        Self {
            before: Vec::new(),
            most: vec![0; points],
            sum: vec![0; points],
        }
    }

    fn count(&mut self, picture: &[u8]) {
        if let [a, b] = &self.before[..] {
            let three = a.as_chunks::<4>().0.iter().zip(b.as_chunks::<4>().0);
            let three = three.zip(picture.as_chunks::<4>().0);
            let totals = self.most.iter_mut().zip(self.sum.iter_mut());
            for (((a, b), c), (most, sum)) in three.zip(totals) {
                let mut off = 0;
                for ((a, b), c) in a.iter().zip(b).zip(c).take(3) {
                    off = off.max((2 * *b as i32 - *a as i32 - *c as i32).abs() / 2);
                }
                *most = (*most).max(off.min(255) as u8);
                *sum = sum.saturating_add(off as u16);
            }
            self.before.remove(0);
        }
        self.before.push(picture.to_vec());
    }

    /// Of every million points, how many tremble, and a map of them.
    fn result(&self) -> (f32, Vec<u8>) {
        let many = self.most.iter().filter(|most| **most as i32 >= TREMBLES);
        let share = many.count() as f32 / self.most.len() as f32 * 1e6;
        let map = self.most.iter().zip(&self.sum).flat_map(|(most, sum)| {
            let usual = *sum as f32 / (WATCHED - 2) as f32;
            [
                (*most as f32 * 8.0).min(255.0) as u8,
                (usual * 32.0).min(255.0) as u8,
                0,
                255,
            ]
        });
        (share, map.collect())
    }
}

pub fn make(wanted: &Wanted) -> Result<(), Error> {
    let mut easel = Easel::new(wanted)?;
    let made = all(&mut easel, wanted);
    easel.close()?;
    made
}

fn all(easel: &mut Easel, wanted: &Wanted) -> Result<(), Error> {
    let (first, last) = match easel.scene.shots[..] {
        [first, last, ..] => (first, last),
        _ => return Err("the display case has no pictures to go between".into()),
    };
    if wanted.gauge {
        return gauge(easel, |share| first.between(&last, share));
    }
    if let Some(path) = wanted.reached {
        let museum = easel.scene.museum.as_ref();
        let museum = museum.ok_or("--reached needs a museum")?;
        // From before the first case, as the round goes by it.
        let all = museum.reached(glam::Vec2::new(-1.4, -1.6), 0.10);
        let told = all.iter().flat_map(|(at, foot, back)| {
            [at.x, at.y, *foot, f32::from(u8::from(*back))].map(f32::to_le_bytes)
        });
        std::fs::write(path, told.flatten().collect::<Vec<u8>>())?;
        println!("{} places", all.len());
        return Ok(());
    }
    if let (Some(round), Some(truth)) = (wanted.round, wanted.truth) {
        return watch(easel, wanted, round, truth, &first);
    }
    if let Some(round) = wanted.round {
        return film(easel, wanted, round, &first);
    }
    let out = wanted.out.ok_or("--out says where to leave it")?;
    let Some(views) = wanted.views else {
        // Standing still, or coming from a little behind.
        if let Some(moment) = wanted.moment {
            let museum = easel.scene.museum.take().ok_or("--moment needs a museum")?;
            let way = |left: usize| museum.at(moment - left as f32 * wanted.pace, &first).0;
            let views: Vec<_> = (0..SETTLING).map(way).collect();
            easel.scene.museum = Some(museum);
            return one(easel, wanted, out.to_owned(), |left| views[left]);
        }
        let way = |left: usize| {
            let share = wanted.share - left as f32 * wanted.pace;
            first.between(&last, share.clamp(0.0, 1.0))
        };
        return one(easel, wanted, out.to_owned(), way);
    };
    std::fs::create_dir_all(out)?;
    for (name, view) in read_views(views, &first)? {
        // Aside and a little up, as one does looking for the best place.
        let ahead = (view.target - view.at).normalize_or(Vec3::Y);
        let aside = (ahead.cross(Vec3::Z).normalize_or(Vec3::X) + Vec3::Z * 0.3) * wanted.drift;
        let museum = easel.scene.museum.take();
        let way = |left: usize| {
            let mut view = view;
            view.at -= aside * left as f32;
            match &museum {
                Some(museum) => museum.stood(&view, !wanted.unlit),
                None => {
                    camera::in_hand(&mut view);
                    view
                }
            }
        };
        let views: Vec<_> = (0..SETTLING).map(way).collect();
        easel.scene.museum = museum;
        one(easel, wanted, out.join(format!("{name}.png")), |left| {
            views[left]
        })?;
    }
    Ok(())
}

/// What is seen at a moment of the round, or of the other way there is through the museum, and
/// in which room; and of that way, how what changes by itself in the rooms that go apart is.
fn seen_at(
    museum: &Museum,
    tour: Option<&Tour>,
    moment: f32,
    like: &Shot,
) -> (Shot, usize, Option<Vec4>) {
    match tour {
        Some(tour) => {
            let (view, told) = tour.seen(museum, moment, like);
            (view, tour.part(moment), Some(told))
        }
        None => {
            let (view, room) = museum.at(moment, like);
            (view, room, None)
        }
    }
}

/// What flickers in the round, or in the other way there is, at each of the moments asked for:
/// see `flicker.rs`. A line to each, and in `out`, its map.
fn watch(
    easel: &mut Easel,
    wanted: &Wanted,
    round: Round,
    truth: usize,
    like: &Shot,
) -> Result<(), Error> {
    let wide = easel.size.width as usize;
    if let Some(out) = wanted.out {
        std::fs::create_dir_all(out)?;
    }
    easel.drawing.showing = Showing::Bare;
    let many = ((round.to - round.from) * round.rate).round().max(1.0) as usize;
    let mut all = [0f32; 3];
    let museum = easel.scene.museum.as_ref();
    let tour = wanted.views.zip(museum);
    let tour = tour.map(|(path, museum)| Tour::read(path, museum, like));
    let tour = tour.transpose()?;
    for n in 0..many {
        let moment = round.from + n as f32 / round.rate;
        let museum = easel.scene.museum.take().ok_or("--round needs a museum")?;
        let (stopped, room, held) = seen_at(&museum, tour.as_ref(), moment, like);
        let way = |k: usize| {
            let time = moment + (k as f32 - COMING as f32 - 1.0) / RATE;
            if wanted.held {
                (Shot { time, ..stopped }, held)
            } else {
                let (view, _, told) = seen_at(&museum, tour.as_ref(), time, like);
                (view, told)
            }
        };
        let (views, tolds): (Vec<Shot>, Vec<_>) = (0..COMING + ROW).map(way).unzip();
        easel.scene.museum = Some(museum);
        easel.drawing.start_again();
        let mut live: [Vec<u8>; ROW] = Default::default();
        for (k, (view, told)) in views.iter().zip(&tolds).enumerate() {
            let kept = k.checked_sub(COMING);
            easel.told = *told;
            easel.draw(k, view, kept.is_some())?;
            if let Some(kept) = kept {
                live[kept] = easel.points()?.to_vec();
            }
        }
        let mut truths: [Vec<u8>; ROW] = Default::default();
        for (kept, made) in truths.iter_mut().enumerate() {
            let (before, view) = (&views[COMING + kept - 1], &views[COMING + kept]);
            easel.told = tolds[COMING + kept];
            easel.drawing.look_for_truth(before);
            for k in 0..truth {
                easel.draw(k, view, k + 1 == truth)?;
            }
            *made = easel.points()?.to_vec();
        }
        // Where each point of the middle one is in the other two.
        let mut ways: [[Vec<u8>; 2]; 2] = Default::default();
        for (moves, whose) in ways
            .iter_mut()
            .zip([Showing::Moves, Showing::MovesReflected])
        {
            easel.drawing.showing = whose;
            for (made, other) in moves.iter_mut().zip([COMING, COMING + 2]) {
                easel.drawing.look_for_truth(&views[other]);
                easel.draw(0, &views[COMING + 1], true)?;
                *made = easel.points()?.to_vec();
            }
        }
        easel.drawing.showing = Showing::Bare;
        let found = flicker::wrong(&live, &truths, &ways, wide);
        let (gone, turned) = flicker::pace(&views[COMING], &views[COMING + 1]);
        let told = |squares: &[([usize; 2], f32)]| {
            let each = squares.iter().take(2);
            let each: Vec<_> = each
                .map(|([x, y], much)| format!("{x},{y} {much:.1}"))
                .collect();
            each.join(" ")
        };
        println!(
            "{moment:6.1} s  {:<18} {gone:3.1} m/s {turned:4.0} deg/s | trembles {:6.0}: {:<28}| grain {:6.0}: {:<28}| off {:.2}",
            ROOMS.get(room).map_or("", |room| room.said),
            found.trembling,
            told(&found.worst),
            found.grainy,
            told(&found.grainiest),
            found.off,
        );
        for (sum, one) in all
            .iter_mut()
            .zip([found.trembling, found.grainy, found.off])
        {
            *sum += one / many as f32;
        }
        if let Some(out) = wanted.out {
            easel.save(&out.join(format!("{moment:05.1}-map.png")), &found.map())?;
            easel.save(&out.join(format!("{moment:05.1}-live.png")), &live[1])?;
            easel.save(&out.join(format!("{moment:05.1}-truth.png")), &truths[1])?;
        }
    }
    let [trembling, grainy, off] = all;
    println!(
        "of every million points {trembling:.0} tremble and {grainy:.0} are grain; {off:.3} off"
    );
    Ok(())
}

/// How long the card takes with a picture half way from the first one to the last, once it has
/// woken up: a card with nothing to do goes slowly, and takes a moment to notice. One of the best
/// there were, for those that wait for another program not to count.
fn gauge(easel: &mut Easel, way: impl Fn(f32) -> Shot) -> Result<(), Error> {
    const WAKES: std::time::Duration = std::time::Duration::from_millis(1200);
    const LOOKS: usize = 120;
    easel.drawing.start_again();
    let began = std::time::Instant::now();
    let mut n = 0;
    // On a very slow one all of them would take minutes, and to know that it is there are enough
    // with a few.
    const WAITS: std::time::Duration = std::time::Duration::from_secs(12);
    let long = |n: usize| n > 8 && began.elapsed() > WAITS;
    while (began.elapsed() < WAKES || n < SETTLING) && !long(n) {
        easel.draw(n, &way(0.0), false)?;
        n += 1;
    }
    let mut took = Vec::with_capacity(LOOKS);
    // All of the same picture: what changes from one to the next is only how fast the card has
    // been set to go, and what it is wanted to tell is its best.
    for _ in 0..LOOKS {
        easel.draw(n, &way(0.5), false)?;
        took.extend(easel.drawing.took(&easel.gpu, n % AHEAD));
        n += 1;
        if took.len() > 8 && long(n) {
            break;
        }
    }
    took.sort_by(f32::total_cmp);
    let best = took.get(took.len() / 10).ok_or("the card has no clock")?;
    println!("{best:.3}");
    Ok(())
}

/// The guard's round, picture by picture, and how long the card takes with those
/// of each room: the usual one, and the slowest of every hundred. What it says
/// goes where errors do, for `out` to be able to be what comes out of it.
fn film(easel: &mut Easel, wanted: &Wanted, round: Round, like: &Shot) -> Result<(), Error> {
    use std::io::Write;
    let out = wanted.out;
    let mut to = out.map(File::create).transpose()?.map(BufWriter::new);
    let mut times = wanted.times.map(File::create).transpose()?;
    if let Some(times) = &mut times {
        writeln!(times, "moment\t{}", STEPS.join("\t"))?;
    }
    let many = ((round.to - round.from) * round.rate).round().max(1.0) as usize;
    let mut took = vec![Vec::new(); ROOMS.len()];
    let mut jumps = wanted
        .jumps
        .then(|| flicker::Steps::new(easel.size.width as usize));
    if wanted.jumps {
        easel.drawing.showing = Showing::Bare;
    }
    easel.drawing.start_again();
    let mut last = *like;
    let museum = easel.scene.museum.as_ref();
    let tour = wanted.views.zip(museum);
    let tour = tour.map(|(path, museum)| Tour::read(path, museum, like));
    let tour = tour.transpose()?;
    let mut watched = None;
    // The first ones, on the spot, only warm it up.
    for n in 0..SETTLING + many {
        let moment = round.from + n.saturating_sub(SETTLING) as f32 / round.rate;
        let museum = easel
            .scene
            .museum
            .as_ref()
            .ok_or("--round needs a museum")?;
        let (view, room, told) = seen_at(museum, tour.as_ref(), moment, like);
        easel.told = told;
        let kept = n >= SETTLING;
        easel.draw(n, &view, kept && (to.is_some() || jumps.is_some()))?;
        if let Some(blocks) = easel.scene.blocks.as_ref().filter(|blocks| blocks.watches) {
            let now = blocks.noticed();
            if watched != Some(now) {
                let ([one, other], there) = now;
                eprintln!("{moment:7.2} s  first {one}  second {other}  there {there}");
                watched = Some(now);
            }
        }
        if !kept {
            continue;
        }
        let steps = easel.drawing.steps(&easel.gpu, n % AHEAD);
        if let (Some(room), Some(steps)) = (took.get_mut(room), steps) {
            room.push(steps.iter().sum());
            if let Some(times) = &mut times {
                let steps = steps.map(|ms| format!("\t{ms:.3}")).concat();
                writeln!(times, "{moment:.3}{steps}")?;
            }
        }
        if let Some(to) = &mut to {
            to.write_all(easel.points()?)?;
        }
        if let Some(jumps) = &mut jumps {
            let picture = easel.points()?.to_vec();
            let place = easel.drawing.place();
            easel.drawing.look_for_truth(&last);
            easel.drawing.showing = Showing::Moves;
            easel.draw(n + 1, &view, true)?;
            easel.drawing.go_on(place);
            jumps.count(&picture, easel.points()?);
            // For whoever reads the pictures to follow each point too.
            if let Some(to) = &mut to {
                to.write_all(easel.points()?)?;
            }
        }
        last = view;
    }
    for (n, [x, y], much, share) in jumps.iter().flat_map(|jumps| &jumps.found) {
        let moment = round.from + *n as f32 / round.rate;
        eprintln!("{moment:7.2} s  jumps {much:+.2} at {x},{y}, and with it {share:.3} of all");
    }
    let all: Vec<f32> = took.concat();
    let named = ROOMS.iter().map(|room| room.said).zip(took);
    let named = named.chain([("all", all)]);
    for (name, mut each) in named.filter(|(_, each)| !each.is_empty()) {
        each.sort_by(f32::total_cmp);
        let usual = each.iter().sum::<f32>() / each.len() as f32;
        let slowest = each[each.len() * 99 / 100];
        eprintln!(
            "{name}: {usual:.2} ms on the card, {slowest:.2} in the slowest hundredth, {} pictures",
            each.len()
        );
    }
    Ok(())
}

/// A picture, as many times as it is wanted, and what flickers on the way to it.
fn one(
    easel: &mut Easel,
    wanted: &Wanted,
    out: PathBuf,
    way: impl Fn(usize) -> Shot,
) -> Result<(), Error> {
    easel.settled(&way)?;
    let picture = easel.points()?.to_vec();
    easel.save(&out, &picture)?;
    let steps = easel.drawing.steps(&easel.gpu, 1).unwrap_or_default();
    let (total, each) = (steps.iter().sum::<f32>(), STEPS.iter().zip(steps));
    let each: Vec<_> = each.map(|(name, ms)| format!("{name} {ms:.2}")).collect();
    println!(
        "{}: {total:.2} ms on {}",
        out.display(),
        easel.gpu.card.name
    );
    println!("  {}", each.join(", "));
    let wide = easel.size.width as usize;
    let mut other = 0;
    for turn in 1..wanted.again.max(1) {
        easel.settled(&way)?;
        let (many, most, place) = compared(&picture, easel.points()?, wide);
        if many > 0 {
            other += 1;
            println!("  time {turn}: {many} points differ, the most by {most}, within {place:?}");
            if other == 1 {
                easel.save(&out.with_extension("other.png"), easel.points()?)?;
            }
        }
    }
    if wanted.again > 1 {
        println!("  made {} times, {other} of them different", wanted.again);
    }
    if wanted.drift != 0.0 {
        let mut tremor = Tremor::new(picture.len() / 4);
        easel.drawing.start_again();
        let watched = SETTLING / 2 + WATCHED;
        for left in (0..watched).rev() {
            easel.draw(left + 1, &way(left), left < WATCHED)?;
            if left < WATCHED {
                tremor.count(easel.points()?);
            }
        }
        let (share, map) = tremor.result();
        easel.save(&out.with_extension("tremor.png"), &map)?;
        println!("  {share:.0} points in a million tremble");
    }
    Ok(())
}
