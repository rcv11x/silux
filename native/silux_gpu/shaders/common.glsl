// What the programs that draw shapes share.

#include "frame.glsl"

layout(push_constant, scalar) uniform Shape {
    uint sheet;
    uint maps;      // which of the four are there
    uint kind;      // 0 has a sheet, 1 carries it in its corners, 2 is glass
    uint flags;     // 1 its own normals, 2 a valve, 4 its inside, 8 mica, 16 smoked, 32 a pane
    vec2 silver;    // between which heights a valve's mirror starts
} shape;

const vec3 NIGHT = vec3(0.50, 0.66, 1.0);

float over(float value, float low, float high, float soft) {
    return smoothstep(low - soft, low + soft, value) * (1.0 - smoothstep(high - soft, high + soft, value));
}

// What a polished thing sees round it: the panes in the roof, the high windows
// behind whoever looks and the ones at the left, as `room.py` has them.
vec3 around(vec3 at, vec3 way, float rough) {
    vec3 found = mix(vec3(0.004, 0.005, 0.008), vec3(0.010, 0.011, 0.015), 0.5 + 0.5 * way.z);
    if (way.z > 0.02) {
        float far = (3.54 - at.z) / way.z;
        vec2 hit = at.xy + way.xy * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = over(hit.x, -1.53, -0.67, soft) + over(hit.x, -0.43, 0.43, soft)
            + over(hit.x, 0.67, 1.53, soft);
        found += NIGHT * 0.55 * panes * over(hit.y, -0.30, 1.40, soft);
    }
    if (way.y < -0.02) {
        float far = (-3.94 - at.y) / way.y;
        vec2 hit = at.xz + way.xz * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = over(hit.x, -4.375, -3.625, soft) + over(hit.x, -2.975, -2.225, soft)
            + over(hit.x, -1.575, -0.825, soft) + over(hit.x, -0.175, 0.575, soft);
        found += NIGHT * 1.5 * panes * over(hit.y, 2.0, 3.15, soft);
    }
    if (way.x < -0.02) {
        float far = (-4.6 - at.x) / way.x;
        vec2 hit = at.yz + way.yz * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = 0.0;
        for (int k = 0; k < 6; k++) {
            float middle = -2.2 + 1.8 * float(k);
            panes += over(hit.x, middle - 0.5, middle + 0.5, soft);
        }
        found += NIGHT * 0.16 * panes * over(hit.y, 0.8, 3.0, soft);
    }
    return found;
}
