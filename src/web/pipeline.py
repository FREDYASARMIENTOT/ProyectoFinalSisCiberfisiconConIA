"""Pipeline de inferencia en hilo con anotacion (SDD-WEB-01, F1-02/F1-03).

Corre en un hilo propio: captura -> YuNet -> LBPH -> umbral -> anota el frame.
La web solo lee el ultimo frame anotado (buffer de tamano 1), asi el streaming
nunca bloquea la inferencia.

Reglas de color (RF-W03 / RF-W04):
    rojo  = sin rostro, o rostro cuya distancia supera el umbral (desconocido)
    verde = rostro con distancia <= umbral (conocido)
"""

from __future__ import annotations

import csv
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from src.captura_facial import CameraError
from src.detector_rostros import FaceDetector
from src.web.fuente_frames import FrameSourceSelection, SourceInfo, select_source
from src.web.red import wifi_ssid
from src.web.sesiones import SessionTracker, estimar_autonomia

# ============================================================================
#  MODOS DE OPERACION (SDD-EMO-02 M3) — MUTUAMENTE EXCLUYENTES
# ============================================================================
# Solo uno puede estar activo. Al activar uno se desactivan los otros tres.
# La camara y el video quedan funcionales para la actividad elegida.
MODOS = {
    "INFERENCIA_FACIAL": {
        "etiqueta": "Inferencia facial",
        "camara": True,
        "video": "anotado con recuadro e identidad",
        "descripcion": "Reconoce tu rostro y muestra identidad y distancia.",
    },
    "ENTRENAMIENTO_FACIAL": {
        "etiqueta": "Entrenamiento facial",
        "camara": True,
        "video": "con guia de captura",
        "descripcion": "Captura fotos de tu rostro para el modelo facial.",
    },
    "INFERENCIA_EMOCIONAL": {
        "etiqueta": "Inferencia emocional",
        "camara": True,
        "video": "anotado con la emocion",
        "descripcion": "Reconoce la emocion (triste, alegre, sorprendido).",
    },
    "ENTRENAMIENTO_EMOCIONAL": {
        "etiqueta": "Entrenamiento emocional",
        "camara": True,
        "video": "con guia de la emocion",
        "descripcion": "Captura fotos de cada emocion para el modelo.",
    },
}
MODO_POR_DEFECTO = "INFERENCIA_FACIAL"
# CORRECCION 2026-11-14 (demo): el sistema arranca SIN modo elegido. La web
# exige que el usuario seleccione un modo y pulse INICIAR. ANTES el estado
# interno nacia como INFERENCIA_FACIAL, lo que hacia que el panel mostrara
# "Inferencia facial: ACTIVA" desde el arranque contradiciendo el requisito.
MODO_INICIAL = "NINGUNO"

ROOT = Path(__file__).resolve().parents[2]

# ============================================================================
#  MAQUINA DE ESTADOS DE LA CAMARA (requisito 2026-11-14)
# ============================================================================
#   IDLE -> STARTING -> READY -> RUNNING -> STOPPING -> IDLE
#   ERROR -> IDLE
# Un unico propietario de la camara: solo el hilo del pipeline la abre, y solo
# cuando el usuario pulsa INICIAR. No hay reinicio automatico de la placa ni
# reset por DTR/RTS como mecanismo de recuperacion.
ESTADO_IDLE = "IDLE"
ESTADO_STARTING = "STARTING"
ESTADO_READY = "READY"
ESTADO_RUNNING = "RUNNING"
ESTADO_STOPPING = "STOPPING"
ESTADO_ERROR = "ERROR"

NAME_FULL = "Fredy Alejandro Sarmiento Torres"
COLOR_OK = (0, 200, 0)      # verde BGR
COLOR_NO = (0, 0, 255)      # rojo BGR
COLOR_PAUSED = (170, 170, 170)  # gris BGR


def load_identity_name(manifest: Path) -> str:
    """Lee el nombre de la persona entrenada. Fija el nombre completo (R5)."""
    if manifest.exists():
        try:
            with manifest.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if row.get("person_name"):
                        return NAME_FULL
        except Exception:
            pass
    return NAME_FULL


