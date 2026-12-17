//! The processor's own benchmark. For now, the prototype of its renderer:
//! enough of it to measure what the design rests on.

pub mod frame;
pub mod render;
pub mod workers;

/// The processor test's engine version, kept with each result: a change that
/// can move its figure raises it, even when the picture stays the same bit
/// for bit, so results from before and after aren't compared as one. Then
/// the reference machine is measured again
/// (`tools/measure_cpu_reference.py`): without that there is no score. What
/// changes the picture or how its work is counted changes the table's key
/// instead.
pub const ENGINE_VERSION: u32 = 1;
