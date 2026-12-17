//! A crew of threads that start together or not at all, and the first thing
//! that went wrong in any of them.
//!
//! The memory test's bandwidth and the disk test's threads start one thread
//! each the same way: every thread waits at the gate until all of them exist,
//! does its work inside `guarded`, and the first error or panic stops the
//! rest and is what the measurement returns. The barriers stay with each
//! test: the disk's has one more party, the thread that times the lap.

use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, PoisonError};
use std::thread::{Builder, Scope, ScopedJoinHandle};

use crate::common::error::{panic_message, Error, Result};
use crate::common::gate::{Gate, Opener};

#[derive(Default)]
pub struct Crew {
    gate: Gate,
    stop: AtomicBool,
    failure: Mutex<Option<Error>>,
}

impl Crew {
    /// Keep the first failure, and tell every thread to stop.
    pub fn fail(&self, error: Error) {
        // A poisoned lock still holds what was put in it: a panic in a
        // thread is caught and kept here, never lost to the poison.
        self.failure
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .get_or_insert(error);
        self.stop.store(true, Ordering::Relaxed);
    }

    /// Tell every thread to stop, with nothing wrong: cancelled from outside.
    pub fn halt(&self) {
        self.stop.store(true, Ordering::Relaxed);
    }

    /// Whether the threads should stop: something failed, or `halt`.
    pub fn stopped(&self) -> bool {
        self.stop.load(Ordering::Relaxed)
    }

    /// Run `work` without letting an error or a panic leave a thread out of
    /// the next barrier, where the rest would wait for it forever.
    pub fn guarded<T>(&self, work: impl FnOnce() -> Result<T>) -> Option<T> {
        match catch_unwind(AssertUnwindSafe(work)) {
            Ok(Ok(value)) => Some(value),
            Ok(Err(error)) => {
                self.fail(error);
                None
            }
            Err(payload) => {
                self.fail(Error::Internal(panic_message(&*payload)));
                None
            }
        }
    }

    /// Wait at the gate for the verdict: whether to work at all.
    pub fn pass(&self) -> bool {
        self.gate.pass()
    }

    /// The first failure, if there was one.
    pub fn take_failure(&self) -> Option<Error> {
        self.failure
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take()
    }

    /// Start a thread in `scope` for each of `items`, named by `name`, each
    /// running `work` with its index and its item; `prepare` adjusts each
    /// builder (how a test makes one fail to start). A thread the system
    /// refuses is a failure, and then the gate tells the others to leave
    /// without working. Returns the handles and whether every thread started.
    pub fn spawn<'scope, 'env, I, T, W>(
        &'env self,
        scope: &'scope Scope<'scope, 'env>,
        items: &'env [I],
        name: impl Fn(usize, &I) -> String,
        prepare: impl Fn(usize, Builder) -> Builder,
        work: &'env W,
    ) -> (Vec<ScopedJoinHandle<'scope, T>>, bool)
    where
        I: Sync,
        T: Send + 'scope,
        W: Fn(usize, &I) -> T + Sync,
    {
        let opener = Opener(&self.gate);
        let mut handles = Vec::with_capacity(items.len());
        for (index, item) in items.iter().enumerate() {
            match prepare(index, Builder::new().name(name(index, item)))
                .spawn_scoped(scope, move || work(index, item))
            {
                Ok(handle) => handles.push(handle),
                Err(error) => self.fail(Error::no_thread(&error)),
            }
        }
        let all = handles.len() == items.len();
        self.gate.open(all);
        drop(opener);
        (handles, all)
    }

    /// Join every thread. One that died is a failure, not a thread with
    /// nothing in it: what it would have counted (`lost`) never adds up to
    /// a figure, because the failure ends the measurement.
    pub fn join<T>(&self, handles: Vec<ScopedJoinHandle<'_, T>>, lost: impl Fn() -> T) -> Vec<T> {
        handles
            .into_iter()
            .map(|handle| match handle.join() {
                Ok(done) => done,
                Err(payload) => {
                    self.fail(Error::Internal(panic_message(&*payload)));
                    lost()
                }
            })
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_first_failure_stands_and_stops_the_rest() {
        let crew = Crew::default();
        assert!(!crew.stopped());
        crew.fail(Error::Cancelled);
        crew.fail(Error::NoSizes);
        assert!(crew.stopped());
        assert_eq!(crew.take_failure(), Some(Error::Cancelled));
    }

    #[test]
    fn a_failure_survives_a_poisoned_lock() {
        let crew = Crew::default();
        let _ = std::thread::scope(|scope| {
            scope
                .spawn(|| {
                    let _held = crew.failure.lock();
                    panic!("poisons the lock");
                })
                .join()
        });
        assert!(crew.failure.is_poisoned());
        crew.fail(Error::NoSizes);
        assert_eq!(crew.take_failure(), Some(Error::NoSizes));
    }

    #[test]
    fn a_panic_outside_guarded_is_a_failure_not_nothing() {
        let crew = Crew::default();
        let work = |index: usize, _: &()| {
            assert!(crew.pass());
            if index == 1 {
                panic!("outside guarded");
            }
            index
        };
        let done = std::thread::scope(|scope| {
            let (handles, all) =
                crew.spawn(scope, &[(); 3], |i, _| format!("t{i}"), |_, b| b, &work);
            assert!(all);
            crew.join(handles, || usize::MAX)
        });
        assert_eq!(done, vec![0, usize::MAX, 2]);
        assert!(
            matches!(crew.take_failure(), Some(Error::Internal(why)) if why.contains("outside guarded"))
        );
    }

    #[test]
    fn a_thread_that_cannot_start_lets_the_others_go() {
        let crew = Crew::default();
        let work = |_: usize, _: &()| crew.pass();
        let passed = std::thread::scope(|scope| {
            let (handles, all) = crew.spawn(
                scope,
                &[(); 3],
                |i, _| format!("t{i}"),
                // No address space holds a stack of 4 EiB: the third fails.
                |index, builder| {
                    if index == 2 {
                        builder.stack_size(1 << 62)
                    } else {
                        builder
                    }
                },
                &work,
            );
            assert!(!all);
            crew.join(handles, || true)
        });
        assert_eq!(passed, vec![false, false]);
        assert!(matches!(crew.take_failure(), Some(Error::NoThread { .. })));
    }
}
