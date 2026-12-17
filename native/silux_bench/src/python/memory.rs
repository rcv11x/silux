//! The memory benchmark, as Python calls it.

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use super::{control_of, guarded, to_python, Control};
use crate::common::error::Error;
use crate::common::frequency::Source;
use crate::common::stats::Summary;
use crate::common::timer::Clock;
use crate::common::{stats, topology};
use crate::memory::bandwidth;
use crate::memory::block::Pages;
use crate::memory::kernels::{Isa, Operation};
use crate::memory::latency::{self, Settings};

/// Latency at each block size in `sizes` (bytes), on one thread pinned to
/// `cpu`. Returns a dict with `points` (one per size, smallest first, each
/// with the frequency it ran at), the pages asked for and those the kernel
/// gave, the CPU, how the frequency was measured and the clock.
#[pyfunction]
#[pyo3(signature = (sizes, *, huge_pages = true, cpu = None, repetitions = 7, seed = 0x5111_0c5e, control = None))]
pub(super) fn latency_curve<'py>(
    py: Python<'py>,
    sizes: Vec<usize>,
    huge_pages: bool,
    cpu: Option<usize>,
    repetitions: usize,
    seed: u64,
    control: Option<&Bound<'py, Control>>,
) -> PyResult<Bound<'py, PyDict>> {
    let control = control_of(control);
    let settings = Settings {
        pages: Pages::from_huge(huge_pages),
        repetitions,
        seed,
    };
    let (curve, clock) = guarded(py, move || {
        let clock = Clock::check()?;
        let curve = topology::on_cpu(cpu, || latency::curve(&sizes, &settings, &clock, &control))?;
        Ok((curve, clock))
    })?;

    let points = PyList::empty(py);
    for point in &curve.points {
        let entry = PyDict::new(py);
        entry.set_item("bytes", point.bytes)?;
        put_summary(&entry, &point.ns, "ns", point.hz)?;
        entry.set_item("hops", point.hops)?;
        entry.set_item("retries", point.retries)?;
        entry.set_item("retaken", point.retaken)?;
        entry.set_item("disturbed", point.disturbed)?;
        entry.set_item("interrupts_watched", point.interrupts_watched)?;
        points.append(entry)?;
    }
    let result = PyDict::new(py);
    result.set_item("points", points)?;
    result.set_item("pages", curve.pages.key())?;
    result.set_item("rss_bytes", curve.residency.map(|r| r.rss_bytes))?;
    result.set_item("huge_bytes", curve.residency.map(|r| r.huge_bytes))?;
    result.set_item("cpu", curve.cpu)?;
    result.set_item("frequency_source", curve.frequency.map(Source::key))?;
    result.set_item("clock_resolution_ns", clock.resolution_ns)?;
    result.set_item("clock_read_ns", clock.read_cost_ns)?;
    Ok(result)
}

/// How fast memory moves: `operation` ("read", "write" or "copy") over
/// `bytes` per array and per thread, one thread pinned to each CPU in `cpus`,
/// with the instruction set `isa` (the widest this processor runs, by
/// default). A noisy result is measured again, up to twice.
#[pyfunction]
#[pyo3(signature = (operation, *, bytes, cpus, isa = None, non_temporal = false, huge_pages = true, repetitions = 7, control = None))]
#[allow(clippy::too_many_arguments)]
pub(super) fn memory_bandwidth<'py>(
    py: Python<'py>,
    operation: &str,
    bytes: usize,
    cpus: Vec<usize>,
    isa: Option<&str>,
    non_temporal: bool,
    huge_pages: bool,
    repetitions: usize,
    control: Option<&Bound<'py, Control>>,
) -> PyResult<Bound<'py, PyDict>> {
    let operation = match operation {
        "read" => Operation::Read,
        "write" => Operation::Write,
        "copy" => Operation::Copy,
        _ => return Err(to_python(&Error::BadSetting("operation"))),
    };
    let isa = match isa {
        None => Isa::widest(),
        Some(key) => Isa::from_key(key).ok_or_else(|| to_python(&Error::BadSetting("isa")))?,
    };
    let control = control_of(control);
    let settings = bandwidth::Settings {
        operation,
        non_temporal,
        isa,
        bytes,
        pages: Pages::from_huge(huge_pages),
        repetitions,
    };
    let (result, retries) = guarded(py, move || {
        let clock = Clock::check()?;
        stats::steadiest(
            || bandwidth::bandwidth(&cpus, &settings, &clock, &control),
            |b| b.gbps.spread,
        )
    })?;
    let out = PyDict::new(py);
    out.set_item("isa", isa.key())?;
    out.set_item("threads", result.threads)?;
    out.set_item("passes", result.passes)?;
    put_summary(&out, &result.gbps, "gbps", result.hz)?;
    out.set_item("frequency_source", result.frequency.map(Source::key))?;
    out.set_item("retries", retries)?;
    Ok(out)
}

/// A summary as the curve's points and the bandwidth give it: the median,
/// the least and the most in `unit` («median_ns», «min_gbps»…), the spread,
/// whether that is noisy, how many repetitions, and the frequency they ran
/// at, in MHz, where it was measured.
fn put_summary(
    dict: &Bound<'_, PyDict>,
    summary: &Summary,
    unit: &str,
    hz: Option<Summary>,
) -> PyResult<()> {
    dict.set_item(format!("median_{unit}"), summary.median)?;
    dict.set_item(format!("min_{unit}"), summary.min)?;
    dict.set_item(format!("max_{unit}"), summary.max)?;
    dict.set_item("spread", summary.spread)?;
    dict.set_item("noisy", summary.is_noisy())?;
    dict.set_item("repetitions", summary.count)?;
    dict.set_item("mhz", hz.map(|hz| hz.median / 1e6))?;
    dict.set_item("mhz_min", hz.map(|hz| hz.min / 1e6))?;
    Ok(())
}

/// The instruction sets this processor runs, widest last.
#[pyfunction]
pub(super) fn instruction_sets() -> Vec<&'static str> {
    Isa::available().into_iter().map(Isa::key).collect()
}
