#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// Smooth edges and shines out of many pictures in a row. Each one is moved
// less than a point; here it joins the ones before it, followed to where they
// were, and what no longer looks like its surroundings is let go.

layout(location = 0) out vec4 light;

#ifdef RAYS
// What the panes reflect, and how far that is, as `glints.frag` puts it over the picture.
layout(set = 0, binding = 63) uniform texture2D kept_now;

// How much of what there is at a point, or right beside it, is a reflection in a pane, and how
// far that is. It goes along the glass at another pace than the glass itself: it is an image
// behind it, as still as what it is of.
float in_a_pane(ivec2 here, ivec2 last, vec3 all, out float far) {
    float most = 0.0;
    far = 0.0;
    // Those beside it too: an edge takes its smoothness with it.
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++) {
            vec4 one = texelFetch(kept_now, clamp(here + ivec2(x, y), ivec2(0), last), 0);
            float much = dot(one.rgb, vec3(0.3, 0.6, 0.1));
            if (one.a <= 0.0 || much <= most) continue;
            most = much;
            far = one.a;
        }
    return far > 0.0 ? smoothstep(0.25, 0.75, most / (dot(as_seen(all), vec3(0.3, 0.6, 0.1)) + 0.02)) : 0.0;
}
#include "cast.glsl"
#else
// What the mirror that is drawn shows (`guard.rs`), and how far that is.
layout(set = 0, binding = 52) uniform texture2D guard_seen;
layout(set = 0, binding = 61) uniform texture2D guard_far;
#endif

// What is seen in a mirror is an image behind it, as still as what it is of, and not something
// painted on it: where that was in the picture before. Followed as the mirror is, all its edges
// went in steps as soon as one walked. Nothing, where there is no mirror.
bool in_a_mirror(ivec2 here, ivec2 last, vec2 uv, out vec2 there) {
    vec3 image = vec3(0.0), faces = vec3(0.0);
    float nearest = 1e9;
    bool his = false;
    // Of those beside it too the nearest: an edge takes its smoothness with it.
    for (int k = 0; k < 5; k++) {
        ivec2 on = clamp(here + ivec2[](ivec2(0), ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1))[k], ivec2(0), last);
        vec2 at = (vec2(on) + 0.5) / vec2(last + 1);
#ifdef RAYS
        vec4 told = texelFetch(cast_now[2], on, 0);
        float far = told.x > 0.0 && told.w <= 0.0 ? texelFetch(cast_now[0], on, 0).a : -1.0;
        if (far < 0.0) { if (k == 0) return false; continue; }
        bool him = far > OF_HIS_OWN - 2.0;
        if (him) far -= OF_HIS_OWN;
        if (far >= nearest) continue;
        vec3 glass = scene_at(at, frame.lens.w / told.x);
        image = glass + normalize(glass - frame.eye.xyz) * far;
        faces = unfolded(told.yz);
#else
        vec3 glass = scene_at(at, texelFetch(depths, on, 0).r);
        bool mirror = dot(frame.mirror.xyz, frame.mirror.xyz) > 0.5 && abs(dot(glass, frame.mirror.xyz) - frame.mirror.w) < 0.006;
        float found = mirror ? texelFetch(guard_seen, on, 0).a : 0.0;
        if (found <= 0.0) { if (k == 0) return false; continue; }
        vec4 is = frame.mirror_back * vec4(at * 2.0 - 1.0, texelFetch(guard_far, on, 0).r, 1.0);
        is.xyz /= is.w;
        float far = distance(is.xyz, glass);
        if (far >= nearest) continue;
        bool him = found < 0.995;
        faces = frame.mirror.xyz;
        image = is.xyz - 2.0 * (dot(is.xyz, faces) - frame.mirror.w) * faces;
#endif
        nearest = far;
        his = him;
    }
    // He goes with whoever looks, and so his image the other way.
    vec3 then = his ? image - frame.went.xyz + 2.0 * dot(frame.went.xyz, faces) * faces : image;
    vec4 now = frame.now * vec4(image, 1.0), was = frame.before * vec4(then, 1.0);
    there = uv + (was.xy / was.w - now.xy / now.w) * 0.5;
    return was.w > 0.0 && all(greaterThan(there, vec2(0.0))) && all(lessThan(there, vec2(1.0)));
}

