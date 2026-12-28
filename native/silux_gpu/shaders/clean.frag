#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"
#include "cast.glsl"

// What the rays found, evened out with what those beside it did, as far as it is
// blurred anyway: the reflection of something in a dull metal, more the further
// it is; the edge of a shadow, more the further from what throws it.

layout(location = 0) out vec4 seen;
layout(location = 1) out float shade;
layout(location = 2) out float gets_there;

// How many of those beside it are looked at; and where there are already this many pictures
// together, that have done most of it.
const int LOOKS = 12, FEWER = 8;
const float SETTLED = 20.0;
int looks_for(float pictures) { return pictures > SETTLED ? FEWER : LOOKS; }

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy), last = textureSize(cast_steady[0], 0) - 1;
    vec4 mine = texelFetch(cast_steady[0], here, 0), how = texelFetch(cast_steady[1], here, 0);
    seen = vec4(let_go(mine.rgb), 1.0);
    shade = how.r;
    vec2 round_all = texelFetch(cast_steady[2], here, 0).rg;
    gets_there = round_all.x;
    if (mine.a <= 0.0 || frame.look.y < 0.0) return;
    look_out();
    Spot spot = spot_at(here);
    // How many points a metre takes up there.
    float metre = length(vec3(frame.now[0].x, frame.now[1].x, frame.now[2].x)) * 0.5 * float(last.x + 1) / spot.far;
    // The same places at every point and in every picture, or it would boil.
    float turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 2.0 * PI;

    // What bounces, among all that is on the same wall a hand round it: the fewer pictures there
    // are in it, the further.
    if (round_all.y > 0.0) {
        float far_out = clamp(0.11 * metre, 3.0, 30.0) * mix(1.0, 0.55, smoothstep(4.0, 28.0, round_all.y));
        float sum = round_all.x, total = 1.0;
        int looks = looks_for(round_all.y);
        for (int k = 0; k < looks; k++) {
            float angle = float(k) * 2.39996323 + turn, out_to = sqrt((float(k) + 0.5) / float(looks));
            ivec2 there = here + ivec2(round(vec2(cos(angle), sin(angle)) * out_to * far_out));
            if (any(lessThan(there, ivec2(0))) || any(greaterThan(there, last))) continue;
            vec2 one = texelFetch(cast_steady[2], there, 0).rg;
            float share = one.y > 0.0 ? alike(spot, spot_at(there)) * exp(-1.4 * out_to * out_to) * min(one.y, 8.0) / 8.0 : 0.0;
            sum += one.x * share;
            total += share;
        }
        gets_there = sum / total;
    }

    // Its lobe, seen from the eye. After many pictures there is little to do.
    float a = spot.rough * spot.rough, reach = how.a * spot.far / (how.a + spot.far);
    float wide = min(reach * a * 1.6 * metre, 26.0) * mix(1.0, 0.45, smoothstep(2.0, 30.0, how.g))
        * smoothstep(0.022, 0.08, spot.rough);
    // On what bends, each point beside it reflects something else: no further than what
    // turns it as much as it is blurred anyway, or a brass ball would be left with nothing.
    float turns = 0.0;
    for (int k = 0; k < 4; k++) {
        ivec2 way = k < 2 ? ivec2(2 - 4 * k, 0) : ivec2(0, 2 - 4 * (k - 2));
        Spot other = spot_at(clamp(here + way, ivec2(0), last));
        // Past an edge it is another thing, and says nothing of this one.
        if (other.far > 0.0 && abs(other.far - spot.far) < 0.02 * spot.far && dot(other.n, spot.n) > 0.85)
            turns = max(turns, length(other.n - spot.n) * 0.5);
    }
    wide = min(wide, 0.55 * a / max(turns, 1e-5));
    if (wide > 0.7) {
        vec3 sum = mine.rgb;
        float total = 1.0;
        int looks = looks_for(how.g);
        for (int k = 0; k < looks; k++) {
            float angle = float(k) * 2.39996323 + turn, out_to = sqrt((float(k) + 0.5) / float(looks));
            ivec2 there = here + ivec2(round(vec2(cos(angle), sin(angle)) * out_to * wide));
            if (any(lessThan(there, ivec2(0))) || any(greaterThan(there, last))) continue;
            vec4 how_there = texelFetch(cast_steady[1], there, 0);
            Spot other = spot_at(there);
            float share = alike(spot, other) * exp(-1.5 * out_to * out_to)
                * (1.0 - smoothstep(0.05, 0.20, abs(other.rough - spot.rough))) * step(0.001, how_there.a);
            sum += texelFetch(cast_steady[0], there, 0).rgb * share;
            total += share;
        }
        seen.rgb = let_go(sum / total);
    }

    // How soft the edge of the shadow is, out of how far what throws it was.
    float hides = 0.0, many = 0.0, least = how.r, most = how.r;
    // And a hand round it: by what is next to the torch itself, an edge is that wide.
    for (int x = -1; x <= 1; x++)
        for (int y = -2; y <= 1; y++) {
            ivec2 aside = y < -1 ? ivec2(x, x == 0 ? 1 : 0) * 14 : ivec2(x, y) * 3;
            ivec2 there = clamp(here + aside, ivec2(0), last);
            float gap = texelFetch(cast_now[1], there, 0).g, seen_there = texelFetch(cast_steady[1], there, 0).r;
            least = min(least, seen_there);
            most = max(most, seen_there);
            if (gap > 0.0) {
                hides += gap;
                many += 1.0;
            }
        }
    if (many <= 0.0 || most - least < 0.02) return;
    float gap = hides / many, torch = distance(frame.torch_at.xyz, spot.at);
    float soft = min(BULB * gap / max(torch - gap, 0.05) * metre, 46.0);
    if (soft < 0.8) return;
    float sum = how.r, total = 1.0;
    int looks = soft > 18.0 ? 2 * LOOKS : LOOKS;
    for (int k = 0; k < looks; k++) {
        float angle = float(k) * 2.39996323 + turn, out_to = sqrt((float(k) + 0.5) / float(looks));
        ivec2 there = here + ivec2(round(vec2(cos(angle), sin(angle)) * out_to * soft * 0.8));
        if (any(lessThan(there, ivec2(0))) || any(greaterThan(there, last))) continue;
        float share = alike(spot, spot_at(there)) * exp(-1.2 * out_to * out_to);
        sum += texelFetch(cast_steady[1], there, 0).r * share;
        total += share;
    }
    shade = sum / total;
}
