---
name: craftsman-hdmi-6bit-live
description: Run and integrate the zero-dependency Craftsman HDMI 6-Bit Live Engine v2.0.0 localhost USB HDMI capture server with Stage 0 Pre-Ingest 0.500 ms timing stabilization, MMCSS Pro Audio, and WebGL2/WebAudio DSP.
license: MPL-2.0
author: jk / jksakkiw (Team Craftsman)
repository: https://github.com/coco12342343456/craftsman-hdmi-6bit-live
---

# Craftsman HDMI 6-Bit Live Engine Skill (`v2.0.0` — `MPL-2.0`)

## When to Use
Use this skill when previewing or streaming USB HDMI capture devices (such as UVC MS2109 dongles for consoles/cameras) locally in a browser with sub-millisecond Windows pre-ingest timing stabilization and live jitter telemetry.

## Quick Procedures
1. Verify syntax:
   ```sh
   python -m py_compile server.py
   ```
2. Start the localhost secure-context server:
   ```sh
   python server.py 8765
   ```
3. Open `http://127.0.0.1:8765/` in Edge or Chrome (optionally with `--app=http://127.0.0.1:8765/`).
4. Optional API checks:
   ```sh
   curl -s http://127.0.0.1:8765/api/jitter
   curl -s -X POST http://127.0.0.1:8765/api/pre-ingest
   ```
5. In-app keyboard controls:
   - `[B]`: Step USB bandwidth resolution/FPS mode (`720p@30`, `720p@50`, `720p@60`, `1080p@24`, `1080p@30`).
   - `[J]`: Toggle Pre-Ingest Jitter Lock.
   - `[Shift+J]`: Trigger immediate safe RAM pre-ingest trim.
   - `[F]`: Fullscreen.
   - `[W]`: Split-screen A/B wipe compare.

## Attribution & Safety Rules
- Licensed under **MPL-2.0** by **jk / jksakkiw (Team Craftsman)**.
- Strictly localhost (`127.0.0.1`), user-mode only, zero OS edits, 100% reversible on exit.
