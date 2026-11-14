"""Pruebas de exclusion mutua de procesos y ciclo de vida de camara/LED.

SDD-P4.1 Fase 10. Origen: SIMULATED / SOFTWARE_ONLY. Sin hardware.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_process_exclusivity.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.camera.camera_manager import CameraManager  # noqa: E402
from src.hardware.device_manager import DeviceManager  # noqa: E402
from src.hardware.interfaces import EstadoCamara  # noqa: E402
from src.orchestration.process_manager import (  # noqa: E402
    PROCESOS,
    PROCESO_POR_DEFECTO,
    EstadoProceso,
    ProcessManager,
)


class R:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, tid, nombre, ok, detalle="", origen="SIMULATED"):
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle, "origen": origen})
        c = "\033[92m" if ok else "\033[91m"
        print(f"  {c}{'PASS' if ok else 'FAIL'}\033[0m  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self):
        t = len(self.rows)
        p = sum(1 for r in self.rows if r["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "pruebas": self.rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_process_exclusivity.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" EXCLUSIVIDAD DE PROCESOS Y CICLO DE VIDA (SIMULADO)")
    print("=" * 70)
    r = R()

    pm = ProcessManager.obtener()
    d = DeviceManager.obtener()
    cm = CameraManager.obtener()

    # --- E1: estado inicial sin proceso ---
    r.add("E1", "Estado inicial sin proceso activo",
          pm.snapshot()["activo"] == PROCESO_POR_DEFECTO,
          pm.snapshot()["activo"])

    # --- E2: los 4 procesos existen ---
    r.add("E2", "Existen los 4 procesos",
          set(PROCESOS) == {"INFERENCIA_FACIAL", "ENTRENAMIENTO_FACIAL",
                            "INFERENCIA_EMOCIONAL", "ENTRENAMIENTO_EMOCIONAL"},
          f"{len(PROCESOS)} procesos")

    # --- E3: activar uno, los otros 3 quedan bloqueados ---
    d.usar_simulador(presente=True, fallo_camara=0.0)
    pm2 = ProcessManager()
    pm2.iniciar("INFERENCIA_FACIAL")
    bloqueados = []
    for otro in PROCESOS:
        if otro == "INFERENCIA_FACIAL":
            continue
        ok, _ = pm2.puede_iniciar(otro)
        if not ok:
            bloqueados.append(otro)
    r.add("E3", "Un proceso activo bloquea los otros 3",
          len(bloqueados) == 3, f"bloqueados: {len(bloqueados)}/3")

    # --- E4: no se puede iniciar dos veces el mismo ---
    ok, motivo = pm2.puede_iniciar("INFERENCIA_FACIAL")
    r.add("E4", "No se puede iniciar dos veces el mismo",
          ok is False and "ya esta activo" in motivo, motivo[:50])

    # --- E5: detener libera el turno ---
    pm2.detener("INFERENCIA_FACIAL")
    ok, _ = pm2.puede_iniciar("ENTRENAMIENTO_EMOCIONAL")
    r.add("E5", "Al detener se libera el turno", ok, "siguiente proceso aceptado")

    # --- E6: pausar y reanudar ---
    pm3 = ProcessManager()
    pm3.iniciar("ENTRENAMIENTO_FACIAL")
    pm3.marcar_activo("ENTRENAMIENTO_FACIAL")
    p1 = pm3.pausar("ENTRENAMIENTO_FACIAL")["ok"]
    est_p = pm3.procesos["ENTRENAMIENTO_FACIAL"].estado.value
    p2 = pm3.reanudar("ENTRENAMIENTO_FACIAL")["ok"]
    est_r = pm3.procesos["ENTRENAMIENTO_FACIAL"].estado.value
    r.add("E6", "PAUSAR y REANUDAR funcionan",
          p1 and p2 and est_p == "PAUSADO" and est_r == "ACTIVO",
          f"{est_p} -> {est_r}")

    # --- E7: detener_todo limpia en desconexion ---
    pm3.iniciar("INFERENCIA_EMOCIONAL") if False else None
    detenidos = pm3.detener_todo("por desconexion")
    r.add("E7", "detener_todo libera todos los procesos",
          pm3.snapshot()["activo"] == PROCESO_POR_DEFECTO,
          f"detenidos: {detenidos}")

    # --- E8: la camara tiene UN solo propietario ---
    cm2 = CameraManager()
    cm2.device = d
    d.usar_simulador(presente=True, fallo_camara=0.0)
    a = cm2.abrir("proceso_A")
    b = cm2.abrir("proceso_B")
    r.add("E8", "La camara rechaza un segundo propietario",
          a.ok is True and b.ok is False and "ya la tiene" in b.detalle,
          b.detalle[:60])

    # --- E9: detener la camara apaga el LED ---
    d.hw.led(True)
    cm2.detener()
    led = d.hw.estado_led()
    r.add("E9", "Detener la camara apaga el LED",
          led.encendido is False, f"led={led.encendido}")

    # --- E10: sin camara abierta no se puede leer frame ---
    cm3 = CameraManager()
    cm3.device = d
    jpg, rc = cm3.leer_frame()
    r.add("E10", "Sin camara abierta no se entrega frame",
          jpg is None and rc.ok is False, rc.detalle)

    # --- E11: abrir sin dispositivo disponible falla con mensaje claro ---
    d2 = DeviceManager.obtener()
    d2.usar_simulador(presente=False)
    cm4 = CameraManager()
    cm4.device = d2
    res = cm4.abrir("prueba")
    r.add("E11", "Sin dispositivo, abrir camara falla claro",
          res.ok is False and "no hay dispositivo" in res.detalle.lower(),
          res.detalle[:60])

    # --- E12: camara INACTIVA != sensor apagado electricamente ---
    d3 = DeviceManager.obtener()
    d3.usar_simulador(presente=True, fallo_camara=0.0)
    d3.hw.iniciar_camara()
    res_det = d3.hw.detener_camara()
    r.add("E12", "No se afirma corte electrico del sensor",
          "NO implica corte de alimentacion" in res_det.detalle,
          res_det.detalle[:65])

    print()
    print("=" * 70)
    res_ = r.resumen()
    print(f"  RESULTADO: {res_['pass']}/{res_['total']} PASS -> {res_['resultado']}")
    print("  ORIGEN: SIMULATED (no acredita hardware real)")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res_, "nota": "Pruebas simuladas de exclusion mutua y ciclo de vida.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {out}")
    return 0 if res_["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())