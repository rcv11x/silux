//! Where the results of the tests are kept: a file for Silux and a picture for whoever
//! made it, side by side.

use std::fs::File;
use std::io::BufWriter;
use std::path::{Path, PathBuf};

use crate::gpu::Error;
use crate::hour::Hour;

/// The folder each program has for its own things, and in it Silux's.
fn usual(data: Option<PathBuf>, home: Option<PathBuf>) -> Option<PathBuf> {
    let data = data.filter(|path| path.is_absolute());
    let data = data.or_else(|| Some(home?.join(".local/share")))?;
    Some(data.join("silux/gpu-tests"))
}

/// A test's two files, by its scene, its level and when it was made.
#[derive(Clone, Debug)]
pub struct Kept {
    pub report: PathBuf,
    pub picture: PathBuf,
}

impl Kept {
    /// In `folder` or, without it, in the usual one. The folder is made if it isn't
    /// there.
    pub fn new(
        folder: Option<&Path>,
        scene: &str,
        level: &str,
        when: Option<Hour>,
    ) -> Result<Self, Error> {
        let of = |name| std::env::var_os(name).map(PathBuf::from);
        let folder = match folder {
            Some(folder) => folder.to_owned(),
            None => usual(of("XDG_DATA_HOME"), of("HOME")).ok_or("there is no home folder")?,
        };
        std::fs::create_dir_all(&folder)?;
        let when = when.map_or("undated".into(), |hour| hour.plain());
        let name = format!("{scene}-{level}-{when}");
        Ok(Self {
            report: folder.join(format!("{name}.json")),
            picture: folder.join(format!("{name}.png")),
        })
    }

    /// The name of the picture, for the file to say it: not where it is.
    pub fn picture_name(&self) -> Option<&str> {
        self.picture.file_name()?.to_str()
    }

    /// Where the file is, without whose computer it is.
    pub fn said(&self) -> String {
        let home = std::env::var_os("HOME").map(PathBuf::from);
        let under = home.and_then(|home| Some(self.report.strip_prefix(home).ok()?.to_owned()));
        match under {
            Some(under) => format!("~/{}", under.display()),
            None => self.report.display().to_string(),
        }
    }
}

/// Four bytes to a point, as they are: red, green, blue and nothing.
pub fn picture(path: &Path, (wide, high): (u32, u32), points: &[u8]) -> Result<(), Error> {
    let mut png = png::Encoder::new(BufWriter::new(File::create(path)?), wide, high);
    png.set_color(png::ColorType::Rgba);
    png.set_depth(png::BitDepth::Eight);
    png.write_header()?.write_image_data(points)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_goes_where_each_program_keeps_its_things() {
        let path = |text: &str| Some(PathBuf::from(text));
        let found = usual(path("/data"), path("/home/me"));
        assert_eq!(found, path("/data/silux/gpu-tests"));
        let found = usual(path("not/whole"), path("/home/me"));
        assert_eq!(found, path("/home/me/.local/share/silux/gpu-tests"));
        assert_eq!(usual(None, None), None);
    }

    #[test]
    fn it_does_not_say_whose_home_it_is_in() {
        let kept = |folder: &str| Kept {
            report: PathBuf::from(folder).join("a.json"),
            picture: PathBuf::from(folder).join("a.png"),
        };
        let home = std::env::var("HOME").unwrap_or("/nowhere".into());
        assert_eq!(kept(&format!("{home}/there")).said(), "~/there/a.json");
        assert_eq!(kept("/there").said(), "/there/a.json");
        assert_eq!(kept("/there").picture_name(), Some("a.png"));
    }
}
