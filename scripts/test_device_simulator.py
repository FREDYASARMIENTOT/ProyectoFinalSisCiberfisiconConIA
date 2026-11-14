"""Pruebas del simulador y la capa de hardware (SDD-P4.1 Fase 10).

Solo SOFTWARE/SIMULADO. No requiere ESP32-CAM.
Marca cada resultado con su origen para no confundirlo con pruebas fisicas.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_device_simulator.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.camera.camera_manager import CameraManager  # noqa: E402
from src.hardware import usb_detector  # noqa: E402
from src.hardware.device_manager import DeviceManager  # noqa: E402
from src.hardware.interfaces import EstadoCamara, Origen  # noqa: E402
from src.orchestration.process_manager import (  # noqa: E402
    PROCESOS,
    PROCESO_POR_DEFECTO,
    ProcessManager,
)

ORIGEN = "SIMULATED"


class R:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, tid: str, nombre: str, ok: bool, detalle: str = "",
            origen: str = ORIGEN) -> None:
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle, "origen": origen})
        c = "\033[92m" if ok else "\033[91m"
        print(f"  {c}{'PASS' if ok else 'FAIL'}\033[0m  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self) -> dict:
        t = len(self.rows)
        p = sum(1 for r in self.rows if r["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "origen": ORIGEN, "pruebas": self.rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_device_simulator.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" PRUEBAS DEL SIMULADOR — origen: SIMULATED (sin hardware)")
    print("=" * 70)
    r = R()

    # --- S1: el sondeo USB no abre puertos y detecta la ausencia ---
    info = usb_detector.resumen()
    r.add("S1", "Sondeo USB sin hardware no falla",
          info["total_puertos"] == 0 and info["placa_detectada"] is False,
          f"puertos={info['total_puertos']} placa={info['placa_detectada']}",
          "SOFTWARE_ONLY")

    # --- S2: no se confunde un VID ajeno con la placa ---
    ajenos = usb_detector.VIDS_AJENOS
    r.add("S2", "VIDs ajenos conocidos (no confundir con la placa)",
          "1a86" in ajenos and "10c4" in ajenos,
          f"excluidos: {', '.join(ajenos)}", "SOFTWARE_ONLY")

    # --- S3: el simulador se identifica como SIMULADO ---
    d = DeviceManager.obtener()
    d.usar_simulador(presente=True, fallo_camara=0.0)
    snap = d.snapshot()
    r.add("S3", "El simulador declara ser SIMULADO",
          snap["es_simulado"] is True
          and "NO ES HARDWARE REAL" in snap["etiqueta_modo"],
          snap["etiqueta_modo"])

    # --- S4: estado inicial tras validar es CONNECTED_IDLE ---
    r.add("S4", "Estado inicial CONNECTED_IDLE",
          snap["estado"] == "CONNECTED_IDLE", snap["estado"])

    # --- S5: LED apagado por defecto y confirmado por el dispositivo ---
    led = d.hw.estado_led()
    r.add("S5", "LED apagado por defecto",
          led.encendido is False and led.confirmado is True,
          f"encendido={led.encendido} confirmado={led.confirmado}")

    # --- S6: lectura de estado NO modifica el LED ---
    antes = d.hw.estado_led().encendido
    for _ in range(5):
        d.hw.estado_led()
    despues = d.hw.estado_led().encendido
    r.add("S6", "La lectura de estado no cambia el LED",
          antes == despues is False, f"{antes} -> {despues}")

    # --- S7: escritura del LED es idempotente ---
    d.hw.led(True)
    a = d.hw.estado_led().encendido
    d.hw.led(True)
    b = d.hw.estado_led().encendido
    d.hw.led(False)
    c = d.hw.estado_led().encendido
    r.add("S7", "Escritura del LED idempotente", a is True and b is True
          and c is False, f"on={a},{b} off={c}")

    # --- S8: la camara arranca INACTIVA ---
    r.add("S8", "Camara INACTIVA al inicio",
          d.hw.estado_camara() == EstadoCamara.INACTIVA,
          d.hw.estado_camara().value)

    # --- S9: capturar sin inicializar devuelve error, no un frame falso ---
    jpg, rc = d.hw.capturar()
    r.add("S9", "Capturar sin inicializar NO devuelve frame",
          jpg is None and rc.ok is False, rc.detalle)

    # --- S10: iniciar camara la deja LISTA ---
    d.hw.iniciar_camara()
    r.add("S10", "Camara LISTA tras inicializar",
          d.hw.estado_camara() == EstadoCamara.LISTA,
          d.hw.estado_camara().value)

    # --- S11: el frame simulado lleva marca visible ---
    jpg, rc = d.hw.capturar()
    ok11 = False
    det11 = "sin frame"
    if jpg:
        import cv2
        import numpy as np
        img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            # La banda superior es negra con texto naranja brillante
            banda = img[0:40, :, :]
            naranja = ((banda[:, :, 2] > 180) & (banda[:, :, 1] > 120)).sum()
            ok11 = int(naranja) > 500
            det11 = f"pixeles de aviso={int(naranja)} (debe ser >500)"
    r.add("S11", "El frame simulado lleva marca de SIMULADO", ok11, det11)

    # --- S12: fallo de camara simulado se reproduce ---
    d2 = DeviceManager.__new__(DeviceManager)   # instancia aislada
    from src.hardware.esp32_simulator import Esp32CamSimulator
    sim = Esp32CamSimulator(presente=True, fallo_camara=1.0, seed=7)
    sim.validar()
    res = sim.iniciar_camara()
    r.add("S12", "Fallo de camara simulado (50 % real)",
          res.ok is False and "ESP_FAIL" in res.detalle, res.detalle[:60])

    # --- S13: desconexion deja el LED sin confirmar ---
    d.hw.desconectar()
    led = d.hw.estado_led()
    r.add("S13", "Tras desconectar, el estado del LED es NO confirmado",
          led.confirmado is False,
          f"confirmado={led.confirmado} detalle={led.detalle[:40]}")

    # --- S14: detener la camara NO afirma corte de alimentacion ---
    d.usar_simulador(presente=True, fallo_camara=0.0)
    d.hw.iniciar_camara()
    res = d.hw.detener_camara()
    r.add("S14", "Detener camara no afirma corte electrico",
          res.ok and "NO implica corte de alimentacion" in res.detalle,
          res.detalle[:70])

    print()
    print("=" * 70)
    res_ = r.resumen()
    print(f"  RESULTADO: {res_['pass']}/{res_['total']} PASS -> {res_['resultado']}")
    print(f"  ORIGEN: {ORIGEN} (no es validacion fisica)")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res_,
        "nota": "Pruebas SIMULADAS. No acreditan funcionamiento del hardware.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {out}")
    return 0 if res_["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())