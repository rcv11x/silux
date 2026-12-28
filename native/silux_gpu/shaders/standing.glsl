// Where each corner is now, for what moves: by itself, round and round or along a
// track, or in little pieces, each along its own. After `common.glsl`.

// Where everything that moves is and where it was in the picture before, by rows:
// `moves.rs` fills it.
layout(set = 0, binding = 42, scalar) readonly buffer Moved { vec4 moved[]; };

vec3 by_rows(uint first, vec4 point) {
    return vec3(dot(moved[first], point), dot(moved[first + 1u], point), dot(moved[first + 2u], point));
}

// Which piece of a flock a corner is of. They have as many corners each, one
// after another: `turn` says which is the first, in two parts (`scene.in_two`), and how many.
uint piece() {
    int first = int(shape.turn[0].z) * 65536 + int(shape.turn[0].x);
    return shape.sheet + uint((gl_VertexIndex - first) / int(shape.turn[0].y));
}

// How far what hangs from up there, as the cloth from the balcony, is pushed when the case
// of the end breaks: away from it, more the lower it is, and with a wave that runs down it.
// Only what `turn` says hangs, with a hundred and the height it does it from; or, with two
// hundred and how far its far end is, a cable, that is held by both ends.
vec3 pushed(vec3 point) {
    if (frame.typing.y <= 0.0) return point;
    vec2 off = point.xy - frame.heart[0].xy;
    float away = max(length(off), 1e-3), hangs = shape.turn[2].z;
    // The blow takes its time to get there.
    float gone = max(frame.typing.y - away / 60.0, 0.0), given = 1.0 - exp(-gone * 7.0);
    if (hangs >= 200.0) {
        float along = clamp((away - 1.0) / (hangs - 201.0), 0.0, 1.0), sways = 4.0 * along * (1.0 - along) * given;
        // It jumps, and a wave goes along it to the balcony.
        return point + vec3(off / away * 0.05 * sways, sways * (0.13 + 0.05 * sin(along * 9.0 - gone * 26.0)));
    }
    float low = max(hangs - 100.0 - point.z, 0.0), share = low * low / (low + 1.6);
    vec2 pushes = off / away * share * (0.30 * given + 0.035 * sin(low * 5.0 - gone * 22.0) * given);
    // Pushed aside it is as long as it was, so it goes up a little.
    return point + vec3(pushes, 0.5 * dot(pushes, pushes) / max(low, 0.3));
}

// How a sheet of paper in the air ripples: a wave that runs along it, each with its own. Only
// while it flies: the higher it is over where it lay, the more.
vec3 rippled(uint first, vec3 point) {
    float flies = smoothstep(0.02, 0.30, abs(by_rows(first, vec4(point, 1.0)).z - point.z));
    float along = dot(point.xy, vec2(41.0, 29.0)), now = frame.moon_light.w * 7.0;
    return point + vec3(0.0, 0.0, flies * (0.0070 * sin(along + now) + 0.0030 * sin(along * 2.3 - now * 1.7)));
}

vec3 standing(vec3 point) {
    if ((shape.flags & 524288u) != 0u) {
        uint first = piece() * 6u;
        if ((shape.flags & 33554432u) != 0u) point = rippled(first, point);
        return by_rows(first, vec4(point, 1.0));
    }
    if (shape.kind == 1u && shape.turn[2].z >= 100.0) return pushed(point);
    return (shape.flags & 2048u) != 0u ? (shape.through * vec4(point, 1.0)).xyz : point;
}

// And which way it looks.
vec3 looking(vec3 way) {
    if ((shape.flags & 524288u) != 0u) return by_rows(piece() * 6u, vec4(way, 0.0));
    return (shape.flags & 2048u) != 0u ? mat3(shape.through) * way : way;
}
