//! Compiles the programs of the card. Only who builds the engine needs
//! `glslangValidator`: what comes out goes inside the program.

use std::path::Path;
use std::process::Command;

const SHADERS: [&str; 38] = [
    "glints.frag",
    "kept.frag",
    "skin.comp",
    "guard.vert",
    "guard.frag",
    "moves.vert",
    "moves.frag",
    "lamp.vert",
    "mote.vert",
    "mote.frag",
    "smear.frag",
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
    "shadow.vert",
    "show.vert",
    "show.frag",
];

/// The same program with something defined: what it is called, which one it is
/// and what is defined.
const VARIANTS: [(&str, &str, &str); 24] = [
    ("round_him.comp", "round_him.comp", "-DRAYS"),
    ("blurred.comp", "blurred.comp", "-DRAYS"),
    ("calm.comp", "calm.comp", "-DRAYS"),
    ("seek.frag", "seek.frag", "-DRAYS"),
    ("amber.frag", "case.frag", "-DONLY_THE_S"),
    ("blown.frag", "glass.frag", "-DBLOWN"),
    ("flat.frag", "glass.frag", "-DFLAT"),
    ("pane.frag", "glass.frag", "-DONLY_FLAT"),
    ("turned.frag", "glass.frag", "-DTURNED"),
    ("turned_case.frag", "case.frag", "-DTURNED"),
    // The same, tracing rays: only for a card that does. The glass goes over what
    // the rays have still to finish, or over the finished picture.
    ("traced_case.frag", "case.frag", "-DRAYS"),
    ("traced_amber.frag", "case.frag", "-DRAYS -DONLY_THE_S"),
    ("traced_blown.frag", "glass.frag", "-DRAYS -DOVER_RAYS -DBLOWN"),
    ("traced_flat.frag", "glass.frag", "-DRAYS -DOVER_RAYS -DFLAT"),
    // What is in focus goes over the finished picture, and looks at it through the glass.
    ("sharp.frag", "glass.frag", "-DBLOWN -DIN_FOCUS"),
    ("traced_sharp.frag", "glass.frag", "-DRAYS -DBLOWN -DIN_FOCUS"),
    ("traced_pane.frag", "glass.frag", "-DRAYS -DONLY_FLAT -DGLINTS"),
    ("film.frag", "glass.frag", "-DONLY_FLAT -DFILM"),
    ("traced_mica.frag", "mica.frag", "-DOVER_RAYS"),
    ("traced_join.frag", "join.frag", "-DRAYS"),
    ("traced_settle.frag", "settle.frag", "-DRAYS"),
    ("cast.frag", "cast.frag", "-DRAYS"),
    ("steady.frag", "steady.frag", "-DRAYS"),
    ("clean.frag", "clean.frag", "-DRAYS"),
];

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("cargo:rerun-if-changed=shaders");
    let out = std::env::var("OUT_DIR")?;
    let plain = SHADERS.iter().map(|name| (*name, *name, "-DPLAIN"));
    for (name, from, with) in plain.chain(VARIANTS) {
        let made = Command::new("glslangValidator")
            .args(["-V", "--target-env", "vulkan1.3", "--quiet", "-Ishaders"])
            .args(with.split(' '))
            .arg("-o")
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
