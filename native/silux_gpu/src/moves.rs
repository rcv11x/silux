//! What moves along a way worked out beforehand, the same in every round: the
//! lamp that swings, the loops of the tapes, a card in the air. `moves.py` works
//! the ways out; here it is only looked up where each thing is.

use ash::vk;
use glam::{Mat4, Quat, Vec3, Vec4};
use gpu_allocator::MemoryLocation;

use crate::ending::{s_follows, s_turns, Flight, HEART, STILL};
use crate::gpu::{Error, Gpu};
use crate::memory::{Buffer, Memory};
use crate::scene::{Moving, Scene, Shape, Shot};
use crate::screen::AHEAD;

/// How many numbers each track has in the file, and each of its poses: how it is
/// turned and how far it has gone.
pub const TRACK: usize = 8;
pub const POSE: usize = 7;

/// The way of one thing: round which of its points it turns, when it begins, how
/// many poses a second and which are its own. Before the first it is as in the
/// first, and after the last, as in the last; or it begins again.
#[derive(Clone, Copy)]
struct Track {
    pivot: Vec3,
    start: f32,
    rate: f32,
    first: usize,
    count: usize,
    again: bool,
}

#[derive(Default)]
pub struct Tracks {
    tracks: Vec<Track>,
    poses: Vec<[f32; POSE]>,
    /// After them, what flies by a sum of its own: water, sparks, glass.
    pub flights: Vec<Flight>,
}

impl Tracks {
    /// Out of the numbers of the file. Nothing, if a track asks for poses that
    /// aren't there.
    pub fn read(tracks: &[f32], poses: &[f32]) -> Option<Self> {
        let poses = poses.as_chunks::<POSE>().0.to_vec();
        let mut found = Vec::new();
        for v in tracks.as_chunks::<TRACK>().0 {
            let track = Track {
                pivot: Vec3::new(v[0], v[1], v[2]),
                start: v[3],
                rate: v[4],
                first: v[5] as usize,
                count: v[6] as usize,
                again: v[7] > 0.5,
            };
            if track.count == 0 || track.first + track.count > poses.len() {
                return None;
            }
            found.push(track);
        }
        Some(Self {
            tracks: found,
            poses,
            flights: Vec::new(),
        })
    }

    pub fn len(&self) -> usize {
        self.tracks.len() + self.flights.len()
    }

    /// Whether it is the one the S goes round with.
    fn is_the_s(&self, n: usize) -> bool {
        let track = self.tracks.get(n);
        track.is_some_and(|track| track.pivot.truncate().distance(HEART.truncate()) < 0.02)
    }

    /// How far the S turns to look at the door, from how it looks at whoever waits for it to
    /// break: that is how it is when the round begins, with nobody there yet.
    fn s_rests(&self) -> f32 {
        let Some(n) = (0..self.tracks.len()).find(|n| self.is_the_s(*n)) else {
            return 0.0;
        };
        let way = |moment| {
            let right = self.at(n, moment).x_axis;
            right.y.atan2(right.x)
        };
        way(0.0) - way(STILL)
    }

    fn flight(&self, n: usize) -> Option<&Flight> {
        self.flights.get(n.checked_sub(self.tracks.len())?)
    }

