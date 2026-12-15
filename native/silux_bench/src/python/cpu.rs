//! The processor test, as Python calls it.
//!
//! It renders the benchmark's scene and checks every unit against the
//! built-in table of that scene: what comes back says which table that was
//! (`table`), and two results of different tables aren't to be compared.

use std::fs::File;
use std::os::fd::FromRawFd;
use std::sync::Mutex;

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use super::{control_of, guarded, to_python, Control};
use crate::common::error::{os_error, Error};
use crate::cpu::frame::Frame;
use crate::cpu::render::table;
use crate::cpu::render::trace::WAVE;
use crate::cpu::render::Kernel;
use crate::cpu::workers::{self, Plan, Reporter, Stop};

/// The tiers that give the checked bits and that this processor runs,
/// narrowest first.
fn tiers() -> Vec<&'static str> {
    Kernel::EXACT
        .into_iter()
        .filter(|kernel| kernel.is_available())
        .map(Kernel::key)
        .collect()
}

/// What the test is and what this processor can run it with: `tiers`
/// (narrowest first) and `widest`, the picture's `width`, `height` and
/// `tile`, and `table`, the key of the table its units are checked against.
#[pyfunction]
pub(super) fn cpu_info(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let out = PyDict::new(py);
    out.set_item("tiers", tiers())?;
    out.set_item("widest", Kernel::widest().key())?;
    out.set_item("width", table::LAYOUT.width)?;
    out.set_item("height", table::LAYOUT.height)?;
    out.set_item("tile", table::LAYOUT.tile)?;
    out.set_item("table", table::key())?;
    Ok(out)
}

