// Rays: what is in the way of one, and what one that bounces off something
// polished gets to see. What they are traced through is made in `rays.rs`. The
// glass isn't there, so they go on through it.

#extension GL_EXT_ray_query : require

layout(set = 0, binding = 29) uniform accelerationStructureEXT all_of_it;

// Whether something is between a point and another, `most` metres that way.
bool in_the_way(vec3 from, vec3 way, float most) {
    rayQueryEXT ray;
    rayQueryInitializeEXT(ray, all_of_it, gl_RayFlagsTerminateOnFirstHitEXT | gl_RayFlagsOpaqueEXT, 0xFF, from, 0.0, way, most);
    while (rayQueryProceedEXT(ray)) {}
    return rayQueryGetIntersectionTypeEXT(ray, true) != gl_RayQueryCommittedIntersectionNoneEXT;
}

// Chance for each point and each picture (PCG, as in `chance.glsl`).
vec2 dice(vec2 point, float turn) {
    uvec3 v = uvec3(uvec2(point), uint(turn) + 1u) * 1664525u + 1013904223u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    return vec2(v.xy) / 4294967295.0;
}
