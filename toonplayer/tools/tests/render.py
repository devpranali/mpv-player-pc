"""Render one frame of a video/image through mpv (optionally with shaders) to a PNG."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MPV = ROOT / "dev" / "mpv" / "mpv.exe"
SHOT_LUA = Path(__file__).with_name("shot.lua")


def render(src, out, shader=None, opts=None, start=None, gpu_api="d3d11", extra=()):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    cmd = [str(MPV), "--no-config", "--no-audio", "--no-terminal", "--vo=gpu-next",
           f"--gpu-api={gpu_api}", "--hwdec=no", "--pause", "--keep-open=yes",
           "--force-window=yes", "--geometry=50%x50%", "--osd-level=0", "--sub-auto=no",
           f"--script={SHOT_LUA}", f"--script-opts=shot-out={out}"]
    if start is not None:
        cmd.append(f"--start={start}")
    if shader:
        cmd.append(f"--glsl-shaders={shader}")
    if opts:
        cmd.append("--glsl-shader-opts=" + ",".join(f"{k}={v}" for k, v in opts.items()))
    cmd += list(extra) + [str(src)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if not out.exists():
        raise RuntimeError(f"mpv produced no screenshot (exit {r.returncode}):\n{r.stdout}\n{r.stderr}")
    return out
