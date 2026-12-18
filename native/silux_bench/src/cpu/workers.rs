//! One thread per CPU rendering units until the work or the time runs out.
//!
//! The units are handed out by a shared counter: whoever finishes takes the
//! next, so a fast core does more of them than a slow one without anyone
//! deciding it. Each thread counts its own work and the processor time it
//! had, and the figure is the sum of their rates. The total over the wall
//! clock would charge every thread for the unit it has half done when time
//! is up, and its own clock, for what other programs took of its CPU.

use std::io::Write;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use crate::common::cancel::Control;
use crate::common::error::{panic_message, Error, Result};
use crate::common::frequency::Meter;
use crate::common::gate::{Gate, Opener};
use crate::common::hash::Fingerprint;
use crate::common::timer::{now_ns, thread_cpu_ns, Clock};
use crate::common::topology::pin_current_thread;
use crate::cpu::frame::Frame;
use crate::cpu::render::film::{fingerprint, pass_samples, render_unit, Layout, Unit, MAX_PASSES};
use crate::cpu::render::scene::Scene;
use crate::cpu::render::table::Table;
use crate::cpu::render::trace::{Counters, Scratch};
use crate::cpu::render::Kernel;

/// Rows a thread has room for before it has to ask for more memory.
const ROWS_AT_START: usize = 1 << 14;
/// Without `keep_rows`, how many wrong units each thread keeps; the rest are
/// only counted.
pub const WRONG_KEPT: usize = 64;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Stop {
    /// Render `n` units, each once: the passes one after another, and the
    /// tiles of each in the layout's order.
    AfterUnits(u64),
    /// Render for this long, going round the table as often as it takes.
    /// The unit a thread is on when time is up is finished and counts.
    AfterNs(u64),
}

/// Who watches a run: told `hz` times a second which units were finished,
/// what each thread is on and, with `Plan::check`, which units came out
/// wrong, a line of JSON each time.
pub struct Reporter {
    pub hz: f64,
    pub sink: Mutex<Box<dyn Write + Send>>,
}

pub struct Plan<'a> {
    pub scene: &'a Scene,
    pub layout: Layout,
    pub kernel: Kernel,
    /// One thread for each entry, kept on that CPU; `None` leaves it to the
    /// scheduler.
    pub cpus: Vec<Option<usize>>,
    /// The table is this many passes over every tile.
    pub passes: u32,
    /// How many passes of one tile a thread takes at once: 1 walks the table
    /// a pass at a time over every tile; `passes` has each thread finish a
    /// tile before it takes another. It changes which units are done when,
    /// never what any of them gives. It has to divide `passes`.
    pub depth: u32,
    pub stop: Stop,
    /// What is rendered before this has passed isn't counted: the cores are
    /// still coming up to speed.
    pub warmup_ns: u64,
    /// How many paths each thread carries at once. It changes the speed and
    /// no result.
    pub wave: usize,
    /// Add every unit into a whole picture, to look at afterwards.
    pub keep_film: bool,
    /// Keep a `Row` for every unit. Without, each thread counts the units it
    /// checked and keeps only the wrong ones (the first `WRONG_KEPT`): a test
    /// of hours would otherwise grow by tens of megabytes an hour. Without
    /// `check`, no unit can be known wrong, and none is kept.
    pub keep_rows: bool,
    /// Paint every unit, as it is finished, where someone is looking.
    pub frame: Option<&'a Frame>,
    /// The table each unit is checked against as soon as it is finished, for
    /// the reporter to tell one that doesn't match at once. The outcome is
    /// checked afterwards all the same (`Outcome::wrong`).
    pub check: Option<&'a Table<'a>>,
    pub reporter: Option<Reporter>,
}

/// One rendered unit.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Row {
    /// Which unit of the table: `pass * tiles + tile`.
    pub index: u64,
    pub unit: Unit,
    pub fingerprint: u64,
    pub counters: Counters,
    /// From the run's start.
    pub begin_ns: u64,
    pub end_ns: u64,
    pub worker: u32,
    /// Inside the counted stretch.
    pub counted: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Worker {
    pub cpu: Option<usize>,
    /// Units, work and time in the counted stretch.
    pub units: u64,
    pub counters: Counters,
    pub ns: u64,
    /// The processor time the thread had over that stretch (user and
    /// system); None where the kernel wouldn't say.
    pub cpu_ns: Option<u64>,
    /// The frequency the thread ran at over that stretch, where it could be
    /// measured.
    pub hz: Option<f64>,
}

