// How far each thing is from the torch, written by hand and a little further
// than it is, so that nothing shades itself: more the more aslant it is, up to
// a millimetre and a half. With no end to it, as the card has it, the rim of
// every round thing would be so far back that its shadow came out smaller.
//
// By hand, because left to the card RDNA 4 keeps it packed by planes, and gives
// it back with another last decimal now and then: enough for a point on the edge
// of a shadow to be in it in one picture and out of it in the next one of the
// very same thing. A test that compares pictures can't have that.

// It never comes nearer than what the card works out, so what is hidden can
// still be skipped.
layout(depth_less) out float gl_FragDepth;

// The nearest the torch's map sees, in metres: see `Drawing::told`.
const float LIT_NEAREST = 0.15;

float behind() {
    float z = gl_FragCoord.z;
    float aslant = 1.5 * max(abs(dFdx(z)), abs(dFdy(z)));
    return z * 0.999999 - min(aslant, z * z / LIT_NEAREST * 0.0015);
}
