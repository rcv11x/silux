//! What took a measuring thread off its work during a sample.
//!
//! Two counts, both free to read: the involuntary context switches the
//! scheduler forced on the thread (`ru_nivcsw` of `getrusage(RUSAGE_THREAD)`)
//! and the interrupts its CPU took, the CPU's column of `/proc/interrupts`.
//! The timer's own tick is left out: on a busy CPU it comes every few
//! milliseconds, every sample has some, and it is part of what any program
//! runs with. Everything else there is a device or another CPU calling this
//! one (`RES`, `CAL`, `TLB`…), which a quiet machine doesn't do.
//!
//! The interrupts are watched only on x86-64, where the tick's line is
//! known: `LOC`, the local APIC timer, and on a Hyper-V guest `HVS`, its
//! stimer0 (`arch/x86/kernel/irq.c`, Linux 7.3). Elsewhere the tick is a
//! numbered line with each platform's name (`arch_timer` on ARM), as on a
//! Xen guest (`timerN`), and every sample would count as interrupted: there
//! only the switches are watched. And only where reading the file costs
//! little next to a sample: it prints a count per CPU and line, and on a
//! machine of hundreds of CPUs it takes milliseconds.

use std::fs;
use std::time::Instant;

/// The per-CPU lines that are the timer's tick on x86-64.
const TICKS: [&str; 2] = ["LOC", "HVS"];
/// Reading /proc/interrupts may take this much of a sample at most.
const MOST_OF_A_SAMPLE: f64 = 0.02;

/// The counts at one moment.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Counts {
    pub involuntary_switches: u64,
    /// None where /proc/interrupts isn't watched (`Watch`).
    pub interrupts: Option<u64>,
}

impl Counts {
    /// Whether anything came between this reading and `later`.
    pub fn disturbed_by(&self, later: &Counts) -> bool {
        later.involuntary_switches > self.involuntary_switches
            || matches!((self.interrupts, later.interrupts), (Some(a), Some(b)) if b > a)
    }
}

/// What is watched around a measuring thread's samples, decided once.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Watch {
    /// The CPU whose interrupts are counted; None: the switches only.
    cpu: Option<usize>,
}

impl Watch {
    /// For a thread on `cpu` (pinned) whose samples last `sample_ns`: its
    /// interrupts too where they can be read, cheaply, on x86-64.
    pub fn new(cpu: Option<usize>, sample_ns: f64) -> Watch {
        let cheap = |cpu: usize| {
            let began = Instant::now();
            let read = interrupts(cpu).is_some();
            read && began.elapsed().as_nanos() as f64 <= sample_ns * MOST_OF_A_SAMPLE
        };
        let cpu = cpu
            .filter(|_| cfg!(target_arch = "x86_64"))
            .filter(|&cpu| cheap(cpu));
        Watch { cpu }
    }

    /// Whether the CPU's interrupts are counted, or only the switches.
    pub fn interrupts(&self) -> bool {
        self.cpu.is_some()
    }

    /// Just before a sample: the interrupts first, the switches last, so
    /// that what is counted starts as close to the sample as can be.
    pub fn before(&self) -> Option<Counts> {
        let interrupts = self.cpu.and_then(interrupts);
        Some(Counts {
            interrupts,
            involuntary_switches: switches()?,
        })
    }

    /// Just after one: the switches first, then the interrupts.
    pub fn after(&self) -> Option<Counts> {
        let involuntary_switches = switches()?;
        Some(Counts {
            involuntary_switches,
            interrupts: self.cpu.and_then(interrupts),
        })
    }
}

fn switches() -> Option<u64> {
    // SAFETY: an all-zero rusage is a valid value of a plain C struct.
    let mut usage: libc::rusage = unsafe { std::mem::zeroed() };
    // SAFETY: `usage` is a valid, writable rusage for the whole call.
    if unsafe { libc::getrusage(libc::RUSAGE_THREAD, &mut usage) } != 0 {
        return None;
    }
    Some(u64::try_from(usage.ru_nivcsw).unwrap_or(0))
}

