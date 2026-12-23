#version 460

// How far each thing is from the torch, written by hand and a hair further than
// it is. Left to the card, RDNA 4 keeps it packed by planes, and gives it back
// with another last decimal now and then: enough for a point on the edge of a
// shadow to be in it in one picture and out of it in the next one of the very
// same thing. A test that compares pictures can't have that.

// It never comes nearer than what the card works out, so what is hidden can
// still be skipped.
layout(depth_less) out float gl_FragDepth;

void main() {
    // Any less, and the driver sees that it is the same and takes it out.
    gl_FragDepth = gl_FragCoord.z * 0.999999;
}
