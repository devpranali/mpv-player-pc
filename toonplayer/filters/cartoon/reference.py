"""CPU reference for the cartoon colour pipeline.

Valid where the smoothing is the identity (locally constant colour) and no edge is present,
with outline = 0 and detail = 0: then output = band(L), chroma * saturation, gamut-mapped.
"""
import numpy as np
import colorlib as cl


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def reference(rgb, p, d):
    """rgb: float array (...,3) in [0,1] (gamma-encoded). p: params. d: mode defines."""
    lab = cl.srgb_to_oklab(rgb)
    x = lab[..., 0] * p["bands"]
    f = np.floor(x)
    Lq = (f + smoothstep(0.5 - p["band_soft"], 0.5 + p["band_soft"], x - f)) / p["bands"]
    out = np.concatenate([Lq[..., None], lab[..., 1:] * p["saturation"]], axis=-1)
    srgb = cl.lin_to_srgb(cl.oklab_to_lin_gm(out, d["GM_ITER"]))
    return np.clip(srgb, 0.0, 1.0)


def sensitive(rgb, p):
    """Mask of colours whose lightness sits on a band transition (steep output slope)."""
    x = cl.srgb_to_oklab(rgb)[..., 0] * p["bands"]
    return np.abs((x - np.floor(x)) - 0.5) < p["band_soft"] + 0.03