fn interrupts(cpu: usize) -> Option<u64> {
    fs::read_to_string("/proc/interrupts")
        .ok()
        .and_then(|text| interrupts_of(&text, cpu))
}

/// The interrupts of `cpu` in a /proc/interrupts text, its timer's tick left
/// out: the header names each column (`CPU0 CPU1…`, only the CPUs online),
/// and each line is a name and a count per column.
pub fn interrupts_of(text: &str, cpu: usize) -> Option<u64> {
    let mut lines = text.lines();
    let header: Vec<&str> = lines.next()?.split_whitespace().collect();
    let wanted = format!("CPU{cpu}");
    let column = header.iter().position(|name| *name == wanted)?;
    let mut total = 0u64;
    for line in lines {
        let Some((name, counts)) = line.split_once(':') else {
            continue;
        };
        if TICKS.contains(&name.trim()) {
            continue;
        }
        // One count per CPU, or it isn't a CPU's: ERR and MIS carry one for
        // the whole machine.
        let counts: Vec<u64> = counts
            .split_whitespace()
            .take(header.len())
            .map_while(|count| count.parse().ok())
            .collect();
        if counts.len() == header.len() {
            total = total.saturating_add(counts.get(column).copied().unwrap_or(0));
        }
    }
    Some(total)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Lines as Linux 7.3 writes them on this 5800X3D, cut to three CPUs.
    const INTERRUPTS: &str = "            CPU0       CPU1       CPU2\n\
           0:        131          0          0  IR-IO-APIC    2-edge      timer\n\
          57:          4       1190          0  IR-PCI-MSIX-0000:01:00.0    1-edge      nvme0q1\n\
         NMI:          0          0          0   Non-maskable interrupts\n\
         LOC:   28632270   31070127   30562769   Local timer interrupts\n\
         HVS:        700        800        900   Hyper-V stimer0 interrupts\n\
         RES:    5677974    5467504    4854641   Rescheduling interrupts\n\
         CAL:   41193408   37060897   34147155   Function call interrupts\n\
         ERR:          1\n\
         MIS:          0\n";

    #[test]
    fn a_cpus_column_without_its_timer() {
        assert_eq!(
            interrupts_of(INTERRUPTS, 1),
            Some(1190 + 5_467_504 + 37_060_897)
        );
        assert_eq!(
            interrupts_of(INTERRUPTS, 0),
            Some(131 + 4 + 5_677_974 + 41_193_408)
        );
    }

    #[test]
    fn a_cpu_not_in_it_has_none() {
        assert_eq!(interrupts_of(INTERRUPTS, 7), None);
        assert_eq!(interrupts_of("", 0), None);
    }

    #[test]
    fn what_came_between_two_readings() {
        let quiet = Counts {
            involuntary_switches: 3,
            interrupts: Some(10),
        };
        assert!(!quiet.disturbed_by(&quiet));
        let switched = Counts {
            involuntary_switches: 4,
            ..quiet
        };
        let interrupted = Counts {
            interrupts: Some(11),
            ..quiet
        };
        assert!(quiet.disturbed_by(&switched));
        assert!(quiet.disturbed_by(&interrupted));
        // Without the interrupts, only the switches say.
        let blind = Counts {
            interrupts: None,
            ..quiet
        };
        assert!(!blind.disturbed_by(&interrupted));
    }

    #[test]
    fn the_switches_are_always_read_and_the_rest_where_they_can_be() {
        // A container may hide /proc/interrupts: then only the switches,
        // and the watch says so.
        let watch = Watch::new(crate::common::topology::current_cpu(), 10e6);
        let (before, after) = (watch.before().unwrap(), watch.after().unwrap());
        assert!(after.involuntary_switches >= before.involuntary_switches);
        assert_eq!(before.interrupts.is_some(), watch.interrupts());
        // A sample no reading could take that little: nothing but switches.
        assert!(!Watch::new(Some(0), 1.0).interrupts());
        assert!(!Watch::new(None, 10e6).interrupts());
    }
}
