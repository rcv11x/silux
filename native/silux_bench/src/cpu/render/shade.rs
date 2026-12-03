//! What a surface does with a path: the light it adds and the ray it sends
//! the path on with.
//!
//! At a matte surface the path asks a light directly: it picks a point on
//! one and sends a ray to see whether anything is in the way. Waiting to
//! run into a light by chance gives the same picture, with far more noise.
//! So a light a path runs into only counts when it comes straight from the
//! camera, a mirror or glass, which can't ask.
//!
//! A rough metal and a coated surface are in between: asking finds a small
//! light and running into it finds a sharp reflection of a large one. They
//! do both, and each way counts for the more the likelier it was to find
//! that light (Veach's power heuristic).

use super::math::{fade, floor_i32, sin_cos_turns, smaller, unit_f32, vec3, Vec3};
use super::scene::{Material, Scene};
use super::trace::{Path, MAX_BOUNCES, NO_HIT};
use crate::common::rng::Rng;

/// From this bounce on, a path that carries little light may end.
const ROULETTE_FROM: u32 = 3;
/// A ray towards a light stops this much short of it, as a part of the way:
/// the light is in the tree too, and mustn't be in its own way.
const SHORT_OF_THE_LIGHT: f32 = 1e-4;
const INVERSE_PI: f32 = std::f32::consts::FRAC_1_PI;

/// What `shade` decided, besides what it changed in the path.
pub(super) struct Shaded {
    /// The path goes on, with the ray now set in it.
    pub goes_on: bool,
    /// A ray to send first, towards a light.
    pub shadow: Option<Shadow>,
}

pub(super) struct Shadow {
    pub direction: Vec3,
    /// How far along the ray something has to be to be in the way.
    pub limit: f32,
    /// The light the path gets if nothing is.
    pub light: Vec3,
}

const OVER: Shaded = Shaded {
    goes_on: false,
    shadow: None,
};

#[inline(always)]
fn sky(scene: &Scene, direction: Vec3) -> Vec3 {
    let up = 0.5 * (direction.y + 1.0);
    (vec3(0.75, 0.78, 0.82) * (1.0 - up) + vec3(0.25, 0.42, 0.78) * up) * scene.sky
}

#[inline(always)]
fn mirrored(direction: Vec3, normal: Vec3) -> Vec3 {
    direction - normal * (2.0 * direction.dot(normal))
}

/// A direction around `normal`, more likely the closer to it: what a matte
/// surface does with light.
#[inline(always)]
fn scattered(normal: Vec3, rng: &mut Rng) -> Vec3 {
    let (out, around) = (unit_f32(rng.next_u64()), unit_f32(rng.next_u64()));
    let (sin, cos) = sin_cos_turns(around);
    let spread = out.sqrt();
    // Two directions square to the normal and to each other, without a
    // branch on which axis the normal is close to (Duff and others, 2017).
    let sign = if normal.z < 0.0 { -1.0 } else { 1.0 };
    let a = -1.0 / (sign + normal.z);
    let b = normal.x * normal.y * a;
    let first = vec3(
        1.0 + sign * normal.x * normal.x * a,
        sign * b,
        -sign * normal.x,
    );
    let second = vec3(b, sign + normal.y * normal.y * a, -normal.y);
    (first * (spread * cos) + second * (spread * sin) + normal * (1.0 - out).sqrt()).normalized()
}

/// How much of the light glass reflects at this angle (Schlick).
#[inline(always)]
fn reflectance(cos: f32, index: f32) -> f32 {
    let head_on = (1.0 - index) / (1.0 + index);
    let head_on = head_on * head_on;
    let away = 1.0 - cos;
    head_on + (1.0 - head_on) * away * away * away * away * away
}

/// A point on one of the scene's lights, seen from `point`, whatever is
/// there: the ray to it, what it gives off, and the solid angle that one
/// point stands for, which is one over how likely it was. Three random
/// numbers, used or not.
struct Lit {
    direction: Vec3,
    limit: f32,
    emission: Vec3,
    solid: f32,
}