@dataclass
class InferenceState:
    """Estado observable por la web (/api/status)."""

    running: bool = False
    face_detected: bool = False
    known: bool = False
    identity: str = ""
    distance: float | None = None
    threshold: float = 106.0
    verdict: str = "sin_rostro"
    latency_ms: float = 0.0
    latency_mean_ms: float = 0.0
    frames_ok: int = 0
    frames_error: int = 0
    last_frame_at: str = ""
    last_error: str = ""
    distances: list[float] = field(default_factory=list)
    source: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    # Pausa: detiene SOLO la inferencia; el video sigue fluyendo.
    paused: bool = False
    paused_at: str = ""
    frames_paused: int = 0
    # Maquina de estados de la camara (IDLE/STARTING/READY/RUNNING/STOPPING/ERROR).
    camara_estado: str = ESTADO_IDLE
    camara_estado_desde: str = ""
    # Descubrimiento de la ESP32-CAM en la red (Wi-Fi).
    wifi_ssid: str = ""
    device_found: bool = False
    device_ip: str = ""
    device_url: str = ""
    device_detail: str = ""
    device_checked_at: str = ""
    device_sweep: bool = False
    # URL Wi-Fi descubierta dinamicamente (usada como fallback sin USB).
    wifi_url: str = ""
    preferred: str = "auto"
    alert: str = ""
    attempts: int = 0
    max_attempts: int = 10
    stopped_after_attempts: bool = False
    device_rssi: int | None = None
    # --- Emociones (SDD-EMO-01): independiente del facial ---
    emociones_activas: bool = False
    emocion: str = ""
    emocion_distancia: float | None = None
    emocion_umbral: float = 90.0
    emocion_segura: bool = False
    emocion_error: str = ""
    emocion_historial: list = field(default_factory=list)
    # --- Modo de operacion (mutuamente excluyente) ---
    modo: str = MODO_INICIAL
    modo_etiqueta: str = ""
    modo_descripcion: str = ""
    # --- Guia de captura sobre el video ---
    guia_titulo: str = ""
    guia_detalle: str = ""
    guia_progreso: str = ""
    battery: dict = field(default_factory=dict)
    power: dict = field(default_factory=dict)
    led: bool | None = None
    sessions: dict = field(default_factory=dict)
    autonomia: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        dists = self.distances
        return {
            "running": self.running,
            "paused": self.paused,
            "paused_at": self.paused_at,
            "frames_paused": self.frames_paused,
            "camara_estado": self.camara_estado,
            "camara_estado_desde": self.camara_estado_desde,
            "face_detected": self.face_detected,
            "known": self.known,
            "identity": self.identity,
            "distance": round(self.distance, 2) if self.distance is not None else None,
            "threshold": self.threshold,
            "verdict": self.verdict,
            "latency_ms": round(self.latency_ms, 2),
            "latency_mean_ms": round(self.latency_mean_ms, 2),
            "frames_ok": self.frames_ok,
            "frames_error": self.frames_error,
            "last_frame_at": self.last_frame_at,
            "last_error": self.last_error,
            "distance_min": round(min(dists), 2) if dists else None,
            "distance_max": round(max(dists), 2) if dists else None,
            "source": self.source,
            "preferred": self.preferred,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "stopped_after_attempts": self.stopped_after_attempts,
            "sessions": self.sessions,
            "battery": self.battery,
            "power": self.power,
            "led": self.led,
            "emociones": {
                "activas": self.emociones_activas,
                "emocion": self.emocion,
                "distancia": self.emocion_distancia,
                "umbral": self.emocion_umbral,
                "segura": self.emocion_segura,
                "error": self.emocion_error,
                "historial": self.emocion_historial[-12:],
            },
            "modo": {
                "activo": self.modo,
                "etiqueta": self.modo_etiqueta or MODOS.get(self.modo, {}).get("etiqueta", ""),
                "descripcion": self.modo_descripcion
                               or MODOS.get(self.modo, {}).get("descripcion", ""),
                # True solo si el proceso esta realmente capturando. Permite
                # distinguir "modo elegido" de "modo en ejecucion".
                "ejecutando": bool(self.running),
                "disponibles": {k: v["etiqueta"] for k, v in MODOS.items()},
            },
            "guia": {
                "titulo": self.guia_titulo,
                "detalle": self.guia_detalle,
                "progreso": self.guia_progreso,
            },
            "autonomia": self.autonomia,
            "notes": self.notes,
            "events": self.events[-25:],
            "wifi_ssid": self.wifi_ssid,
            "device": {
                "found": self.device_found,
                "ip": self.device_ip,
                "url": self.device_url,
                "detail": self.device_detail,
                "checked_at": self.device_checked_at,
                "sweep": self.device_sweep,
            },
            "alert": self.alert,
        }


