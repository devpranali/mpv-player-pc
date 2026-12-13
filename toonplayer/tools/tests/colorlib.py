"""CPU colour math (numpy, float64) mirroring lib/oklab.glsl and lib/gamut.glsl."""
import numpy as np


def srgb_to_lin(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.maximum(c, 0.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])
_M2I = np.array([[1.0, 0.3963377774, 0.2158037573],
                 [1.0, -0.1055613458, -0.0638541728],
                 [1.0, -0.0894841775, -1.2914855480]])
_M1I = np.array([[4.0767416621, -3.3077115913, 0.2309699292],
                 [-1.2684380046, 2.6097574011, -0.3413193965],
                 [-0.0041960863, -0.7034186147, 1.7076147010]])


def lin_to_oklab(c):
    q = np.cbrt(np.maximum(c @ _M1.T, 0.0))
    return q @ _M2.T


def oklab_to_lin(lab):
    return ((lab @ _M2I.T) ** 3) @ _M1I.T


def srgb_to_oklab(c):
    return lin_to_oklab(srgb_to_lin(c))


def gm_over(c):
    return np.maximum(c.max(axis=-1) - 1.0, -c.min(axis=-1))


def oklab_to_lin_gm(lab, iters):
    """Chroma-reduction gamut map (Illinois regula falsi on the overshoot), same as the shader."""
    lab = np.array(lab, dtype=np.float64)
    lab[..., 0] = np.clip(lab[..., 0], 0.0, 1.0)
    rgb = oklab_to_lin(lab)
    eps = 0.0004
    g1 = gm_over(rgb)
    ok = g1 <= eps
    gray = lab.copy()
    gray[..., 1:] = 0.0
    shp = lab.shape[:-1]
    lo, hi = np.zeros(shp), np.ones(shp)
    glo = gm_over(oklab_to_lin(gray)) - eps
    ghi = g1 - eps
    side = np.zeros(shp, int)

    def scaled(t):
        s = lab.copy()
        s[..., 1:] *= t[..., None]
        return s

    for _ in range(iters):
        t = lo + (hi - lo) * (-glo) / np.maximum(ghi - glo, 1e-9)
        g = gm_over(oklab_to_lin(scaled(t))) - eps
        inside = g <= 0.0
        ghi = np.where(inside & (side == -1), ghi * 0.5, ghi)
        glo = np.where(~inside & (side == 1), glo * 0.5, glo)
        lo, glo = np.where(inside, t, lo), np.where(inside, g, glo)
        hi, ghi = np.where(inside, hi, t), np.where(inside, ghi, g)
        side = np.where(inside, -1, 1)
    tf = lo + (hi - lo) * (-glo) / np.maximum(ghi - glo, 1e-9)
    return np.clip(np.where(ok[..., None], rgb, oklab_to_lin(scaled(tf))), 0.0, 1.0)


def hue_deg(lab):
    return np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))


def chroma(lab):
    return np.hypot(lab[..., 1], lab[..., 2])
