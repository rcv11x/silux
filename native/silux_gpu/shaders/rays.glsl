// Rays: what they are traced through, which `rays.rs` makes, and which kinds of
// thing a ray can meet. The glass isn't there, so they go on through it.

#extension GL_EXT_ray_query : require

layout(set = 0, binding = 29) uniform accelerationStructureEXT all_of_it;

// What hides all that is behind it, and what only hides the torch.
// `CARD`, the ones with the text of each case: solid too, but in its own glass they would
// be a white stain over what one looks at. `LETS_BY`, the S of amber glass: it is seen in what
// shines, but the torch goes through it (`through_the_s`). `HIM`, the guard: only what comes off
// something that shines finds him, and he is never in his own light.
const uint SOLID = 1u, DIM = 2u, CARD = 4u, LETS_BY = 8u, HIM = 16u;
