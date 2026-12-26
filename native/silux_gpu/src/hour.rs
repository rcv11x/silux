//! What time it is where the computer is, for a result to say when it was made.

use std::ffi::{c_char, c_int, c_long};
use std::time::{SystemTime, UNIX_EPOCH};

/// The C library's own `struct tm`, as glibc and musl have it.
#[repr(C)]
struct Tm {
    sec: c_int,
    min: c_int,
    hour: c_int,
    mday: c_int,
    mon: c_int,
    year: c_int,
    wday: c_int,
    yday: c_int,
    isdst: c_int,
    gmtoff: c_long,
    zone: *const c_char,
}

extern "C" {
    fn tzset();
    fn localtime_r(time: *const i64, into: *mut Tm) -> *mut Tm;
}

/// A moment, as a clock on the wall there would say it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Hour {
    pub year: i32,
    pub month: i32,
    pub day: i32,
    pub hour: i32,
    pub minute: i32,
    pub second: i32,
    /// Minutes ahead of the one of Greenwich.
    pub ahead: i32,
}

impl Hour {
    pub fn now() -> Option<Self> {
        let since = SystemTime::now().duration_since(UNIX_EPOCH).ok()?;
        Self::of(i64::try_from(since.as_secs()).ok()?)
    }

    fn of(seconds: i64) -> Option<Self> {
        let mut found = Tm {
            sec: 0,
            min: 0,
            hour: 0,
            mday: 0,
            mon: 0,
            year: 0,
            wday: 0,
            yday: 0,
            isdst: 0,
            gmtoff: 0,
            zone: std::ptr::null(),
        };
        // SAFETY: both are the C library's, `time_t` has 64 bits wherever this engine
        // is built, and what they write is as big as what they are given.
        let made = unsafe {
            tzset();
            localtime_r(&seconds, &mut found)
        };
        (!made.is_null()).then(|| Self {
            year: found.year + 1900,
            month: found.mon + 1,
            day: found.mday,
            hour: found.hour,
            minute: found.min,
            second: found.sec,
            ahead: (found.gmtoff / 60) as i32,
        })
    }

    /// 23:41:07
    pub fn clock(&self) -> String {
        format!("{:02}:{:02}:{:02}", self.hour, self.minute, self.second)
    }

    /// 26-12-2026
    pub fn date(&self) -> String {
        format!("{:02}-{:02}-{}", self.day, self.month, self.year)
    }

    /// 2026-12-26T00:41:07+01:00, as every program reads it.
    pub fn told(&self) -> String {
        let (sign, ahead) = (if self.ahead < 0 { '-' } else { '+' }, self.ahead.abs());
        format!(
            "{}-{:02}-{:02}T{}{sign}{:02}:{:02}",
            self.year,
            self.month,
            self.day,
            self.clock(),
            ahead / 60,
            ahead % 60
        )
    }

    /// For the name of a file: 20261226-004107
    pub fn plain(&self) -> String {
        format!(
            "{}{:02}{:02}-{:02}{:02}{:02}",
            self.year, self.month, self.day, self.hour, self.minute, self.second
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_is_said_in_every_way() {
        let hour = Hour {
            year: 2026,
            month: 3,
            day: 7,
            hour: 1,
            minute: 5,
            second: 9,
            ahead: -210,
        };
        assert_eq!(hour.told(), "2026-03-07T01:05:09-03:30");
        assert_eq!(
            (hour.clock(), hour.date()),
            ("01:05:09".into(), "07-03-2026".into())
        );
        assert_eq!(hour.plain(), "20260307-010509");
    }

    /// Wherever it runs, a clock there and how far it is from Greenwich say the same
    /// moment.
    #[test]
    fn the_hour_is_the_computers() {
        let found = Hour::of(1_798_243_200).expect("the C library knows");
        let minutes = found.hour * 60 + found.minute - found.ahead;
        assert_eq!((minutes.rem_euclid(1440), found.second), (0, 0));
        assert_eq!(found.year, 2026);
    }
}