// Along the edge of what moves by itself there are points that are of it, by how far they are,
// and that `moves.vert` didn't reach, half a point aside: they'd be followed as if it stood
// still, and the edge of whatever flies by came out as a comb. The one beside it that knows.
ivec2 of_what_moves(ivec2 at, float depth, ivec2 last) {
    if (texelFetch(moves, at, 0).r < 9.0) return at;
    ivec2 found = at;
    float least = 0.02 * depth;
    for (int k = 0; k < 8; k++) {
        ivec2 on = clamp(at + ivec2[](ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1), ivec2(1, 1), ivec2(-1, 1), ivec2(1, -1), ivec2(-1, -1))[k], ivec2(0), last);
        if (texelFetch(moves, on, 0).r >= 9.0) continue;
        float off = abs(texelFetch(depths, on, 0).r - depth);
        if (off < least) {
            least = off;
            found = on;
        }
    }
    return found;
}

vec3 squeezed(vec3 c) { return c / (1.0 + max(c.r, max(c.g, c.b))); }
vec3 spread(vec3 c) {
    // Held a little under the most there is: beyond it a point would explode.
    c = max(c, vec3(0.0));
    float most = max(c.r, max(c.g, c.b));
    c *= min(1.0, 0.985 / max(most, 1e-6));
    return c / (1.0 - min(most, 0.985));
}
vec3 apart(vec3 c) {
    return vec3(dot(c, vec3(0.25, 0.5, 0.25)), dot(c, vec3(0.5, 0.0, -0.5)), dot(c, vec3(-0.25, 0.5, -0.25)));
}
vec3 together(vec3 c) { return vec3(c.x + c.y - c.z, c.x + c.z, c.x - c.y - c.z); }

// The past, read with a sharp filter: read plainly, it would blur a little
// more every time the camera moves (a cubic in nine readings: Keys, 1981). With half it would
// be Catmull and Rom's, that still loses the finest detail, picture after picture. Any keener
// than this, and what it goes beyond by an edge adds up instead: a dark rim round all that
// shines, that came and went as one walked.
const float KEEN = 0.65;

vec3 of_past(vec2 uv, vec2 size) {
    vec2 at = uv * size, middle = floor(at - 0.5) + 0.5, f = at - middle, g = 1.0 - f;
    vec2 w0 = -KEEN * f * g * g, w3 = -KEEN * g * f * f;
    vec2 w1 = 1.0 + f * f * ((2.0 - KEEN) * f - (3.0 - KEEN)), w2 = 1.0 + g * g * ((2.0 - KEEN) * g - (3.0 - KEEN));
    vec2 w12 = w1 + w2, near = (middle - 1.0) / size, far = (middle + 2.0) / size;
    vec2 inner = (middle + w2 / w12) / size;
    vec2 places[3] = vec2[](near, inner, far), weights[3] = vec2[](w0, w12, w3);
    vec3 total = vec3(0.0);
    for (int x = 0; x < 3; x++)
        for (int y = 0; y < 3; y++)
            total += textureLod(sampler2D(past, smooth_sampler), vec2(places[x].x, places[y].y), 0.0).rgb
                * weights[x].x * weights[y].y;
    return max(total, vec3(0.0));
}

// Beside its light, each point keeps in how many pictures it has been seen, a whole number, and
// how far it was, as a fraction: ten doublings, from a hand's width to a hundred metres.
const float MOST_SEEN = 15.0;

float as_kept(float far) { return clamp(log2(far * 10.0) / 10.0, 0.0, 0.98); }
float kept_with(float seen, float depth) {
    return min(floor(seen + 0.01), MOST_SEEN) + as_kept(frame.lens.w / max(depth, 1e-5));
}

// Whether what is seen at a point was behind something else in the picture before, where it would
// have been: all there was round there was a good deal nearer. And if not, in how many it had been
// seen.
bool was_hidden(vec2 old, ivec2 last, float depth, vec2 uv, inout float seen) {
    vec4 was = frame.before * vec4(scene_at(uv, depth), 1.0);
    float far = as_kept(max(was.w, 0.1)), most = 0.0;
    ivec2 first = ivec2(floor(old * vec2(last + 1) - 0.5));
    bool hidden = true;
    for (int k = 0; k < 4; k++) {
        float kept = texelFetch(past, clamp(first + ivec2(k & 1, k >> 1), ivec2(0), last), 0).a;
        if (fract(kept) < far - 0.028) continue;
        hidden = false;
        most = max(most, floor(kept));
    }
    if (!hidden) seen = min(seen, most);
    return hidden;
}

