#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
#include "common.glsl"
#include "standing.glsl"

layout(location = 0) in vec3 point;

void main() {
    gl_Position = frame.lit * vec4(standing(point), 1.0);
}
