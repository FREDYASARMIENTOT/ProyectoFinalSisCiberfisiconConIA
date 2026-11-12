"""Metricas de sesion de conexion (SDD-INTERACTIVE-01).

Responde a la peticion del usuario:

  "muestra mas monitoreo si el ESP32-CAM alcanza hacer conexion wifi y por
   cuanto tiempo le alcanza su energia autonoma y que bateria interna por
   cuanto mantiene su wifi e inferencia y led prendidos; muestrame estos
   datos en la webapp, fecha inicio y fin de conexion o intentos en la
   seccion de eventos"

Registra:
  - Sesiones de conexion (USB y Wi-Fi) con inicio, fin y duracion
  - Intentos fallidos con su marca de tiempo
  - Estimacion de autonomia energetica a partir de consumo medido + capacidad
    de bateria CONFIGURABLE (no se inventa: si no hay dato, se declara).

IMPORTANTE sobre la autonomia:
  El consumo real y la capacidad de la bateria NO se han medido en este
  proyecto. Se usa un MODELO con valores declarados y se marca claramente
  como ESTIMACION. No se presenta como medicion.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SESSIONS_PATH = ROOT / "evidence" / "network" / "connection_sessions.json"

# --- Modelo energetico (VALORES DECLARADOS, no medidos) --------------------
# Corriente tipica del ESP32-CAM segun el estado de sus subsistemas.
# Fuente: ordenes de magnitud publicos del ESP32 + OV3660. NO medidos aqui.
CONSUMO_MA = {
    "wifi_tx": 160.0,      # Wi-Fi transmitiendo (picos >300 mA)
    "wifi_idle": 80.0,     # Wi-Fi asociado, sin trafico intenso
    "camara": 60.0,        # sensor activo capturando
    "led": 8.0,            # LED/flash encendido
    "usb_only": 70.0,      # solo camara, sin Wi-Fi
}

# Capacidad de referencia de una bateria interna Li-ion 18650 tipica.
BATERIA_MAH_DEFAULT = 2000.0
EFICIENCIA_REGULADOR = 0.85   # perdidas del regulador 3.3 V


@dataclass
class Session:
    """Una sesion continua de conexion por una fuente."""

    source: str                      # "usb" | "wifi"
    started: str = ""
    ended: str = ""
    frames: int = 0
    duration_s: float = 0.0
    ip: str = ""
    rssi: int | None = None

    def as_dict(self) -> dict:
        return {
            "source": self.source,
            "started": self.started,
            "ended": self.ended,
            "duration_s": round(self.duration_s, 1),
            "duration_human": human(self.duration_s),
            "frames": self.frames,
            "ip": self.ip,
            "rssi": self.rssi,
        }


def human(seconds: float) -> str:
    """Duracion legible: 1 h 23 min 45 s."""
    s = int(max(0, seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h} h {m} min {sec} s"
    if m:
        return f"{m} min {sec} s"
    return f"{sec} s"


def estimar_autonomia(bateria_mah: float = BATERIA_MAH_DEFAULT,
                      wifi: bool = True, camara: bool = True,
                      led: bool = False, transmitiendo: bool = True) -> dict:
    """Estimacion de autonomia. Declara explicitamente que NO es medicion."""
    consumo = 0.0
    detalle = {}
    if camara:
        consumo += CONSUMO_MA["camara"]
        detalle["camara"] = CONSUMO_MA["camara"]
    if wifi:
        clave = "wifi_tx" if transmitiendo else "wifi_idle"
        consumo += CONSUMO_MA[clave]
        detalle[clave] = CONSUMO_MA[clave]
    if not wifi and camara:
        detalle["usb_only"] = CONSUMO_MA["usb_only"]
    if led:
        consumo += CONSUMO_MA["led"]
        detalle["led"] = CONSUMO_MA["led"]

    # autonomia = capacidad util / consumo
    util = bateria_mah * EFICIENCIA_REGULADOR
    horas = util / consumo if consumo > 0 else 0.0

    return {
        "es_estimacion": True,
        "aviso": ("ESTIMACION con valores declarados. El consumo real y la "
                  "capacidad de la bateria NO se han medido en este proyecto."),
        "bateria_mah": bateria_mah,
        "eficiencia_regulador": EFICIENCIA_REGULADOR,
        "consumo_ma": round(consumo, 1),
        "consumo_detalle": detalle,
        "horas_estimadas": round(horas, 2),
        "autonomia_human": human(horas * 3600),
        "escenarios": {
            "solo_camara_usb": round(util / CONSUMO_MA["camara"], 2),
            "camara_mas_wifi_tx": round(util / (CONSUMO_MA["camara"] + CONSUMO_MA["wifi_tx"]), 2),
            "todo_con_led": round(util / (CONSUMO_MA["camara"] + CONSUMO_MA["wifi_tx"] + CONSUMO_MA["led"]), 2),
        },
    }


class SessionTracker:
    """Sigue sesiones de conexion y las persiste para evidencia."""

    def __init__(self, path: Path = SESSIONS_PATH):
        self.path = path
        self.current: Session | None = None
        self.sessions: list[Session] = []
        self.attempts: list[dict] = []
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.sessions = [Session(**s) for s in data.get("sessions", [])]
            self.attempts = data.get("attempts", [])
        except Exception:
            pass

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
            "sessions": [s.as_dict() for s in self.sessions[-50:]],
            "attempts": self.attempts[-100:],
        }
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                             encoding="utf-8")

    def open_session(self, source: str, ip: str = "",
                     rssi: int | None = None) -> dict | None:
        """Abre una sesion. Si ya habia una de otra fuente, la cierra."""
        now = datetime.now().astimezone()
        closed = None
        if self.current and self.current.source != source:
            closed = self.close_session()
        if self.current is None:
            self.current = Session(
                source=source,
                started=now.isoformat(timespec="seconds"),
                ip=ip,
                rssi=rssi,
            )
            self._save()
        return closed

    def close_session(self) -> dict | None:
        """Cierra la sesion actual y la archiva."""
        if self.current is None:
            return None
        now = datetime.now().astimezone()
        self.current.ended = now.isoformat(timespec="seconds")
        try:
            t0 = datetime.fromisoformat(self.current.started)
            self.current.duration_s = (now - t0).total_seconds()
        except Exception:
            self.current.duration_s = 0.0
        self.sessions.append(self.current)
        out = self.current.as_dict()
        self.current = None
        self._save()
        return out

    def tick(self, frames: int, ip: str = "", rssi: int | None = None) -> None:
        """Actualiza la sesion activa con el progreso."""
        if self.current is None:
            return
        self.current.frames = frames
        if ip:
            self.current.ip = ip
        if rssi is not None:
            self.current.rssi = rssi
        try:
            t0 = datetime.fromisoformat(self.current.started)
            self.current.duration_s = (
                datetime.now().astimezone() - t0).total_seconds()
        except Exception:
            pass

    def record_attempt(self, n: int, total: int, error: str) -> None:
        """Registra un intento fallido con su marca de tiempo."""
        self.attempts.append({
            "at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "attempt": n,
            "total": total,
            "error": error[:200],
        })
        self._save()

    def summary(self) -> dict:
        """Resumen para la webapp: sesiones con inicio, fin y duracion."""
        act = None
        if self.current:
            try:
                t0 = datetime.fromisoformat(self.current.started)
                dur = (datetime.now().astimezone() - t0).total_seconds()
            except Exception:
                dur = 0.0
            act = {
                "source": self.current.source,
                "started": self.current.started,
                "duration_s": round(dur, 1),
                "duration_human": human(dur),
                "frames": self.current.frames,
                "ip": self.current.ip,
                "rssi": self.current.rssi,
            }
        return {
            "active_session": act,
            "recent_sessions": [s.as_dict() for s in self.sessions[-10:]],
            "recent_attempts": self.attempts[-15:],
            "total_sessions": len(self.sessions),
        }