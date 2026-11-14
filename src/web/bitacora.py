"""Bitacora persistente de actividad de la camara (SDD-P5.4 Fase E).

TODO se guarda en el disco del PC Windows, NUNCA en la ESP32-CAM:
no se usa SPIFFS, LittleFS, NVS ni tarjeta SD de la placa.

Formato: JSON Lines UTF-8, append-only, un objeto por linea.

Politica de disco:
  - Archivo activo   : logs/camera/camera_activity.jsonl
  - Rotacion         : al superar 10 MB
  - Historicos       : camera_activity.1.jsonl ... .10.jsonl (maximo 10)
  - Retencion        : 30 dias (los mas viejos se borran)
  - Criticos         : flush inmediato a disco
  - Metricas         : se pueden agrupar (no se pierde nada al cerrar normal)

PRIVACIDAD (regla dura):
  NUNCA se registran imagenes, recortes, embeddings, coordenadas faciales,
  nombres de personas, contrasenas, tokens ni secretos Wi-Fi. Solo metricas
  y estados. `_LIMPIAR` elimina cualquier clave sensible que llegue por error.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR_LOGS = ROOT / "logs" / "camera"
ARCHIVO = DIR_LOGS / "camera_activity.jsonl"

SCHEMA_VERSION = 1
MAX_BYTES = 10 * 1024 * 1024      # 10 MB por archivo
MAX_HISTORICOS = 10               # camera_activity.1 .. .10
RETENCION_DIAS = 30

# Niveles validos
NIVELES = {"DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"}

# Estados fisicos que NO se pueden afirmar sin medicion
NO_VERIFICADO = "NOT_VERIFIED"
NO_DISPONIBLE = "NOT_AVAILABLE"

# Claves prohibidas: se descartan aunque lleguen por error.
_PROHIBIDAS = {
    "image", "imagen", "jpeg", "frame_jpeg", "foto", "photo", "picture",
    "base64", "img_b64", "face_crop", "recorte", "embedding", "embeddings",
    "descriptor", "encoding", "landmarks", "face_box", "bbox",
    "identity", "identidad", "person_name", "nombre_persona", "name",
    "password", "contrasena", "token", "device_token", "wifi_password",
    "secret", "secreto", "api_key", "authorization",
}

_lock = threading.RLock()
_session_id = ""
_correlacion = ""


def _ahora() -> tuple[str, str]:
    """(local con zona, UTC). UTC en formato ISO Z."""
    local = datetime.now().astimezone()
    utc = datetime.now(timezone.utc)
    return (local.isoformat(timespec="milliseconds"),
            utc.isoformat(timespec="milliseconds").replace("+00:00", "Z"))


def iniciar_sesion() -> str:
    """Crea el ID de sesion de esta ejecucion del servidor."""
    global _session_id, _correlacion
    with _lock:
        if not _session_id:
            _session_id = datetime.now().strftime("S%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
        _correlacion = uuid.uuid4().hex[:12]
        return _session_id


def session_id() -> str:
    with _lock:
        return _session_id or iniciar_sesion()


def correlacion() -> str:
    with _lock:
        return _correlacion


def nueva_correlacion() -> str:
    """Para agrupar los eventos de una misma operacion (p. ej. un inicio)."""
    global _correlacion
    with _lock:
        _correlacion = uuid.uuid4().hex[:12]
        return _correlacion


def _filtrar(datos: dict) -> dict:
    """Quita claves prohibidas y valores no serializables."""
    limpio: dict = {}
    for k, v in datos.items():
        if k.lower() in _PROHIBIDAS:
            continue
        if isinstance(v, (bytes, bytearray, memoryview)):
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            limpio[k] = v
        elif isinstance(v, (list, tuple)):
            # Solo listas de escalares cortas (p.ej. contadores por clase)
            try:
                limpio[k] = [x for x in v if isinstance(x, (str, int, float, bool))][:32]
            except Exception:
                continue
        elif isinstance(v, dict):
            try:
                limpio[k] = {str(a): b for a, b in list(v.items())[:32]
                             if isinstance(b, (str, int, float, bool)) or b is None}
            except Exception:
                continue
    return limpio


def _rotar_si_hace_falta() -> None:
    """Rota el archivo activo si supera MAX_BYTES."""
    try:
        if not ARCHIVO.exists() or ARCHIVO.stat().st_size < MAX_BYTES:
            return
        # 1) Desplazar historicos: .9 -> .10, .8 -> .9, ...
        for i in range(MAX_HISTORICOS - 1, 0, -1):
            viejo = DIR_LOGS / f"camera_activity.{i}.jsonl"
            nuevo = DIR_LOGS / f"camera_activity.{i + 1}.jsonl"
            if viejo.exists():
                if nuevo.exists():
                    nuevo.unlink(missing_ok=True)
                viejo.rename(nuevo)
        # 2) El activo pasa a .1
        destino = DIR_LOGS / "camera_activity.1.jsonl"
        if destino.exists():
            destino.unlink(missing_ok=True)
        ARCHIVO.rename(destino)
    except Exception:
        # Nunca romper la aplicacion por la rotacion
        pass


def _purgar_antiguos() -> None:
    """Borra historicos con mas de RETENCION_DIAS."""
    limite = time.time() - RETENCION_DIAS * 86400
    try:
        for f in DIR_LOGS.glob("camera_activity*.jsonl"):
            try:
                if f.stat().st_mtime < limite:
                    f.unlink(missing_ok=True)
            except Exception:
                continue
    except Exception:
        pass


def log(event: str, *, component: str = "web", level: str = "INFO",
        flush: bool = False, **campos) -> dict | None:
    """Escribe un evento. Devuelve el registro escrito (o None si fallo).

    `flush=True` fuerza el vaciado a disco: usarlo en eventos criticos y
    errores, no en metricas de alta frecuencia.
    """
    try:
        DIR_LOGS.mkdir(parents=True, exist_ok=True)
        _rotar_si_hace_falta()

        local, utc = _ahora()
        reg = {
            "schema_version": SCHEMA_VERSION,
            "event_id": uuid.uuid4().hex,
            "timestamp_local": local,
            "timestamp_utc": utc,
            "session_id": session_id(),
            "correlation_id": correlacion(),
            "component": component,
            "event": event,
            "level": level if level in NIVELES else "INFO",
        }
        # Estados por defecto: NO se inventan valores, se declaran ausentes.
        reg.setdefault("flash_physical_state", NO_VERIFICADO)
        reg.update(_filtrar(campos))

        linea = json.dumps(reg, ensure_ascii=False, separators=(",", ":"))
        with _lock:
            with ARCHIVO.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(linea + "\n")
                if flush or level in ("ERROR", "CRITICAL", "WARN"):
                    fh.flush()
                    os.fsync(fh.fileno())
        return reg
    except Exception:
        # La observabilidad NUNCA debe tumbar la aplicacion.
        return None


def log_agregado_frames(*, ok: int, err: int, ventana_s: float,
                        modo: str = "", **campos) -> dict | None:
    """Resumen de frames (no una linea por frame).

    Se llama cada 100 frames o cada 30 s, lo que ocurra primero, y solo
    mientras hay un proceso activo.
    """
    fps = round(ok / ventana_s, 2) if ventana_s > 0 else None
    return log("frame_capture_batch", component="camara", level="INFO",
               frame_count_ok=ok, frame_count_error=err,
               duration_ms=int(ventana_s * 1000), fps=fps, mode=modo,
               **campos)


def estado_flash(orden: bool | None, logico: bool | None,
                 fisico_observado: str | None = None) -> dict:
    """Representa el estado del flash SIN afirmar lo fisico.

    `orden` viene del endpoint que manda encender/apagar; `logico` es lo que
    el firmware reporta; `fisico_observado` solo si una persona lo verifico.
    Si no hay verificacion, queda NOT_VERIFIED.
    """
    return {
        "flash_command_state": ("ON" if orden else "OFF") if orden is not None else NO_DISPONIBLE,
        "flash_logical_state": ("ON" if logico else "OFF") if logico is not None else NO_DISPONIBLE,
        "flash_physical_state": fisico_observado or NO_VERIFICADO,
    }


def estado_mismatch(logico: bool, observado: str,
                    detalle: str = "") -> dict | None:
    """Registra LED_STATE_MISMATCH cuando lo logico y lo fisico no cuadran."""
    return log("led_state_mismatch", component="iluminacion", level="WARN",
               flush=True,
               flash_logical_state=("ON" if logico else "OFF"),
               flash_physical_state=observado,
               error_message=detalle or "el estado logico y el fisico no coinciden")


def resumen_archivos() -> dict:
    """Estado de los archivos de bitacora (para la web y los informes)."""
    try:
        DIR_LOGS.mkdir(parents=True, exist_ok=True)
        activo = ARCHIVO.stat().st_size if ARCHIVO.exists() else 0
        hist = sorted(DIR_LOGS.glob("camera_activity.*.jsonl"))
        total = activo + sum(f.stat().st_size for f in hist if f.exists())
        return {
            "ruta": str(ARCHIVO),
            "activo_bytes": activo,
            "historicos": len(hist),
            "total_bytes": total,
            "max_por_archivo": MAX_BYTES,
            "max_historicos": MAX_HISTORICOS,
            "retencion_dias": RETENCION_DIAS,
            "solo_en_pc": True,
        }
    except Exception:
        return {"ruta": str(ARCHIVO), "activo_bytes": 0, "historicos": 0,
                "total_bytes": 0, "solo_en_pc": True}


def cerrar() -> None:
    """Vacia lo pendiente al cerrar el servidor (cierre ordenado)."""
    log("web_stopped", component="servidor", level="INFO", flush=True) 
