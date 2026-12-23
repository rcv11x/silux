// What the programs that draw shapes share.

#include "frame.glsl"

layout(push_constant, scalar) uniform Shape {
    uint sheet;
    uint maps;      // which of the four are there
    uint kind;      // 0 has a sheet, 1 carries it in its corners, 2 is glass
    uint flags;     // 1 its corners carry its light, 2 a valve, 4 its inside, 8 mica, 16 smoked, 32 a pane, 64 a lit pilot,
                    // 128 the room's, 256 drawn after the lens's blur
    vec2 silver;    // between which heights a valve's mirror starts
    mat3 turn;      // from the way its normals are painted to the scene
    mat4 through;   // only for `near.vert`: what it is seen through
} shape;

const vec3 NIGHT = vec3(0.50, 0.66, 1.0);

// Which way a surface faces. In the middle of a wire so thin that its sides
// cancel out there is none, and it is taken to face whoever looks.
vec3 way_of(vec3 facing, vec3 looks) {
    float size = length(facing);
    return size > 1e-3 ? facing / size : looks;
}

// The torch's light that gets to a surface off the things it falls on, out of
// the lamps `gather.frag` makes. Each is a little disc, so that it doesn't
// burn what it touches. What is in the way isn't looked at.
vec3 bounced(vec3 at, vec3 n) {
    vec3 found = vec3(0.0);
    for (int k = 0; k < 32; k++) {
        vec4 where = texelFetch(lamps, ivec2(k, 0), 0);
        if (where.w <= 0.0) continue;
        vec3 way = where.xyz - at;
        float far = max(length(way), 1e-4);
        way /= far;
        float in_front = max(dot(n, way), 0.0) * max(dot(texelFetch(lamps, ivec2(k, 1), 0).xyz, -way), 0.0);
        found += texelFetch(lamps, ivec2(k, 2), 0).rgb * in_front / (PI * far * far + where.w);
    }
    return found;
}

// The night where nothing is, as `room.night_sky` has it.
const vec3 NIGHT_SKY = vec3(0.007, 0.0105, 0.019);

// What the high windows give to something that shines: what it sees straight
// ahead of its reflection, how far that is, and what gets to it from aside,
// which in anything a little rough is a good part of its shine.
struct High {
    vec3 straight;
    float far;
    vec3 aside;
};

// One of them, by its middle, half its size and which way it faces. Of all that
// a shine as rough as this takes in, its share is what it takes up (GGX, seen
// from the nearest of its points to the reflection: Karis, 2013).
void high_window(vec3 at, vec3 way, vec3 n, float a, vec3 middle, vec3 size, vec3 faces, float area, vec3 light,
                 inout High found) {
    float turned = dot(way, faces), far = dot(middle - at, faces) / (abs(turned) > 1e-4 ? turned : 1e-4);
    vec3 place = clamp(at + way * (far > 0.0 ? far : 1e3), middle - size, middle + size);
    vec3 l = place - at;
    float away = dot(l, l);
    l /= sqrt(away);
    float along = dot(way, l), bent = (0.5 + 0.5 * along) * (a * a - 1.0) + 1.0;
    float solid = area * abs(dot(l, faces)) / away, wide = a + 0.5 * sqrt(solid / PI);
    float share = min(solid * a * a / (4.0 * PI * bent * bent) * (a * a) / (wide * wide), 1.0);
    vec3 got = light * share * smoothstep(-0.05, 0.10, dot(n, l));
    float straight = far > 0.0 ? smoothstep(0.970, 0.999, along) : 0.0;
    found.straight += got * straight;
    found.aside += got * (1.0 - straight);
    if (straight > 0.0) found.far = min(found.far, far);
}

