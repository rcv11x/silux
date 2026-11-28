//! What a surface does with a path: the light it adds and the ray it sends
//! the path on with.
//!
//! At a matte surface the path asks a light directly: it picks a point on
//! one and sends a ray to see whether anything is in the way. Waiting to
//! run into a light by chance gives the same picture, with far more noise.
//! So a light a path runs into only counts when it comes straight from the
//! camera, a mirror or glass, which can't ask.

use super::math::{floor_i32, sin_cos_turns, smaller, unit_f32, vec3, Vec3};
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
        shadow
    };
    match material {
        Material::Light { emission } => {
            // Its bright side only, and not twice: a matte surface already
            // asked for it.
            if outside && (path.sharp || !scene.direct) {
                path.light = path.light + path.carried * emission;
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

    #[test]
    fn glass_reflects_little_head_on_and_everything_at_a_glance() {
        assert!((reflectance(1.0, 1.5) - 0.04).abs() < 1e-6);
        assert!((reflectance(0.0, 1.5) - 1.0).abs() < 1e-6);
    }
}