    /// Everywhere the `n`th thing is.
    pub fn every(&self, n: usize) -> impl Iterator<Item = Mat4> + '_ {
        let track = self.tracks.get(n);
        let moments = track.map_or(0, |track| track.count);
        (0..moments).map(move |k| {
            let when = track.map_or(0.0, |track| track.start + k as f32 / track.rate);
            self.at(n, when)
        })
    }

    /// The same, but only where the point it turns round gets to.
    pub fn middles(&self, n: usize) -> impl Iterator<Item = Vec3> + '_ {
        let track = self.tracks.get(n);
        let poses = track.map_or(0..0, |track| track.first..track.first + track.count);
        let pivot = track.map_or(Vec3::ZERO, |track| track.pivot);
        let poses = self.poses.get(poses).unwrap_or_default();
        let along = poses
            .iter()
            .map(move |p| pivot + Vec3::new(p[4], p[5], p[6]));
        along.chain(self.flight(n).into_iter().flat_map(Flight::middles))
    }

    /// Where the `n`th thing is, from where it was taken out of Blender.
    pub fn at(&self, n: usize, moment: f32) -> Mat4 {
        let Some(track) = self.tracks.get(n) else {
            let Some(flight) = self.flight(n) else {
                return Mat4::IDENTITY;
            };
            // A track, and never another flight.
            let on = flight.rides.filter(|on| *on < self.tracks.len());
            let with = on.map_or(Mat4::IDENTITY, |on| self.at(on, moment));
            return with * flight.at(moment);
        };
        let last = track.count as f32;
        let mut place = (moment - track.start) * track.rate;
        place = if track.again {
            place.rem_euclid(last)
        } else {
            place.clamp(0.0, last - 1.0)
        };
        let (one, share) = (place as usize % track.count, place.fract());
        let next = if track.again {
            (one + 1) % track.count
        } else {
            (one + 1).min(track.count - 1)
        };
        let pose = |k: usize| self.poses.get(track.first + k).copied().unwrap_or_default();
        let (a, b) = (pose(one), pose(next));
        let turn = |p: &[f32; POSE]| Quat::from_xyzw(p[0], p[1], p[2], p[3]);
        let moved = |p: &[f32; POSE]| Vec3::new(p[4], p[5], p[6]);
        let turned = turn(&a).lerp(turn(&b), share);
        Mat4::from_translation(track.pivot + moved(&a).lerp(moved(&b), share))
            * Mat4::from_quat(turned)
            * Mat4::from_translation(-track.pivot)
    }
}

/// Where everything that moves is and was: first what has a track, in their order,
/// and then what goes round, in the order of the shapes. By rows and without the
/// last one, it is what `standing.glsl` reads: a buffer to each picture ahead.
pub struct Moved {
    pub places: Vec<Buffer>,
    told: Vec<[Vec4; 3]>,
    is: Vec<Mat4>,
    /// How far the S had turned by itself in the picture before, if it did: see
    /// `ending::s_turns`.
    turned: Option<f32>,
}

fn rows(of: &Mat4) -> [Vec4; 3] {
    let by_rows = of.transpose();
    [by_rows.x_axis, by_rows.y_axis, by_rows.z_axis]
}

/// Out of how it was taken out of Blender, `stands` in `pack_museum.py`, and how it has moved
/// since: its middle, its right and its up, these two as long as its units.
fn amber_told([middle, right, _up]: [[f32; 3]; 3], is: &Mat4) -> [Vec4; 2] {
    let right = is.transform_vector3(Vec3::from(right));
    let middle = is.transform_point3(Vec3::from(middle));
    [
        middle.extend(right.length()),
        right.normalize_or_zero().extend(0.0),
    ]
}

impl Moved {
    pub fn new(gpu: &Gpu, memory: &mut Memory, scene: &Scene) -> Result<Self, Error> {
        let many = Self::everything(scene, [0.0; 3], None).count();
        let size = (many.max(1) * 2 * std::mem::size_of::<[Vec4; 3]>()) as u64;
        let usage = vk::BufferUsageFlags::STORAGE_BUFFER;
        let places = (0..AHEAD)
            .map(|_| memory.buffer(gpu, "what moves", size, usage, MemoryLocation::CpuToGpu))
            .collect::<Result<_, _>>()?;
        Ok(Self {
            places,
            told: Vec::with_capacity(many * 2),
            is: Vec::with_capacity(many),
            turned: None,
        })
    }

