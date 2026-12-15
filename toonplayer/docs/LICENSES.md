# Third-party components

| Component | Version | License | Use |
|---|---|---|---|
| mpv (prebuilt Windows build by shinchiro, not committed) | v0.42.0-269-gafd386480 | GPL-2.0+ (build has `gpl` enabled) | the player; run from `dev/mpv/` |
| uosc | 5.13.0 | LGPL-2.1 (`docs/LICENSE.uosc`) | on-screen UI, file browser, menus (`portable_config/scripts/uosc`, `fonts/`, `script-opts/uosc.conf`) |
| thumbfast | commit 330d25ff55 | MPL-2.0 (`docs/LICENSE.thumbfast`) | seek-bar thumbnails (`portable_config/scripts/thumbfast.lua`) |
| OKLab conversion (Bjorn Ottosson) | - | public domain / MIT | `lib/oklab.glsl` |
| Python 3, numpy, Pillow | dev tools only | PSF / BSD / HPND | generator and tests, not needed to play |