// What there is at a point along the edge that goes through it, for one that has no past to be
// smooth with: what a bar uncovers as one turns, that came out in steps. As Lottes's FXAA does
// (2009), and `moved` is where in this picture that point is.
vec3 along_the_edge(vec2 moved, vec2 size, vec3 fresh, vec4 corners) {
    // How bright it is towards each corner: up and left, up and right, down and left, down and right.
    vec2 way = vec2((corners.z + corners.w) - (corners.x + corners.y), (corners.x + corners.z) - (corners.y + corners.w));
    float least = min(abs(way.x), abs(way.y));
    if (max(abs(way.x), abs(way.y)) < 0.02) return fresh;
    way = clamp(way / max(least, 0.012), vec2(-6.0), vec2(6.0)) / size;
    vec2 middle = (gl_FragCoord.xy + moved) / size;
    vec3 near = vec3(0.0), far = vec3(0.0);
    for (int k = 0; k < 4; k++) {
        float gone = float[](-1.0 / 6.0, 1.0 / 6.0, -0.5, 0.5)[k];
        vec3 one = apart(squeezed(textureLod(sampler2D(focused, smooth_sampler), middle + way * gone, 0.0).rgb));
        if (k < 2) near += 0.5 * one; else far += 0.5 * one;
    }
    // The two far ones may be of something else already.
    vec2 low_two = min(corners.xy, corners.zw), high_two = max(corners.xy, corners.zw);
    float low = min(min(low_two.x, low_two.y), fresh.x), high = max(max(high_two.x, high_two.y), fresh.x);
    vec3 both = 0.5 * (near + far);
    return both.x < low || both.x > high ? near : both;
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy), last = textureSize(focused, 0) - 1;
    vec2 size = vec2(last + 1), uv = gl_FragCoord.xy / size;
    if (frame.look.y < 0.0) {
        // Its truth: the same view again and again, all of them worth the same.
        vec3 last_ones = squeezed(texelFetch(past, here, 0).rgb), new = squeezed(texelFetch(focused, here, 0).rgb);
        light = vec4(spread(mix(last_ones, new, -1.0 / frame.look.y)), 1.0);
        return;
    }

    // Follows whatever is nearest of what touches this point: an edge takes
    // its smoothness with it.
    float depth = 0.0;
    ivec2 at = here;
    vec3 mean = vec3(0.0), square = vec3(0.0), least = vec3(1e9), most = vec3(-1e9), sum = vec3(0.0);
    float weight = 0.0;
    vec4 corners = vec4(0.0);
    // How far this picture was moved, in points: what goes in each of its points
    // is read there. Read straight, every edge would dance a little with it.
    vec4 ahead = vec4(scene_at(uv, 0.1), 1.0), moved_to = frame.seen * ahead, still_at = frame.now * ahead;
    vec2 moved = (moved_to.xy / moved_to.w - still_at.xy / still_at.w) * 0.5 * size;
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++) {
            ivec2 there = clamp(here + ivec2(x, y), ivec2(0), last);
            float d = texelFetch(depths, there, 0).r;
            if (d > depth) { depth = d; at = there; }
            vec3 c = apart(squeezed(texelFetch(focused, there, 0).rgb));
            mean += c;
            square += c * c;
            least = min(least, c);
            most = max(most, c);
            if (x != 0 && y != 0) corners[(y + 1) + (x + 1) / 2] = c.x;
            vec2 off = vec2(x, y) - moved;
            // Each point is already the mean of what there is in it: any wider, and it
            // would be blurred twice.
            float near = exp(-3.4 * dot(off, off));
            sum += c * near;
            weight += near;
        }
    mean /= 9.0;
    vec3 wide = sqrt(max(square / 9.0 - mean * mean, vec3(0.0)));
    vec3 fresh = sum / weight;

    at = of_what_moves(at, depth, last);
    vec2 old = uv + way_gone(at, (vec2(at) + 0.5) / size);
    bool lost = any(lessThan(old, vec2(0.0))) || any(greaterThan(old, vec2(1.0))) || frame.look.y < 0.5;
    if (lost) {
        light = vec4(max(spread(together(along_the_edge(moved, size, fresh, corners))), vec3(0.0)),
                     kept_with(1.0, texelFetch(depths, here, 0).r));
        return;
    }
    vec3 before = apart(squeezed(of_past(old, size)));
    float seen = MOST_SEEN, mine = texelFetch(depths, here, 0).r;
    bool hidden = was_hidden(old, last, mine, (vec2(here) + 0.5) / size, seen);
    // Beside a thin bar there is also what is behind it, that goes at another pace. If it followed
    // the bar it would take its past from somewhere else, and each column a bar goes by would be
    // left out of its place: a comb. Of the two pasts, the one that is more like what there is.
    if (mine < depth * 0.97) {
        ivec2 on = of_what_moves(here, mine, last);
        vec2 own = uv + way_gone(on, (vec2(on) + 0.5) / size);
        float differ = length((own - old) * size);
        if (differ > 0.05 && all(greaterThan(own, vec2(0.0))) && all(lessThan(own, vec2(1.0)))) {
            vec3 other = apart(squeezed(of_past(own, size))), one = before - fresh, two = other - fresh;
            float far_one = dot(one, one) + 1e-6, far_two = dot(two, two) + 1e-6;
            float its_own = smoothstep(0.05, 0.5, differ) * far_one * far_one / (far_one * far_one + far_two * far_two);
            float seen_there = MOST_SEEN;
            hidden = was_hidden(own, last, mine, (vec2(here) + 0.5) / size, seen_there);
            before = mix(before, other, its_own);
            seen = mix(seen, seen_there, its_own);
            old = mix(old, own, its_own);
            // And neither may be quite right: for what comes next to weigh more.
            seen = min(seen, mix(MOST_SEEN, 3.0, smoothstep(0.05, 0.5, differ)));
        }
    }
    // What was behind something has no past at all.
    if (hidden) seen = 0.0;
    vec3 place = scene_at((vec2(at) + 0.5) / size, depth);
    if ((int(frame.panes.x) >> 6 & 1) == 1 && abs(place.z) < 0.003) {
        // What the floor reflects doesn't go with the floor: it is an image under
        // it, as far as the thing is. Of the two pasts, the one that is more like
        // what there is now.
        vec4 image = vec4(scene_at(uv, textureLod(sampler2D(in_floor_depth, exact_sampler), uv, 0.0).r), 1.0);
        vec4 now = frame.now * image, was = frame.before * image;
        vec2 there = uv + (was.xy / was.w - now.xy / now.w) * 0.5;
        if (was.w > 0.0 && all(greaterThan(there, vec2(0.0))) && all(lessThan(there, vec2(1.0)))) {
            vec3 other = apart(squeezed(of_past(there, size))), one = before - mean;
            vec3 two = other - mean;
            float far_one = dot(one, one) + 1e-5, far_two = dot(two, two) + 1e-5;
            before = mix(before, other, far_one / (far_one + far_two));
        }
    }
    vec2 behind_glass;
    if (in_a_mirror(here, last, uv, behind_glass)) {
        before = apart(squeezed(of_past(behind_glass, size)));
        seen = MOST_SEEN;
    }