// The panes in the roof and the high windows behind whoever looks, as
// `room.py` has them. They are in no mirror: Blender only shows them to what
// shines.
High high_windows(vec3 at, vec3 way, vec3 n, float rough) {
    High found = High(vec3(0.0), 1e9, vec3(0.0));
    float a = max(rough * rough, 4e-4);
    for (int k = -1; k <= 1; k++)
        high_window(at, way, n, a, vec3(1.10 * float(k), 0.55, 3.54), vec3(0.43, 0.85, 0.0), vec3(0.0, 0.0, 1.0),
                    1.462, NIGHT * 0.55, found);
    for (int k = 0; k < 4; k++)
        high_window(at, way, n, a, vec3(-4.0 + 1.4 * float(k), -3.94, 2.575), vec3(0.375, 0.0, 0.575),
                    vec3(0.0, 1.0, 0.0), 0.8625, NIGHT * 1.5, found);
    return found;
}

// What the two faces of a pane send back between them, for glass.
float two_faces(float seen) {
    float inside = sqrt(1.0 - (1.0 - seen * seen) / 2.25);
    float across = (seen - 1.5 * inside) / (seen + 1.5 * inside), along = (inside - 1.5 * seen) / (inside + 1.5 * seen);
    float one = 0.5 * (across * across + along * along);
    return 2.0 * one / (1.0 + one);
}

// How far from the `n`th mirror's place what it sees that way is, as
// `mirrors.rs` draws it.
float mirror_reach(float n, vec3 way) {
    vec3 across = abs(way);
    float depth = textureLod(samplerCubeArray(mirrored_depth, exact_sampler), vec4(way, n), 0.0).r;
    float ahead = 0.004 / max(depth, 0.0001);
    return ahead * length(way) / max(across.x, max(across.y, across.z));
}

// What the `n`th mirror has where a line from `at` ends. The mirror was drawn
// from somewhere else, so the end is looked for: each try goes as far as the
// thing the one before it found. `gone` is how far it was.
vec4 mirror_seen(float n, vec3 at, vec3 way, float rough, out float gone) {
    vec3 from = at - frame.mirrors[int(n)].xyz;
    float along = dot(from, way), away = dot(from, from);
    float reach = mirror_reach(n, way);
    for (int k = 0; k < 4; k++) {
        gone = max(sqrt(max(along * along - away + reach * reach, 0.0)) - along, 0.0005);
        reach = mirror_reach(n, from + way * gone);
    }
    // As wide as the shine spreads by the time it gets there.
    float wide = max(rough * rough * gone / max(reach, 0.01), 0.004);
    float level = log2(wide * 256.0 * 1.3);
    return textureLod(samplerCubeArray(mirrored, smooth_sampler), vec4(from + way * gone, n), level);
}

// What a polished thing sees round it, out of the mirrors nearest to it. For the
// room, and for anything as flat as a pane, those that only see the room: what
// is near would show that it was drawn from elsewhere.
vec3 around(vec3 at, vec3 way, vec3 n, float rough) {
    int whole = int(frame.mirrors[0].w), room = int(frame.mirrors[1].w);
    bool far = (shape.flags & (16u | 32u | 128u)) != 0u && room > 0;
    int first = far ? whole : 0, end = far ? whole + room : whole;
    High high = high_windows(at, way, n, rough);
    if (end == first) return NIGHT_SKY + high.straight + high.aside;
    float nearest = 1e9;
    for (int k = first; k < end; k++) nearest = min(nearest, distance(at, frame.mirrors[k].xyz));
    vec3 found = vec3(0.0);
    float total = 0.0;
    for (int k = first; k < end; k++) {
        float share = max(1.0 - distance(at, frame.mirrors[k].xyz) / (nearest * 1.6 + 0.01), 0.0);
        if (share <= 0.0) continue;
        share *= share;
        float gone;
        vec4 seen = mirror_seen(float(k), at, way, rough, gone);
        // With another program working on the card, RADV 26.3 now and then
        // leaves part of a mirror spoiled: a point that isn't a number would
        // spread over the picture.
        if (any(isnan(seen)) || any(isinf(seen))) seen = vec4(0.0);
        float empty = 1.0 - min(seen.a, 1.0);
        // A window is seen when the mirror found nothing before it.
        float open = max(smoothstep(high.far - 0.6, high.far - 0.2, gone), empty);
        found += share * (seen.rgb + high.straight * open + NIGHT_SKY * empty);
        total += share;
    }
    return found / total + high.aside;
}
