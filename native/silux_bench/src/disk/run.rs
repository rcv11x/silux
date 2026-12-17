//! What a lap of a test leaves: what moved, in how long, and how long each
//! request took.

use crate::disk::histogram::Histogram;

/// How often a lap notes how much has moved so far.
pub const SAMPLE_NS: u64 = 250_000_000;

/// The next time a sample is due after one taken at `now`: the first mark of
/// the quarter seconds still ahead. Late, adding one quarter took a second
/// sample at once, and a stretch of no time made a speed of nothing.
pub fn next_sample(due_ns: u64, now_ns: u64) -> u64 {
    due_ns + SAMPLE_NS * ((now_ns.saturating_sub(due_ns)) / SAMPLE_NS + 1)
}

/// The processor time a thread of the queue had in a lap: with it at a whole
/// core, the figure may come from the processor or the file system, and the
/// disk may be able to do more.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct ThreadCpu {
    pub user_ns: u64,
    pub system_ns: u64,
}

impl ThreadCpu {
    /// What a thread had between two `timer::thread_cpu_ns` readings.
    pub fn between(before: Option<(u64, u64)>, after: Option<(u64, u64)>) -> Option<ThreadCpu> {
        let ((user0, system0), (user1, system1)) = (before?, after?);
        Some(ThreadCpu {
            user_ns: user1.checked_sub(user0)?,
            system_ns: system1.checked_sub(system0)?,
        })
    }

    pub fn total_ns(&self) -> u64 {
        self.user_ns.saturating_add(self.system_ns)
    }
}

/// How much had moved in all, this long into the lap.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Sample {
    pub at_ns: u64,
    pub bytes: u64,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Lap {
    pub bytes: u64,
    pub requests: u64,
    /// From the start to the end of the last request: those in flight when
    /// the time is up are waited for and counted, as fio does.
    pub elapsed_ns: u64,
    /// Each request's whole time, from asking to having it.
    pub latency: Histogram,
    /// One every `SAMPLE_NS`, to see a speed that falls during the lap.
    pub samples: Vec<Sample>,
    /// The threads the queue was made of.
    pub threads: usize,
    /// The processor time of the thread that kept the queue: io_uring's one
    /// thread, or with a thread per request the busiest of them. None if
    /// the kernel didn't say.
    pub queue_cpu: Option<ThreadCpu>,
    /// io_uring's setup the kernel took (`uring::SETUPS`); None with threads.
    pub ring: Option<&'static str>,
}

/// The disk engines' version, kept with each result: a change in how a lap
/// is run that can move its figures (the ring's setup, 2) raises it, so
/// results from before and after aren't compared as one.
pub const ENGINE_VERSION: u32 = 2;

impl Lap {
    /// A lap with nothing moved yet, of a queue of `threads` threads and,
    /// with io_uring, the setup the kernel took.
    pub fn new(threads: usize, ring: Option<&'static str>) -> Lap {
        Lap {
            bytes: 0,
            requests: 0,
            elapsed_ns: 0,
            latency: Histogram::default(),
            samples: Vec::new(),
            threads,
            queue_cpu: None,
            ring,
        }
    }

    /// Its time, once over: from `began_ns` to the end of the last request,
    /// or, if nothing ended, the `lasts_ns` it was asked to last.
    pub fn finish(&mut self, began_ns: u64, ended_ns: u64, lasts_ns: u64) {
        self.elapsed_ns = if self.requests == 0 {
            lasts_ns
        } else {
            ended_ns - began_ns
        };
    }

    pub fn bytes_per_second(&self) -> f64 {
        self.per_second(self.bytes)
    }

    pub fn requests_per_second(&self) -> f64 {
        self.per_second(self.requests)
    }

    fn per_second(&self, amount: u64) -> f64 {
        if self.elapsed_ns == 0 {
            return 0.0;
        }
        amount as f64 * 1e9 / self.elapsed_ns as f64
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_lap_lasts_to_its_last_request_or_what_was_asked() {
        let mut lap = Lap::new(4, None);
        assert_eq!((lap.threads, lap.bytes, lap.ring), (4, 0, None));
        // Nothing ended: it lasted what it was asked to.
        lap.finish(100, 100, 5_000);
        assert_eq!(lap.elapsed_ns, 5_000);
        lap.requests = 3;
        lap.finish(100, 900, 5_000);
        assert_eq!(lap.elapsed_ns, 800);
    }

    #[test]
    fn rates_come_from_what_moved_and_how_long_it_took() {
        let mut lap = Lap {
            bytes: 5 << 30,
            requests: 5120,
            elapsed_ns: 2_000_000_000,
            latency: Histogram::default(),
            samples: Vec::new(),
            threads: 1,
            queue_cpu: None,
            ring: None,
        };
        assert_eq!(lap.bytes_per_second(), (5u64 << 29) as f64);
        assert_eq!(lap.requests_per_second(), 2560.0);
        lap.elapsed_ns = 0;
        assert_eq!(lap.bytes_per_second(), 0.0);
    }

    #[test]
    fn a_late_sample_skips_the_marks_already_past() {
        // On time, the next quarter.
        assert_eq!(next_sample(250, 250), 250 + SAMPLE_NS);
        // A quarter and a half late: the mark after now, not the one behind.
        let due = SAMPLE_NS;
        let now = due + SAMPLE_NS + SAMPLE_NS / 2;
        let next = next_sample(due, now);
        assert!(next > now);
        assert!(next - now <= SAMPLE_NS);
        assert_eq!((next - due) % SAMPLE_NS, 0);
    }
}