    /// Where each thing is and was. `moments`: when it was taken out of Blender,
    /// this one and that of the picture before; `turns`, how far the S has turned by
    /// itself in these two, if it does and isn't on its track.
    fn everything(
        scene: &Scene,
        [taken, now, was]: [f32; 3],
        turns: Option<[f32; 2]>,
    ) -> impl Iterator<Item = (Mat4, Mat4)> + '_ {
        let museum = scene.museum.as_ref();
        let along = museum.into_iter().flat_map(move |museum| {
            let tracks = &museum.tracks;
            (0..tracks.len()).map(move |n| {
                let Some(turns) = turns.filter(|_| tracks.is_the_s(n)) else {
                    return (tracks.at(n, now), tracks.at(n, was));
                };
                let [is, before] = turns.map(|turn| {
                    // From how it looked at whoever waited there, whatever the moment is.
                    let middle = Vec3::new(HEART.x, HEART.y, 0.0);
                    Mat4::from_translation(middle)
                        * Mat4::from_rotation_z(turn)
                        * Mat4::from_translation(-middle)
                        * tracks.at(n, STILL)
                });
                (is, before)
            })
        });
        let round = scene.shapes.iter().filter_map(move |shape| {
            let Some(Moving::Spin(spin, _)) = shape.moves else {
                return None;
            };
            Some((spin.turned(taken, now), spin.turned(taken, was)))
        });
        along.chain(round)
    }

    /// Works out where everything is for the picture of that turn.
    /// `view`: from where it is looked at, and by whom.
    pub fn tell(
        &mut self,
        turn: usize,
        scene: &Scene,
        moments: [f32; 3],
        view: &Shot,
    ) -> Result<(), Error> {
        self.told.clear();
        self.is.clear();
        let turns = if view.ends {
            Some(s_turns(view.at))
        } else {
            let museum = scene.museum.as_ref();
            let rests = museum.map_or(0.0, |museum| museum.tracks.s_rests());
            let follows = || s_follows(view.at, rests, self.turned, moments[1] - moments[2]);
            view.free.then(follows)
        };
        let before = std::mem::replace(&mut self.turned, turns);
        let turns = turns.map(|now| [now, before.unwrap_or(now)]);
        for (is, was) in Self::everything(scene, moments, turns) {
            self.told.extend([rows(&is), rows(&was)]);
            self.is.push(is);
        }
        let place = self.places.get_mut(turn).ok_or("no such turn")?;
        crate::memory::copy_in(place, bytemuck::cast_slice(&self.told))
    }

    /// Where a shape is, from where it was taken out of Blender, and which of the
    /// places is its own. Of a flock, only each of its pieces knows.
    pub fn of(&self, shape: &Shape) -> Option<(u32, Mat4)> {
        let slot = shape.moves?.slot()?;
        Some((slot as u32, self.is.get(slot).copied()?))
    }

    /// Whoever is looked at from now on wasn't there before: the S looks at them already.
    pub fn start_again(&mut self) {
        self.turned = None;
    }

    /// The S of amber glass nearest to there, as it is in this picture: its middle and how many
    /// of its units there are to a metre; and which way its right goes. Nought, if there is none.
    pub fn amber(&self, shapes: &[Shape], to: Vec3) -> [Vec4; 2] {
        let all = shapes.iter().filter(|shape| shape.amber());
        let all = all.map(|shape| {
            let is = self.of(shape).map_or(Mat4::IDENTITY, |(_, is)| is);
            amber_told(shape.told.turn, &is)
        });
        all.min_by(|one, other| {
            let far = |told: &[Vec4; 2]| told[0].truncate().distance_squared(to);
            far(one).total_cmp(&far(other))
        })
        .unwrap_or_default()
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        for place in self.places {
            memory.forget_buffer(gpu, place)?;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Two poses, a second apart: from where it is to a metre up, turned round.
    fn one(again: f32) -> Tracks {
        let track = [1.0, 0.0, 0.0, 10.0, 1.0, 0.0, 2.0, again];
        let turned = Quat::from_rotation_z(1.0);
        let poses = [
            [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            [turned.x, turned.y, turned.z, turned.w, 0.0, 0.0, 1.0],
        ];
        Tracks::read(&track, poses.as_flattened()).unwrap()
    }

    /// Each museum has its door on its own side: the S rests looking at that of its own.
    #[test]
    fn the_s_rests_as_its_round_begins() {
        let track = [HEART.x, HEART.y, 2.4, 0.0, 1.0 / STILL, 0.0, 2.0, 0.0];
        let turned = |angle: f32| {
            let way = Quat::from_rotation_z(angle);
            [way.x, way.y, way.z, way.w, 0.0, 0.0, 0.0]
        };
        for (begins, waits) in [(0.4, 1.1), (-0.9, 0.2)] {
            let poses = [turned(begins), turned(waits)];
            let tracks = Tracks::read(&track, poses.as_flattened()).unwrap();
            assert!((tracks.s_rests() - (begins - waits)).abs() < 1e-3);
        }
        assert_eq!(one(0.0).s_rests(), 0.0);
    }

    /// The S says where it is once it has turned, and its units stay as they were.
    #[test]
    fn the_s_is_told_as_it_stands() {
        let turn = [[2.0, 1.0, 2.4], [80.0, 0.0, 0.0], [0.0, 0.0, 80.0]];
        let still = amber_told(turn, &Mat4::IDENTITY);
        assert_eq!(still, [Vec4::new(2.0, 1.0, 2.4, 80.0), Vec4::X]);
        let quarter = Mat4::from_rotation_z(std::f32::consts::FRAC_PI_2);
        let [middle, right] = amber_told(turn, &quarter);
        assert!(middle.abs_diff_eq(Vec4::new(-1.0, 2.0, 2.4, 80.0), 1e-3));
        assert!(right.abs_diff_eq(Vec4::Y, 1e-5));
    }

    #[test]
    fn it_waits_at_both_ends_and_goes_between_them() {
        let tracks = one(0.0);
        let pivot = Vec3::X;
        let at = |moment| tracks.at(0, moment).transform_point3(pivot);
        assert!(at(0.0).distance(pivot) < 1e-6 && at(10.0).distance(pivot) < 1e-6);
        assert!((at(10.5).z - 0.5).abs() < 1e-6);
        assert!((at(11.0).z - 1.0).abs() < 1e-6 && (at(99.0).z - 1.0).abs() < 1e-6);
        // What isn't at the pivot goes round it too.
        let off = tracks.at(0, 11.0).transform_point3(Vec3::X * 2.0);
        assert!(off.distance(Vec3::new(1.0 + 1f32.cos(), 1f32.sin(), 1.0)) < 1e-5);
    }

    #[test]
    fn what_begins_again_gives_the_same_every_time() {
        let tracks = one(1.0);
        for moment in [10.0, 10.3, 11.7] {
            let (one, other) = (tracks.at(0, moment), tracks.at(0, moment + 6.0));
            assert!(one.abs_diff_eq(other, 1e-4));
        }
        // From the last it goes back to the first.
        let up = tracks.at(0, 11.5).transform_point3(Vec3::X).z;
        assert!((up - 0.5).abs() < 1e-5);
    }

    /// The moth goes with the lamp: what takes the lamp up takes it too, and as much.
    #[test]
    fn what_rides_goes_with_it() {
        use crate::ending::How;
        use crate::moth::Part;

        let mut tracks = one(0.0);
        let bulb = Vec3::new(1.0, 0.3, 0.0);
        let alone = Flight::new(bulb, How::Moth(Part::Body));
        tracks.flights = vec![alone, alone.riding(Some(0)), alone.riding(Some(9))];
        for moment in [3.0, 10.0, 10.5, 11.0, 40.0] {
            let with = tracks.at(0, moment) * tracks.at(1, moment);
            assert!(tracks.at(2, moment).abs_diff_eq(with, 1e-5));
            // With something that isn't there it stays where it is.
            assert_eq!(tracks.at(3, moment), tracks.at(1, moment));
        }
    }

    #[test]
    fn a_track_without_its_poses_is_no_track() {
        assert!(Tracks::read(&[0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 2.0, 0.0], &[0.0; POSE]).is_none());
        assert!(one(0.0).at(5, 3.0) == Mat4::IDENTITY);
    }
}
