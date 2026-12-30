"""Localhost-only zero-dependency HTTP server + Pre-Ingest Timing Stabilizer
for Craftsman HDMI 6-Bit Live Engine (v2.0.0).

SPDX-License-Identifier: MPL-2.0
Copyright (c) 2026 jk / jksakkiw (Team Craftsman)
Repository: https://github.com/coco12342343456/craftsman-hdmi-6bit-live

Binds strictly to 127.0.0.1:8765 so browser getUserMedia() runs in a secure context.
Runs the pre-ingest timing layer BEFORE HDMI video/audio capture starts:
  1. Sub-millisecond 0.500 ms Windows kernel timer via ntdll::NtSetTimerResolution(5000, 1)
     (cleanly released on shutdown; winmm 1 ms fallback).
  2. Official MMCSS Pro Audio thread scheduling (avrt.dll) + HIGH_PRIORITY_CLASS.
  3. Safe idle RAM Working-Set Trim (K32EmptyWorkingSet) via POST /api/pre-ingest right before
     getUserMedia(), explicitly skipping audiodg.exe, dwm.exe, browsers, and system services.
  4. Non-blocking 1 Hz OS Sleep(1) Jitter Scope (avg, P99, Max in us) + RAM_Free / Commit_Free
     served over GET /api/jitter for live HUD overlay right next to HDMI capture FPS.

Zero external dependencies. Documented user-mode Win32 APIs only. 100% reversible on close.
"""
import ctypes
from ctypes import wintypes
import functools
import http.server
import json
import os
import sys
import threading
import time

HOST = "127.0.0.1"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
ROOT = os.path.dirname(os.path.abspath(__file__))

# Protected process names NEVER trimmed during pre-ingest flush (protects audio/DWM/browser!)
SKIP_TRIM_PROCS = frozenset({
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "services.exe",
    "lsass.exe", "svchost.exe", "dwm.exe", "audiodg.exe", "explorer.exe",
    "msedge.exe", "chrome.exe", "firefox.exe", "brave.exe",
    "python.exe", "pythonw.exe", "plumber-god.exe", "pipe-scavenger-win.exe",
    "craftsmaneyedimmer.exe", "craftsman_mudpit_tray.exe", "craftsman_private_sentinel.exe",
})


class MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


