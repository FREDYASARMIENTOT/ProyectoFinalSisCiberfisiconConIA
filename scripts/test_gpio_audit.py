"""Auditoria estatica de GPIO4 y GPIO33 (SDD-P5.5 Fase F).

Origen: COMPILE_ONLY / SOFTWARE_ONLY. No toca hardware.

Comprueba, sobre el CODIGO EFECTIVO (sin comentarios):

  - Todas las escrituras de GPIO4 y quien las hace.
  - Que existe un unico propietario del flash.
  - Que GPIO33 NO se usa en ninguna parte.
  - Que el pinout coincide con AI-Thinker (evidencia de la variante).
  - Que no hay PWM/temporizadores que enciendan el flash.
  - Que el firmware no enciende el flash en ningun camino.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_gpio_audit.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "firmware" / "esp32cam_dual" / "esp32cam_dual.ino"

# Pinout de referencia AI-Thinker (easytarget/esp32-cam-webserver camera_pins.h)
AI_THINKER = {
    "PWDN_GPIO_NUM": "32", "RESET_GPIO_NUM": "-1", "XCLK_GPIO_NUM": "0",
    "SIOD_GPIO_NUM": "26", "SIOC_GPIO_NUM": "27", "Y9_GPIO_NUM": "35",
    "Y8_GPIO_NUM": "34", "Y7_GPIO_NUM": "39", "Y6_GPIO_NUM": "36",
    "Y5_GPIO_NUM": "21", "Y4_GPIO_NUM": "19", "Y3_GPIO_NUM": "18",
    "Y2_GPIO_NUM": "5", "VSYNC_GPIO_NUM": "25", "HREF_GPIO_NUM": "23",
    "PCLK_GPIO_NUM": "22",
}


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SOFTWARE_ONLY"):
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


def codigo_efectivo(texto: str) -> str:
    """Quita comentarios de bloque y de linea de un .ino."""
    t = re.sub(r"(?s)/\*.*?\*/", "", texto)
    return "\n".join(l for l in t.splitlines()
                     if not l.strip().startswith("//"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_gpio_audit.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" AUDITORIA DE GPIO4 / GPIO33 — SDD-P5.5")
    print("=" * 70)
    print(" Origen: COMPILE_ONLY / SOFTWARE_ONLY (sin hardware)")
    print()
    r = R()

    if not FW.exists():
        print("ERROR: no se encuentra el firmware")
        return 1
    bruto = FW.read_text(encoding="utf-8", errors="replace")
    code = codigo_efectivo(bruto)

    # ---- G1: pinout coincide con AI-Thinker ----
    definidos = dict(re.findall(r"#define\s+(\w+)\s+(-?\d+)", code))
    coinciden = {k: (definidos.get(k) == v) for k, v in AI_THINKER.items()}
    n_ok = sum(1 for v in coinciden.values() if v)
    r.add("G1", "Pinout de camara coincide con AI-Thinker",
          n_ok == len(AI_THINKER), f"{n_ok}/{len(AI_THINKER)} pines")

    # ---- G2: GPIO4 es el flash declarado ----
    led = re.search(r"#define\s+LED_GPIO_NUM\s+(\d+)", code)
    r.add("G2", "LED_GPIO_NUM declarado como 4 (flash)",
          bool(led) and led.group(1) == "4",
          f"LED_GPIO_NUM={led.group(1) if led else '?'}")

    # ---- G3: inventario de escrituras de GPIO4 ----
    escrituras = re.findall(r"digitalWrite\(LED_GPIO_NUM,\s*(LOW|HIGH)\)", code)
    llamadas = re.findall(r"ledWrite\((true|false|atoi[^)]*)\)", code)
    r.add("G3", "Inventario de escrituras de GPIO4",
          len(escrituras) + len(llamadas) >= 3,
          f"{len(escrituras)} digitalWrite + {len(llamadas)} ledWrite")

    # ---- G4: ninguna escritura directa enciende el flash ----
    r.add("G4", "Todas las digitalWrite directas son HIGH (apagado)",
          all(e == "HIGH" for e in escrituras) and len(escrituras) >= 2,
          f"{escrituras}")

    # ---- G5: no existe ledWrite(true) literal ----
    r.add("G5", "No hay ningun ledWrite(true) en el firmware",
          "ledWrite(true)" not in code,
          "solo se enciende por valor de endpoint HTTP")

    # ---- G6: propietario unico ----
    r.add("G6", "Un unico propietario de GPIO4 (ledWrite)",
          code.count("static void ledWrite(") == 1,
          "una sola definicion de ledWrite")

    # ---- G7: ledGuard solo apaga ----
    m = re.search(r"static void ledGuard\(\)\s*\{(.*?)\n\}", code, re.S)
    guard = m.group(1) if m else ""
    r.add("G7", "ledGuard solo apaga, nunca enciende",
          "ledWrite(false)" in guard and "ledWrite(true)" not in guard,
          "proteccion termica = apagado")

    # ---- G8: ledGuard no lee el pin ----
    r.add("G8", "ledGuard no usa digitalRead (no reenciende)",
          "digitalRead" not in guard,
          "g_led es la unica fuente de verdad")

    # ---- G9: GPIO33 no se usa ----
    usos33 = re.findall(r"\bGPIO_NUM\s+33\b|\bpinMode\(33|digitalWrite\(33"
                        r"|\bledcWrite\(\s*33", code)
    r.add("G9", "GPIO33 NO se usa en el firmware",
          len(usos33) == 0, f"{len(usos33)} usos")

    # ---- G10: sin PWM sobre el flash ----
    r.add("G10", "Sin PWM ni ledcWrite sobre el flash",
          "ledcWrite" not in code and "ledcAttach" not in code,
          "sin modulacion de anchura de pulso")

    # ---- G11: sin temporizadores ni tareas que toquen el LED ----
    toca_timer = re.search(r"(Ticker|esp_timer_create|xTaskCreate)[^;]{0,200}"
                           r"(ledWrite|LED_GPIO_NUM)", code, re.S)
    r.add("G11", "Ningun temporizador o tarea de FreeRTOS enciende el flash",
          toca_timer is None, "sin Ticker/timer/task sobre GPIO4")

    # ---- G12: setup apaga el flash antes de cualquier otra cosa ----
    m_setup = re.search(r"void setup\(\)\s*\{(.*?)\n\}", code, re.S)
    setup = m_setup.group(1) if m_setup else ""
    pos_pin = setup.find("pinMode(LED_GPIO_NUM")
    pos_serial = setup.find("Serial.begin")
    r.add("G12", "setup() apaga el flash ANTES de Serial.begin",
          pos_pin != -1 and pos_serial != -1 and pos_pin < pos_serial,
          f"pinMode en {pos_pin} < Serial.begin en {pos_serial}")

    # ---- G13: el flash tambien se reafirma tras los delays ----
    r.add("G13", "El apagado se reafirma tras los delays de arranque",
          setup.count("digitalWrite(LED_GPIO_NUM, HIGH)") >= 2,
          f"{setup.count('digitalWrite(LED_GPIO_NUM, HIGH)')} reafirmaciones")

    # ---- G14: polaridad documentada en el codigo ----
    r.add("G14", "Polaridad LOW=encendido declarada en el codigo",
          "on ? LOW : HIGH" in code, "activo en LOW")

    # ---- G15: endpoints de iluminacion son explicitos ----
    ep = re.findall(r'"/api/control"|"/control"', code)
    r.add("G15", "Iluminacion solo por endpoints explicitos",
          len(ep) >= 2, f"{len(ep)} endpoint(s)")

    # ---- G16: el backend no enciende el LED solo ----
    app = (ROOT / "src" / "web" / "app.py").read_text(encoding="utf-8",
                                                      errors="replace")
    # Buscar esp32_led(... True) fuera del endpoint /api/led
    enciende_auto = re.findall(r"esp32_led\([^)]*,\s*True", app)
    r.add("G16", "El backend no ordena encender el LED automaticamente",
          len(enciende_auto) == 0, f"{len(enciende_auto)} llamadas con True")

    # ---- G17: hay un solo endpoint que enciende y lo pide el usuario ----
    # La condicion real es `if isinstance(payload, dict) and "on" in payload:`,
    # por eso se busca la subcadena sin el `if` delante.
    r.add("G17", "El endpoint /api/led exige el parametro 'on'",
          ('"on" in payload' in app) and ("falta 'on'" in app),
          "orden explicita obligatoria")

    print()
    print("=" * 70)
    res = r.resumen()
    print(f"  RESULTADO: {res['pass']}/{res['total']} PASS -> {res['resultado']}")
    print("  ORIGEN: COMPILE_ONLY / SOFTWARE_ONLY (no acredita hardware)")
    print("=" * 70)

    # ---- Informe del inventario para documentar ----
    print()
    print("  INVENTARIO DE ESCRITURAS DE GPIO4 (codigo efectivo):")
    for i, linea in enumerate(code.splitlines(), 1):
        if "LED_GPIO_NUM" in linea and ("digitalWrite" in linea or "pinMode" in linea):
            print(f"    {linea.strip()}")

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res,
        "pinout_ai_thinker": coinciden,
        "escrituras_digitalWrite": escrituras,
        "nota": ("Auditoria estatica. No se activo ningun GPIO. "
                 "La placa permanecio desconectada."),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {args.out}")
    return 0 if res["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())