// Shared: gamut mapping by chroma reduction (hue and lightness are kept).
// Needs oklab.glsl and the define GM_ITER (solver steps).
// g(t) = worst channel overshoot of (L, a*t, b*t) outside [0,1]. We solve g(t) = eps for the
// largest in-gamut chroma scale t using the Illinois variant of regula falsi (converges from
// both sides). The result varies continuously with the input colour, so few iterations give
// small errors instead of the visible jumps plain bisection produces. The final value is the
// last secant estimate; a tiny remaining overshoot is clamped.
float gm_over(vec3 c) {
    return max(max(c.r, max(c.g, c.b)) - 1.0, -min(c.r, min(c.g, c.b)));
}
vec3 oklab_to_lin_gm(vec3 lab) {
    lab.x = clamp(lab.x, 0.0, 1.0);
    vec3 rgb = oklab_to_lin(lab);
    float eps = 0.0004;
    float g1 = gm_over(rgb);
    if (g1 <= eps) return clamp(rgb, 0.0, 1.0);
    float lo = 0.0, hi = 1.0;
    float glo = gm_over(oklab_to_lin(vec3(lab.x, 0.0, 0.0))) - eps;   // <= 0
    float ghi = g1 - eps;                                                // > 0
    int side = 0;
    for (int i = 0; i < {{GM_ITER}}; i++) {
        float t = lo + (hi - lo) * (-glo) / max(ghi - glo, 1e-9);
        float g = gm_over(oklab_to_lin(vec3(lab.x, lab.yz * t))) - eps;
        if (g <= 0.0) { lo = t; glo = g; if (side == -1) ghi *= 0.5; side = -1; }
        else          { hi = t; ghi = g; if (side ==  1) glo *= 0.5; side =  1; }
    }
    float tf = lo + (hi - lo) * (-glo) / max(ghi - glo, 1e-9);
    return clamp(oklab_to_lin(vec3(lab.x, lab.yz * tf)), 0.0, 1.0);
}