#[inline(always)]
fn a_light(scene: &Scene, point: Vec3, rng: &mut Rng) -> Option<Lit> {
    let (which, along, across) = (
        unit_f32(rng.next_u64()),
        unit_f32(rng.next_u64()),
        unit_f32(rng.next_u64()),
    );
    let count = scene.emitters.len();
    let emitter = scene
        .emitters
        .get(((which * count as f32) as usize).min(count.wrapping_sub(1)))?;
    let spread = along.sqrt();
    let on_light =
        emitter.corner + emitter.edge1 * (1.0 - spread) + emitter.edge2 * (across * spread);
    let to_light = on_light - point;
    let distance2 = to_light.dot(to_light);
    let distance = distance2.sqrt();
    let direction = to_light * (1.0 / distance);
    let leaving = -direction.dot(emitter.normal);
    (leaving > 0.0).then(|| Lit {
        direction,
        limit: distance * (1.0 - SHORT_OF_THE_LIGHT),
        emission: emitter.emission,
        solid: leaving * emitter.area * count as f32 / distance2,
    })
}

/// Two directions square to `normal` and to each other (Duff and others).
#[inline(always)]
fn frame(normal: Vec3) -> (Vec3, Vec3) {
    let sign = if normal.z < 0.0 { -1.0 } else { 1.0 };
    let a = -1.0 / (sign + normal.z);
    let b = normal.x * normal.y * a;
    (
        vec3(
            1.0 + sign * normal.x * normal.x * a,
            sign * b,
            -sign * normal.x,
        ),
        vec3(b, sign + normal.y * normal.y * a, -normal.y),
    )
}

/// How much of a facet's light goes on in a direction whose third part is
/// `up`, not hidden by its neighbours (Smith, for the facets below).
#[inline(always)]
fn unhidden(up: f32, rough2: f32) -> f32 {
    2.0 * up / (up + (rough2 + (1.0 - rough2) * up * up).sqrt())
}

/// The normal of one of a rough surface's facets, picked among those that
/// `out` sees (Heitz, 2018). Everything here is in the surface's own
/// frame, with its normal third.
#[inline(always)]
fn facet(out: Vec3, rough: f32, first: f32, second: f32) -> Vec3 {
    let stretched = vec3(rough * out.x, rough * out.y, out.z).normalized();
    let flat = stretched.x * stretched.x + stretched.y * stretched.y;
    let aside = if flat > 0.0 {
        vec3(-stretched.y, stretched.x, 0.0) * (1.0 / flat.sqrt())
    } else {
        vec3(1.0, 0.0, 0.0)
    };
    let above = stretched.cross(aside);
    let (sin, cos) = sin_cos_turns(second);
    let spread = first.sqrt();
    let across = spread * cos;
    let share = 0.5 * (1.0 + stretched.z);
    let along = (1.0 - share) * (1.0 - across * across).sqrt() + share * (spread * sin);
    let rest = 1.0 - across * across - along * along;
    let rest = if rest > 0.0 { rest.sqrt() } else { 0.0 };
    let seen = aside * across + above * along + stretched * rest;
    let up = if seen.z > 0.0 { seen.z } else { 0.0 };
    vec3(rough * seen.x, rough * seen.y, up).normalized()
}

/// A rough metal, or a matte colour under a clear coat, as one direction
/// sees it. Everything is in the surface's own frame, its normal third.
struct Rough {
    /// Towards where the path came from.
    out: Vec3,
    rough: f32,
    rough2: f32,
    /// What it mirrors head on: the metal's colour, or the little a clear
    /// coat does.
    head_on: Vec3,
    /// Under the coat, what it didn't mirror, for a unit of cosine; a bare
    /// metal has nothing under it.
    matte: Vec3,
    /// How often the next direction is taken from the mirroring part.
    from_mirror: f32,
}

/// What a clear coat mirrors head on.
const COAT: f32 = 0.04;

#[inline(always)]
fn glance(cos: f32) -> f32 {
    let away = 1.0 - cos;
    away * away * away * away * away
}

impl Rough {
    #[inline(always)]
    fn seen_from(out: Vec3, colour: Vec3, roughness: f32, coated: bool) -> Rough {
        // A perfect mirror would divide by zero, and past one it is as
        // rough as it gets.
        let rough = smaller(if roughness > 0.02 { roughness } else { 0.02 }, 1.0);
        let coat = COAT + (1.0 - COAT) * glance(out.z);
        Rough {
            out,
            rough,
            rough2: rough * rough,
            head_on: if coated { Vec3::splat(COAT) } else { colour },
            matte: if coated {
                colour * ((1.0 - coat) * INVERSE_PI)
            } else {
                Vec3::ZERO
            },
            from_mirror: if coated { 0.25 + 0.5 * coat } else { 1.0 },
        }
    }

