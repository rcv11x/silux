#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"
#include "cast.glsl"

// The rays of this picture joined with those of the ones before it. What is
// reflected is followed as what it is, something behind the surface, and not as
// if it were painted on it: walking by a brass post, its reflection stays with
// the wall it is of, and what was worked out for it is still good.

layout(location = 0) out vec4 seen;   // and how far the surface is, to know it again
layout(location = 1) out vec4 shade;  // how much of the bulb is seen, how many pictures there are
                                      // in each of the two, and how far what is reflected is

// The four points of the past round a place, but only those of the same surface.
// How much of it there was.
float of_past(vec2 uv, float far, out vec4 was, out vec4 how) {
    vec2 size = vec2(textureSize(cast_before[0], 0)), on = uv * size - 0.5, base = floor(on), part = on - base;
    was = how = vec4(0.0);
    float total = 0.0;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return 0.0;
    for (int k = 0; k < 4; k++) {
        ivec2 aside = ivec2(k & 1, k >> 1), there = clamp(ivec2(base) + aside, ivec2(0), ivec2(size) - 1);
        vec4 one = texelFetch(cast_before[0], there, 0);
        vec2 near = mix(1.0 - part, part, vec2(aside));
        float share = abs(one.a - far) < 0.06 * far + 0.004 ? near.x * near.y : 0.0;
        was += one * share;
        how += texelFetch(cast_before[1], there, 0) * share;
        total += share;
    }
    if (total < 0.01) return 0.0;
    was /= total;
    how /= total;
    return total;
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy), last = textureSize(cast_now[0], 0) - 1;
    vec4 fresh = texelFetch(cast_now[0], here, 0);
    vec2 bulb = texelFetch(cast_now[1], here, 0).rg;
    look_out();
    Spot spot = spot_at(here);
    seen = vec4(held(fresh.rgb), spot.far);
    shade = vec4(bulb.r, 1.0, 1.0, max(fresh.a, 0.0));
    // For its truth, as they come: the many pictures there are of it do the rest.
    if (spot.far <= 0.0 || frame.look.y < 0.0) return;

    // What the ones beside it say. All alone, a ray that found a lamp is a spark.
    vec3 sum = vec3(0.0), square = vec3(0.0), brightest = vec3(0.0);
    float many = 0.0, hits = 0.0, lit = 0.0, round_it = 0.0, least = 1.0, most = 0.0;
    vec3 mine = held(fresh.rgb);
    const ivec2 BESIDE[13] = ivec2[](ivec2(0, 0), ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1), ivec2(1, 1),
                                     ivec2(-1, 1), ivec2(1, -1), ivec2(-1, -1), ivec2(2, 0), ivec2(-2, 0), ivec2(0, 2),
                                     ivec2(0, -2));
    for (int k = 0; k < 13; k++) {
        ivec2 there = clamp(here + BESIDE[k], ivec2(0), last);
        float same = k == 0 ? 1.0 : alike(spot, spot_at(there)) * exp(-0.35 * float(dot(BESIDE[k], BESIDE[k])));
        if (same < 0.01) continue;
        float bulb_there = texelFetch(cast_now[1], there, 0).r;
        lit += bulb_there * same;
        round_it += same;
        least = min(least, bulb_there);
        most = max(most, bulb_there);
        // Most of what there is reflects nothing worth a ray.
        if (fresh.a < 0.0) continue;
        vec4 one = texelFetch(cast_now[0], there, 0);
        if (one.a < 0.0) continue;
        vec3 c = held(one.rgb);
        sum += c * same;
        square += c * c * same;
        many += same;
        hits += same / (0.05 + one.a);
        if (k > 0) brightest = max(brightest, c);
    }
    vec2 size = vec2(last + 1);
    vec4 was, how;

    // The bulb: an edge of a shadow goes with what throws it, so not many are kept.
    vec4 on_it = frame.before * vec4(spot.at, 1.0);
    vec2 old = on_it.w > 0.0 ? on_it.xy / on_it.w * 0.5 + 0.5 : vec2(-1.0);
    // `now` and not `seen`: this picture was moved less than a point.
    vec4 is = frame.now * vec4(spot.at, 1.0);
    vec2 by_itself = texelFetch(moves, here, 0).rg;
    if (by_itself.x < 9.0) old = is.xy / is.w * 0.5 + 0.5 + by_itself;
    vec2 slip = gl_FragCoord.xy / size - (is.xy / is.w * 0.5 + 0.5);
    float there_was = frame.look.y < 0.5 ? 0.0 : of_past(old + slip, on_it.w, was, how);
    float even = round_it > 0.0 ? lit / round_it : bulb.r;
    shade.r = most > least ? even : bulb.r;
    if (there_was > 0.0) {
        float count = min(how.b + 1.0, 8.0);
        // Where all round it agree there is nothing to even out.
        float past = most > least ? how.r : clamp(how.r, least, most);
        float loose = 0.28;
        past = clamp(past, even - loose, even + loose);
        shade.r = mix(past, shade.r, 1.0 / count);
        shade.b = count;
    }
    if (fresh.a < 0.0 || many <= 0.0) return;

    // What is reflected.
    vec3 mean = sum / many, wide = sqrt(max(square / many - mean * mean, vec3(0.0)));
    float hit = many / hits - 0.05;
    mine = min(mine, brightest);
    // A mirror has no noise, and its image would only be blurred.
    float noisy = smoothstep(0.022, 0.10, spot.rough);
    mine = mix(held(fresh.rgb), mix(mine, mean, 0.5), noisy);
    seen.rgb = mine;
    shade.a = hit;
    if (noisy <= 0.0) return;
    // Where the surface bends, what it reflects is seen nearer.
    vec2 beside = vec2(0.0);
    for (int k = 0; k < 2; k++) {
        ivec2 way = ivec2(1 - k, k);
        Spot a = spot_at(clamp(here + way, ivec2(0), last)), b = spot_at(clamp(here - way, ivec2(0), last));
        if (alike(spot, a) > 0.2 && alike(spot, b) > 0.2)
            beside[k] = length(a.n - b.n) / max(distance(a.at, b.at), 1e-5);
    }
    float bends = max(beside.x, beside.y), a = spot.rough * spot.rough;
    vec3 looks = spot.at - frame.eye.xyz;
    float away = length(looks), behind = hit / (1.0 + 2.0 * bends * hit) * (1.0 - a) * (sqrt(1.0 - a) + a);
    vec4 image = frame.before * vec4(spot.at + looks / away * behind, 1.0);
    vec4 image_now = frame.now * vec4(spot.at + looks / away * behind, 1.0);
    old = image.w > 0.0 ? image.xy / image.w * 0.5 + 0.5 : vec2(-1.0);
    slip = gl_FragCoord.xy / size - (image_now.xy / image_now.w * 0.5 + 0.5);
    there_was = frame.look.y < 0.5 ? 0.0 : of_past(old + slip, on_it.w, was, how);
    if (there_was <= 0.0) {
        seen.rgb = mix(seen.rgb, mean, noisy);
        return;
    }
    float still = 1.0 - smoothstep(0.05, 1.0, length((old + slip) * size - gl_FragCoord.xy));
    float count = min(how.g + 1.0, mix(4.0, mix(24.0, 48.0, still), noisy));
    vec3 loose = wide * mix(1.4, 3.0, still) + 0.004;
    vec3 past = clamp(was.rgb, mean - loose, mean + loose);
    seen.rgb = mix(past, seen.rgb, 1.0 / count);
    shade.g = count;
    shade.a = mix(how.a, hit, max(1.0 / count, 0.1));
}
