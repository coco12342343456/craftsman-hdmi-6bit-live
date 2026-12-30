# AGENTS.md — Instructions for AI Coding & Runtime Agents

## Attribution & License Gate (MPL-2.0)
- Original Author: `jk / jksakkiw (Team Craftsman)`
- Repository: `https://github.com/coco12342343456/craftsman-hdmi-6bit-live`
- License: `MPL-2.0` (commercial integration allowed; all modifications to covered source files MUST stay open-source under `MPL-2.0` and preserve original author attribution in `NOTICE` and file headers).

## Core Engineering Invariants
1. **Zero external dependencies**: Keep `server.py` strictly Python 3 standard library only, and `index.html` strictly self-contained with zero CDN or npm imports.
2. **Localhost-only binding**: Keep `HOST = "127.0.0.1"`. Do NOT bind `0.0.0.0` by default.
3. **Zero OS modifications**: Never modify Windows Registry, OS files, drivers, or user camera/microphone privacy settings. If `getUserMedia()` returns `NotAllowedError`, instruct the user to enable Camera/Microphone access in standard OS Privacy settings.
4. **100% reversibility**: Always release `NtSetTimerResolution`, `winmm`, and MMCSS handles cleanly in shutdown hooks.

## Mandatory Verification Commands Before Any PR / Commit
```sh
python -m py_compile server.py
python -c "import json; json.load(open('openapi.json', encoding='utf-8'))"
```
Verify live HTTP responses when running `python server.py 8765`:
```sh
curl -s http://127.0.0.1:8765/api/jitter
curl -s -X POST http://127.0.0.1:8765/api/pre-ingest
```