    /// What the surface sends towards `out` of light from `to`, with the
    /// cosine in, and how likely `to` is to be the direction `next` takes,
    /// per unit of solid angle.
    #[inline(always)]
    fn towards(&self, to: Vec3) -> (Vec3, f32) {
        let half = (self.out + to).normalized();
        let spread = half.z * half.z * (self.rough2 - 1.0) + 1.0;
        let facets = self.rough2 * INVERSE_PI / (spread * spread);
        let mirrored =
            self.head_on + (Vec3::splat(1.0) - self.head_on) * glance(self.out.dot(half));
        let seen = facets * unhidden(self.out.z, self.rough2) / (4.0 * self.out.z);
        let value = mirrored * (seen * unhidden(to.z, self.rough2)) + self.matte * to.z;
        let likelihood = self.from_mirror * seen + (1.0 - self.from_mirror) * to.z * INVERSE_PI;
        (value, likelihood)
    }

    /// The path's next direction, from three random numbers: off one of
    /// the facets `out` sees, or anywhere above the matte colour.
    #[inline(always)]
    fn next(&self, which: f32, first: f32, second: f32) -> Vec3 {
        if which < self.from_mirror {
            let half = facet(self.out, self.rough, first, second);
            half * (2.0 * self.out.dot(half)) - self.out
        } else {
            let (sin, cos) = sin_cos_turns(second);
            let spread = first.sqrt();
            vec3(spread * cos, spread * sin, (1.0 - first).sqrt())
        }
    }
}

/// A rough metal or a coated surface: the light it asks for, and the
/// path's next direction. `false` if the path ends here.
#[inline(always)]
fn rough(
    scene: &Scene,
    path: &mut Path,
    point: Vec3,
    normal: Vec3,
    colour: Vec3,
    roughness: f32,
    coated: bool,
) -> (bool, Option<Shadow>) {
    let (aside, above) = frame(normal);
    let inside = |v: Vec3| vec3(v.dot(aside), v.dot(above), v.dot(normal));
    let out = inside(-path.direction);
    if out.z <= 0.0 {
        return (false, None);
    }
    let surface = Rough::seen_from(out, colour, roughness, coated);

    let mut shadow = None;
    if scene.direct {
        if let Some(lit) = a_light(scene, point, &mut path.rng) {
            let to = inside(lit.direction);
            if to.z > 0.0 {
                let (value, likelihood) = surface.towards(to);
                // The light's own likelihood is one over `solid`.
                let both = likelihood * lit.solid;
                let share = 1.0 / (1.0 + both * both);
                shadow = Some(Shadow {
                    direction: lit.direction,
                    limit: lit.limit,
                    light: path.carried * lit.emission * value * (lit.solid * share),
                });
            }
        }
    }

    let rng = &mut path.rng;
    let (which, first, second) = (
        unit_f32(rng.next_u64()),
        unit_f32(rng.next_u64()),
        unit_f32(rng.next_u64()),
    );
    let to = surface.next(which, first, second);
    if to.z <= 0.0 {
        return (false, shadow);
    }
    let (value, likelihood) = surface.towards(to);
    path.carried = path.carried * value * (1.0 / likelihood);
    path.direction = (aside * to.x + above * to.y + normal * to.z).normalized();
    path.sharp = false;
    path.likelihood = likelihood;
    (true, shadow)
}

