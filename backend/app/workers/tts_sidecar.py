"""Isolated local CPU Vietnamese TTS sidecar worker.

CRITICAL DESIGN RULES:
- Runs strictly as a separate child Python process (NEVER imported into FastAPI main process).
- Loads ONLY ONE provider per invocation (NEVER loads KorvaTTS and ZeroTTS simultaneously).
- Performs Windows pre-flight RAM safety check before loading ONNX weights.
- Supports narration ONLY (never singing) and blocks unauthorized real-person voice cloning.
- Outputs JSON result on the final stdout line prefixed with `TTS_SIDECAR_JSON:`.
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import os
import sys
import time
from pathlib import Path
from typing import Any


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_system_memory_info() -> dict[str, Any]:
    if sys.platform == "win32":
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return {
                "total_ram_mb": round(stat.ullTotalPhys / (1024 * 1024), 1),
                "avail_ram_mb": round(stat.ullAvailPhys / (1024 * 1024), 1),
                "used_pct": float(stat.dwMemoryLoad),
            }
    return {"total_ram_mb": 0.0, "avail_ram_mb": 0.0, "used_pct": 0.0}


def get_process_peak_rss_mb() -> float:
    if sys.platform == "win32":
        counters = _PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
        k32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        handle = k32.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return round(counters.PeakWorkingSetSize / (1024 * 1024), 1)
    return 0.0


def _emit(payload: dict[str, Any]) -> None:
    print("TTS_SIDECAR_JSON:" + json.dumps(payload, ensure_ascii=False), flush=True)


def _check_pkg(name: str) -> tuple[bool, str | None]:
    try:
        mod = __import__(name)
        return True, getattr(mod, "__version__", "installed")
    except Exception:
        return False, None


def handle_health() -> None:
    korva_ok, korva_ver = _check_pkg("korvatts")
    zero_ok, zero_ver = _check_pkg("zerotts")
    ort_ok, ort_ver = _check_pkg("onnxruntime")
    mem = get_system_memory_info()
    low_ram_warn = mem["avail_ram_mb"] > 0 and mem["avail_ram_mb"] < 900
    _emit(
        {
            "ok": True,
            "pid": os.getpid(),
            "memory": mem,
            "low_ram_warning": low_ram_warn,
            "packages": {
                "korvatts": {"installed": korva_ok, "version": korva_ver, "license": "Apache-2.0"},
                "zerotts": {"installed": zero_ok, "version": zero_ver, "license": "MIT"},
                "onnxruntime": {"installed": ort_ok, "version": ort_ver},
            },
        }
    )


def handle_list_voices(provider: str) -> None:
    if provider == "korvatts":
        from korvatts import TTS

        tts = TTS(device="cpu", auto_download=True, num_threads=4)
        voices = list(tts.list_voices())
        _emit({"ok": True, "provider": "korvatts", "voices": voices, "peak_rss_mb": get_process_peak_rss_mb()})
    elif provider == "zerotts":
        from zerotts import ZeroTTS

        tts = ZeroTTS.from_pretrained("zeroweight-ai/ZeroTTS")
        raw_voices = list(tts.list_voices())
        voices = [str(getattr(v, "name", getattr(v, "id", v))) for v in raw_voices]
        _emit({"ok": True, "provider": "zerotts", "voices": voices, "peak_rss_mb": get_process_peak_rss_mb()})
    else:
        _emit({"ok": False, "error": f"Unknown provider: {provider}"})
        sys.exit(2)


def _synthesize_korvatts(
    items: list[dict[str, str]],
    voice: str,
    speed: float,
    num_threads: int,
) -> dict[str, Any]:
    import soundfile as sf
    from korvatts import TTS

    t0 = time.perf_counter()
    tts = TTS(device="cpu", auto_download=True, num_threads=num_threads)
    load_sec = time.perf_counter() - t0
    voices = list(tts.list_voices())
    selected_voice = voice if voice in voices else (voices[0] if voices else "khanh_vy")

    results: list[dict[str, Any]] = []
    for item in items:
        text = item["text"].strip()
        out_path = Path(item["out_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        ts = time.perf_counter()
        wav, duration = tts.synthesize(text, voice=selected_voice, lang="vi", speed=speed, seed=42)
        infer_sec = time.perf_counter() - ts
        tts.save_audio(wav, str(out_path))
        info = sf.info(str(out_path))
        dur = float(info.duration)
        results.append(
            {
                "id": item.get("id", ""),
                "out_path": str(out_path),
                "voice": selected_voice,
                "sample_rate": int(info.samplerate),
                "duration_sec": round(dur, 3),
                "inference_sec": round(infer_sec, 3),
                "rtf": round(infer_sec / max(0.05, dur), 3),
            }
        )

    peak_mb = get_process_peak_rss_mb()
    del tts
    gc.collect()
    return {
        "ok": True,
        "provider": "korvatts",
        "license": "Apache-2.0",
        "voice": selected_voice,
        "available_voices": voices,
        "model_load_sec": round(load_sec, 3),
        "peak_rss_mb": peak_mb,
        "results": results,
    }


def _synthesize_zerotts(
    items: list[dict[str, str]],
    voice: str,
) -> dict[str, Any]:
    import soundfile as sf
    from zerotts import ZeroTTS

    t0 = time.perf_counter()
    tts = ZeroTTS.from_pretrained("zeroweight-ai/ZeroTTS")
    load_sec = time.perf_counter() - t0
    raw_voices = list(tts.list_voices())
    voice_names = [str(getattr(v, "name", getattr(v, "id", v))) for v in raw_voices]
    selected_voice = voice if (voice and voice in voice_names) else (voice_names[0] if voice_names else None)

    results: list[dict[str, Any]] = []
    for item in items:
        text = item["text"].strip()
        out_path = Path(item["out_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        ts = time.perf_counter()
        wav = tts.synthesize(text, voice=selected_voice)
        infer_sec = time.perf_counter() - ts
        tts.save_audio(wav, str(out_path))
        info = sf.info(str(out_path))
        dur = float(info.duration)
        results.append(
            {
                "id": item.get("id", ""),
                "out_path": str(out_path),
                "voice": str(selected_voice or "default"),
                "sample_rate": int(info.samplerate),
                "duration_sec": round(dur, 3),
                "inference_sec": round(infer_sec, 3),
                "rtf": round(infer_sec / max(0.05, dur), 3),
            }
        )

    peak_mb = get_process_peak_rss_mb()
    del tts
    gc.collect()
    return {
        "ok": True,
        "provider": "zerotts",
        "license": "MIT",
        "voice": str(selected_voice or "default"),
        "available_voices": voice_names,
        "model_load_sec": round(load_sec, 3),
        "peak_rss_mb": peak_mb,
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Isolated local CPU Vietnamese TTS sidecar")
    parser.add_argument("--action", required=True, choices=["health", "list-voices", "synthesize", "batch"])
    parser.add_argument("--provider", default="korvatts", choices=["korvatts", "zerotts"])
    parser.add_argument("--text-file", default="")
    parser.add_argument("--batch-json", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--voice", default="")
    parser.add_argument("--speed", type=float, default=1.02)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--min-free-ram-mb", type=float, default=500.0)
    args = parser.parse_args()

    try:
        if args.action == "health":
            handle_health()
            return
        if args.action == "list-voices":
            handle_list_voices(args.provider)
            return

        mem = get_system_memory_info()
        if mem["avail_ram_mb"] > 0 and mem["avail_ram_mb"] < args.min_free_ram_mb:
            _emit(
                {
                    "ok": False,
                    "error_code": "INSUFFICIENT_RAM",
                    "error": (
                        f"RAM trống hiện chỉ còn {mem['avail_ram_mb']:.0f} MB "
                        f"(tối thiểu cần {args.min_free_ram_mb:.0f} MB để nạp model ONNX an toàn)."
                    ),
                    "memory": mem,
                }
            )
            sys.exit(3)

        if args.action == "synthesize":
            text = Path(args.text_file).read_text(encoding="utf-8").strip()
            if not text:
                raise ValueError("Nội dung lời thoại trống.")
            items = [{"id": "single", "text": text, "out_path": args.out}]
        else:
            items = json.loads(Path(args.batch_json).read_text(encoding="utf-8"))

        if args.provider == "korvatts":
            res = _synthesize_korvatts(items, voice=args.voice, speed=args.speed, num_threads=args.threads)
        else:
            res = _synthesize_zerotts(items, voice=args.voice)
        res["memory_after"] = get_system_memory_info()
        _emit(res)
    except Exception as exc:
        _emit({"ok": False, "error": str(exc), "provider": args.provider, "peak_rss_mb": get_process_peak_rss_mb()})
        sys.exit(1)


if __name__ == "__main__":
    main()
