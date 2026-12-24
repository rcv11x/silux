// The colours of what has lines closer together than a hair: a disc's tracks and
// a wafer's circuits. The same sums as `pieces/optics.py`: between where a light
// is and where the eye is, one wavelength has all of its waves in step.

// What a wavelength looks like, in nanometres, for a screen: the eye's three
// curves (Wyman, Sloan and Shirley, 2013), without what no screen can show.
float lobe(float nm, float middle, float below, float above) {
    float off = (nm - middle) / (nm < middle ? below : above);
    return exp(-0.5 * off * off);
}

vec3 of_wave(float nm) {
    float x = 1.056 * lobe(nm, 599.8, 37.9, 31.0) + 0.362 * lobe(nm, 442.0, 16.0, 26.7) - 0.065 * lobe(nm, 501.1, 20.4, 26.2);
    float y = 0.821 * lobe(nm, 568.8, 46.9, 40.5) + 0.286 * lobe(nm, 530.9, 16.3, 31.1);
    float z = 1.217 * lobe(nm, 437.0, 11.8, 36.0) + 0.681 * lobe(nm, 459.0, 26.0, 13.8);
    return max(vec3(3.2406 * x - 1.5372 * y - 0.4986 * z, -0.9689 * x + 1.8758 * y + 0.0415 * z,
                    0.0557 * x - 0.2040 * y + 1.0570 * z), 0.0);
}

// What lines `spacing` nanometres apart, that repeat `across`, send to `v` of a
// light that comes from `l`. `wide`, how much of a circle the light takes up.
vec3 split_by(vec3 v, vec3 l, vec3 across, vec3 beside, float spacing, float wide) {
    vec3 both = v + l;
    float steps = abs(dot(both, across)) * spacing, off = dot(both, beside) / wide;
    float kept = exp(-off * off) + 0.05 / (1.0 + off * off);
    return (of_wave(steps) + 0.45 * of_wave(steps / 2.0) + 0.20 * of_wave(steps / 3.0)) * kept;
}

// The torch and, wider and fainter, the lamp over the case and the windows.
vec3 split_all(vec3 v, vec3 n, vec3 across, float spacing, vec3 of_torch, vec3 to_torch, vec3 around_it) {
    vec3 beside = normalize(cross(n, across));
    vec3 found = split_by(v, to_torch, across, beside, spacing, 0.09) * of_torch * 0.55;
    found += split_by(v, vec3(0.0, 0.0, 1.0), across, beside, spacing, 0.18) * around_it * 0.90;
    vec3 aside = normalize(cross(vec3(0.0, 0.0, 1.0), n) + vec3(0.0, 0.0, 1e-4));
    found += split_by(v, normalize(n + aside * 0.8 + vec3(0.0, 0.0, 0.5)), across, beside, spacing, 0.24) * around_it * 0.55;
    found += split_by(v, normalize(n - aside * 0.7 + vec3(0.0, 0.0, 0.3)), across, beside, spacing, 0.22) * around_it * 0.55;
    return found;
}
