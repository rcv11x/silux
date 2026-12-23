//! Compiles the programs of the card. Only who builds the engine needs
//! `glslangValidator`: what comes out goes inside the program.

use std::path::Path;
use std::process::Command;

const SHADERS: [&str; 24] = [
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

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("cargo:rerun-if-changed=shaders");
    let out = std::env::var("OUT_DIR")?;
    for name in SHADERS {
        let made = Command::new("glslangValidator")
            .args([
                "-V",
                "--target-env",
                "vulkan1.3",
                "--quiet",
                "-Ishaders",
                "-o",
            ])
            .arg(Path::new(&out).join(format!("{name}.spv")))
            .arg(Path::new("shaders").join(name))
            .output()
            .map_err(|_| "glslangValidator isn't here: it comes with glslang")?;
        if !made.status.success() {
            let said = String::from_utf8_lossy(&made.stdout);
            return Err(format!("{name} doesn't compile:\n{said}").into());
        }
    }
    Ok(())
}
