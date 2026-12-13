// Shared: edge detection helpers (operate on already-fetched samples).
float luma709(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
// Sobel gradient magnitude scaled so a unit step in luma gives ~1.0.
float sobel_mag(float tl, float tc, float tr, float ml, float mr, float bl, float bc, float br) {
    float gx = (tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl);
    float gy = (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr);
    return sqrt(gx * gx + gy * gy) * 0.25;
}