impl Worker {
    /// Work per second of the thread's own processor time: what another
    /// program took of its CPU meanwhile doesn't count against it, as it did
    /// per second of the clock. Of the clock where that time isn't known.
    pub fn rate(&self) -> f64 {
        let ns = self.cpu_ns.filter(|&ns| ns > 0).unwrap_or(self.ns);
        if ns == 0 {
            0.0
        } else {
            self.counters.weight() as f64 / (ns as f64 / 1e9)
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Outcome {
    pub workers: Vec<Worker>,
    /// Every unit rendered, in the order of the table and then of time; with
    /// `keep_rows` off, only the wrong ones kept.
    pub rows: Vec<Row>,
    /// How many units were rendered and checked, kept as rows or not.
    pub checked: u64,
    /// Wrong units beyond those kept, with `keep_rows` off.
    pub wrong_dropped: u64,
    /// The sum of every sample of every pixel, three floats each, if asked.
    pub film: Option<Vec<f32>>,
    pub wall_ns: u64,
    /// Stopped by `Control::cancel` before its time or its units were up:
    /// what it holds is what was done until then.
    pub interrupted: bool,
}

impl Outcome {
    /// Work per second: the sum of every thread's own rate.
    pub fn rate(&self) -> f64 {
        self.workers.iter().map(Worker::rate).sum()
    }

    pub fn counters(&self) -> Counters {
        let mut all = Counters::default();
        for worker in &self.workers {
            all.add(worker.counters);
        }
        all
    }

    /// The units whose fingerprint isn't the table's: what a processor that
    /// miscalculates gives. A unit the table doesn't have is one of them.
    pub fn wrong(&self, table: &Table<'_>) -> Vec<Row> {
        self.rows
            .iter()
            .filter(|row| table.fingerprint(row.index) != Some(row.fingerprint))
            .copied()
            .collect()
    }

    /// One number for every row's result and work, in table order.
    pub fn table_id(&self) -> u64 {
        let mut id = Fingerprint::default();
        for row in &self.rows {
            id.word(row.index);
            id.word(row.fingerprint);
            id.word(row.counters.nodes);
            id.word(row.counters.leaves);
            id.word(row.counters.rays);
            id.word(row.counters.paths);
        }
        id.finish()
    }
}

/// What a worker leaves for the reporter without waiting for it.
#[derive(Default)]
struct Feed {
    done: Mutex<Vec<Unit>>,
    /// Of those, the ones that didn't give the fingerprint `Plan::check` has.
    wrong: Mutex<Vec<Unit>>,
    /// The table index of the unit in hand, plus one; zero for none.
    active: AtomicU64,
    /// The rays and the weight of every unit it finished, warm-up included:
    /// whoever watches works out the rate of the moment from them.
    rays: AtomicU64,
    work: AtomicU64,
}

struct Shared<'a> {
    plan: &'a Plan<'a>,
    table: u64,
    /// The tiles in the order every pass takes them.
    order: Vec<u32>,
    next: AtomicU64,
    gate: Gate,
    start_ns: AtomicU64,
    finished: AtomicBool,
    control: &'a Control,
    film: Option<Mutex<Vec<f32>>>,
    feeds: Vec<Feed>,
}

/// The unit of a turn of the table. The turns go in bands of `depth`
/// passes; inside a band, tile after tile in `order`, each tile with its
/// `depth` passes in a row. With a depth of 1 that is a pass at a time over
/// every tile.
fn unit_at(turn: u64, tiles: u64, depth: u64, order: &[u32]) -> Option<Unit> {
    let band = turn / (depth * tiles);
    let within = turn % (depth * tiles);
    let tile = *order.get((within / depth) as usize)?;
    let pass = u32::try_from(band * depth + within % depth).ok()?;
    Some(Unit { pass, tile })
}

fn locked<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

/// A failure of ours, said in a few words: out of the hot loop, built only
/// when it happens.
#[cold]
fn internal(what: &str) -> Error {
    Error::Internal(what.to_owned())
}

pub fn run(plan: &Plan, control: &Control) -> Result<Outcome> {
    Clock::check()?;
    let tiles = u64::from(plan.layout.tiles());
    let table = u64::from(plan.passes) * tiles;
    if table == 0 || plan.passes > MAX_PASSES {
        return Err(Error::BadSetting("passes"));
    }
    if plan.depth == 0 || !plan.passes.is_multiple_of(plan.depth) {
        return Err(Error::BadSetting("depth"));
    }
    if plan.cpus.is_empty() {
        return Err(Error::BadSetting("cpus"));
    }
    if !plan.kernel.is_available() {
        return Err(Error::BadSetting("kernel"));
    }
    if matches!(plan.stop, Stop::AfterUnits(units) if units > table) {
        return Err(Error::BadSetting("units"));
    }
    if matches!(&plan.reporter, Some(reporter) if reporter.hz.is_nan() || reporter.hz <= 0.0) {
        return Err(Error::BadSetting("reporter"));
    }
    let pixels = plan.layout.width as usize * plan.layout.height as usize;
    let shared = Shared {
        plan,
        table,
        order: plan.layout.order(),
        next: AtomicU64::new(0),
        gate: Gate::default(),
        start_ns: AtomicU64::new(0),
        finished: AtomicBool::new(false),
        control,
        film: plan.keep_film.then(|| Mutex::new(vec![0.0; pixels * 3])),
        feeds: plan.cpus.iter().map(|_| Feed::default()).collect(),
    };
    let shared = &shared;

    let (results, wall_ns) = std::thread::scope(|scope| {
        // If a thread can't be started, this lets the ones that were leave.
        let opener = Opener(&shared.gate);
        let mut handles = Vec::new();
        for (index, cpu) in plan.cpus.iter().enumerate() {
            let handle = std::thread::Builder::new()
                .name(format!("silux-cpu-{index}"))
                .spawn_scoped(scope, move || work(shared, index as u32, *cpu))
                .map_err(|error| Error::no_thread(&error))?;
            handles.push(handle);
        }
        let reporting = match &plan.reporter {
            Some(reporter) => Some(
                std::thread::Builder::new()
                    .name("silux-cpu-report".to_owned())
                    .spawn_scoped(scope, move || report(shared, reporter))
                    .map_err(|error| Error::no_thread(&error))?,
            ),
            None => None,
        };
        let start = now_ns();
        shared.start_ns.store(start, Ordering::Relaxed);
        shared.gate.open(true);
        drop(opener);
        let results: Vec<Result<Done>> = handles
            .into_iter()
            .map(|handle| match handle.join() {
                Ok(result) => result,
                Err(payload) => Err(Error::Internal(panic_message(&*payload))),
            })
            .collect();
        let wall_ns = now_ns().saturating_sub(start);
        shared.finished.store(true, Ordering::Relaxed);
        if let Some(reporting) = reporting {
            if let Err(payload) = reporting.join() {
                return Err(Error::Internal(panic_message(&*payload)));
            }
        }
        Ok((results, wall_ns))
    })?;

    let mut workers = Vec::new();
    let mut rows = Vec::new();
    let mut interrupted = false;
    let (mut checked, mut wrong_dropped) = (0, 0);
    for result in results {
        let done = result?;
        workers.push(done.worker);
        rows.extend(done.rows);
        checked += done.checked;
        wrong_dropped += done.wrong_dropped;
        interrupted |= done.cancelled;
    }
    rows.sort_by_key(|row| (row.index, row.begin_ns));
    let film = shared
        .film
        .as_ref()
        .map(|film| std::mem::take(&mut *locked(film)));
    Ok(Outcome {
        workers,
        rows,
        checked,
        wrong_dropped,
        film,
        wall_ns,
        interrupted,
    })
}

/// What one thread did, and whether it left because of a cancel.
struct Done {
    worker: Worker,
    rows: Vec<Row>,
    checked: u64,
    wrong_dropped: u64,
    cancelled: bool,
}

fn work(shared: &Shared, index: u32, cpu: Option<usize>) -> Result<Done> {
    let plan = shared.plan;
    let pinned = cpu.map_or(Ok(()), pin_current_thread);
    let meter = Meter::open();
    let mut scratch = Scratch::carrying(plan.wave);
    let largest = plan.layout.tile as usize * plan.layout.tile as usize * 3;
    let mut sums = vec![0.0f32; largest];
    let mut rows = Vec::with_capacity(if plan.keep_rows { ROWS_AT_START } else { 0 });
    let (mut checked, mut wrong_dropped) = (0u64, 0u64);
    let feed = match &plan.reporter {
        Some(_) => shared.feeds.get(index as usize),
        None => None,
    };
    // Every thread reaches the gate, the one that can't run too: the gate
    // opens for all or for none.
    let measure = shared.gate.pass();
    pinned?;
    if !measure {
        return Err(Error::Cancelled);
    }
    let start = shared.start_ns.load(Ordering::Relaxed);
    let counted_from = start.saturating_add(plan.warmup_ns);
    let tiles = u64::from(plan.layout.tiles());

    let mut worker = Worker {
        cpu,
        units: 0,
        counters: Counters::default(),
        ns: 0,
        cpu_ns: None,
        hz: None,
    };
    // The thread's processor time when the counted stretch began, and after
    // its last unit.
    let (mut cpu_first, mut cpu_last) = (None, None);
    let depth = u64::from(plan.depth);
    // The turns of the claim in hand: the next one, and where it ends.
    let (mut next, mut end) = (0u64, 0u64);
    let mut first = None;
    let mut last = 0;
    let mut cancelled = false;
    loop {
        if shared.control.is_cancelled() {
            cancelled = true;
            break;
        }
        let begin = now_ns();
        if matches!(plan.stop, Stop::AfterNs(ns) if begin >= counted_from.saturating_add(ns)) {
            break;
        }
        if begin >= counted_from {
            cpu_first.get_or_insert_with(thread_cpu_ns);
        }
        if next >= end {
            next = shared
                .next
                .fetch_add(1, Ordering::Relaxed)
                .saturating_mul(depth);
            end = next.saturating_add(depth);
        }
        let taken = next;
        next += 1;
        if matches!(plan.stop, Stop::AfterUnits(units) if taken >= units) {
            break;
        }
        // A unit keeps the place it has in the table whatever its turn.
        let turn = taken % shared.table;
        // The plan was checked before any thread started: what fails from
        // here is ours, not a setting asked for (`Internal`, not `BadSetting`).
        let unit = unit_at(turn, tiles, depth, &shared.order)
            .ok_or_else(|| internal("a turn of the table has no unit"))?;
        let tile = unit.tile;
        let at = u64::from(unit.pass) * tiles + u64::from(tile);
        let floats = plan
            .layout
            .floats(unit.tile)
            .ok_or_else(|| internal("a unit's tile is outside the layout"))?;
        let sums = sums
            .get_mut(..floats)
            .ok_or_else(|| internal("a tile is larger than its thread's sums"))?;
        if let Some(feed) = feed {
            feed.active.store(at + 1, Ordering::Relaxed);
        }
        let counters = render_unit(
            plan.kernel,
            plan.scene,
            plan.layout,
            unit,
            &mut scratch,
            sums,
        )?;
        let print = fingerprint(sums, &counters);
        let end = now_ns();
        let counted = begin >= counted_from;
        if counted {
            first.get_or_insert_with(|| (begin, meter.begin()));
            worker.units += 1;
            worker.counters.add(counters);
            last = end;
            cpu_last = thread_cpu_ns();
        }
        let wrong = plan
            .check
            .is_some_and(|table| table.fingerprint(at) != Some(print));
        checked += 1;
        if plan.keep_rows || (wrong && rows.len() < WRONG_KEPT) {
            rows.push(Row {
                index: at,
                unit,
                fingerprint: print,
                counters,
                begin_ns: begin.saturating_sub(start),
                end_ns: end.saturating_sub(start),
                worker: index,
                counted,
            });
        } else if wrong {
            wrong_dropped += 1;
        }
        if let Some(film) = &shared.film {
            add_to_film(&mut locked(film), plan.layout, unit.tile, sums);
        }
        if let Some(frame) = plan.frame {
            frame.paint(unit.tile, sums, pass_samples(unit.pass).1);
        }
        if let Some(feed) = feed {
            // Before the unit is listed: a line never lists a unit whose
            // work it hasn't counted.
            feed.rays.fetch_add(counters.rays, Ordering::Relaxed);
            feed.work.fetch_add(counters.weight(), Ordering::Relaxed);
            if wrong {
                locked(&feed.wrong).push(unit);
            }
            locked(&feed.done).push(unit);
        }
    }
    if let Some(feed) = feed {
        feed.active.store(0, Ordering::Relaxed);
    }
    if let Some((begin, mark)) = first {
        worker.ns = last.saturating_sub(begin);
        worker.hz = meter.end(mark, worker.ns as f64);
        worker.cpu_ns = match (cpu_first.flatten(), cpu_last) {
            (Some((user, system)), Some((user_end, system_end))) => {
                Some((user_end + system_end).saturating_sub(user + system))
            }
            _ => None,
        };
    }
    Ok(Done {
        worker,
        rows,
        checked,
        wrong_dropped,
        cancelled,
    })
}

fn add_to_film(film: &mut [f32], layout: Layout, tile: u32, sums: &[f32]) {
    let Some((left, top, width, height)) = layout.rect(tile) else {
        return;
    };
    let row_floats = width as usize * 3;
    for (row, sums) in (top..top + height).zip(sums.chunks_exact(row_floats)) {
        let from = (row as usize * layout.width as usize + left as usize) * 3;
        let Some(pixels) = film.get_mut(from..from + row_floats) else {
            return;
        };
        for (pixel, sum) in pixels.iter_mut().zip(sums) {
            *pixel += sum;
        }
    }
}

/// Every unit each worker left in the list `pick` gives, as
/// `[pass,tile,worker]` and separated by commas, taken by swapping the list
/// for `taken`, which is left empty.
fn push_units(
    line: &mut String,
    shared: &Shared,
    taken: &mut Vec<Unit>,
    pick: impl Fn(&Feed) -> &Mutex<Vec<Unit>>,
) {
    let mut any = false;
    for (worker, feed) in shared.feeds.iter().enumerate() {
        std::mem::swap(&mut *locked(pick(feed)), taken);
        for unit in taken.drain(..) {
            if std::mem::replace(&mut any, true) {
                line.push(',');
            }
            line.push_str(&format!("[{},{},{worker}]", unit.pass, unit.tile));
        }
    }
}

/// The reporter's thread. It takes what each worker left by swapping their
/// list for an empty one, so a worker never waits longer than that.
fn report(shared: &Shared, reporter: &Reporter) {
    let period = Duration::from_secs_f64(1.0 / reporter.hz.clamp(0.1, 1000.0));
    let mut taken = Vec::new();
    let mut line = String::new();
    loop {
        // Read before draining: whatever was finished by now is in this
        // line, which is then the last.
        let last = shared.finished.load(Ordering::Relaxed);
        line.clear();
        line.push_str("{\"done\":[");
        push_units(&mut line, shared, &mut taken, |feed| &feed.done);
        line.push_str("],\"active\":[");
        let mut any = false;
        for (worker, feed) in shared.feeds.iter().enumerate() {
            let active = feed.active.load(Ordering::Relaxed);
            if active == 0 {
                continue;
            }
            if std::mem::replace(&mut any, true) {
                line.push(',');
            }
            line.push_str(&format!("[{worker},{}]", active - 1));
        }
        line.push_str("],\"wrong\":[");
        push_units(&mut line, shared, &mut taken, |feed| &feed.wrong);
        let (rays, work) = shared.feeds.iter().fold((0, 0), |(rays, work), feed| {
            (
                rays + feed.rays.load(Ordering::Relaxed),
                work + feed.work.load(Ordering::Relaxed),
            )
        });
        // The workers are started before the clock is: until then, no time.
        let start = shared.start_ns.load(Ordering::Relaxed);
        let ns = if start == 0 {
            0
        } else {
            now_ns().saturating_sub(start)
        };
        line.push_str(&format!(
            "],\"ns\":{ns},\"rays\":{rays},\"work\":{work}}}\n"
        ));
        // A sink that fails is whoever was watching gone: the run goes on.
        let _ = locked(&reporter.sink).write_all(line.as_bytes());
        if last {
            return;
        }
        std::thread::sleep(period);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::common::topology::allowed_cpus;
    use crate::cpu::render::film::tests::{table, SMALL};
    use crate::cpu::render::scene::spheres;
    use std::sync::Arc;

    const PASSES: u32 = 3;

    fn plan(scene: &Scene, cpus: Vec<Option<usize>>, stop: Stop) -> Plan<'_> {
        Plan {
            scene,
            layout: SMALL,
            kernel: Kernel::widest(),
            cpus,
            passes: PASSES,
            depth: 1,
            stop,
            warmup_ns: 0,
            wave: crate::cpu::render::trace::WAVE,
            keep_film: false,
            keep_rows: true,
            frame: None,
            check: None,
            reporter: None,
        }
    }

    fn whole_table() -> Stop {
        Stop::AfterUnits(u64::from(PASSES) * u64::from(SMALL.tiles()))
    }

    fn some_cpus(count: usize) -> Vec<Option<usize>> {
        allowed_cpus()
            .into_iter()
            .cycle()
            .take(count)
            .map(Some)
            .collect()
    }

    #[test]
    fn any_number_of_threads_gives_the_units_one_alone_gives() {
        let scene = spheres(0).unwrap();
        let expected = table(Kernel::widest(), &scene, PASSES);
        for threads in [1, 2, 5] {
            let outcome = run(
                &plan(&scene, some_cpus(threads), whole_table()),
                &Control::default(),
            )
            .unwrap();
            let got: Vec<_> = outcome
                .rows
                .iter()
                .map(|row| (row.fingerprint, row.counters))
                .collect();
            assert_eq!(got, expected, "{threads} threads");
            assert_eq!(outcome.workers.len(), threads);
            // Every unit was counted by exactly one thread.
            let units: u64 = outcome.workers.iter().map(|worker| worker.units).sum();
            assert_eq!(units, expected.len() as u64);
            let mut work = Counters::default();
            for (_, counters) in &expected {
                work.add(*counters);
            }
            assert_eq!(outcome.counters(), work);
        }
    }

    #[test]
    fn starting_the_picture_shown_again_changes_no_unit_nor_its_work() {
        use crate::cpu::frame::CONTROL_BYTES;
        use std::os::fd::{AsRawFd, FromRawFd};
        use std::os::unix::fs::FileExt;

        let scene = spheres(0).unwrap();
        let unwatched = run(
            &plan(&scene, some_cpus(3), whole_table()),
            &Control::default(),
        )
        .unwrap();
        let pixels = SMALL.width as u64 * SMALL.height as u64 * 4;
        // SAFETY: the name is a C string that outlives the call, and the
        // descriptor it returns is ours alone.
        let file = unsafe {
            let fd = libc::memfd_create(c"silux-frame-test".as_ptr(), 0);
            assert!(fd >= 0);
            std::fs::File::from_raw_fd(fd)
        };
        file.set_len(pixels + CONTROL_BYTES as u64).unwrap();
        let frame = Frame::map(file.as_raw_fd(), SMALL).unwrap();
        // Whoever watches asks for the picture to start again all the time
        // the run lasts.
        let done = AtomicBool::new(false);
        let watched = std::thread::scope(|scope| {
            scope.spawn(|| {
                let mut times = 0u32;
                while !done.load(Ordering::Relaxed) {
                    times = times.wrapping_add(1);
                    file.write_at(&times.to_ne_bytes(), pixels).unwrap();
                    std::thread::yield_now();
                }
            });
            let mut watched = plan(&scene, some_cpus(3), whole_table());
            watched.frame = Some(&frame);
            let outcome = run(&watched, &Control::default()).unwrap();
            done.store(true, Ordering::Relaxed);
            outcome
        });
        // The same units with the same results and the same work: what is
        // shown never reaches what is measured.
        assert_eq!(watched.table_id(), unwatched.table_id());
        assert_eq!(watched.counters(), unwatched.counters());
        let units = |outcome: &Outcome| -> u64 { outcome.workers.iter().map(|w| w.units).sum() };
        assert_eq!(units(&watched), units(&unwatched));
    }

    #[test]
    fn a_depth_of_one_is_a_pass_at_a_time_over_every_tile() {
        let order = SMALL.order();
        let tiles = u64::from(SMALL.tiles());
        for turn in 0..u64::from(PASSES) * tiles {
            let unit = unit_at(turn, tiles, 1, &order).unwrap();
            assert_eq!(
                (unit.pass, unit.tile),
                ((turn / tiles) as u32, order[(turn % tiles) as usize])
            );
        }
    }

    #[test]
    fn a_whole_tile_per_thread_gives_the_units_a_pass_at_a_time_gives() {
        let scene = spheres(0).unwrap();
        let by_passes = run(
            &plan(&scene, some_cpus(3), whole_table()),
            &Control::default(),
        )
        .unwrap();
        let mut whole = plan(&scene, some_cpus(3), whole_table());
        whole.depth = PASSES;
        let by_tiles = run(&whole, &Control::default()).unwrap();
        // The same units, with the same results and work: the table and its
        // checks don't change with the order.
        assert_eq!(by_tiles.table_id(), by_passes.table_id());
        assert_eq!(by_tiles.counters(), by_passes.counters());
        // Each tile by one thread, its passes one after another.
        for tile in 0..SMALL.tiles() {
            let mut rows: Vec<_> = by_tiles
                .rows
                .iter()
                .filter(|row| row.unit.tile == tile)
                .collect();
            rows.sort_by_key(|row| row.begin_ns);
            assert_eq!(rows.len(), PASSES as usize);
            assert!(
                rows.iter().all(|row| row.worker == rows[0].worker),
                "{tile}"
            );
            let passes: Vec<u32> = rows.iter().map(|row| row.unit.pass).collect();
            assert_eq!(passes, (0..PASSES).collect::<Vec<_>>(), "{tile}");
        }
    }

    #[test]
    fn a_depth_that_doesnt_divide_the_passes_is_refused() {
        let scene = spheres(0).unwrap();
        for depth in [0, 2] {
            let mut odd = plan(&scene, some_cpus(1), whole_table());
            odd.depth = depth;
            assert_eq!(
                run(&odd, &Control::default()).err(),
                Some(Error::BadSetting("depth"))
            );
        }
    }

    #[test]
    fn a_run_that_stops_early_did_the_first_tiles_of_the_layouts_order() {
        let scene = spheres(0).unwrap();
        let expected = table(Kernel::widest(), &scene, 1);
        let tiles = u64::from(SMALL.tiles());
        let some = tiles / 2;
        let outcome = run(
            &plan(&scene, some_cpus(2), Stop::AfterUnits(some)),
            &Control::default(),
        )
        .unwrap();
        let mut done: Vec<u32> = outcome.rows.iter().map(|row| row.unit.tile).collect();
        let mut first = SMALL.order()[..some as usize].to_vec();
        done.sort_unstable();
        first.sort_unstable();
        assert_eq!(done, first);
        // Not the first tiles of the picture, and each with its own result.
        assert_ne!(done, (0..some as u32).collect::<Vec<_>>());
        for row in &outcome.rows {
            assert_eq!(row.index, u64::from(row.unit.tile));
            let (print, counters) = expected[row.index as usize];
            assert_eq!((row.fingerprint, row.counters), (print, counters));
        }
    }

    #[test]
    fn a_unit_that_isnt_what_the_table_says_is_told_apart() {
        let scene = spheres(0).unwrap();
        let units = |passes| {
            table(Kernel::Portable, &scene, passes)
                .into_iter()
                .map(|(print, counters)| (print, counters.weight() as u32))
        };
        let bytes = crate::cpu::render::table::write(PASSES, SMALL.tiles(), units(PASSES));
        let expected = Table::read(&bytes).unwrap();
        let mut outcome = run(
            &plan(&scene, some_cpus(2), whole_table()),
            &Control::default(),
        )
        .unwrap();
        assert_eq!(outcome.wrong(&expected), vec![]);
        // One bit of one unit.
        outcome.rows[21].fingerprint ^= 1 << 40;
        assert_eq!(outcome.wrong(&expected), vec![outcome.rows[21]]);
        // A table of fewer passes doesn't vouch for the units past its end.
        let short = crate::cpu::render::table::write(1, SMALL.tiles(), units(1));
        let short = Table::read(&short).unwrap();
        let beyond = outcome.wrong(&short);
        assert_eq!(
            beyond.len(),
            1 + (PASSES as usize - 1) * SMALL.tiles() as usize
        );
    }

    #[test]
    fn the_table_id_changes_with_any_unit() {
        let scene = spheres(0).unwrap();
        let outcome = run(
            &plan(&scene, vec![None], whole_table()),
            &Control::default(),
        )
        .unwrap();
        let id = outcome.table_id();
        let mut wrong = outcome.clone();
        wrong.rows[17].fingerprint ^= 1;
        assert_ne!(wrong.table_id(), id);
        let mut heavier = outcome.clone();
        heavier.rows[40].counters.nodes += 1;
        assert_ne!(heavier.table_id(), id);
        // And the two-thread run of the test above has the same one.
        let two = run(
            &plan(&scene, some_cpus(2), whole_table()),
            &Control::default(),
        )
        .unwrap();
        assert_eq!(two.table_id(), id);
    }

    #[test]
    fn a_timed_run_goes_round_the_table_and_counts_after_the_warm_up() {
        let scene = spheres(0).unwrap();
        let mut plan = plan(&scene, some_cpus(2), Stop::AfterNs(120_000_000));
        plan.passes = 1;
        plan.warmup_ns = 30_000_000;
        let outcome = run(&plan, &Control::default()).unwrap();
        let expected = table(Kernel::widest(), &scene, 1);
        // One pass of this picture takes a few milliseconds: it comes round.
        assert!(outcome.rows.len() > expected.len());
        for row in &outcome.rows {
            let (print, counters) = expected[row.index as usize];
            assert_eq!((row.fingerprint, row.counters), (print, counters));
            assert_eq!(row.counted, row.begin_ns >= plan.warmup_ns);
        }
        assert!(outcome.rows.iter().any(|row| !row.counted));
        for (index, worker) in outcome.workers.iter().enumerate() {
            let counted = outcome
                .rows
                .iter()
                .filter(|row| row.counted && row.worker as usize == index);
            assert_eq!(worker.units, counted.count() as u64);
            // Its own time, from its first counted unit to its last: about
            // the stretch asked for, however busy the machine is.
            assert!(
                worker.ns > 60_000_000 && worker.ns < 2_000_000_000,
                "{}",
                worker.ns
            );
            // And the processor time it had over that stretch: never more
            // than the stretch, give or take the readings' microsecond.
            let cpu_ns = worker.cpu_ns.expect("the kernel says a thread's time");
            assert!(cpu_ns > 0 && cpu_ns <= worker.ns + 1_000_000, "{cpu_ns} {}", worker.ns);
            assert!(worker.rate() > 0.0);
        }
        assert!(
            (outcome.rate() - outcome.workers.iter().map(Worker::rate).sum::<f64>()).abs() < 1.0
        );
    }

    #[test]
    fn a_threads_rate_is_per_second_of_its_own_processor_time() {
        let mut worker = Worker {
            cpu: Some(0),
            units: 10,
            counters: Counters::default(),
            ns: 2_000_000_000,
            cpu_ns: Some(1_000_000_000),
            hz: None,
        };
        worker.counters.rays = 1_000;
        let weight = worker.counters.weight() as f64;
        // Half the stretch another program had its CPU: the same work in
        // half the processor time is twice the rate of the clock's.
        assert_eq!(worker.rate(), weight);
        // Where the kernel wouldn't say, the clock's.
        worker.cpu_ns = None;
        assert_eq!(worker.rate(), weight / 2.0);
        worker.cpu_ns = Some(0);
        assert_eq!(worker.rate(), weight / 2.0);
    }

    /// On one thread: with more, the passes of a pixel reach the film in
    /// the order their threads finish, and a sum of floats in another order
    /// can differ in its last bit. The film is only to look at.
    #[test]
    fn the_film_is_the_sum_of_every_unit() {
        let scene = spheres(0).unwrap();
        let mut plan = plan(&scene, some_cpus(1), whole_table());
        plan.keep_film = true;
        let outcome = run(&plan, &Control::default()).unwrap();
        let film = outcome.film.unwrap();
        assert_eq!(film.len(), (SMALL.width * SMALL.height * 3) as usize);
        // One tile, added by hand over the passes.
        let tile = 9;
        let (left, top, width, height) = SMALL.rect(tile).unwrap();
        let mut expected = vec![0.0f32; SMALL.floats(tile).unwrap()];
        let mut scratch = Scratch::default();
        for pass in 0..PASSES {
            let mut sums = vec![0.0; expected.len()];
            let unit = Unit { pass, tile };
            render_unit(
                Kernel::widest(),
                &scene,
                SMALL,
                unit,
                &mut scratch,
                &mut sums,
            )
            .unwrap();
            for (total, sum) in expected.iter_mut().zip(&sums) {
                *total += sum;
            }
        }
        let mut expected = expected.as_chunks::<3>().0.iter();
        for y in top..top + height {
            for x in left..left + width {
                let at = ((y * SMALL.width + x) * 3) as usize;
                let pixel = expected.next().map(<[f32; 3]>::as_slice);
                assert_eq!(Some(&film[at..at + 3]), pixel);
            }
        }
        assert!(film.iter().any(|sum| *sum > 0.0));
    }

    /// A sink the test can read back.
    #[derive(Clone, Default)]
    struct Kept(Arc<Mutex<Vec<u8>>>);

    impl Write for Kept {
        fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
            locked(&self.0).extend_from_slice(bytes);
            Ok(bytes.len())
        }
        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn the_reporter_tells_every_unit_once_and_changes_nothing() {
        let scene = spheres(0).unwrap();
        let quiet = run(
            &plan(&scene, some_cpus(3), whole_table()),
            &Control::default(),
        )
        .unwrap();
        let kept = Kept::default();
        let mut plan = plan(&scene, some_cpus(3), whole_table());
        plan.reporter = Some(Reporter {
            hz: 200.0,
            sink: Mutex::new(Box::new(kept.clone())),
        });
        let watched = run(&plan, &Control::default()).unwrap();
        assert_eq!(watched.table_id(), quiet.table_id());

        let text = String::from_utf8(locked(&kept.0).clone()).unwrap();
        let mut told = Vec::new();
        // Each line's time, rays and weight, which only go up.
        let mut so_far = (0, 0, 0);
        for line in text.lines() {
            assert!(
                line.starts_with("{\"done\":[") && line.ends_with('}'),
                "{line}"
            );
            let (lists, tail) = line.split_once("],\"ns\":").unwrap();
            let numbers: Vec<u64> = tail
                .trim_end_matches('}')
                .split(&[',', ':'][..])
                .filter_map(|word| word.parse().ok())
                .collect();
            let [ns, rays, work] = numbers[..] else {
                panic!("{line}");
            };
            assert!(tail.starts_with(&format!("{ns},\"rays\":{rays},\"work\":{work}")));
            assert!(
                ns >= so_far.0 && rays >= so_far.1 && work >= so_far.2,
                "{line}"
            );
            so_far = (ns, rays, work);
            let done = lists
                .strip_prefix("{\"done\":[")
                .and_then(|rest| rest.split("],\"active\":[").next())
                .unwrap();
            for entry in done.split("],[").filter(|entry| !entry.is_empty()) {
                let numbers: Vec<u64> = entry
                    .trim_matches(|c| c == '[' || c == ']')
                    .split(',')
                    .map(|n| n.parse().unwrap())
                    .collect();
                assert_eq!(numbers.len(), 3, "{entry}");
                assert!(numbers[2] < 3);
                told.push(numbers[0] * u64::from(SMALL.tiles()) + numbers[1]);
            }
        }
        told.sort_unstable();
        let every: Vec<u64> = (0..watched.rows.len() as u64).collect();
        assert_eq!(told, every);
        // The last line is written after every thread has left, with all the
        // work every unit took, those of the warm-up too.
        let last = text.lines().last().unwrap();
        let end = "\"active\":[],\"wrong\":[],\"ns\":";
        assert!(last.contains(end), "{last}");
        let mut all = Counters::default();
        for row in &watched.rows {
            all.add(row.counters);
        }
        assert_eq!((so_far.1, so_far.2), (all.rays, all.weight()));
        assert!(so_far.0 > 0 && so_far.0 <= watched.wall_ns + 1_000_000_000);
    }

    #[test]
    fn the_reporter_tells_a_unit_that_isnt_the_tables_as_soon_as_it_is_done() {
        let scene = spheres(0).unwrap();
        let mut units: Vec<(u64, u32)> = table(Kernel::Portable, &scene, PASSES)
            .into_iter()
            .map(|(print, counters)| (print, counters.weight() as u32))
            .collect();
        // One bit of one unit of the table.
        units[30].0 ^= 1 << 7;
        let bytes = crate::cpu::render::table::write(PASSES, SMALL.tiles(), units);
        let expected = Table::read(&bytes).unwrap();
        let kept = Kept::default();
        let mut plan = plan(&scene, some_cpus(2), whole_table());
        plan.check = Some(&expected);
        plan.reporter = Some(Reporter {
            hz: 200.0,
            sink: Mutex::new(Box::new(kept.clone())),
        });
        let outcome = run(&plan, &Control::default()).unwrap();
        let text = String::from_utf8(locked(&kept.0).clone()).unwrap();
        let mut told = Vec::new();
        for line in text.lines() {
            let wrong = line
                .split_once("\"wrong\":[")
                .and_then(|(_, rest)| rest.split_once("],\"ns\":"))
                .map(|(wrong, _)| wrong)
                .unwrap_or_else(|| panic!("{line}"));
            for entry in wrong.split("],[").filter(|entry| !entry.is_empty()) {
                let numbers: Vec<u64> = entry
                    .trim_matches(|c| c == '[' || c == ']')
                    .split(',')
                    .map(|n| n.parse().unwrap())
                    .collect();
                told.push(numbers[0] * u64::from(SMALL.tiles()) + numbers[1]);
            }
        }
        assert_eq!(told, vec![30]);
        // The same one the outcome finds afterwards.
        let after = outcome.wrong(&expected);
        assert_eq!(after.iter().map(|row| row.index).collect::<Vec<_>>(), [30]);
        // And the run went on to its end: an unstable overclock is tested
        // for the whole time asked, and counted at the end.
        assert_eq!(outcome.rows.len(), PASSES as usize * SMALL.tiles() as usize);
    }

    #[test]
    fn without_every_row_a_run_keeps_the_wrong_units_and_counts_the_rest() {
        let scene = spheres(0).unwrap();
        let right = table(Kernel::Portable, &scene, PASSES);
        let total = right.len() as u64;
        assert!(
            total > WRONG_KEPT as u64,
            "{total} units: too few to drop any"
        );
        let written = |wrong: &dyn Fn(usize) -> bool| {
            let units = right.iter().enumerate().map(|(at, (print, counters))| {
                (print ^ u64::from(wrong(at)), counters.weight() as u32)
            });
            crate::cpu::render::table::write(PASSES, SMALL.tiles(), units)
        };
        // One wrong unit: only it is kept, and every unit was checked.
        let bytes = written(&|at| at == 30);
        let expected = Table::read(&bytes).unwrap();
        let mut one = plan(&scene, some_cpus(2), whole_table());
        one.keep_rows = false;
        one.check = Some(&expected);
        let outcome = run(&one, &Control::default()).unwrap();
        assert_eq!(
            outcome.rows.iter().map(|row| row.index).collect::<Vec<_>>(),
            [30]
        );
        assert_eq!((outcome.checked, outcome.wrong_dropped), (total, 0));
        // All of them wrong: one thread keeps the first `WRONG_KEPT` and
        // counts the others, so none goes unsaid.
        let bytes = written(&|_| true);
        let expected = Table::read(&bytes).unwrap();
        let mut all = plan(&scene, some_cpus(1), whole_table());
        all.keep_rows = false;
        all.check = Some(&expected);
        let outcome = run(&all, &Control::default()).unwrap();
        assert_eq!(outcome.rows.len(), WRONG_KEPT);
        assert_eq!(outcome.rows.len() as u64 + outcome.wrong_dropped, total);
        assert_eq!(outcome.checked, total);
    }

    #[test]
    fn a_run_cancelled_before_it_starts_did_nothing_and_says_so() {
        let scene = spheres(0).unwrap();
        let control = Control::default();
        control.cancel();
        let plan = plan(&scene, some_cpus(2), Stop::AfterNs(60_000_000_000));
        let outcome = run(&plan, &control).unwrap();
        assert!(outcome.interrupted);
        assert_eq!(outcome.rows, vec![]);
        let units: u64 = outcome.workers.iter().map(|worker| worker.units).sum();
        assert_eq!(units, 0);
    }

    #[test]
    fn a_cancelled_run_keeps_what_it_did() {
        let scene = spheres(0).unwrap();
        let expected = table(Kernel::widest(), &scene, PASSES);
        let control = Control::default();
        let plan = plan(&scene, some_cpus(2), Stop::AfterNs(60_000_000_000));
        let outcome = std::thread::scope(|scope| {
            // A pass of this picture takes a few milliseconds.
            scope.spawn(|| {
                std::thread::sleep(Duration::from_millis(300));
                control.cancel();
            });
            run(&plan, &control)
        })
        .unwrap();
        assert!(outcome.interrupted);
        assert!(outcome.wall_ns < 30_000_000_000, "{}", outcome.wall_ns);
        assert!(!outcome.rows.is_empty());
        let units: u64 = outcome.workers.iter().map(|worker| worker.units).sum();
        assert_eq!(units, outcome.rows.len() as u64);
        for row in &outcome.rows {
            let (print, counters) = expected[row.index as usize];
            assert_eq!((row.fingerprint, row.counters), (print, counters));
        }
    }

    #[test]
    fn a_run_that_isnt_cancelled_isnt_interrupted() {
        let scene = spheres(0).unwrap();
        let outcome = run(
            &plan(&scene, some_cpus(2), whole_table()),
            &Control::default(),
        )
        .unwrap();
        assert!(!outcome.interrupted);
    }

    #[test]
    fn a_cpu_that_isnt_there_fails_the_run_without_hanging_it() {
        let scene = spheres(0).unwrap();
        let mut cpus = some_cpus(2);
        cpus.push(Some(libc::CPU_SETSIZE as usize));
        let result = run(&plan(&scene, cpus, whole_table()), &Control::default());
        assert!(matches!(result, Err(Error::BadCpu { .. })), "{result:?}");
    }

    #[test]
    fn what_cant_run_is_refused() {
        let scene = spheres(0).unwrap();
        let control = Control::default();
        let refused = |change: &dyn Fn(&mut Plan)| {
            let mut plan = plan(&scene, vec![None], whole_table());
            change(&mut plan);
            run(&plan, &control).map(|_| ())
        };
        assert_eq!(
            refused(&|plan| plan.cpus.clear()),
            Err(Error::BadSetting("cpus"))
        );
        assert_eq!(
            refused(&|plan| plan.passes = 0),
            Err(Error::BadSetting("passes"))
        );
        assert_eq!(
            refused(&|plan| plan.passes = MAX_PASSES + 1),
            Err(Error::BadSetting("passes"))
        );
        assert_eq!(
            refused(&|plan| plan.stop = Stop::AfterUnits(u64::MAX)),
            Err(Error::BadSetting("units"))
        );
        assert_eq!(
            refused(&|plan| {
                plan.reporter = Some(Reporter {
                    hz: 0.0,
                    sink: Mutex::new(Box::new(std::io::sink())),
                })
            }),
            Err(Error::BadSetting("reporter"))
        );
        assert_eq!(refused(&|_| {}), Ok(()));
    }
}