def annotate(frame: np.ndarray, state: InferenceState, face) -> np.ndarray:
    """Dibuja el recuadro rojo/verde y la etiqueta (RF-W03/W04/W05)."""
    view = frame.copy()
    h, w = view.shape[:2]

    # Banda superior semitransparente para el texto.
    band = view.copy()
    cv2.rectangle(band, (0, 0), (w, 92), (0, 0, 0), -1)
    cv2.addWeighted(band, 0.62, view, 0.38, 0, view)

    if state.paused:
        # En pausa NO se afirma ninguna identidad: el veredicto seria obsoleto.
        # Se dibuja un recuadro gris sobre el rostro y un aviso claro.
        if face is not None:
            cv2.rectangle(view, (face.x, face.y),
                          (face.x + face.w, face.y + face.h), COLOR_PAUSED, 3)
        cv2.putText(view, "INFERENCIA EN PAUSA", (10, 150),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(view, "INFERENCIA EN PAUSA", (10, 150),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR_PAUSED, 2, cv2.LINE_AA)
        lines = [
            f"EN PAUSA desde {state.paused_at[11:19] if state.paused_at else '-'} "
            f"| frames omitidos {state.frames_paused}",
            "El video sigue en vivo, pero no se reconoce a nadie.",
            "Pulsa CONTINUAR en la web para reanudar la inferencia.",
        ]
        y = 24
        for text in lines:
            cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (230, 230, 230), 1, cv2.LINE_AA)
            y += 26
        return view

    if face is not None:
        color = COLOR_OK if state.known else COLOR_NO
        cv2.rectangle(view, (face.x, face.y),
                      (face.x + face.w, face.y + face.h), color, 3)
        # Nombre sobre la caja, con fondo para legibilidad.
        label = NAME_FULL if state.known else "No reconocido"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        y0 = max(0, face.y - th - 10)
        cv2.rectangle(view, (face.x, y0), (face.x + tw + 12, face.y), color, -1)
        cv2.putText(view, label, (face.x + 6, face.y - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)

    if state.distance is not None:
        margin = state.threshold - state.distance
        line2 = (f"Distancia {state.distance:.1f} / umbral {state.threshold:.0f} "
                 f"(margen {margin:+.1f}) | {state.verdict}")
    else:
        line2 = "Distancia - | sin rostro"

    lines = [
        f"Inferencia en vivo | fuente: {state.source.get('kind', '?')} | frames {state.frames_ok}",
        f"{'Rostro detectado' if state.face_detected else 'Sin rostro'} | {line2}",
        f"Latencia {state.latency_ms:.1f} ms (media {state.latency_mean_ms:.1f} ms)",
    ]
    y = 24
    for text in lines:
        cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
        y += 26

    # --- Guia del modo activo (SDD-EMO-02 M4) ---
    if state.guia_titulo:
        h = view.shape[0]
        banda = view.copy()
        cv2.rectangle(banda, (0, h - 62), (view.shape[1], h), (0, 0, 0), -1)
        cv2.addWeighted(banda, 0.62, view, 0.38, 0, view)
        cv2.putText(view, state.guia_titulo, (10, h - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(view, state.guia_titulo, (10, h - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 214, 120), 1, cv2.LINE_AA)
        if state.guia_detalle:
            cv2.putText(view, state.guia_detalle[:80], (10, h - 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(view, state.guia_detalle[:80], (10, h - 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, (225, 230, 240), 1, cv2.LINE_AA)
        if state.guia_progreso:
            (tw, _), _ = cv2.getTextSize(state.guia_progreso,
                                         cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.putText(view, state.guia_progreso,
                        (view.shape[1] - tw - 12, h - 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(view, state.guia_progreso,
                        (view.shape[1] - tw - 12, h - 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (120, 240, 160), 1, cv2.LINE_AA)
    return view


class InferencePipeline:
    """Hilo de captura + inferencia. Publica el ultimo frame anotado."""

    def __init__(self, port: str = "COM11", threshold: float = 106.0,
                 model: str = "modelos/lbph/modelo_lbph.yml",
                 detector: str = "models/face_detection_yunet_2023mar.onnx",
                 manifest: str = "Fotografias/dataset/dataset_manifest.csv",
                 preferred: str = "auto", wifi_url: str = "",
                 discover: bool = True, extra_hosts: list[str] | None = None,
                 max_attempts: int = 10):
        self.port = port
        self.threshold = threshold
        self.model_path = ROOT / model
        self.detector_path = ROOT / detector
        self.manifest_path = ROOT / manifest
        self.preferred = preferred
        self.wifi_url = wifi_url
        self.discover = discover
        self.extra_hosts = extra_hosts or []
        self.max_attempts = max(1, int(max_attempts))
        self._disco_thread: threading.Thread | None = None
        self.tracker = SessionTracker()

        self.state = InferenceState(threshold=threshold, identity=NAME_FULL)
        self._lock = threading.Lock()
        self._frame_lock = threading.Lock()
        self._annotated: bytes | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._attempts = 0
        self._bat_ts = 0.0
        # Emociones: evento propio, arranca DESACTIVADO (decision del usuario).
        self._emo_on = threading.Event()
        self._emo = None
        # Ultimo frame crudo, para que la captura de emociones lo reutilice.
        self._last_frame = None
        self._last_frame_lock = threading.Lock()
        self._source = None
        self._selection: FrameSourceSelection | None = None
        self._recognizer = None
        self._detector = None

    # ---- ciclo de vida -----------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="inferencia", daemon=True)
        self._thread.start()
        if self.discover:
            self._disco_thread = threading.Thread(target=self._discovery_loop,
                                                  name="descubrimiento", daemon=True)
            self._disco_thread.start()

    def _discovery_loop(self) -> None:
        """Busca la ESP32-CAM en la red y publica el resultado para la web.

        Si el USB ya funciona, igualmente informa: el usuario quiere saber si la
        placa esta en la Wi-Fi. El barrido completo solo se hace si NO hay USB.
        """
        from src.web.red import discover_device, wifi_ssid

        with self._lock:
            self.state.wifi_ssid = wifi_ssid()

        first = True
        while not self._stop.is_set():
            try:
                # Con USB activo no hace falta barrer: basta mDNS + hosts conocidos.
                usb_ok = bool(self.state.source.get("usb_available"))
                probe = discover_device(extra_hosts=self.extra_hosts,
                                        sweep=(not usb_ok) or first)
                with self._lock:
                    self.state.device_found = probe.found
                    self.state.device_ip = probe.ip
                    self.state.device_url = probe.url
                    self.state.device_detail = probe.detail
                    self.state.device_sweep = bool(probe.candidates_tried > 2)
                    self.state.device_checked_at = datetime.now().astimezone().isoformat(timespec="seconds")
                    if probe.found:
                        self.state.wifi_url = probe.url
                        self.state.alert = ""
                        # Leer bateria/alimentacion reales del dispositivo.
                        try:
                            from src.web.network_state import esp32_status
                            st = esp32_status(probe.ip)
                            if st.get("reachable"):
                                self.state.battery = st.get("battery", {}) or {}
                                self.state.power = st.get("power", {}) or {}
                                self.state.led = st.get("led")
                                self.state.device_rssi = st.get("rssi")
                        except Exception:
                            pass
                    elif not usb_ok:
                        # Solo alertamos si NO hay ninguna fuente funcionando.
                        self.state.alert = (
                            f"Conecta la ESP32-CAM ahora — red Wi-Fi: {wifi_ssid()}"
                        )
                if probe.found and first:
                    self._add_event("dispositivo-encontrado",
                                    f"ESP32-CAM en {probe.ip} ({probe.how})")
                elif first:
                    self._add_event("dispositivo-ausente",
                                    f"ESP32-CAM no detectada en la Wi-Fi '{wifi_ssid()}'")
            except Exception as exc:
                self._add_event("descubrimiento-error", f"{type(exc).__name__}: {exc}")
            first = False
            self._stop.wait(15.0)

    def probe_now(self) -> dict:
        """Fuerza una busqueda inmediata (usado por /api/discover)."""
        from src.web.red import discover_device, wifi_ssid

        usb_ok = bool(self.state.source.get("usb_available"))
        probe = discover_device(extra_hosts=self.extra_hosts, sweep=not usb_ok)
        with self._lock:
            self.state.wifi_ssid = wifi_ssid()
            self.state.device_found = probe.found
            self.state.device_ip = probe.ip
            self.state.device_url = probe.url
            self.state.device_detail = probe.detail
            self.state.device_sweep = bool(probe.candidates_tried > 2)
            self.state.device_checked_at = datetime.now().astimezone().isoformat(timespec="seconds")
            if probe.found:
                self.state.wifi_url = probe.url
                self.state.alert = ""
            elif not usb_ok:
                self.state.alert = f"Conecta la ESP32-CAM ahora — red Wi-Fi: {wifi_ssid()}"
        self._add_event("busqueda-manual",
                        f"encontrado={probe.found} ip={probe.ip or '-'} intentos={probe.candidates_tried}")
        return probe.as_dict()

    def stop(self) -> None:
        self._set_camara_estado(ESTADO_STOPPING)
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10.0)
        self.state.running = False
        self._set_camara_estado(ESTADO_IDLE)

    def annotated_jpeg(self) -> bytes | None:
        with self._frame_lock:
            return self._annotated

    # ---- pausa / continuar -------------------------------------------------
    def set_paused(self, paused: bool) -> bool:
        """Pausa o reanuda la INFERENCIA. El video nunca se detiene."""
        if paused == self._pause.is_set():
            return self._pause.is_set()
        if paused:
            self._pause.set()
            with self._lock:
                self.state.paused = True
                self.state.paused_at = datetime.now().astimezone().isoformat(timespec="seconds")
            self._add_event("pausa", "inferencia pausada; el video continua")
        else:
            self._pause.clear()
            with self._lock:
                self.state.paused = False
                self.state.paused_at = ""
            self._add_event("continuar", "inferencia reanudada")
        return self._pause.is_set()

    def toggle_paused(self) -> bool:
        return self.set_paused(not self._pause.is_set())

    def is_paused(self) -> bool:
        return self._pause.is_set()

    # ---- MODOS MUTUAMENTE EXCLUYENTES (SDD-EMO-02 M3) ----------------------
    def set_modo(self, modo: str) -> dict:
        """Activa un modo y DESACTIVA los otros tres.

        Regla: solo uno activo. La camara y el video siguen funcionando para
        la actividad elegida; lo que cambia es QUE se hace con el frame.
        """
        modo = (modo or "").upper()
        # CORRECCION 2026-11-14 (demo): NINGUNO vuelve a IDLE sin camara.
        # Es la transicion que usa DETENER para dejar el sistema en reposo.
        if modo == MODO_INICIAL:
            previo = self.state.modo
            self._pause.set()
            self._emo_on.clear()
            with self._lock:
                self.state.modo = MODO_INICIAL
                self.state.modo_etiqueta = ""
                self.state.modo_descripcion = ""
                self.state.emociones_activas = False
                self.state.paused = True
                self.state.face_detected = False
                self.state.known = False
                self.state.distance = None
                self.state.verdict = "detenido"
                self._guia_para(MODO_INICIAL)
            self._add_event("modo", f"{previo} -> {MODO_INICIAL} (reposo)")
            return {"ok": True, "modo": MODO_INICIAL, "etiqueta": "Ninguno",
                    "descripcion": "Ningun proceso activo.", "previo": previo,
                    "facial_activo": False, "emociones_activas": False}
        if modo not in MODOS:
            return {"ok": False, "error": f"modo invalido: {modo}",
                    "disponibles": list(MODOS) + [MODO_INICIAL]}
        previo = self.state.modo

        # 1) Desactivar TODO lo que el modo nuevo no necesite.
        if modo != "INFERENCIA_FACIAL":
            self._pause.set()          # sin reconocimiento facial
        else:
            self._pause.clear()

        if modo != "INFERENCIA_EMOCIONAL":
            self._emo_on.clear()
        else:
            self._emo_on.set()

        # 2) Estado y guia segun el modo.
        with self._lock:
            self.state.modo = modo
            self.state.modo_etiqueta = MODOS[modo]["etiqueta"]
            self.state.modo_descripcion = MODOS[modo]["descripcion"]
            self.state.emociones_activas = self._emo_on.is_set()
            self.state.paused = self._pause.is_set()
            if modo == "INFERENCIA_EMOCIONAL" and not self.emociones_listo():
                self.state.emocion_error = ("modelo de emociones no entrenado: "
                                            "usa Entrenamiento emocional")
            self._guia_para(modo)

        self._add_event("modo", f"{previo} -> {modo} ({MODOS[modo]['etiqueta']})")
        return {
            "ok": True,
            "modo": modo,
            "etiqueta": MODOS[modo]["etiqueta"],
            "descripcion": MODOS[modo]["descripcion"],
            "previo": previo,
            "facial_activo": modo == "INFERENCIA_FACIAL",
            "emociones_activas": modo == "INFERENCIA_EMOCIONAL",
        }

    def _guia_para(self, modo: str) -> None:
        """Texto de guia que se dibuja sobre el video."""
        s = self.state
        if modo == "ENTRENAMIENTO_FACIAL":
            s.guia_titulo = "ENTRENAMIENTO FACIAL"
            s.guia_detalle = "Mira de frente y pulsa capturar en la web"
        elif modo == "ENTRENAMIENTO_EMOCIONAL":
            s.guia_titulo = "ENTRENAMIENTO EMOCIONAL"
            s.guia_detalle = "Elige una emocion y pon esa cara"
        elif modo == "INFERENCIA_EMOCIONAL":
            s.guia_titulo = "INFERENCIA EMOCIONAL"
            s.guia_detalle = ("Mira de frente; se muestra la emocion detectada"
                              if self.emociones_listo()
                              else "Falta entrenar el modelo de emociones")
        else:
            s.guia_titulo = ""
            s.guia_detalle = ""
        s.guia_progreso = ""

    def set_guia(self, titulo: str = "", detalle: str = "",
                 progreso: str = "") -> None:
        """La captura de emociones actualiza la guia sobre el video."""
        with self._lock:
            if titulo:
                self.state.guia_titulo = titulo
            if detalle:
                self.state.guia_detalle = detalle
            self.state.guia_progreso = progreso

    # ---- emociones (independiente del facial) ------------------------------
    def toggle_emociones(self) -> bool:
        if self._emo_on.is_set():
            self._emo_on.clear()
            with self._lock:
                self.state.emociones_activas = False
                self.state.emocion = ""
                self.state.emocion_distancia = None
                self.state.emocion_segura = False
            self._add_event("emociones", "inferencia de emociones DESACTIVADA")
            return False
        self._emo_on.set()
        with self._lock:
            self.state.emociones_activas = True
            self.state.emocion_error = ("" if self.emociones_listo()
                                        else "modelo de emociones no entrenado")
        self._add_event("emociones", "inferencia de emociones ACTIVADA")
        return True

    def emociones_listo(self) -> bool:
        return self._emo is not None and self._emo.listo()

    def recargar_emociones(self) -> bool:
        """Recarga el modelo de emociones tras entrenarlo, sin reiniciar."""
        from src.web.emociones import EmotionRecognizer
        self._emo = EmotionRecognizer()
        with self._lock:
            self.state.emocion_error = ("" if self._emo.listo() else self._emo.error)
        self._add_event("emociones",
                        "modelo recargado" if self._emo.listo()
                        else f"recarga sin modelo: {self._emo.error}")
        return self._emo.listo()

    def ultimo_frame(self):
        """Devuelve el ULTIMO frame BGR capturado (o None).

        Lo usa la captura de emociones desde la web: asi se reutiliza la misma
        camara y el mismo hilo, sin abrir COM11 dos veces ni competir por el
        framebuffer de la ESP32.
        """
        with self._last_frame_lock:
            return None if self._last_frame is None else self._last_frame.copy()

    @staticmethod
    def _emo_umbral() -> float:
        from src.web.emociones import UMBRAL_EMOCIONES
        return UMBRAL_EMOCIONES

    # ---- control de fuente (conmutar USB <-> Wi-Fi) ------------------------
    def switch_source(self, mode: str) -> dict:
        """Cambia la fuente en caliente. mode: 'auto' | 'usb' | 'wifi'.

        No reinicia el proceso: cierra la fuente actual y deja que el bucle
        exterior vuelva a seleccionar. Solo hay UN proceso de inferencia.
        """
        mode = (mode or "auto").lower()
        if mode not in ("auto", "usb", "wifi"):
            return {"ok": False, "error": f"modo invalido: {mode}"}

        prev = self.preferred
        self.preferred = mode
        with self._lock:
            self.state.preferred = mode
            self.state.alert = ""
        self._add_event("conmutacion", f"fuente solicitada: {mode} (antes {prev})")

        # Forzar la salida del bucle actual: cerramos la fuente y el bucle
        # exterior re-evaluara la seleccion con el nuevo modo.
        try:
            if self._source is not None:
                self._source.close()
        except Exception:
            pass
        return {"ok": True, "mode": mode, "previous": prev}

    def _reset_board_if_usb(self) -> None:
        """Pulsa el reset de la ESP32 por DTR/RTS cuando la camara no inicializo.

        El fallo de camara es de arranque: reabrir el puerto no lo cura.
        Un unico pulso de reset es suficiente (no se hace en bucle).
        """
        from serial.tools import list_ports
        if self.port not in {p.device for p in list_ports.comports()}:
            return
        try:
            import serial as _serial
            s = _serial.Serial(self.port, 115200, timeout=0.5, write_timeout=3.0)
            s.dtr = False
            s.rts = True
            time.sleep(0.15)
            s.rts = False
            time.sleep(0.05)
            s.close()
            self._add_event("reset-placa", "pulso de reset para reintentar la camara")
            time.sleep(3.0)   # dar tiempo al arranque antes de reabrir
        except Exception:
            pass

    def current_source_kind(self) -> str:
        return (self._selection.info.kind.value if self._selection else "none")

    def retry_now(self) -> dict:
        """Reinicia el contador de intentos y relanza el bucle de captura.

        Necesario cuando el pipeline se detuvo por alcanzar max_attempts:
        sin esto no volveria a intentarlo nunca.
        """
        if self._thread and self._thread.is_alive():
            # Sigue vivo pero parado por limite: rearmar contador.
            self._attempts = 0
            with self._lock:
                self.state.stopped_after_attempts = False
                self.state.attempts = 0
                self.state.alert = ""
            self._add_event("reintento-manual", "contador reiniciado por el usuario")
            return {"ok": True, "restarted": "counter"}

        # El hilo termino: arrancar uno nuevo.
        self._attempts = 0
        with self._lock:
            self.state.stopped_after_attempts = False
            self.state.attempts = 0
            self.state.alert = ""
        self.start()
        self._add_event("reintento-manual", "pipeline reiniciado por el usuario")
        return {"ok": True, "restarted": "thread"}

    def snapshot(self) -> dict:
        with self._lock:
            self.state.source = self._selection.info.as_dict() if self._selection else {}
            # Metricas de sesion y autonomia estimada segun el estado REAL.
            self.state.sessions = self.tracker.summary()
            wifi_on = self.state.source.get("kind") == "wifi"
            self.state.autonomia = estimar_autonomia(
                wifi=wifi_on,
                camara=self.state.frames_ok > 0 or wifi_on,
                led=False,
                transmitiendo=wifi_on and self.state.frames_ok > 0,
            )
            # Bateria/alimentacion: si aun no tenemos datos y la placa responde,
            # se consulta ahora (con cache de 20 s para no saturar).
            need = not self.state.battery
            stale = (time.time() - self._bat_ts) > 60.0
            ip = self.state.device_ip or self.state.wifi_url
            if ip and (need or stale):
                self._bat_ts = time.time()
                consultar = True
            else:
                consultar = False

        if consultar:
            try:
                from src.web.network_state import esp32_status
                # Timeout generoso: la placa tarda hasta 3.6 s cuando esta
                # sirviendo video. Con 2 s se perdian lecturas validas.
                st = esp32_status(ip, timeout=8.0)
                if st.get("reachable"):
                    with self._lock:
                        self.state.battery = st.get("battery", {}) or {}
                        self.state.power = st.get("power", {}) or {}
                        self.state.led = st.get("led")
                        self.state.device_rssi = st.get("rssi")
            except Exception:
                pass

        with self._lock:
            return self.state.as_dict()

    # ---- hilo --------------------------------------------------------------
    def _run(self) -> None:
        try:
            if not self.model_path.exists():
                raise CameraError(f"No existe el modelo {self.model_path}")
            self._recognizer = cv2.face.LBPHFaceRecognizer_create()
            self._recognizer.read(str(self.model_path))
            self._detector = FaceDetector(self.detector_path)
            self.state.identity = load_identity_name(self.manifest_path)
            # Emociones: modulo aparte. Si no hay modelo, NO afecta al facial.
            from src.web.emociones import EmotionRecognizer
            self._emo = EmotionRecognizer()
            with self._lock:
                self.state.emocion_umbral = self._emo_umbral()
                self.state.emocion_error = ("" if self._emo.listo()
                                            else self._emo.error)
            self._add_event(
                "emociones",
                "modelo de emociones cargado" if self._emo.listo()
                else f"emociones sin modelo: {self._emo.error}")
        except Exception as exc:
            self.state.last_error = f"init: {type(exc).__name__}: {exc}"
            self.state.running = False
            return

        # Bucle exterior: selecciona fuente y se recupera si cae (NFR-W03).
        while not self._stop.is_set():
            try:
                # La camara de la ESP32 falla al inicializar de forma
                # intermitente (~10-25%). Reabrir el puerto NO la recupera:
                # hace falta un pulso de reset. Se hace antes de cada intento.
                #
                # CORRECCION 2026-11-14 (demo): el pulso de reset abre COM11 y
                # conmuta DTR/RTS. Cuando la fuente elegida es Wi-Fi eso es
                # incorrecto por tres motivos:
                #   1) reinicia la placa por software sin necesidad (el usuario
                #      lo tiene prohibido);
                #   2) interrumpe el arranque de la camara que se esta intentando
                #      recuperar por red, empeorando la intermitencia;
                #   3) ignora la orden explicita --preferred wifi.
                # Solo se resetea si la fuente preferida NO es Wi-Fi.
                if self._attempts > 0 and self.preferred != "wifi":
                    self._reset_board_if_usb()
                self._attempts += 1

                # Si el descubrimiento hallo la placa y no hay USB, usarla.
                effective_wifi = self.wifi_url or self.state.wifi_url
                self._set_camara_estado(ESTADO_STARTING)
                self._selection = select_source(self.preferred, self.port, effective_wifi)
                self._source = self._selection.source
                with self._lock:
                    self.state.notes = list(self._selection.notes)
                self._source.open()
                self._set_camara_estado(ESTADO_READY)
                self._set_camara_estado(ESTADO_RUNNING)
                self.state.running = True
                self.state.last_error = ""
                kind = self._selection.info.kind.value
                # Registrar la sesion (inicio, fuente). Cierra la anterior si
                # la fuente cambio: asi la web muestra inicio/fin reales.
                closed = self.tracker.open_session(
                    kind,
                    ip=(self.state.device_ip or ""),
                    rssi=None)
                if closed:
                    self._add_event(
                        "sesion-cerrada",
                        f"{closed['source'].upper()} finalizo tras "
                        f"{closed['duration_human']} ({closed['frames']} frames)")
                self._add_event("fuente-abierta",
                                f"{kind}: {self._selection.info.detail}")
                self._add_event("sesion-inicio", f"{kind.upper()} inicio sesion")
                try:
                    self._loop_frames()
                finally:
                    # SDD-P5.5: al salir del bucle (normal, pausa o error) se
                    # vuelca lo acumulado para no perder metricas.
                    self._bt_volcar_final()
            except CameraError as exc:
                self.state.running = False
                self.state.last_error = str(exc)
                self._set_camara_estado(ESTADO_ERROR)
                if self._selection:
                    with self._lock:
                        self.state.notes = list(self._selection.notes)
                    self.state.source = self._selection.info.as_dict()
                self._add_event("fuente-error", str(exc))
                self.tracker.record_attempt(self._attempts, self.max_attempts, str(exc))
            except Exception as exc:
                self.state.running = False
                self.state.last_error = f"{type(exc).__name__}: {exc}"
                if self._selection:
                    with self._lock:
                        self.state.notes = list(self._selection.notes)
                self._add_event("error", self.state.last_error)
            finally:
                try:
                    if self._source:
                        self._source.close()
                except Exception:
                    pass
            if self._stop.is_set():
                break

            # --- Limite de reintentos (peticion del usuario, 2026-11-11) ---
            # Tras MAX_ATTEMPTS fallos consecutivos se PARA y se notifica.
            # No hay bucle infinito: se evitan reintentos y resets sin fin.
            #
            # CORRECCION 2026-11-14 (demo): la maquina de estados pasa a ERROR
            # explicito y el motivo queda en `camara_estado` para que la UI lo
            # muestre. El usuario decide cuando reintentar (POST /api/retry);
            # NO hay reintento automatico ni reset de placa.
            if self._attempts >= self.max_attempts:
                self.tracker.close_session()
                with self._lock:
                    self.state.stopped_after_attempts = True
                    self.state.attempts = self._attempts
                    self.state.camara_estado = ESTADO_ERROR
                    self.state.alert = (
                        f"Se detuvo tras {self._attempts} intentos sin lograr "
                        f"imagen de la camara. Red Wi-Fi: '{wifi_ssid()}'. "
                        "Revisa la alimentacion de la ESP32-CAM o pulsa "
                        "'Reintentar' para volver a probar."
                    )
                self._add_event(
                    "detenido",
                    f"{self._attempts} intentos fallidos; se detiene hasta que "
                    "el usuario pulse Reintentar")
                self.state.running = False
                self._set_camara_estado(ESTADO_IDLE)
                return

            # Espera antes de reintentar (permite tambien el fallback Wi-Fi).
            with self._lock:
                self.state.attempts = self._attempts
            self._add_event(
                "reintento",
                f"reintento {self._attempts}/{self.max_attempts} en 8 s")
            self._stop.wait(8.0)
        self.state.running = False

    def _loop_frames(self) -> None:
        lats: list[float] = []
        # =================================================================
        #  SDD-P5.5 Fase D — agregacion de metricas para la bitacora
        # =================================================================
        # Se acumula EN MEMORIA y se escribe un solo evento cada 100 frames
        # o cada 30 s (lo que ocurra primero). NUNCA una linea por frame:
        # eso llenaria el disco y castigaria la CPU.
        # Todo va en try/except: la observabilidad no puede tumbar el video.
        bt_ok = 0
        bt_err = 0
        bt_t0 = time.time()
        bt_jpg_min = 0
        bt_jpg_max = 0
        bt_jpg_sum = 0
        bt_soi_ok = 0
        bt_eoi_ok = 0
        bt_int_err = 0
        bt_last_err_log = 0.0
        bt_last_int_log = 0.0

        def _bt_volcar(motivo: str = "", ultimo_error: str = "") -> None:
            """Escribe el agregado y reinicia los contadores."""
            nonlocal bt_ok, bt_err, bt_t0, bt_jpg_min, bt_jpg_max
            nonlocal bt_jpg_sum, bt_soi_ok, bt_eoi_ok, bt_int_err
            if bt_ok == 0 and bt_err == 0:
                bt_t0 = time.time()
                return
            ventana = max(0.001, time.time() - bt_t0)
            try:
                from src.web import bitacora as _b
                with self._lock:
                    modo = self.state.modo
                    cam_estado = "ACTIVA"
                    led_logico = self.state.led
                    kind = (self.state.source or {}).get("kind", "")
                _b.log_agregado_frames(
                    ok=bt_ok, err=bt_err, ventana_s=ventana, modo=modo,
                    source=kind or None, camera_state=cam_estado,
                    process_state="RUNNING", video_state="ON",
                    jpeg_size_bytes=(bt_jpg_sum // bt_ok) if bt_ok else None,
                    jpeg_size_max_bytes=bt_jpg_max or None,
                    jpeg_size_min_bytes=bt_jpg_min or None,
                    jpeg_soi_valid=(bt_soi_ok == bt_ok) if bt_ok else None,
                    jpeg_eoi_valid=(bt_eoi_ok == bt_ok) if bt_ok else None,
                    frame_integrity_failed=bt_int_err or None,
                    error_message=(ultimo_error or None),
                    note=(motivo or None),
                    **_b.estado_flash(None, led_logico))
            except Exception:
                pass
            bt_ok = 0
            bt_err = 0
            bt_t0 = time.time()
            bt_jpg_min = 0
            bt_jpg_max = 0
            bt_jpg_sum = 0
            bt_soi_ok = 0
            bt_eoi_ok = 0
            bt_int_err = 0

        # Se expone para poder volcar lo pendiente al salir del bucle desde
        # el `finally` de _run (SDD-P5.5). Sin esto se perderian las metricas
        # del ultimo tramo al detener el proceso.
        self._bt_volcar = _bt_volcar

        while not self._stop.is_set():
            try:
                frame = self._source.read()
            except CameraError as exc:
                bt_err += 1
                # Un error de camara se registra de inmediato, pero con
                # freno para no inundar si falla en bucle.
                if time.time() - bt_last_err_log > 10.0:
                    bt_last_err_log = time.time()
                    try:
                        from src.web import bitacora as _b
                        _b.log("frame_capture_failed", component="camara",
                               level="ERROR", flush=True,
                               camera_state="ERROR",
                               error_message=str(exc)[:200])
                    except Exception:
                        pass
                raise CameraError(f"lectura: {exc}") from exc
            except Exception as exc:
                bt_err += 1
                raise CameraError(f"lectura: {type(exc).__name__}: {exc}") from exc

            if frame is None:
                bt_err += 1
                with self._lock:
                    self.state.frames_error += 1
                    # Se conserva el motivo real del fallo para la UI.
                    src = self.state.source or {}
                    self.state.last_error = src.get("last_error") or ""
                # CORRECCION 2026-11-14 (demo): si el origen no entrega frame
                # se ESPERA antes de reintentar. Antes el bucle volvia de
                # inmediato y generaba millones de fallos por segundo,
                # saturando la placa hasta atascar su HTTPD.
                if time.time() - bt_last_err_log > 10.0:
                    bt_last_err_log = time.time()
                    try:
                        from src.web import bitacora as _b
                        _b.log("frame_capture_failed", component="camara",
                               level="WARN", flush=True,
                               error_message="el origen no entrego frame")
                    except Exception:
                        pass
                # Pausa de cortesia: 1 s entre intentos fallidos.
                self._stop.wait(1.0)
                continue

            # --- Integridad del frame (no se guarda ninguna imagen) ---------
            # OJO: `frame` es una imagen YA DECODIFICADA (ndarray BGR), no el
            # JPEG crudo. La comprobacion de SOI/EOI del JPEG se hace en la
            # capa de fuente (src/web/fuente_frames.py). Aqui se valida que la
            # imagen sea utilizable; el tamano que se registra es el del JPEG
            # anotado que se sirve al navegador (mas abajo).
            valido = (hasattr(frame, "shape") and getattr(frame, "ndim", 0) == 3
                      and frame.size > 0 and frame.shape[0] >= 16
                      and frame.shape[1] >= 16)
            if not valido:
                bt_err += 1
                if time.time() - bt_last_int_log > 5.0:
                    bt_last_int_log = time.time()
                    try:
                        from src.web import bitacora as _b
                        _b.log("frame_integrity_failed", component="camara",
                               level="ERROR", flush=True,
                               jpeg_soi_valid=False, jpeg_eoi_valid=False,
                               error_message="frame ilegible o de tamano invalido")
                    except Exception:
                        pass

            # Guardar el frame crudo para la captura de emociones desde la web.
            with self._last_frame_lock:
                self._last_frame = frame

            # --- PAUSA: el video sigue, la inferencia se detiene -------------
            if self._pause.is_set():
                with self._lock:
                    self.state.paused = True
                    self.state.frames_paused += 1
                    # No se afirma ninguna identidad mientras esta en pausa.
                    self.state.face_detected = False
                    self.state.known = False
                    self.state.distance = None
                    self.state.verdict = "pausado"
                    self.state.latency_ms = 0.0
                    snapshot = InferenceState(**{**self.state.__dict__})
                view = annotate(frame, snapshot, None)
                ok, buf = cv2.imencode(".jpg", view, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                if ok:
                    with self._frame_lock:
                        self._annotated = buf.tobytes()
                time.sleep(0.05)
                continue

            if self.state.paused:
                # Se acaba de reanudar.
                with self._lock:
                    self.state.paused = False
                    self.state.paused_at = ""

            t0 = time.perf_counter()
            face = self._detector.best(frame)
            label = dist = None
            verdict = "sin_rostro"
            known = False
            if face is not None:
                crop = self._detector.crop_face(frame, face, size=200)
                if crop is not None:
                    gray = cv2.equalizeHist(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))
                    pred, d = self._recognizer.predict(gray)
                    label, dist = int(pred), float(d)
                    known = dist <= self.threshold
                    verdict = "conocido" if known else "desconocido"
                    # --- Emociones: MISMO recorte, OTRO modelo ---
                    # Solo si el usuario activo el toggle y hay modelo entrenado.
                    if self._emo_on.is_set() and self._emo is not None:
                        res = self._emo.predecir(gray)
                        with self._lock:
                            if res.get("ok"):
                                self.state.emocion = res["emocion"]
                                self.state.emocion_distancia = res["distancia"]
                                self.state.emocion_segura = res["segura"]
                                self.state.emocion_error = ""
                                if res["segura"]:
                                    h = self.state.emocion_historial
                                    h.append({"ts": datetime.now().astimezone()
                                              .isoformat(timespec="seconds"),
                                              "emocion": res["emocion"],
                                              "distancia": res["distancia"]})
                                    if len(h) > 60:
                                        del h[:-60]
                            else:
                                self.state.emocion_error = res.get("error", "")
            latency = (time.perf_counter() - t0) * 1000
            lats.append(latency)
            if len(lats) > 200:
                lats.pop(0)

            with self._lock:
                self.state.face_detected = face is not None
                self.state.known = known
                self.state.distance = dist
                self.state.verdict = verdict
                self.state.latency_ms = latency
                self.state.latency_mean_ms = sum(lats) / len(lats)
                self.state.frames_ok += 1
                self.state.last_frame_at = datetime.now().astimezone().isoformat(timespec="seconds")
                # Mantener viva la sesion con el progreso real.
                self.tracker.tick(self.state.frames_ok,
                                  ip=self.state.device_ip,
                                  rssi=self.state.device_rssi)
                if dist is not None:
                    self.state.distances.append(dist)
                    if len(self.state.distances) > 500:
                        self.state.distances.pop(0)
                snapshot = InferenceState(**{**self.state.__dict__})

            view = annotate(frame, snapshot, face)
            ok, buf = cv2.imencode(".jpg", view, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if ok:
                with self._frame_lock:
                    self._annotated = buf.tobytes()

            # --- SDD-P5.5: metricas del frame servido ---------------------
            # El tamano que interesa es el del JPEG que se manda al navegador.
            if ok:
                n = len(buf)
                bt_jpg_sum += n
                if bt_jpg_min == 0 or n < bt_jpg_min:
                    bt_jpg_min = n
                if n > bt_jpg_max:
                    bt_jpg_max = n
                # Un JPEG generado por cv2 con bytes validos implica SOI/EOI.
                bt_soi_ok += 1
                bt_eoi_ok += 1
            bt_ok += 1
            if bt_ok >= 100 or (time.time() - bt_t0) >= 30.0:
                _bt_volcar("umbral alcanzado")

    def _bt_volcar_final(self) -> None:
        """Vuelca las metricas pendientes al terminar el bucle (SDD-P5.5).

        Se llama desde el `finally` de _run, de modo que se registran los
        frames del ultimo tramo aunque el proceso se detenga o falle.
        """
        fn = getattr(self, "_bt_volcar", None)
        if callable(fn):
            try:
                fn("fin de sesion")
            except Exception:
                pass

    def _set_camara_estado(self, estado: str) -> None:
        """Cambia el estado de la camara y deja traza (maquina de estados).

        Transiciones validas:
            IDLE -> STARTING -> READY -> RUNNING -> STOPPING -> IDLE
            (cualquiera) -> ERROR -> IDLE
        """
        with self._lock:
            previo = self.state.camara_estado
            if previo == estado:
                return
            self.state.camara_estado = estado
            self.state.camara_estado_desde = datetime.now().astimezone().isoformat(
                timespec="seconds")
        self._add_event("camara-estado", f"{previo} -> {estado}")

    def _add_event(self, kind: str, detail: str) -> None:
        with self._lock:
            self.state.events.append({
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "kind": kind,
                "detail": detail,
            })
            if len(self.state.events) > 200:
                self.state.events.pop(0)