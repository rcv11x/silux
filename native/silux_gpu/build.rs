//! Compiles the programs of the card. Only who builds the engine needs
//! `glslangValidator`: what comes out goes inside the program.

use std::path::Path;
use std::process::Command;

const SHADERS: [&str; 28] = [
    "glare.frag",
    "moon.vert",
    "sky.frag",
    "mist.frag",
    "relight.comp",
    "shade.vert",
    "shade.frag",
    "mica.frag",
    "halve.frag",
    "shadow.frag",
    "join.frag",
    "first.vert",
    "throw.vert",
    "throw.frag",
    "gather.frag",
    "near.vert",
    "near.frag",
    "silver.frag",
    "fill.frag",
    "air.frag",
    "settle.frag",
    "focus.frag",
    "case.vert",
    "case.frag",
    "glass.frag",
    "shadow.vert",
    "show.vert",
    "show.frag",
];

/// The same program with something defined: what it is called, which one it is
/// and what is defined.
const VARIANTS: [(&str, &str, &str); 3] = [
    ("pane.frag", "glass.frag", "-DONLY_FLAT"),
    ("turned.frag", "glass.frag", "-DTURNED"),
    ("turned_case.frag", "case.frag", "-DTURNED"),
];

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("cargo:rerun-if-changed=shaders");
    let out = std::env::var("OUT_DIR")?;
    let plain = SHADERS.iter().map(|name| (*name, *name, "-DPLAIN"));
    for (name, from, with) in plain.chain(VARIANTS) {
        let made = Command::new("glslangValidator")
            .args([
                "-V",
                "--target-env",
                "vulkan1.3",
                "--quiet",
                "-Ishaders",
                with,
                "-o",
            ])
            .arg(Path::new(&out).join(format!("{name}.spv")))
            .arg(Path::new("shaders").join(from))
            .output()
            .map_err(|_| "glslangValidator isn't here: it comes with glslang")?;
        if !made.status.success() {
            let said = String::from_utf8_lossy(&made.stdout);
            return Err(format!("{name} doesn't compile:\n{said}").into());
        }
    }
    Ok(())
}
