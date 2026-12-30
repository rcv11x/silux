//! Silux's own icon on its windows. With X11 a window carries it. With Wayland the desktop looks
//! for it in what is installed, and this may be opened from a folder with nothing installed: it is
//! given to the window with `xdg-toplevel-icon`, where the desktop knows of it, as KDE's does.
//! Where it doesn't, whoever has Silux installed sees it all the same, for its name.

use std::fs::File;
use std::io::Write;
use std::os::fd::AsFd;

use raw_window_handle::{HasDisplayHandle, RawDisplayHandle};
use rustix::fs::{memfd_create, MemfdFlags};
use wayland_client::backend::{Backend, ObjectId};
use wayland_client::globals::{registry_queue_init, GlobalListContents};
use wayland_client::protocol::{wl_buffer, wl_registry, wl_shm, wl_shm_pool};
use wayland_client::{delegate_noop, Connection, Dispatch, Proxy, QueueHandle};
use wayland_protocols::xdg::shell::client::xdg_toplevel::XdgToplevel;
use wayland_protocols::xdg::toplevel_icon::v1::client::{
    xdg_toplevel_icon_manager_v1::XdgToplevelIconManagerV1 as Manager,
    xdg_toplevel_icon_v1::XdgToplevelIconV1 as Icon,
};
use winit::platform::wayland::WindowExtWayland;
use winit::window::{Window, WindowAttributes};

use crate::ink::{round, rounded, At, Page};

/// How many points it has to a side.
const SIDE: usize = 128;
/// What Silux's own windows are called, for the desktop to know whose this is.
const NAME: &str = "silux";

/// It, with the numbers of `silux/ui/assets/silux.svg`, that is 96 to a side.
fn drawn() -> Page {
    let mut page = Page::new(SIDE, SIDE);
    let s = SIDE as f32 / 96.0;
    let tile = |down: f32| rounded([6.0 * s, down * s], [84.0 * s; 2], 20.0 * s);
    page.fill(&[tile(9.0)], [0.698, 0.353, 0.043, 1.0]);
    let (top, foot) = ([0.973, 0.682, 0.384], [0.886, 0.498, 0.133]);
    page.fill_by(&[tile(5.0)], |_, y| {
        let share = ((y / s - 5.0) / 84.0).clamp(0.0, 1.0);
        let [r, g, b] = [0, 1, 2].map(|k| top[k] + (foot[k] - top[k]) * share);
        [r, g, b, 1.0]
    });
    // Its way, that ends where its two rings begin, and its shade first.
    const WAY: [At; 10] = [
        [54.0, 28.0],
        [40.0, 28.0],
        [32.0, 36.0],
        [32.0, 40.0],
        [40.0, 48.0],
        [56.0, 48.0],
        [64.0, 56.0],
        [64.0, 60.0],
        [56.0, 68.0],
        [42.0, 68.0],
    ];
    for (down, ink) in [(2.0, [0.0, 0.0, 0.0, 0.28]), (0.0, [1.0; 4])] {
        let there = |[x, y]: At| {
            [
                (48.0 + 0.86 * (x - 48.0)) * s,
                (46.0 + 0.86 * (y + down - 48.0)) * s,
            ]
        };
        let way = WAY.map(there);
        page.stroke(&way, 8.0 * 0.86 * s, ink);
        for middle in [[64.0, 28.0], [32.0, 68.0]] {
            let ring = |far: f32| round(there(middle), far * 0.86 * s);
            // The other way round, it is a hole.
            let hole = ring(3.9).into_iter().rev().collect();
            page.fill(&[ring(9.0), hole], ink);
        }
    }
    page
}

/// What a window is asked for with, for it to be known as Silux's.
pub fn on(about: WindowAttributes) -> WindowAttributes {
    // Each of the two has its own way of saying the same.
    let about = winit::platform::wayland::WindowAttributesExtWayland::with_name(about, NAME, NAME);
    let about = winit::platform::x11::WindowAttributesExtX11::with_name(about, NAME, NAME);
    // X11 wants each colour by itself, without what covers in it.
    let alone = |[r, g, b, a]: &[u8; 4]| {
        let by = |c: u8| (u16::from(c) * 255 / u16::from(*a).max(1)).min(255) as u8;
        [by(*r), by(*g), by(*b), *a]
    };
    let page = drawn();
    let points = page.bytes().as_chunks::<4>().0.iter().flat_map(alone);
    let icon = winit::window::Icon::from_rgba(points.collect(), SIDE as u32, SIDE as u32);
    about.with_window_icon(icon.ok())
}

