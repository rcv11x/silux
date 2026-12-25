#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// Where the torch's light falls, turned into a few small lamps: sixteen for its
// spot and sixteen for what spills round it. Each has a column: where it is and
// how big, which way it faces, and what it sends on.

layout(location = 0) out vec4 lamp;

const int FINE = 16;
// It only bounces once here, and in a room it goes on: what the rest adds, for
// walls as light as the museum's.
const float AROUND = 1.55;

// The point of the scene the torch sees at `uv`, from the torch.
vec3 lit_at(vec2 uv, vec3 right, vec3 down) {
    float depth = textureLod(sampler2D(shadow_map, exact_sampler), uv, 0.0).r;
    vec2 on = uv * 2.0 - 1.0;
    return (frame.torch_way.xyz + right * on.x + down * on.y) * frame.lit[3][2] / max(depth, 0.012);
}

void main() {
    int which = int(gl_FragCoord.x), row = int(gl_FragCoord.y);
    vec3 right = vec3(frame.lit[0][0], frame.lit[1][0], frame.lit[2][0]);
    vec3 down = vec3(frame.lit[0][1], frame.lit[1][1], frame.lit[2][1]);
    float zoom = length(right);
    right /= zoom * zoom;
    down /= zoom * zoom;
    // The spot takes up the middle of what the torch sees.
    float spot = 0.5 * zoom * sqrt(1.0 / (frame.torch_cone.x * frame.torch_cone.x) - 1.0) + 0.02;
    bool inside = which < 16;
    float side = inside ? 2.0 * spot : 1.0;
    vec2 corner = vec2(0.5 - side * 0.5) + vec2(which % 4, (which / 4) % 4) * side / 4.0;
    float step = side / float(4 * FINE);

    vec3 flux = vec3(0.0), place = vec3(0.0), faces = vec3(0.0);
    float weight = 0.0, area = 0.0;
    for (int y = 0; y < FINE; y++)
        for (int x = 0; x < FINE; x++) {
            vec2 uv = corner + (vec2(x, y) + 0.5) * step;
            if (!inside && max(abs(uv.x - 0.5), abs(uv.y - 0.5)) < spot) continue;
            vec3 at = lit_at(uv, right, down);
            float ahead = dot(at, frame.torch_way.xyz), far = length(at);
            // Across and down for each metre ahead, as the map has it.
            vec3 share = of_the_reflector((uv * 2.0 - 1.0) / zoom).rgb;
            // Nothing is lit so far away that it matters here.
            if (share.r <= 0.0 || far > 9.0) continue;
            vec3 across = lit_at(uv + vec2(step, 0.0), right, down) - at;
            vec3 below = lit_at(uv + vec2(0.0, step), right, down) - at;
            vec3 n = cross(across, below);
            float size = length(n);
            if (size <= 0.0) continue;
            n *= dot(n, at) > 0.0 ? -1.0 / size : 1.0 / size;
            // What a point of the picture takes of all there is to see.
            float straight = ahead / far, angle = pow(2.0 * step / zoom, 2.0) * straight * straight * straight;
            vec3 sent = textureLod(sampler2D(thrown, exact_sampler), uv, 0.0).rgb * share * angle;
            float much = dot(sent, vec3(0.3, 0.6, 0.1)) + 1e-12;
            flux += sent;
            place += at * much;
            faces += n * much;
            weight += much;
            area += angle * far * far / max(dot(n, -at) / far, 0.15);
        }
    if (weight <= 0.0) lamp = vec4(0.0);
    else if (row == 0) lamp = vec4(frame.torch_at.xyz + place / weight, area);
    else if (row == 1) lamp = vec4(faces / max(length(faces), 1e-12), 1.0);
    else lamp = vec4(flux * AROUND * frame.torch_at.w, 1.0);
}
