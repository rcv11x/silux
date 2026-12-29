// The pilots of the room of the servers, as they are drawn and as a ray finds them in the glass
// of the other side. See `pilots.rs`. After `frame.glsl`.

float chance_of(float one, float other) {
    return fract(sin(one * 12.9898 + other * 78.233) * 43758.5453);
}

// How much work there is for whatever is at that height of that cabinet, from nought to one: it
// comes in fits, and what is in one unit has it at the same time.
float work_of(vec3 there, float now) {
    const float UNIT = 0.04445, RACK = 0.60;
    float which = chance_of(floor(there.z / UNIT + 0.38), floor(there.x / RACK) + (there.y > 4.4 ? 40.0 : 0.0));
    float goes = now * (0.35 + 0.50 * which) + which * 61.0, step_of = floor(goes), part = fract(goes);
    float work = mix(chance_of(step_of, which), chance_of(step_of + 1.0, which), part * part * (3.0 - 2.0 * part));
    return smoothstep(0.22, 0.74, work);
}

// How bright one is now. `told`: whether it has work to do or, over a half, is only there to say
// that all is well; and a number of its own (`pack_museum.told_to_pilots`). They wake up before
// whoever comes in, from the door to the end and each in its own moment; those of the ones that
// never sleep were on already. And then each has its own pace, that is only of the moment it is
// and is the same in every round: some are always on, most blink as what they are of reads,
// writes or sends, and a few beat like a heart. Those that blink do so many times in a second.
// Each is a couple of millimetres wide, so of the picture hardly anything changes at once:
// `flashes.py` says how much.
float of_a_pilot(vec3 told, vec3 there) {
    const float DOOR = 20.84;
    float now = frame.moon_light.w, own = told.y, since = frame.apart.w, kind = fract(own * 7.31);
    bool only_says = told.x > 0.6;
    float wakes = 0.4 + 0.27 * max(there.x - DOOR, 0.0) + (only_says ? 0.0 : 1.4 * fract(own * 5.17));
    float on = own < 0.12 && !only_says ? 1.0 : smoothstep(0.0, 0.12, since - wakes);
    if (on <= 0.0) return 0.0;
    if (only_says) return on * (0.88 + 0.12 * sin(now * 0.9 + 0.6 * there.x));
    // They are smaller than a point of the picture from a few steps away, and still are what one
    // sees of the room: a real one is brighter than anything it lights.
    on *= 2.8 + 4.0 * smoothstep(2.0, 7.0, distance(there, frame.eye.xyz));
    if (kind < 0.20) return 0.85 * on;
    if (kind < 0.88) {
        float pace = 6.0 + 7.0 * fract(own * 13.7), work = work_of(there, now);
        float chance = chance_of(floor(now * pace + own * 19.0), own);
        // Those of the discs are dark until there is something to do; those of the net are on
        // until something goes by.
        bool lit = kind < 0.58 ? chance < mix(0.03, 0.72, work) : chance > mix(0.02, 0.60, work);
        // Out is out: a twentieth of what they give is still as white as all of it.
        return lit ? on : 0.0;
    }
    float beat = fract(now / (1.5 + 0.9 * fract(own * 23.3)) + own * 7.0);
    return on * mix(0.0, 1.0, max(smoothstep(0.05, 0.0, abs(beat - 0.10)), smoothstep(0.05, 0.0, abs(beat - 0.26))));
}
