#version 460
#extension GL_GOOGLE_include_directive : require
#include "behind.glsl"

void main() {
    gl_FragDepth = behind();
}
