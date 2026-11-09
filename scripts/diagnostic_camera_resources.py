#!/usr/bin/env python3
"""Diagnóstico headless vs GUI de la captura ESP32-CAM.

No guarda imágenes ni envía C. Una sola sesión por invocación.
Mide longitud, lecturas seriales, buffers, tiempos y recursos de Windows.
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import sys
import threading
import time
import tracemalloc
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.captura_facial import CameraError, CaptureInstance, FrameCorrupt, SerialCamera
from src.detector_rostros import FaceDetector

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
GetCurrentProcess = kernel32.GetCurrentProcess
GetCurrentProcess.restype = wintypes.HANDLE
GetProcessMemoryInfo = psapi.GetProcessMemoryInfo
GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX), wintypes.DWORD]
GetProcessMemoryInfo.restype = wintypes.BOOL
GetProcessHandleCount = kernel32.GetProcessHandleCount
GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
GetProcessHandleCount.restype = wintypes.BOOL
GlobalMemoryStatusEx = kernel32.GlobalMemoryStatusEx
GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
GlobalMemoryStatusEx.restype = wintypes.BOOL


def process_metrics() -> dict:
    pmc = PROCESS_MEMORY_COUNTERS_EX()
    pmc.cb = ctypes.sizeof(pmc)
    ok = GetProcessMemoryInfo(GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    handles = wintypes.DWORD()
    GetProcessHandleCount(GetCurrentProcess(), ctypes.byref(handles))
    return {
        "rss_bytes": int(pmc.WorkingSetSize),
        "peak_working_set_bytes": int(pmc.PeakWorkingSetSize),
        "private_bytes": int(pmc.PrivateUsage),
        "pagefile_bytes": int(pmc.PagefileUsage),
        "handles": int(handles.value),
        "threads_python": threading.active_count(),
    }


def system_metrics() -> dict:
    mem = MEMORYSTATUSEX()
    mem.dwLength = ctypes.sizeof(mem)
    GlobalMemoryStatusEx(ctypes.byref(mem))
    return {
        "memory_load_pct": int(mem.dwMemoryLoad),
        "total_phys_bytes": int(mem.ullTotalPhys),
        "avail_phys_bytes": int(mem.ullAvailPhys),
        "avail_pagefile_bytes": int(mem.ullAvailPageFile),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["headless", "gui"], required=True)
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--model", default="models/face_detection_yunet_2023mar.onnx")
    ap.add_argument("--output", default="evidence/firmware/RESOURCE_DIAGNOSTIC_METRICS.json")
    args = ap.parse_args()

    result: dict = {
        "mode": args.mode,
        "port": args.port,
        "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "pid": None,
        "init": False,
        "ready": False,
        "frames": [],
        "error": None,
        "system_before": system_metrics(),
        "process_before": None,
        "tracemalloc": None,
    }
    instance = CaptureInstance(args.port)
    instance.acquire()
    result["pid"] = instance.log_path and json.loads(instance.log_path.read_text(encoding="utf-8")).get("pid")
    cam = SerialCamera(args.port, timeout=20.0, verbose=False)
    window = "Diagnostico recursos (no captura)"
    try:
        cam.open()
        instance.set_state("serial-open")
        cam.reset()
        cam.wait_ready()
        result["init"] = True
        result["ready"] = True
        instance.set_state("diagnostic")
        result["process_before"] = process_metrics()
        tracemalloc.start()
        detector = FaceDetector(args.model) if args.mode == "gui" else None
        if args.mode == "gui":
            cv2.namedWindow(window, cv2.WINDOW_AUTOSIZE)
            cv2.moveWindow(window, 100, 100)

        for seq in range(1, args.frames + 1):
            cam.read_count = 0
            cam.last_frame_meta = None
            in_before = int(cam.ser.in_waiting or 0)
            mem_before = process_metrics()
            traced_before = tracemalloc.get_traced_memory()
            t0 = time.perf_counter()
            cpu0 = time.process_time()
            frame_bytes = b""
            rec: dict = {
                "seq": seq,
                "in_waiting_before": in_before,
                "mem_before": mem_before,
                "traced_before": list(traced_before),
            }
            try:
                cam._send("P")
                frame_bytes = cam.read_frame()
            except (FrameCorrupt, CameraError) as exc:
                rec["status"] = "FAIL"
                rec["error"] = str(exc)
                rec["meta"] = cam.last_frame_meta
                rec["status_lines"] = cam.last_status_lines
                rec["read_calls"] = cam.read_count
                rec["elapsed_s"] = round(time.perf_counter() - t0, 3)
                rec["in_waiting_after"] = int(cam.ser.in_waiting or 0)
                leftover = cam.ser.read(rec["in_waiting_after"]) if rec["in_waiting_after"] else b""
                printable = bytes(b for b in leftover if 32 <= b < 127)
                rec["leftover_len"] = len(leftover)
                rec["leftover_printable"] = printable[:80].decode("ascii", "replace")
                rec["leftover_has_jpeg_end"] = b"JPEG_END" in leftover
                rec["leftover_has_frame"] = b"FRAME " in leftover
                rec["mem_after"] = process_metrics()
                rec["traced_after"] = list(tracemalloc.get_traced_memory())
                result["frames"].append(rec)
                break
            t1 = time.perf_counter()
            cpu1 = time.process_time()
            meta = cam.last_frame_meta or {}
            img = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
            rec.update({
                "meta": meta,
                "status_lines": cam.last_status_lines,
                "read_calls": cam.read_count,
                "transfer_s": round(t1 - t0, 3),
                "in_waiting_after": int(cam.ser.in_waiting or 0),
                "decode_ok": img is not None,
                "shape": None if img is None else [int(img.shape[1]), int(img.shape[0])],
            })
            if img is None:
                rec["status"] = "FAIL"
                rec["error"] = "JPEG no decodificable"
            else:
                if args.mode == "gui":
                    quality = detector.evaluate(img)
                    rec["face_detected"] = bool(quality.face_detected)
                    rec["quality"] = round(float(quality.face_quality), 1)
                    if quality.box:
                        x, y, w, h = quality.box["x"], quality.box["y"], quality.box["w"], quality.box["h"]
                        cv2.rectangle(img, (int(x), int(y)), (int(x + w), int(y + h)), (0, 255, 0), 2)
                    cv2.putText(img, f"F{seq} q={quality.face_quality:.0f}", (8, 22),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
                    cv2.putText(img, f"F{seq} q={quality.face_quality:.0f}", (8, 22),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
                    cv2.imshow(window, img)
                    cv2.waitKey(1)
                rec["status"] = "PASS"
            t2 = time.perf_counter()
            rec["cpu_s"] = round(cpu1 - cpu0, 4)
            rec["process_s"] = round(t2 - t1, 3)
            rec["mem_after"] = process_metrics()
            rec["traced_after"] = list(tracemalloc.get_traced_memory())
            result["frames"].append(rec)
            if rec["status"] == "FAIL":
                break
        result["init"] = True
        result["valid"] = sum(1 for f in result["frames"] if f.get("status") == "PASS" and f.get("decode_ok"))
        result["process_after"] = process_metrics()
        result["system_after"] = system_metrics()
        result["tracemalloc"] = {
            "current": tracemalloc.get_traced_memory()[0],
            "peak": tracemalloc.get_traced_memory()[1],
        }
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            cam.close()
        except Exception:
            pass
        instance.release()
        tracemalloc.stop()
        if args.mode == "gui":
            cv2.destroyAllWindows()
        result["finished"] = datetime.now().astimezone().isoformat(timespec="seconds")
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({
            "mode": result["mode"],
            "init": result["init"],
            "valid": result.get("valid", 0),
            "frames": len(result["frames"]),
            "error": result["error"],
            "output": str(out),
        }, ensure_ascii=False))
    return 0 if result.get("valid", 0) == args.frames and not result["error"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
