// Shared: edge-preserving (bilateral) blur of the bound texture HOOKED.
// Defines: BIL_R (tap radius), BIL_STEP (tap spacing in source texels).
// sigma_r = colour sigma in gamma-encoded RGB units.
vec3 bilateral(vec2 pos, vec2 pt, float sigma_r) {
    vec3 c0 = HOOKED_tex(pos).rgb;
    float inv_r = 1.0 / (2.0 * sigma_r * sigma_r + 1e-6);
    float inv_s = 1.0 / (2.0 * float({{BIL_R}} * {{BIL_R}}) * 0.5625 + 1e-6);
    vec3 acc = vec3(0.0);
    float wsum = 0.0;
    for (int j = -{{BIL_R}}; j <= {{BIL_R}}; j++) {
        for (int i = -{{BIL_R}}; i <= {{BIL_R}}; i++) {
            vec3 c = HOOKED_tex(pos + pt * vec2(float(i), float(j)) * float({{BIL_STEP}})).rgb;
            vec3 d = c - c0;
            float w = exp(-(dot(d, d) * inv_r + float(i * i + j * j) * inv_s));
            acc += c * w;
            wsum += w;
        }
    }
    return acc / wsum;
}
