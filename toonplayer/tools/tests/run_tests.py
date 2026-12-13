#!/usr/bin/env python3
"""Automated colour checks, looping over every filter in filters/*/.

For each filter and mode it renders real frames through mpv (vo=gpu-next, user shader) and checks:
  1. intensity=0 equals plain mpv output (max / mean abs difference, 8-bit levels)
  2. GPU result agrees with the CPU reference (if filters/<id>/reference.py exists), on a patch image
  3. hue shift (degrees) and chroma ratio on real footage (--video), for every style

Usage:  python tools/tests/run_tests.py --video path\\to\\clip.mp4 [--start 5] [--modes fast,balanced]
Needs:  dev/mpv/mpv.exe, numpy, Pillow.  Needs a GPU (or a software renderer) for vo=gpu-next.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))

import colorlib as cl  # noqa: E402
import gen_shaders  # noqa: E402
from render import render  # noqa: E402

OUT = HERE / "out"
PATCH = 80
GRID = (16, 9)


def make_patch_image(path):
    """144 flat colour patches: grays, primaries, saturated, pastel, dark, near-gamut-edge, random."""
    rng = np.random.default_rng(1234)
    cols = [(v, v, v) for v in np.linspace(0, 1, 16)]
    cols += [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (0, 1, 1), (1, 0, 1),
             (1, 0.5, 0), (0.5, 0, 1), (0, 0.5, 1), (0.2, 0.8, 0.2), (0.9, 0.1, 0.4), (0.05, 0.05, 0.9)]
    while len(cols) < GRID[0] * GRID[1]:
        cols.append(tuple(rng.random(3)))
    img = np.zeros((GRID[1] * PATCH, GRID[0] * PATCH, 3), np.uint8)
    for i, c in enumerate(cols):
        y, x = divmod(i, GRID[0])
        img[y * PATCH:(y + 1) * PATCH, x * PATCH:(x + 1) * PATCH] = np.round(np.array(c) * 255)
    Image.fromarray(img).save(path)
    return img


def load(path):
    return np.asarray(Image.open(path).convert("RGB"))


def interior_mask(shape, margin=18):
    m = np.zeros(shape[:2], bool)
    for gy in range(GRID[1]):
        for gx in range(GRID[0]):
            m[gy * PATCH + margin:(gy + 1) * PATCH - margin, gx * PATCH + margin:(gx + 1) * PATCH - margin] = True
    return m


def load_reference(fid):
    p = ROOT / "filters" / fid / "reference.py"
    if not p.is_file():
        return None, None
    spec = importlib.util.spec_from_file_location(f"ref_{fid}", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.reference, getattr(mod, "sensitive", None)


def prefixed(fid, d):
    return {f"{fid}_{k}": v for k, v in d.items()}


def pct(a, q):
    return float(np.percentile(a, q))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True, help="real footage for intensity-0 and hue/chroma tests")
    ap.add_argument("--start", type=float, default=5.0)
    ap.add_argument("--modes", default="")
    ap.add_argument("--gpu-api", default="d3d11")
    a = ap.parse_args()

    manifest = gen_shaders.build()
    OUT.mkdir(exist_ok=True)
    patch_png = OUT / "patches.png"
    make_patch_image(patch_png)
    mask = interior_mask((GRID[1] * PATCH, GRID[0] * PATCH))

    plain_video = load(render(a.video, OUT / "plain_video.png", start=a.start, gpu_api=a.gpu_api))
    plain_patch = load(render(patch_png, OUT / "plain_patch.png", gpu_api=a.gpu_api))
    assert plain_patch.shape[:2] == (GRID[1] * PATCH, GRID[0] * PATCH), plain_patch.shape
    print(f"video frame {plain_video.shape[1]}x{plain_video.shape[0]}; patch image {plain_patch.shape[1]}x{plain_patch.shape[0]}")
    print("mpv:", (ROOT / "dev" / "mpv" / "mpv.exe"))

    ident = HERE / "passthrough.glsl"
    ident_video = load(render(a.video, OUT / "ident_video.png", shader=ident, start=a.start, gpu_api=a.gpu_api))
    ident_patch = load(render(patch_png, OUT / "ident_patch.png", shader=ident, gpu_api=a.gpu_api))
    d = np.abs(ident_video.astype(int) - plain_video.astype(int))
    iv = (int(d.max()), 100 * float((d != 0).mean()))
    rows = [("(baseline)", "-", "identity user shader vs plain mpv (video)",
             f"max {iv[0]}, {iv[1]:.2f}% of values differ (mpv's own cost of any user shader)")]
    failures = []
    if int(np.abs(ident_patch.astype(int) - plain_patch.astype(int)).max()) > 1 or iv[0] > 1:
        failures.append("identity shader differs from plain mpv by more than 1 level")
    for f in manifest["filters"]:
        fid = f["id"]
        spec = json.loads((ROOT / "filters" / fid / "filter.json").read_text(encoding="utf-8"))
        defaults = {k: p["default"] for k, p in f["params"].items()}
        ref, sens_fn = load_reference(fid)
        modes = [m for m in f["cost"] if not a.modes or m in a.modes.split(",")]
        for mode in modes:
            shader = ROOT / "portable_config" / "shaders" / f"{fid}_{mode}.glsl"
            defines = spec["modes"][mode]["defines"]

            # 1. intensity = 0
            r = {}
            for name, src, plain, idn, kw in (("video", a.video, plain_video, ident_video, {"start": a.start}),
                                              ("patch", patch_png, plain_patch, ident_patch, {})):
                img = load(render(src, OUT / f"i0_{fid}_{mode}_{name}.png", shader=shader,
                                  opts=prefixed(fid, {"intensity": 0}), gpu_api=a.gpu_api, **kw))
                dp = np.abs(img.astype(int) - plain.astype(int))
                di = np.abs(img.astype(int) - idn.astype(int))
                r[name] = (int(dp.max()), float(dp.mean()), int(di.max()))
            for name in ("video", "patch"):
                rows.append((fid, mode, f"intensity=0 vs plain mpv ({name})",
                             f"max {r[name][0]}, mean {r[name][1]:.5f} levels; vs identity user shader: max {r[name][2]}"))
            if max(r["video"][2], r["patch"][2]) != 0 or max(r["video"][0], r["patch"][0]) > 1:
                failures.append(f"{fid}/{mode}: intensity=0 not equal to identity shader / >1 level from plain mpv")

            # 2. CPU reference on flat patches
            if ref:
                for label, over in (("default", {"outline": 0, "detail": 0}),
                                    ("heavy-gamut", {"outline": 0, "detail": 0, "saturation": 1.8, "bands": 4})):
                    p = {**defaults, **over}
                    gpu = load(render(patch_png, OUT / f"ref_{fid}_{mode}_{label}.png", shader=shader,
                                      opts=prefixed(fid, p), gpu_api=a.gpu_api)).astype(np.float64)
                    cpu = ref(plain_patch.astype(np.float64) / 255.0, p, defines) * 255.0
                    d_all = np.abs(gpu - cpu).max(axis=2)
                    sens = sens_fn(plain_patch.astype(np.float64) / 255.0, p) if sens_fn else np.zeros_like(mask)
                    calm, edge = mask & ~sens, mask & sens
                    rows.append((fid, mode, f"GPU vs CPU reference ({label}), steady colours",
                                 f"max {d_all[calm].max():.2f}, mean {d_all[calm].mean():.3f}, p99.9 {pct(d_all[calm], 99.9):.2f} (8-bit levels)"))
                    if edge.any():
                        rows.append((fid, mode, f"GPU vs CPU reference ({label}), colours on a band edge",
                                     f"max {d_all[edge].max():.2f}, mean {d_all[edge].mean():.3f} (output slope ~6x there: float16 noise is amplified)"))
                    if d_all[calm].max() > 4.0 or d_all[calm].mean() > 1.0:
                        failures.append(f"{fid}/{mode}/{label}: GPU vs CPU max {d_all[calm].max():.2f} / mean {d_all[calm].mean():.2f}")

        # 3. hue shift / chroma on real footage (balanced if available)
        hm = "balanced" if "balanced" in f["cost"] else list(f["cost"])[0]
        shader = ROOT / "portable_config" / "shaders" / f"{fid}_{hm}.glsl"
        lab_in = cl.srgb_to_oklab(plain_video / 255.0)
        for style, over in f["styles"].items():
            p = {**defaults, **over}
            out = load(render(a.video, OUT / f"hue_{fid}_{style.replace(' ', '_')}.png", shader=shader,
                              opts=prefixed(fid, p), start=a.start, gpu_api=a.gpu_api))
            lab_out = cl.srgb_to_oklab(out / 255.0)
            ci, co = cl.chroma(lab_in), cl.chroma(lab_out)
            sel = (ci > 0.04) & (co > 0.02)
            dh = np.abs((cl.hue_deg(lab_out) - cl.hue_deg(lab_in) + 180) % 360 - 180)[sel]
            rows.append((fid, f"{hm}/{style}", "hue shift on footage (deg)",
                         f"mean {dh.mean():.2f}, median {np.median(dh):.2f}, p95 {pct(dh, 95):.2f} "
                         f"({100*sel.mean():.0f}% of pixels measured)"))
            rows.append((fid, f"{hm}/{style}", "chroma ratio out/in",
                         f"total {co.sum()/ci.sum():.3f}, median per-pixel {np.median(co[sel]/ci[sel]):.3f}"))

    lines = ["| filter | mode | check | result |", "|---|---|---|---|"]
    lines += [f"| {a_} | {b} | {c} | {d} |" for a_, b, c, d in rows]
    report = "\n".join(lines)
    print("\n" + report)
    (OUT / "results.md").write_text(report + "\n", encoding="utf-8")
    if failures:
        print("\nFAILURES:\n  " + "\n  ".join(failures))
        sys.exit(1)
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