/// A point on one of the scene's lights, as seen from a matte surface at
/// `point`: the ray to it, and the light that arrives from it per unit of
/// what the surface reflects. Three random numbers, used or not, so the
/// path draws the same ones whatever it finds.
#[inline(always)]
fn towards_a_light(scene: &Scene, point: Vec3, normal: Vec3, rng: &mut Rng) -> Option<Shadow> {
    let (which, along, across) = (
        unit_f32(rng.next_u64()),
        unit_f32(rng.next_u64()),
        unit_f32(rng.next_u64()),
    );
    let count = scene.emitters.len();
    let emitter = scene
        .emitters
        .get(((which * count as f32) as usize).min(count.wrapping_sub(1)))?;
    // Evenly over the triangle: the square root keeps the corner from
    // getting more than its share.
    let spread = along.sqrt();
    let on_light =
        emitter.corner + emitter.edge1 * (1.0 - spread) + emitter.edge2 * (across * spread);
    let to_light = on_light - point;
    let distance2 = to_light.dot(to_light);
    let distance = distance2.sqrt();
    let direction = to_light * (1.0 / distance);
    // The light has one bright side, and the surface one side it is lit on.
    let (leaving, arriving) = (-direction.dot(emitter.normal), direction.dot(normal));
    if leaving > 0.0 && arriving > 0.0 {
        // One point stands for the whole light, and one light for all.
        let solid = leaving * emitter.area * count as f32 / distance2;
        Some(Shadow {
            direction,
            limit: distance * (1.0 - SHORT_OF_THE_LIGHT),
            light: emitter.emission * (solid * arriving * INVERSE_PI),
        })
    } else {
        None
    }
}