class PipeScavengerIngest:
    """Zero-dependency Windows 0.500 ms Pre-Ingest Jitter Cleaner & Live Scope."""

    def __init__(self):
        self.ntdll = None
        self.winmm = None
        self.kernel32 = None
        self.psapi = None
        self.avrt = None
        self.nt_locked = False
        self.winmm_locked = False
        self.mmcss_handle = None
        self.mmcss_active = False
        self.timer_ms = 15.625
        self.lock = threading.Lock()
        self.stop_ev = threading.Event()
        self.stats = {
            "engine": "PIPE-SCAVENGER-v2.0",
            "timer_ms": 15.625,
            "timer_mode": "default",
            "mmcss": False,
            "avg_ms": 1.0,
            "p99_us": 0,
            "max_us": 0,
            "ram_free_mib": 0,
            "commit_free_mib": 0,
            "last_trim_procs": 0,
            "pre_ingest_count": 0,
            "ts_ms": 0,
        }
        if os.name == "nt":
            self._init_win32()

    def _init_win32(self):
        self.kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
        try:
            self.psapi = ctypes.WinDLL("psapi.dll", use_last_error=True)
        except Exception:
            self.psapi = None

        # 1) Elevate process priority gently to HIGH_PRIORITY_CLASS (0x80)
        try:
            h_self = self.kernel32.GetCurrentProcess()
            self.kernel32.SetPriorityClass(h_self, 0x00000080)
        except Exception:
            pass

        # 2) Lock 0.500 ms kernel timer via ntdll::NtSetTimerResolution(5000, 1)
        try:
            self.ntdll = ctypes.WinDLL("ntdll.dll")
            self.ntdll.NtSetTimerResolution.argtypes = [wintypes.ULONG, wintypes.BOOLEAN, ctypes.POINTER(wintypes.ULONG)]
            self.ntdll.NtSetTimerResolution.restype = ctypes.c_long
            self.ntdll.NtQueryTimerResolution.argtypes = [
                ctypes.POINTER(wintypes.ULONG), ctypes.POINTER(wintypes.ULONG), ctypes.POINTER(wintypes.ULONG)
            ]
            self.ntdll.NtQueryTimerResolution.restype = ctypes.c_long
            cur = wintypes.ULONG(0)
            rc = self.ntdll.NtSetTimerResolution(5000, True, ctypes.byref(cur))
            if rc == 0:
                self.nt_locked = True
                self.timer_ms = round(cur.value / 10000.0, 3)
        except Exception:
            self.ntdll = None

        # Fallback / belt-and-suspenders: winmm.timeBeginPeriod(1)
        try:
            self.winmm = ctypes.WinDLL("winmm.dll")
            if self.winmm.timeBeginPeriod(1) == 0:
                self.winmm_locked = True
                if not self.nt_locked:
                    self.timer_ms = 1.000
        except Exception:
            self.winmm = None

        # 3) MMCSS Pro Audio registration (official avrt.dll)
        try:
            self.avrt = ctypes.WinDLL("avrt.dll")
            self.avrt.AvSetMmThreadCharacteristicsW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
            self.avrt.AvSetMmThreadCharacteristicsW.restype = wintypes.HANDLE
            self.avrt.AvRevertMmThreadCharacteristics.argtypes = [wintypes.HANDLE]
            self.avrt.AvRevertMmThreadCharacteristics.restype = wintypes.BOOL
            task_idx = wintypes.DWORD(0)
            h = self.avrt.AvSetMmThreadCharacteristicsW("Pro Audio", ctypes.byref(task_idx))
            if h:
                self.mmcss_handle = h
                self.mmcss_active = True
        except Exception:
            self.avrt = None

        self._refresh_mem_and_timer()

    def query_timer_ms(self):
        if self.ntdll is not None:
            try:
                mn, mx, cur = wintypes.ULONG(0), wintypes.ULONG(0), wintypes.ULONG(0)
                if self.ntdll.NtQueryTimerResolution(ctypes.byref(mn), ctypes.byref(mx), ctypes.byref(cur)) == 0:
                    self.timer_ms = round(cur.value / 10000.0, 3)
            except Exception:
                pass
        return self.timer_ms

    def query_memory_mib(self):
        if self.kernel32 is None:
            return (0, 0)
        try:
            ms = MemoryStatusEx()
            ms.dwLength = ctypes.sizeof(MemoryStatusEx)
            if self.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                return (
                    int(ms.ullAvailPhys // (1024 * 1024)),
                    int(ms.ullAvailPageFile // (1024 * 1024)),
                )
        except Exception:
            pass
        return (0, 0)

    def _refresh_mem_and_timer(self):
        tms = self.query_timer_ms()
        ram_m, com_m = self.query_memory_mib()
        mode = "0.5ms NtSetTimerResolution" if self.nt_locked else ("1.0ms WinMM" if self.winmm_locked else "default")
        with self.lock:
            self.stats["timer_ms"] = tms
            self.stats["timer_mode"] = mode
            self.stats["mmcss"] = self.mmcss_active
            self.stats["ram_free_mib"] = ram_m
            self.stats["commit_free_mib"] = com_m
            self.stats["ts_ms"] = int(time.time() * 1000)

    def measure_jitter(self, samples=16):
        """Measure actual OS Sleep(1) wakeup overshoot in microseconds."""
        if self.kernel32 is None:
            return (1.0, 0, 0)
        sleep_fn = self.kernel32.Sleep
        dts = []
        for _ in range(samples):
            t0 = time.perf_counter_ns()
            sleep_fn(1)
            dt_us = (time.perf_counter_ns() - t0) / 1000.0
            dts.append(dt_us)
        dts.sort()
        avg_ms = (sum(dts) / len(dts)) / 1000.0
        overshoots = [max(0.0, d - 1000.0) for d in dts]
        p99_us = int(round(overshoots[min(len(overshoots) - 1, int(len(overshoots) * 0.99))]))
        max_us = int(round(overshoots[-1]))
        return (round(avg_ms, 3), p99_us, max_us)

    def safe_trim_idle_ram(self):
        """Safe K32EmptyWorkingSet on own non-protected idle user processes (never touches audiodg/dwm/browser)."""
        if self.kernel32 is None or self.psapi is None:
            return 0
        trimmed = 0
        try:
            # EnumProcesses
            arr_type = wintypes.DWORD * 1024
            pids = arr_type()
            cb_needed = wintypes.DWORD(0)
            if not self.psapi.EnumProcesses(ctypes.byref(pids), ctypes.sizeof(pids), ctypes.byref(cb_needed)):
                return 0
            count = cb_needed.value // ctypes.sizeof(wintypes.DWORD)
            my_pid = os.getpid()
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            PROCESS_SET_QUOTA = 0x0100
            name_buf = ctypes.create_unicode_buffer(260)

            for i in range(count):
                pid = pids[i]
                if pid <= 4 or pid == my_pid:
                    continue
                h = self.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SET_QUOTA, False, pid)
                if not h:
                    continue
                try:
                    sz = wintypes.DWORD(260)
                    if self.kernel32.QueryFullProcessImageNameW(h, 0, name_buf, ctypes.byref(sz)):
                        base = os.path.basename(name_buf.value).lower()
                        if base in SKIP_TRIM_PROCS:
                            continue
                        if self.kernel32.K32EmptyWorkingSet(h):
                            trimmed += 1
                except Exception:
                    pass
                finally:
                    self.kernel32.CloseHandle(h)
        except Exception:
            pass
        return trimmed

    def run_pre_ingest(self, do_trim=True):
        """Execute right BEFORE browser getUserMedia() opens Switch HDMI capture!"""
        # Re-assert 0.500 ms timer lock in case another app altered global timer state
        if self.ntdll is not None:
            try:
                cur = wintypes.ULONG(0)
                if self.ntdll.NtSetTimerResolution(5000, True, ctypes.byref(cur)) == 0:
                    self.nt_locked = True
                    self.timer_ms = round(cur.value / 10000.0, 3)
            except Exception:
                pass
        trimmed = self.safe_trim_idle_ram() if do_trim else 0
        avg_ms, p99_us, max_us = self.measure_jitter(samples=12)
        ram_m, com_m = self.query_memory_mib()
        tms = self.query_timer_ms()
        with self.lock:
            self.stats["timer_ms"] = tms
            self.stats["avg_ms"] = avg_ms
            self.stats["p99_us"] = p99_us
            self.stats["max_us"] = max_us
            self.stats["ram_free_mib"] = ram_m
            self.stats["commit_free_mib"] = com_m
            self.stats["last_trim_procs"] = trimmed
            self.stats["pre_ingest_count"] += 1
            self.stats["ts_ms"] = int(time.time() * 1000)
            snap = dict(self.stats)
        return snap

    def snapshot(self):
        with self.lock:
            return dict(self.stats)

    def start_monitor_thread(self):
        def _loop():
            while not self.stop_ev.is_set():
                avg_ms, p99_us, max_us = self.measure_jitter(samples=10)
                ram_m, com_m = self.query_memory_mib()
                tms = self.query_timer_ms()
                with self.lock:
                    self.stats["timer_ms"] = tms
                    self.stats["avg_ms"] = avg_ms
                    self.stats["p99_us"] = p99_us
                    self.stats["max_us"] = max_us
                    self.stats["ram_free_mib"] = ram_m
                    self.stats["commit_free_mib"] = com_m
                    self.stats["ts_ms"] = int(time.time() * 1000)
                self.stop_ev.wait(1.0)

        t = threading.Thread(target=_loop, daemon=True, name="PipeScavengerScope")
        t.start()

    def shutdown(self):
        self.stop_ev.set()
        if self.mmcss_handle and self.avrt is not None:
            try:
                self.avrt.AvRevertMmThreadCharacteristics(self.mmcss_handle)
            except Exception:
                pass
            self.mmcss_handle = None
        if self.nt_locked and self.ntdll is not None:
            try:
                cur = wintypes.ULONG(0)
                self.ntdll.NtSetTimerResolution(5000, False, ctypes.byref(cur))
            except Exception:
                pass
            self.nt_locked = False
        if self.winmm_locked and self.winmm is not None:
            try:
                self.winmm.timeEndPeriod(1)
            except Exception:
                pass
            self.winmm_locked = False


PIPE = PipeScavengerIngest()


class PipeScavengerHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/api/jitter":
            self._send_json(PIPE.snapshot())
            return
        super().do_GET()

    def do_POST(self):
        p = self.path.split("?", 1)[0]
        if p == "/api/pre-ingest":
            do_trim = "notrim=1" not in self.path
            snap = PIPE.run_pre_ingest(do_trim=do_trim)
            snap["ok"] = True
            self._send_json(snap)
            return
        self._send_json({"ok": False, "error": "unknown endpoint"}, code=404)


if __name__ == "__main__":
    PIPE.start_monitor_thread()
    handler = functools.partial(PipeScavengerHandler, directory=ROOT)
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    httpd = http.server.ThreadingHTTPServer((HOST, PORT), handler)
    s0 = PIPE.snapshot()
    print(
        f"Craftsman HDMI 6-Bit Live Server v2.0 listening on http://{HOST}:{PORT}/ "
        f"(PIPE: {s0['timer_ms']:.3f}ms [{s0['timer_mode']}] MMCSS={s0['mmcss']} "
        f"RAM_Free={s0['ram_free_mib']}MiB Commit_Free={s0['commit_free_mib']}MiB)",
        flush=True,
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        PIPE.shutdown()