/// Nothing that is told back matters here.
struct Deaf;

impl Dispatch<wl_registry::WlRegistry, GlobalListContents> for Deaf {
    fn event(
        _: &mut Self,
        _: &wl_registry::WlRegistry,
        _: wl_registry::Event,
        _: &GlobalListContents,
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
    }
}
delegate_noop!(Deaf: ignore wl_shm::WlShm);
delegate_noop!(Deaf: ignore wl_shm_pool::WlShmPool);
delegate_noop!(Deaf: ignore wl_buffer::WlBuffer);
delegate_noop!(Deaf: ignore Manager);
delegate_noop!(Deaf: ignore Icon);

/// As Wayland's memory has them: blue first. What covers is already in each colour, as it wants.
fn as_wayland_has_them(points: &[u8]) -> Vec<u8> {
    let of = |[r, g, b, a]: &[u8; 4]| [*b, *g, *r, *a];
    points.as_chunks::<4>().0.iter().flat_map(of).collect()
}

/// Gives it to a window that is already there, where that is how it is done. An icon is no reason
/// for not opening: if it can't be, nothing happens.
pub fn give(window: &Window) {
    let _ = give_on_wayland(window);
}

fn give_on_wayland(window: &Window) -> Option<()> {
    let RawDisplayHandle::Wayland(display) = window.display_handle().ok()?.as_raw() else {
        return None;
    };
    let top = window.xdg_toplevel()?;
    // SAFETY: it is the window's own connection, that is there until the program ends.
    let backend = unsafe { Backend::from_foreign_display(display.display.as_ptr().cast()) };
    let connection = Connection::from_backend(backend);
    let (globals, mut queue) = registry_queue_init::<Deaf>(&connection).ok()?;
    let own = queue.handle();
    let manager: Option<Manager> = globals.bind(&own, 1..=1, ()).ok();
    let shared: Option<wl_shm::WlShm> = globals.bind(&own, 1..=1, ()).ok();
    if let (Some(manager), Some(shared)) = (manager, shared) {
        // SAFETY: the window is there for as long as this lasts, and with it what it is for
        // Wayland.
        let top = unsafe { ObjectId::from_ptr(XdgToplevel::interface(), top.as_ptr().cast()) };
        let top = XdgToplevel::from_id(&connection, top.ok()?).ok()?;
        let points = as_wayland_has_them(drawn().bytes());
        let mut file = File::from(memfd_create("silux-icon", MemfdFlags::CLOEXEC).ok()?);
        file.write_all(&points).ok()?;
        let (wide, format) = (SIDE as i32, wl_shm::Format::Argb8888);
        let pool = shared.create_pool(file.as_fd(), points.len() as i32, &own, ());
        let buffer = pool.create_buffer(0, wide, wide, wide * 4, format, &own, ());
        let icon = manager.create_icon(&own, ());
        icon.add_buffer(&buffer, 1);
        manager.set_icon(&top, Some(&icon));
        let _ = queue.roundtrip(&mut Deaf);
    }
    // The desktop may look at it whenever it wants: it is left there until the program ends.
    std::mem::forget((globals, queue));
    Some(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn there_is_an_icon_and_it_is_as_wayland_wants_it() {
        let page = drawn();
        let at = |x: f32, y: f32| {
            let s = SIDE as f32 / 96.0;
            page.point((x * s) as usize, (y * s) as usize)
        };
        // Nothing in its corner, orange by its edge, white along its way and orange again in the
        // hole of each of its rings.
        assert_eq!(at(0.5, 0.5), [0; 4]);
        let orange = |[r, g, b, a]: [u8; 4]| r > g && g > b && b < 120 && a == 255;
        assert!(orange(at(12.0, 48.0)) && orange(at(61.8, 28.8)) && orange(at(34.2, 63.2)));
        assert_eq!(at(48.0, 46.0), [255; 4]);
        assert_eq!(as_wayland_has_them(&[255, 128, 0, 128]), [0, 128, 255, 128]);
    }
}