/// Render for `seconds`, one thread pinned to each CPU in `cpus`, after
/// `warmup` seconds that don't count, with the tier `isa` (the widest this
/// processor runs, by default). Each thread takes `depth` passes of a tile
/// in a row (1: a pass at a time over every tile); it has to divide the
/// table's passes, and changes when each unit is done, never what it gives.
///
/// With `report_fd`, a line of JSON goes to that descriptor `report_hz`
/// times a second: `{"done":[[pass,tile,thread],…],"active":[[thread,unit],…],
/// "wrong":[[pass,tile,thread],…],"ns":N,"rays":R,"work":W}`, with the units
/// that didn't give the table's fingerprint as soon as they are done, the
/// nanoseconds since the threads started and the rays and weight of every
/// unit finished so far, warm-up included.
/// With `frame_fd`, every unit is painted as it is finished in the file
/// behind that descriptor, which has to hold the picture at four bytes a
/// pixel (blue, green, red, 255), for whoever maps it too. Both descriptors
/// stay the caller's.
///
/// Returns the work per second (`rate`) and its rays and paths, the tier,
/// the units rendered and the seconds they took, and for each thread its
/// CPU, its units, its rate and the frequency it ran at. Every unit is
/// checked against the table: `checked` says how many were, and `wrong`
/// lists the ones that didn't give its fingerprint, each with its `cpu`.
/// Cancelled through `control`, it stops within a unit and returns all the
/// same, with `interrupted` true: what it gives is what was done until then.
#[pyfunction]
#[pyo3(signature = (*, seconds, cpus, isa = None, warmup = 3.0, depth = 1, report_fd = None, report_hz = 15.0, frame_fd = None, control = None))]
#[allow(clippy::too_many_arguments)]
pub(super) fn render_run<'py>(
    py: Python<'py>,
    seconds: f64,
    cpus: Vec<usize>,
    isa: Option<&str>,
    warmup: f64,
    depth: u32,
    report_fd: Option<i32>,
    report_hz: f64,
    frame_fd: Option<i32>,
    control: Option<&Bound<'py, Control>>,
) -> PyResult<Bound<'py, PyDict>> {
    let kernel = match isa {
        None => Kernel::widest(),
        Some(key) => Kernel::from_key(key)
            .filter(|kernel| Kernel::EXACT.contains(kernel))
            .ok_or_else(|| to_python(&Error::BadSetting("isa")))?,
    };
    // Not a number, negative or absurd: nothing to run for.
    let whole = |value: f64, most: f64| (0.0..=most).contains(&value);
    if !whole(seconds, 86_400.0) || seconds == 0.0 {
        return Err(to_python(&Error::BadSetting("seconds")));
    }
    if !whole(warmup, 600.0) {
        return Err(to_python(&Error::BadSetting("warmup")));
    }
    let reporter = match report_fd {
        Some(fd) => {
            // SAFETY: `dup` takes any number and gives back a descriptor of
            // our own or -1.
            let copy = unsafe { libc::dup(fd) };
            if copy < 0 {
                return Err(to_python(&Error::Io {
                    call: "dup",
                    errno: os_error(),
                }));
            }
            // SAFETY: `copy` is open and nobody else has it.
            let sink = unsafe { File::from_raw_fd(copy) };
            Some(Reporter {
                hz: report_hz,
                sink: Mutex::new(Box::new(sink)),
            })
        }
        None => None,
    };
    let frame = match frame_fd {
        Some(fd) => Some(Frame::map(fd, table::LAYOUT).map_err(|error| to_python(&error))?),
        None => None,
    };
    let expected = table::built_in()
        .ok_or_else(|| to_python(&Error::Internal("the built-in table isn't one".to_owned())))?;
    let control = control_of(control);
    let (outcome, triangles, bytes) = guarded(py, move || {
        let scene = table::scene()?;
        let plan = Plan {
            scene: &scene,
            layout: table::LAYOUT,
            kernel,
            cpus: cpus.into_iter().map(Some).collect(),
            passes: expected.passes(),
            depth,
            stop: Stop::AfterNs((seconds * 1e9) as u64),
            warmup_ns: (warmup * 1e9) as u64,
            wave: WAVE,
            keep_film: false,
            // Python wants how many were checked and which were wrong: a
            // row per unit would grow without end in a test of hours.
            keep_rows: false,
            frame: frame.as_ref(),
            check: Some(&expected),
            reporter,
        };
        let outcome = workers::run(&plan, &control)?;
        Ok((outcome, scene.triangles(), scene.bytes()))
    })?;

    let work = outcome.counters();
    let rate = outcome.rate();
    let per_weight = |count: u64| rate * count as f64 / work.weight().max(1) as f64;
    let counted_ns = outcome
        .workers
        .iter()
        .map(|worker| worker.ns)
        .max()
        .unwrap_or(0);
    let threads = PyList::empty(py);
    for worker in &outcome.workers {
        let thread = PyDict::new(py);
        thread.set_item("cpu", worker.cpu)?;
        thread.set_item("units", worker.units)?;
        thread.set_item("rate", worker.rate())?;
        thread.set_item("mhz", worker.hz.map(|hz| hz / 1e6))?;
        threads.append(thread)?;
    }
    let out = PyDict::new(py);
    out.set_item("isa", kernel.key())?;
    out.set_item("rate", rate)?;
    out.set_item("rays_per_s", per_weight(work.rays))?;
    out.set_item("paths_per_s", per_weight(work.paths))?;
    out.set_item(
        "units",
        outcome
            .workers
            .iter()
            .map(|worker| worker.units)
            .sum::<u64>(),
    )?;
    out.set_item("measured_seconds", counted_ns as f64 / 1e9)?;
    out.set_item("interrupted", outcome.interrupted)?;
    out.set_item("threads", threads)?;
    out.set_item("strays", work.strays)?;
    out.set_item("table", table::key())?;
    out.set_item("checked", outcome.checked)?;
    // Wrong units beyond those listed, which only counts.
    out.set_item("wrong_more", outcome.wrong_dropped)?;
    let wrong = PyList::empty(py);
    for row in outcome.wrong(&expected) {
        let unit = PyDict::new(py);
        let cpu = outcome
            .workers
            .get(row.worker as usize)
            .and_then(|worker| worker.cpu);
        unit.set_item("cpu", cpu)?;
        unit.set_item("pass", row.unit.pass)?;
        unit.set_item("tile", row.unit.tile)?;
        wrong.append(unit)?;
    }
    out.set_item("wrong", wrong)?;
    out.set_item("scene_triangles", triangles)?;
    out.set_item("scene_bytes", bytes)?;
    Ok(out)
}
