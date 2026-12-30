# Craftsman HDMI 6-Bit Live Engine (`v2.0.0`)

> **Zero-Dependency Localhost USB HDMI Capture Viewer with Stage 0 Pre-Ingest `0.500 ms` Timing Stabilization, MMCSS Pro Audio, WebGL2 Rendering & WebAudio DSP.**

- **Original Author:** `jk / jksakkiw` (Team Craftsman)
- **License:** **Mozilla Public License 2.0 (`MPL-2.0`)** — Full commercial use and integration permitted; every covered source file (and modifications to covered files) must remain open-source under `MPL-2.0` with original attribution intact (see [LICENSE](LICENSE), [NOTICE](NOTICE), and [CITATION.cff](CITATION.cff)).
- **AI-Native Ready:** Ships with [`llms.txt`](llms.txt), [`AGENTS.md`](AGENTS.md), [`SKILL.md`](SKILL.md), and [`openapi.json`](openapi.json).
- **Zero Dependencies & Safe:** Pure Python 3 standard library (`server.py`) + self-contained HTML5/WebGL2/WebAudio (`index.html`). Strictly localhost (`127.0.0.1`), zero OS file or registry modifications, 100% reversible on exit.

---

## Measured Real-Hardware Verification (USB 2.0 MS2109 + Console HDMI)

| Component | Measured Result | Notes |
| :--- | :--- | :--- |
| **Kernel Timer Lock** | **`0.496 ms`** (`NtSetTimerResolution`, `MMCSS=true`) | Released automatically on server exit (`winmm` fallback included) |
| **Stage 0 `POST /api/pre-ingest`** | **`87` idle procs trimmed · `+505 MiB` RAM reclaimed in `515 ms`** | Protects `audiodg.exe`, `dwm.exe`, browsers, Python, and system services |
| **Live Capture Stability** | **USB 2.0 `1080p@30` and `720p@60` smooth capture** | Adaptive USB burst pacing + live jitter HUD overlay |

---

## Architecture (English & ภาษาไทย)

### Stage 0: Pre-Ingest Timing Cleaner (`server.py`)
Runs before browser `getUserMedia()` opens the USB capture stream:
1. Locks Windows kernel timer resolution to `0.500 ms` via `ntdll::NtSetTimerResolution` (`winmm` 1 ms fallback).
2. Registers official Windows `avrt.dll` MMCSS `"Pro Audio"` thread scheduling + `HIGH_PRIORITY_CLASS`.
3. Serves `GET /api/jitter` (live 1 Hz `Sleep(1)` jitter in `us` + `RAM_Free` / `Commit_Free`) and `POST /api/pre-ingest` (safe idle working-set flush).
4. Binds strictly to `127.0.0.1` so browsers treat the page as a secure context for `getUserMedia()`.

### Stage 1: Browser WebGL2 + WebAudio Inline Pipe (`index.html`)
- Triggers `POST /api/pre-ingest` (with `1500 ms` fail-open timeout) before requesting USB video/audio tracks.
- Adaptive USB burst frame pacing + live jitter HUD right alongside capture FPS.
- Bandwidth presets (`720p@25`, `720p@30`, `720p@50`, `720p@60`, `1080p@24`, `1080p@30`) + split-screen A/B wipe compare + WebAudio spatial DSP controls.

### ภาษาไทย — ท่อรับภาพ HDMI ผ่าน USB แบบคุม Jitter ก่อนรับสัญญาณ (`v2.0.0`)
- ฝังชั้น **Pre-Ingest** ล็อก Kernel Timer `0.500 ms` + `MMCSS Pro Audio` + ล้าง RAM โปรเซสว่างแบบปลอดภัย (`POST /api/pre-ingest`) ก่อนเปิดรับภาพจากกล่อง Capture USB (เช่น `MS2109`)
- รันผ่าน `127.0.0.1:8765` ด้วย Python 3 ล้วนและหน้า HTML เดียว ไม่มีไลบรารีภายนอก ไม่แก้ระบบ Windows ปิดแล้วคืนค่า 100%

---

## Quick Start (`0` Pip / `0` NPM Dependencies)

```sh
# 1. Verify syntax
python -m py_compile server.py

# 2. Start localhost server (127.0.0.1:8765)
python server.py 8765
```

Then open **`http://127.0.0.1:8765/`** in Microsoft Edge or Google Chrome (or launch frameless app mode):
```powershell
msedge --app="http://127.0.0.1:8765/" --window-size=1280,780
```

> **Note on Windows Privacy Permissions:** Windows treats USB HDMI video capture as a "Camera" and USB digital audio as a "Microphone". If your browser reports permission denied, enable Camera/Microphone access in standard Windows Settings (`Privacy & security`). This tool never modifies system privacy settings automatically.

### Keyboard Controls
- `[B]` — Cycle USB bandwidth preset (`720p@30` / `720p@50` / `720p@60` / `1080p@24` / `1080p@30`)
- `[J]` — Toggle Pre-Ingest Jitter Lock
- `[Shift+J]` — Trigger immediate safe RAM pre-ingest trim
- `[W]` — Toggle split-screen A/B wipe compare
- `[F]` — Toggle fullscreen

### Companion Project
Pairs cleanly with [Craftsman Plumber God (`v1.1.0` Silicon De-Jitter Hub)](https://github.com/coco12342343456/craftsman-plumber-god) on `127.0.0.1:8766` with zero port conflict.

---

## License & Attribution

Licensed under the **Mozilla Public License Version 2.0 (`MPL-2.0`)**.
- Commercial adoption and integration into larger products are **explicitly allowed**.
- Modifications to covered files (`server.py`, `index.html`) must stay open under `MPL-2.0` and retain credit to **jk / jksakkiw (Team Craftsman)**.
