#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// What `throw.frag` leaves, where rays are traced: a ray from the torch to each place it looks
// at finds what there is, and none of the museum has to be drawn for so small a picture.

layout(location = 0) out vec4 sent;

// Points to a side: as `bounce.rs` has it.
const float SIDE = 256.0;

void main() {
    // As `gather.frag` finds where each of them is.
    vec3 right = vec3(frame.lit[0][0], frame.lit[1][0], frame.lit[2][0]);
    vec3 down = vec3(frame.lit[0][1], frame.lit[1][1], frame.lit[2][1]);
    vec2 on = gl_FragCoord.xy / SIDE * 2.0 - 1.0;
    vec3 way = frame.torch_way.xyz + right / dot(right, right) * on.x + down / dot(down, down) * on.y;
    sent = vec4(sent_on(frame.torch_at.xyz, normalize(way)), 1.0);
}