/// What the path's ray found, and what the path does about it.
#[inline(always)]
pub(super) fn shade(scene: &Scene, path: &mut Path) -> Shaded {
    let hit = path.hit();
    let direction = path.direction;
    if hit.prim == NO_HIT {
        path.light = path.light + path.carried * sky(scene, direction);
        return OVER;
    }
    let point = path.origin + direction * hit.t;
    let Some((outward, material)) = scene.surface(hit.prim, point) else {
        return OVER;
    };
    let outside = outward.dot(direction) < 0.0;
    let normal = if outside { outward } else { -outward };
    let mut shadow = None;
    let matte = |albedo: Vec3, path: &mut Path| {
        let shadow = if scene.direct {
            towards_a_light(scene, point, normal, &mut path.rng).map(|shadow| Shadow {
                light: path.carried * albedo * shadow.light,
                ..shadow
            })
        } else {
            None
        };
        path.carried = path.carried * albedo;
        path.direction = scattered(normal, &mut path.rng);
        path.sharp = false;
        path.likelihood = 0.0;
        shadow
    };
    match material {
        Material::Light { emission } => {
            // Its bright side only, and not twice: a matte surface already
            // asked for it.
            if outside && (path.sharp || !scene.direct) {
                path.light = path.light + path.carried * emission;
            } else if outside && path.likelihood > 0.0 {
                // The last surface asked for this light too: this way of
                // finding it has its share.
                if let Some(area) = scene.light_area(hit.prim) {
                    let facing = -direction.dot(outward);
                    let asking = hit.t * hit.t / (facing * area * scene.emitters.len() as f32);
                    let (this, other) = (path.likelihood * path.likelihood, asking * asking);
                    path.light = path.light + path.carried * emission * (this / (this + other));
                }
            }
            return OVER;
        }
        Material::Diffuse { albedo } => shadow = matte(albedo, path),
        Material::Checker { dark, pale } => {
            let square = floor_i32(point.x * 0.5).wrapping_add(floor_i32(point.z * 0.5));
            shadow = matte(if square & 1 == 0 { dark } else { pale }, path);
        }
        Material::Metal { albedo, fuzz } => {
            let bounced = (mirrored(direction, normal) + scattered(normal, &mut path.rng) * fuzz)
                .normalized();
            if bounced.dot(normal) <= 0.0 {
                return OVER;
            }
            path.carried = path.carried * albedo;
            path.direction = bounced;
            path.sharp = true;
        }
        Material::Metallic { colour, roughness } | Material::Coated { colour, roughness } => {
            let coated = matches!(material, Material::Coated { .. });
            let (goes_on, asked) = rough(scene, path, point, normal, colour, roughness, coated);
            if !goes_on {
                return Shaded {
                    goes_on: false,
                    shadow: asked,
                };
            }
            shadow = asked;
        }
        Material::Crystal { index, absorb } => {
            // What the ray crossed to get here from inside was glass.
            if !outside {
                let left = vec3(
                    fade(absorb.x * hit.t),
                    fade(absorb.y * hit.t),
                    fade(absorb.z * hit.t),
                );
                path.carried = path.carried * left;
            }
            let ratio = if outside { 1.0 / index } else { index };
            let cos_in = -direction.dot(normal);
            let sin2_out = ratio * ratio * (1.0 - cos_in * cos_in);
            let cos_out = if sin2_out < 1.0 {
                Some((1.0 - sin2_out).sqrt())
            } else {
                None
            };
            let rng = &mut path.rng;
            let through = cos_out.filter(|&cos_out| {
                let cos = if outside { cos_in } else { cos_out };
                unit_f32(rng.next_u64()) >= reflectance(cos, index)
            });
            path.direction = match through {
                Some(cos_out) => {
                    (direction * ratio + normal * (ratio * cos_in - cos_out)).normalized()
                }
                None => mirrored(direction, normal),
            };
            path.sharp = true;
        }
        Material::Glass { index, tint } => {
            let ratio = if outside { 1.0 / index } else { index };
            let cos_in = -direction.dot(normal);
            let sin2_out = ratio * ratio * (1.0 - cos_in * cos_in);
            // Past the critical angle everything reflects.
            let cos_out = if sin2_out < 1.0 {
                Some((1.0 - sin2_out).sqrt())
            } else {
                None
            };
            let rng = &mut path.rng;
            let through = cos_out.filter(|&cos_out| {
                // Schlick's curve is for the angle on the thin side.
                let cos = if outside { cos_in } else { cos_out };
                unit_f32(rng.next_u64()) >= reflectance(cos, index)
            });
            match through {
                Some(cos_out) => {
                    path.direction =
                        (direction * ratio + normal * (ratio * cos_in - cos_out)).normalized();
                    path.carried = path.carried * tint;
                }
                None => path.direction = mirrored(direction, normal),
            }
            path.sharp = true;
        }
    }
    path.origin = point;
    let mut goes_on = true;
    if path.bounce >= ROULETTE_FROM {
        let keep = smaller(path.carried.max_component(), 0.95);
        if unit_f32(path.rng.next_u64()) >= keep {
            goes_on = false;
        }
        path.carried = path.carried * (1.0 / keep);
    }
    path.bounce += 1;
    Shaded {
        goes_on: goes_on && path.bounce < MAX_BOUNCES,
        shadow,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cpu::render::scene::{prototype, Emitter};
    use std::f32::consts::FRAC_1_SQRT_2;

    /// A small light a long way off, so that any point on it is as good as
    /// another: what arrives is what the inverse square law says.
    #[test]
    fn a_point_gets_from_a_light_what_the_inverse_square_law_says() {
        let mut scene = prototype(0).unwrap();
        // Facing down, 0.02 on a side, at a height of 10 and 10 to one side.
        let emitter = Emitter {
            corner: vec3(10.0, 10.0, 0.0),
            edge1: vec3(0.02, 0.0, 0.0),
            edge2: vec3(0.0, 0.0, 0.02),
            normal: vec3(0.0, -1.0, 0.0),
            emission: vec3(1000.0, 500.0, 250.0),
            triangle: 0,
            area: 0.0002,
        };
        // Two lights the same: either stands for both.
        scene.emitters = vec![emitter; 2];
        let up = vec3(0.0, 1.0, 0.0);
        let mut rng = Rng::new(5);
        for _ in 0..50 {
            let shadow = towards_a_light(&scene, Vec3::ZERO, up, &mut rng).unwrap();
            // At 45 degrees both ways: cosines of 0.7071, over 200 of
            // distance squared, twice the area, over pi.
            let expected = 1000.0 * 0.5 * 0.0004 / 200.0 / std::f32::consts::PI;
            assert!(
                (shadow.light.x / expected - 1.0).abs() < 0.01,
                "{}",
                shadow.light.x
            );
            assert!((shadow.light.y / shadow.light.x - 0.5).abs() < 1e-6);
            assert!((shadow.direction - vec3(FRAC_1_SQRT_2, FRAC_1_SQRT_2, 0.0)).length() < 0.01);
            // Just short of the light, whose far corner is at 14.1563: it
            // is in the tree too.
            assert!(
                shadow.limit < 14.157 && shadow.limit > 14.13,
                "{}",
                shadow.limit
            );
        }
        // Nothing for a surface that faces away, nor from behind the light.
        assert!(towards_a_light(&scene, Vec3::ZERO, -up, &mut rng).is_none());
        let above = vec3(0.0, 20.0, 0.0);
        assert!(towards_a_light(&scene, above, -up, &mut rng).is_none());
        // And the same three numbers drawn, with a light or without.
        let (mut with, mut without) = (Rng::new(9), Rng::new(9));
        towards_a_light(&scene, Vec3::ZERO, up, &mut with);
        scene.emitters.clear();
        assert!(towards_a_light(&scene, Vec3::ZERO, up, &mut without).is_none());
        assert_eq!(with.next_u64(), without.next_u64());
    }

    #[test]
    fn a_point_on_a_light_is_as_likely_as_any_other() {
        let mut scene = prototype(0).unwrap();
        // A right triangle of legs 4 and 2, lying a long way above.
        scene.emitters = vec![Emitter {
            corner: vec3(0.0, 1000.0, 0.0),
            edge1: vec3(4.0, 0.0, 0.0),
            edge2: vec3(0.0, 0.0, 2.0),
            normal: vec3(0.0, -1.0, 0.0),
            emission: Vec3::splat(1.0),
            triangle: 0,
            area: 4.0,
        }];
        let mut rng = Rng::new(3);
        let mut mean = Vec3::ZERO;
        let count = 20_000;
        for _ in 0..count {
            let shadow =
                towards_a_light(&scene, Vec3::ZERO, vec3(0.0, 1.0, 0.0), &mut rng).unwrap();
            // Back to the point on the light, which is at a height of 1000.
            let on_light = shadow.direction * (1000.0 / shadow.direction.y);
            assert!(on_light.x >= -1e-3 && on_light.z >= -1e-3);
            assert!(on_light.x / 4.0 + on_light.z / 2.0 <= 1.001);
            mean = mean + on_light * (1.0 / count as f32);
        }
        // Evenly spread, they average at the triangle's centre.
        assert!((mean.x - 4.0 / 3.0).abs() < 0.03, "{mean:?}");
        assert!((mean.z - 2.0 / 3.0).abs() < 0.015, "{mean:?}");
    }

    #[test]
    fn a_scattered_direction_is_a_unit_on_the_normals_side() {
        let mut rng = Rng::new(8);
        for normal in [
            vec3(0.0, 0.0, 1.0),
            vec3(0.0, 0.0, -1.0),
            vec3(0.0, 1.0, 0.0),
            vec3(0.6, -0.8, 0.0),
            vec3(-0.48, 0.6, -0.64),
        ] {
            let mut mean = Vec3::ZERO;
            for _ in 0..2000 {
                let direction = scattered(normal, &mut rng);
                assert!((direction.length() - 1.0).abs() < 1e-5);
                assert!(direction.dot(normal) >= 0.0);
                mean = mean + direction * (1.0 / 2000.0);
            }
            // Weighted by the cosine, the mean is two thirds of the normal.
            assert!((mean - normal * (2.0 / 3.0)).length() < 0.05, "{mean:?}");
        }
    }

    /// Directions spread evenly over the half of the sphere above a
    /// surface, each standing for the same solid angle.
    fn above(count: u32, seed: u64) -> impl Iterator<Item = Vec3> {
        let mut rng = Rng::new(seed);
        (0..count).map(move |_| {
            let (height, around) = (unit_f32(rng.next_u64()), unit_f32(rng.next_u64()));
            let (sin, cos) = sin_cos_turns(around);
            let flat = (1.0 - height * height).sqrt();
            vec3(flat * cos, flat * sin, height)
        })
    }

    /// Rough surfaces of both kinds, seen from head on to a glance.
    fn rough_surfaces() -> Vec<(Rough, &'static str)> {
        let mut surfaces = Vec::new();
        for out in [
            vec3(0.0, 0.0, 1.0),
            vec3(0.6, 0.0, 0.8),
            vec3(-0.3, 0.9, (1.0f32 - 0.9).sqrt()),
        ] {
            for roughness in [0.15, 0.4, 0.9] {
                let white = Vec3::splat(1.0);
                surfaces.push((Rough::seen_from(out, white, roughness, false), "metal"));
                surfaces.push((Rough::seen_from(out, white, roughness, true), "coated"));
            }
        }
        surfaces
    }

    /// The directions a rough surface takes are as likely as it says: over
    /// every direction its likelihood adds up to one, less what its facets
    /// would send below the surface.
    #[test]
    fn a_rough_surfaces_likelihoods_add_up_to_one() {
        const COUNT: u32 = 400_000;
        let each = 2.0 * std::f64::consts::PI / f64::from(COUNT);
        for (surface, kind) in rough_surfaces() {
            let total: f64 = above(COUNT, 21)
                .map(|to| f64::from(surface.towards(to).1) * each)
                .sum();
            let what = format!("{kind} {} {:?}: {total}", surface.rough, surface.out);
            assert!(total < 1.03 && total > 0.5, "{what}");
            // Seen from head on, the facets that mirror below the surface
            // are those tilted more than half a right angle: one part in
            // (1 + 1 / roughness squared) of them.
            if surface.out.z == 1.0 {
                let above = f64::from(1.0 / (1.0 + surface.rough2));
                let mirror = f64::from(surface.from_mirror);
                let expected = mirror * above + (1.0 - mirror);
                assert!((total - expected).abs() < 0.02, "{what}, not {expected}");
            }
        }
    }

    /// Taking its own directions and dividing by how likely each was gives
    /// what adding up over every direction gives: the two don't know of
    /// each other. And a white surface sends back no more than it gets.
    #[test]
    fn a_rough_surface_sends_back_the_same_whichever_way_it_is_added_up() {
        const COUNT: u32 = 400_000;
        let each = 2.0 * std::f64::consts::PI / f64::from(COUNT);
        for (surface, kind) in rough_surfaces() {
            let even: f64 = above(COUNT, 22)
                .map(|to| f64::from(surface.towards(to).0.x) * each)
                .sum();
            let mut rng = Rng::new(23);
            let mut own = 0.0f64;
            for _ in 0..COUNT {
                let to = surface.next(
                    unit_f32(rng.next_u64()),
                    unit_f32(rng.next_u64()),
                    unit_f32(rng.next_u64()),
                );
                assert!((to.length() - 1.0).abs() < 1e-4, "{to:?}");
                if to.z > 0.0 {
                    let (value, likelihood) = surface.towards(to);
                    own += f64::from(value.x / likelihood) / f64::from(COUNT);
                }
            }
            let what = format!(
                "{kind} {} {:?}: {even} evenly, {own} its own way",
                surface.rough, surface.out
            );
            assert!((own / even - 1.0).abs() < 0.03, "{what}");
            // A very rough metal loses most of what its facets send into
            // each other; nothing sends back more than it gets.
            assert!(own <= 1.0 + 1e-3 && own > 0.3, "{what}");
        }
    }

    #[test]
    fn a_smooth_metal_mirrors_and_a_rough_one_spreads() {
        let out = vec3(0.6, 0.0, 0.8);
        let mirror = vec3(-0.6, 0.0, 0.8);
        let spread = |roughness: f32| {
            let surface = Rough::seen_from(out, Vec3::splat(1.0), roughness, false);
            let mut rng = Rng::new(31);
            let mut off = 0.0;
            for _ in 0..2000 {
                let to = surface.next(0.0, unit_f32(rng.next_u64()), unit_f32(rng.next_u64()));
                off += (to - mirror).length() / 2000.0;
            }
            off
        };
        // The smoothest it gets is not quite a mirror.
        assert!(spread(0.0) < 0.1, "{}", spread(0.0));
        assert!(spread(0.3) > 3.0 * spread(0.05));
        assert!(spread(0.8) > 1.5 * spread(0.3));
    }

    #[test]
    fn a_frame_is_three_units_square_to_each_other() {
        for normal in [
            vec3(0.0, 0.0, 1.0),
            vec3(0.0, 0.0, -1.0),
            vec3(0.0, 1.0, 0.0),
            vec3(0.6, -0.8, 0.0),
            vec3(-0.48, 0.6, -0.64),
        ] {
            let (aside, above) = frame(normal);
            for (a, b) in [(aside, above), (aside, normal), (above, normal)] {
                assert!(a.dot(b).abs() < 1e-6, "{normal:?}");
            }
            assert!((aside.length() - 1.0).abs() < 1e-6);
            assert!((above.length() - 1.0).abs() < 1e-6);
            // Right-handed: the third is the first across the second.
            assert!((aside.cross(above) - normal).length() < 1e-5, "{normal:?}");
        }
    }

    #[test]
    fn glass_reflects_little_head_on_and_everything_at_a_glance() {
        assert!((reflectance(1.0, 1.5) - 0.04).abs() < 1e-6);
        assert!((reflectance(0.0, 1.5) - 1.0).abs() < 1e-6);
    }
}
