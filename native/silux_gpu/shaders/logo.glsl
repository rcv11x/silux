// The S of Silux, flat: its shape, for whoever has to know what is glass and what isn't.

// The same numbers as `logo.py`, that checks them against the logo: the middle of the track,
// those of the rings, half as wide as the track is, how far a ring and its hole get, how
// thick the glass is and how much of its edges is cut away.
const vec2 TRACK[10] = vec2[](vec2(8.0, 20.0), vec2(-8.0, 20.0), vec2(-16.0, 12.0), vec2(-16.0, 8.0), vec2(-8.0, 0.0),
                              vec2(8.0, 0.0), vec2(16.0, -8.0), vec2(16.0, -12.0), vec2(8.0, -20.0), vec2(-8.0, -20.0));
const vec2 RING = vec2(16.0, 20.0);
const float TRACK_HALF = 4.0, RING_OUTER = 9.0, RING_HOLE = 3.9, GLASS_THICK = 7.5, GLASS_CUT = 2.2;
// What each unit of the way inside it takes of each colour: as in the processor's test, where
// the S lies on its lid in broad daylight, and half as much again, for it to be as amber in
// the dark.
const vec3 AMBER = vec3(0.0052, 0.0950, 0.3560);

// How far a place is from its edge, under nought inside, and from its middle line.
vec2 logo_at(vec2 p) {
    float track = 1e9;
    for (int k = 0; k < 9; k++) {
        vec2 way = TRACK[k + 1] - TRACK[k], off = p - TRACK[k];
        off -= way * clamp(dot(off, way) / dot(way, way), 0.0, 1.0);
        track = min(track, dot(off, off));
    }
    track = sqrt(track);
    // The two rings are the same one, half a turn round.
    float far = min(length(p - RING), length(p + RING));
    return vec2(min(track - TRACK_HALF, max(far - RING_OUTER, RING_HOLE - far)),
                min(track, abs(far - 0.5 * (RING_OUTER + RING_HOLE))));
}
