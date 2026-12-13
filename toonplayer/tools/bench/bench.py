#!/usr/bin/env python3
"""Benchmark every filter x mode x resolution on this machine and write a table.

  python tools/bench/bench.py                       # synthetic 720p+1080p clips (made with ffmpeg)
  python tools/bench/bench.py --video my.mp4        # your own footage, native resolution
  python tools/bench/bench.py --mpv "C:\\path\\mpv.exe" --hwdec no --frames 500

Frames are rendered un-timed (as fast as possible, no audio, vsync off), so frame time = how long
this PC needs per frame: real-time 30 fps needs <= 33.3 ms, 60 fps needs <= 16.7 ms (check p99).
Send me BENCHMARK_<machine>.md (it is written to tools/bench/out/).
"""
import argparse, csv, json, os, platform, subprocess, sys, tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "out"


def sh(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def gpu_names():
    if platform.system() == "Windows":
        out = sh(["powershell", "-NoProfile", "-Command",
                  "(Get-CimInstance Win32_VideoController | Select -Expand Name) -join '; '"])
        return out or "unknown"
    return sh(["sh", "-c", "lspci | grep -iE 'vga|3d' | cut -d: -f3- | paste -sd';'"]) or "unknown"


def make_clip(path, w, h, ffmpeg):
    """Synthetic but non-trivial: moving test pattern + temporal noise (grain), H.264 yuv420p."""
    if path.exists():
        return
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi",
                    "-i", f"testsrc2=size={w}x{h}:rate=30:duration=12,noise=alls=12:allf=t+u",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(path)], check=True)


def run_one(mpv, clip, shader, opts, a, tag):
    out_json = Path(tempfile.gettempdir()) / f"toonbench_{os.getpid()}.json"
    if out_json.exists():
        out_json.unlink()
    cmd = [str(mpv), "--no-config", "--no-audio", "--no-terminal", "--vo=gpu-next", f"--gpu-api={a.gpu_api}",
           f"--hwdec={a.hwdec}", "--untimed", "--video-sync=desync", "--framedrop=no", "--osd-level=0",
           "--force-window=yes", "--geometry=50%x50%", "--d3d11-sync-interval=0", "--vo-passes=yes" if False else "--no-osc",
           "--loop-file=inf", f"--script={HERE / 'bench.lua'}",
           f"--script-opts=bench-out={out_json},bench-frames={a.frames},bench-warmup=30"]
    if shader:
        cmd.append(f"--glsl-shaders={shader}")
        cmd.append("--glsl-shader-opts=" + ",".join(f"{k}={v}" for k, v in opts.items()))
    cmd.append(str(clip))
    subprocess.run(cmd, capture_output=True, timeout=300)
    if not out_json.exists():
        raise RuntimeError(f"no result for {tag}")
    return json.loads(out_json.read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mpv", default=str(ROOT / "dev" / "mpv" / "mpv.exe"))
    ap.add_argument("--video", action="append", help="clip(s) to use instead of synthetic ones")
    ap.add_argument("--sizes", default="1280x720,1920x1080")
    ap.add_argument("--frames", type=int, default=300)
    ap.add_argument("--hwdec", default="auto-safe")
    ap.add_argument("--gpu-api", default="d3d11")
    ap.add_argument("--style", default=None, help="style name (default: each filter's default style)")
    ap.add_argument("--filters", default="", help="comma list of filter ids (default: all)")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--name", default=platform.node() or "machine")
    a = ap.parse_args()

    sys.path.insert(0, str(ROOT / "tools"))
    import gen_shaders
    manifest = gen_shaders.build()
    OUT.mkdir(exist_ok=True)

    clips = []
    if a.video:
        clips = [(Path(v), "native") for v in a.video]
    else:
        for s in a.sizes.split(","):
            w, h = map(int, s.split("x"))
            p = OUT / f"synthetic_{w}x{h}.mp4"
            make_clip(p, w, h, a.ffmpeg)
            clips.append((p, s))

    mpv_ver = sh([a.mpv, "--version"]).splitlines()[0] if Path(a.mpv).exists() else "?"
    rows = []
    for clip, label in clips:
        base = run_one(a.mpv, clip, None, {}, a, "baseline")
        rows.append(("(no filter)", "-", f"{base['width']}x{base['height']}", base))
        print(f"{clip.name}: baseline avg {base['avg_ms']:.2f} ms")
        for f in manifest["filters"]:
            if a.filters and f["id"] not in a.filters.split(","):
                continue
            style = a.style or f["default_style"]
            params = {k: p["default"] for k, p in f["params"].items()}
            params.update(f["styles"][style])
            opts = {f"{f['id']}_{k}": v for k, v in params.items()}
            for mode in f["cost"]:
                shader = ROOT / "portable_config" / "shaders" / f"{f['id']}_{mode}.glsl"
                r = run_one(a.mpv, clip, shader, opts, a, f"{f['id']}/{mode}")
                rows.append((f["id"], mode, f"{r['width']}x{r['height']}", r))
                print(f"  {f['id']:10s} {mode:9s} avg {r['avg_ms']:.2f}  p99 {r['p99_ms']:.2f} ms")

    lines = [f"# ToonPlayer benchmark: {a.name} ({date.today()})", "",
             f"- GPU(s): {gpu_names()}", f"- OS: {platform.platform()}", f"- mpv: {mpv_ver}",
             f"- backend: gpu-api={a.gpu_api}, hwdec={a.hwdec}; {a.frames} frames per run (after 30 warm-up), un-timed, vsync off",
             f"- clips: {', '.join(c.name for c, _ in clips)}", "",
             "| filter | mode | resolution | avg ms | p50 ms | p99 ms | max ms | avg fps | GPU filter ms | dropped (vo/dec) | real-time 30 / 60 fps (by p99) |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for fid, mode, res, r in rows:
        fps = 1000 / r["avg_ms"] if r["avg_ms"] else 0
        rt = lambda t: "yes" if r["p99_ms"] <= t else "NO"
        lines.append(f"| {fid} | {mode} | {res} | {r['avg_ms']:.2f} | {r['p50_ms']:.2f} | {r['p99_ms']:.2f} | {r['max_ms']:.2f} | "
                     f"{fps:.0f} | {r['gpu_filter_ms']:.2f} | {r['vo_dropped']}/{r['dec_dropped']} | {rt(33.3)} / {rt(16.7)} |")
    md = OUT / f"BENCHMARK_{a.name}.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with open(OUT / f"BENCHMARK_{a.name}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["filter", "mode", "resolution", "avg_ms", "p50_ms", "p99_ms", "max_ms", "gpu_filter_ms", "vo_dropped", "dec_dropped"])
        for fid, mode, res, r in rows:
            w.writerow([fid, mode, res, f"{r['avg_ms']:.3f}", f"{r['p50_ms']:.3f}", f"{r['p99_ms']:.3f}", f"{r['max_ms']:.3f}",
                        f"{r['gpu_filter_ms']:.3f}", r["vo_dropped"], r["dec_dropped"]])
    print("\n" + "\n".join(lines) + f"\n\nWritten: {md}")


if __name__ == "__main__":
    main()
