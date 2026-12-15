# ToonPlayer (mpv filter framework, filter #1: cartoon)

Real-time GLSL filters for [mpv](https://mpv.io). Shader-only: no extra player, no AI, fully offline.

## Run (development)
```
python tools\gen_shaders.py                      # generate shaders + manifest from filters/*
powershell -File dev\run.ps1 "C:\path\video.mp4" # prebuilt mpv in dev\mpv + this portable_config
```
Keys: `c` on/off, `v`/`V` next/prev style, `b` mode (fast/balanced/quality), `Ctrl+Up/Down` intensity,
`Alt+f`/`Alt+F` focus next/prev filter, `Alt+g` add/remove focused filter (stacking), `Ctrl+a` auto quality.
UI (uosc + thumbfast): right-click or `MENU` = menu, `T` = filter menu, `Ctrl+o` = open file/folder browser,
`s` subtitles, `a` audio tracks, `p` playlist, `<` / `>` previous/next video in folder.

## Tests
```
python tools\tests\run_tests.py --video "C:\path\clip.mp4"
```
Loops over every filter and mode: intensity=0 vs plain mpv, GPU vs numpy CPU reference, hue shift / chroma ratio.

## Add a filter
Create `filters/<id>/` with `filter.json` (params with default/min/max, styles, modes with `defines`),
`template.glsl` (tokens `{{id}}`, `{{param}}`, `{{DEFINE}}`, `@include name` for `lib/name.glsl`) and optionally
`reference.py` (CPU reference). Run `tools\gen_shaders.py`. `toon.lua` needs no change. Use `filters/cartoon/` as the example.

## Status / limits
- Benchmark script (`tools/bench`) is NOT working yet: mpv still paces playback in real time, so frame times are not measured.
- Previous-frame access (temporal smoothing) in user shaders: not yet investigated.
- HDR (PQ/HLG) video: effect is switched off with a message. SDR/BT.709 only.
