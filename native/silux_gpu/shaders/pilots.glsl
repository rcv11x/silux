// The pilots of the room of the servers, as they are drawn and as a ray finds them in the glass
// of the other side. See `pilots.rs`. After `frame.glsl`.

float chance_of(float one, float other) {
    return fract(sin(one * 12.9898 + other * 78.233) * 43758.5453);
}

// How bright one is now. `told`: whether it has work to do, 1, or is only there to say that all
// is well, 2; and a number of its own. They wake up before whoever comes in, from the door to
// the end and each in its own moment; those of the ones that never sleep were on already. And
// then each has its own pace: some are always on, some come and go as there is work for them,
// and some go slowly up and down. None changes three times in a second.
float of_a_pilot(vec3 told, vec3 there) {
    const float DOOR = 20.84;
    float now = frame.moon_light.w, own = told.y, since = frame.apart.w, kind = fract(own * 7.31);
    float wakes = 0.4 + 0.27 * max(there.x - DOOR, 0.0) + (told.x > 1.5 ? 0.0 : 1.4 * fract(own * 5.17));
    float on = own < 0.12 && told.x < 1.5 ? 1.0 : smoothstep(0.0, 0.12, since - wakes);
    if (on <= 0.0) return 0.0;
    if (told.x > 1.5) return on * (0.88 + 0.12 * sin(now * 0.9 + 0.6 * there.x));
    // They are smaller than a point of the picture from a few steps away, and still are what one
    // sees of the room: a real one is brighter than anything it lights.
    on *= 2.8;
    if (kind < 0.40) return 0.85 * on;
    if (kind < 0.82) {
        float pace = 0.8 + 1.5 * fract(own * 13.7);
        return on * mix(0.05, 1.15, step(0.44, chance_of(floor(now * pace + own * 19.0), own)));
    }
    return on * (0.30 + 0.70 * smoothstep(-0.6, 0.8, sin(now * (1.1 + 1.6 * own) + own * 40.0)));
}
