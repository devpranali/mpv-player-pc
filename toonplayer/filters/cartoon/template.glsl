// Cartoon filter template. Token syntax is documented at the top of tools/gen_shaders.py.

//!HOOK MAIN
//!BIND HOOKED
//!SAVE {{id}}_smooth
//!WIDTH HOOKED.w {{DIV}} /
//!HEIGHT HOOKED.h {{DIV}} /
//!DESC cartoon: edge-preserving smoothing
@include bilateral
vec4 hook() {
    return vec4(bilateral(HOOKED_pos, HOOKED_pt * float({{DIV}}), {{smooth_range}}), 1.0);
}

//!HOOK MAIN
//!BIND HOOKED
//!BIND {{id}}_smooth
//!DESC cartoon: OKLab banding + outlines
@include oklab
@include gamut
@include edges
float soft_band(float L) {
    float x = L * {{bands}};
    float f = floor(x);
    float w = {{band_soft}};
    return (f + smoothstep(0.5 - w, 0.5 + w, x - f)) / {{bands}};
}
vec4 hook() {
    vec4 orig = HOOKED_tex(HOOKED_pos);
    if ({{intensity}} <= 0.0) return orig;

    vec2 p = HOOKED_pos;
    vec3 sm = {{id}}_smooth_tex(p).rgb;
    vec3 lab = srgb_to_oklab(sm);

    // outlines: Sobel on the smoothed image (grain does not reach the edge detector)
    vec2 o = {{id}}_smooth_pt * {{outline_width}};
    float tl = luma709({{id}}_smooth_tex(p + o * vec2(-1.0, -1.0)).rgb);
    float tc = luma709({{id}}_smooth_tex(p + o * vec2( 0.0, -1.0)).rgb);
    float tr = luma709({{id}}_smooth_tex(p + o * vec2( 1.0, -1.0)).rgb);
    float ml = luma709({{id}}_smooth_tex(p + o * vec2(-1.0,  0.0)).rgb);
    float mr = luma709({{id}}_smooth_tex(p + o * vec2( 1.0,  0.0)).rgb);
    float bl = luma709({{id}}_smooth_tex(p + o * vec2(-1.0,  1.0)).rgb);
    float bc = luma709({{id}}_smooth_tex(p + o * vec2( 0.0,  1.0)).rgb);
    float br = luma709({{id}}_smooth_tex(p + o * vec2( 1.0,  1.0)).rgb);
    float edge = smoothstep({{outline_thresh}}, {{outline_thresh}} + {{outline_soft}},
                            sobel_mag(tl, tc, tr, ml, mr, bl, bc, br));
    float ink = edge * {{outline}};

    // lightness only: band L, keep (a,b) direction = hue
    float Lq = soft_band(lab.x);
    vec2 ab = lab.yz;
    if ({{detail}} > 0.0) {
        vec3 lo = srgb_to_oklab(orig.rgb);
        Lq += {{detail}} * (lo.x - lab.x);
        ab += {{detail}} * (lo.yz - lab.yz);
    }
    ab *= {{saturation}};
    Lq *= 1.0 - ink * {{outline_dark}};          // ink = darker version of local colour

    vec3 rgb = lin_to_srgb(oklab_to_lin_gm(vec3(Lq, ab)));
    return vec4(mix(orig.rgb, rgb, {{intensity}}), orig.a);
}