#ifdef RAYS
    float behind, in_pane = in_a_pane(here, last, spread(together(fresh)), behind);
    if (in_pane > 0.0) {
        vec4 image = vec4(frame.eye.xyz + normalize(ahead.xyz - frame.eye.xyz) * behind, 1.0);
        vec4 now = frame.now * image, was = frame.before * image;
        vec2 there = uv + (was.xy / was.w - now.xy / now.w) * 0.5;
        if (was.w > 0.0 && all(greaterThan(there, vec2(0.0))) && all(lessThan(there, vec2(1.0))))
            before = mix(before, apart(squeezed(of_past(there, size))), in_pane);
    }
#endif
    // Standing still there is nothing to let go of: every picture counts.
    // Nor does whoever breathes move enough for it to be another thing.
    float still = 1.0 - smoothstep(0.15, 1.8, length((uv - old) * size));
    vec3 low = max(mean - wide * mix(1.25, 3.0, still), least - 0.25 * still * (most - least));
    vec3 high = min(mean + wide * mix(1.25, 3.0, still), most + 0.25 * still * (most - least));
    vec3 middle = 0.5 * (low + high), half_way = 0.5 * (high - low) + 1e-5, off = before - middle;
    vec3 share = abs(off / half_way);
    float beyond = max(share.x, max(share.y, share.z));
    if (beyond > 1.0) before = middle + off / beyond;

    // Moving, the past is read between its points, and loses a little each time: the fewer
    // times, the sharper.
    float part = max(1.0 / (frame.look.y + 1.0), mix(0.115, 0.030, still));
    // A past that has had to be brought near what there is now was of something else: this is as
    // good as new, and all that has been seen of it counts the same. Until there is enough, it is
    // smoothed along its edges.
    seen = 1.0 + min(seen, MOST_SEEN) * smoothstep(4.0, 1.5, beyond);
    // Standing still, what is as thin as a point is there in one picture and not in the next.
    part = max(part, (1.0 - still) / seen);
    float alone = smoothstep(5.0, 1.5, seen) * (1.0 - still);
    if (alone > 0.0) fresh = mix(fresh, along_the_edge(moved, size, fresh, corners), alone);
    light = vec4(max(spread(together(mix(before, fresh, part))), vec3(0.0)), kept_with(seen, mine));
}
