//! A sum of `src/`, compiled into the module as `SOURCE`: the suite checks
//! that the module it loads was built from the tree it runs
//! (`tests/test_native_module_is_the_branchs.py`, which makes the same sum).
//!
//! FNV-1a, 64 bits, over each file's path from `src/` (with «/») and its
//! contents, in the paths' order, each followed by a zero byte. Not a
//! cryptographic sum: it tells one tree from another, nothing more.

use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};

const FNV_OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
const FNV_PRIME: u64 = 0x0000_0100_0000_01b3;

fn files(dir: &Path, out: &mut Vec<PathBuf>) -> Result<(), Box<dyn Error>> {
    for entry in fs::read_dir(dir)? {
        let path = entry?.path();
        if path.is_dir() {
            files(&path, out)?;
        } else if path.is_file() {
            out.push(path);
        }
    }
    Ok(())
}

fn add(sum: &mut u64, bytes: &[u8]) {
    for byte in bytes {
        *sum = (*sum ^ u64::from(*byte)).wrapping_mul(FNV_PRIME);
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let src = Path::new("src");
    println!("cargo:rerun-if-changed=src");
    let mut found = Vec::new();
    files(src, &mut found)?;
    let mut named = found
        .into_iter()
        .map(|path| {
            let relative =
                path.strip_prefix(src)?
                    .components()
                    .fold(String::new(), |mut name, part| {
                        if !name.is_empty() {
                            name.push('/');
                        }
                        name.push_str(&part.as_os_str().to_string_lossy());
                        name
                    });
            Ok((relative, path))
        })
        .collect::<Result<Vec<(String, PathBuf)>, Box<dyn Error>>>()?;
    named.sort();
    let mut sum = FNV_OFFSET;
    for (relative, path) in named {
        add(&mut sum, relative.as_bytes());
        add(&mut sum, &[0]);
        add(&mut sum, &fs::read(path)?);
        add(&mut sum, &[0]);
    }
    println!("cargo:rustc-env=SILUX_BENCH_SOURCE={sum:016x}");
    Ok(())
}
