#!/usr/bin/env python3
"""
Captura un JPEG enviado por la ESP32-CAM por Serial.

Protocolo del firmware:
    JPEG_BEGIN <bytes>\n
    <bytes binarios>
    \nJPEG_END\n

Uso real (requiere autorización y Monitor/Serial):
    python scripts/capture_serial_jpeg.py --port COM11 --baud 115200 \
        --output evidence/camera/camera_vga_test_2026-11-08_223000.jpg

Modo de prueba sin hardware:
    python scripts/capture_serial_jpeg.py --file protocol.bin --output test.jpg

No usa Wi-Fi ni servicios externos. No ejecuta reconocimiento facial.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import serial  # pyserial

BEGIN_RE = re.compile(rb"JPEG_BEGIN\s+(\d+)")
MAX_JPEG = 2 * 1024 * 1024  # 2 MB


def read_line(stream) -> bytes:
    line = stream.readline()
    if not line:
        raise EOFError("Fin de stream antes de JPEG_BEGIN")
    return line


def read_exact(stream, size: int) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        chunk = stream.read(size - len(buf))
        if not chunk:
            raise EOFError(f"Stream terminó con {len(buf)}/{size} bytes")
        buf.extend(chunk)
    return bytes(buf)


def parse_stream(stream, output: Path) -> None:
    # Busca JPEG_BEGIN en líneas de texto
    while True:
        line = read_line(stream)
        m = BEGIN_RE.search(line)
        if m:
            size = int(m.group(1))
            break
        if b"RESULTADO:" in line or b"CAMARA NO" in line:
            print(line.decode("utf-8", "replace").strip())

    if size <= 0 or size > MAX_JPEG:
        raise ValueError(f"Tamaño JPEG fuera de rango: {size}")

    data = read_exact(stream, size)
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("El frame no empieza con SOI JPEG (FF D8)")
    if not data.endswith(b"\xff\xd9"):
        raise ValueError("El frame no termina con EOI JPEG (FF D9)")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    print(f"Guardado: {output} ({len(data)} bytes)")


def verify_jpeg(path: Path) -> None:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV no está instalado en el entorno") from exc

    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("OpenCV no pudo decodificar el JPEG")
    h, w = img.shape[:2]
    if w <= 0 or h <= 0:
        raise ValueError("Dimensiones inválidas")
    print(f"JPEG válido: {w}x{h} ({path.stat().st_size} bytes)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="Puerto serie (ej. COM11)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--reset", action="store_true", help="Reiniciar la placa tras abrir el puerto")
    ap.add_argument("--file", help="Archivo con el protocolo (modo prueba, sin hardware)")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    out = Path(args.output)
    try:
        if args.file:
            with open(args.file, "rb") as f:
                parse_stream(f, out)
        else:
            if not args.port:
                ap.error("Indique --port o --file")
            with serial.Serial(args.port, args.baud, timeout=30) as ser:
                if args.reset:
                    ser.dtr = False
                    ser.rts = True
                    time.sleep(0.15)
                    ser.rts = False
                    time.sleep(0.05)
                parse_stream(ser, out)
        verify_jpeg(out)
        return 0
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
