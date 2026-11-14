"""Maquina de estados y exclusion mutua de procesos (SDD-P4.1 Fase 3 y 7).

Los CUATRO procesos son mutuamente excluyentes. Solo uno puede estar activo.
Cada uno tiene: INICIAR, PAUSAR, REANUDAR, DETENER.

Estados de un proceso:
    INACTIVO -> INICIANDO -> ACTIVO <-> PAUSADO
                       \\-> ERROR
    cualquiera -> DETENIENDO -> INACTIVO
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from src.hardware.interfaces import Origen


class EstadoProceso(str, Enum):
    INACTIVO = "INACTIVO"
    INICIANDO = "INICIANDO"
    ACTIVO = "ACTIVO"
    PAUSADO = "PAUSADO"
    DETENIENDO = "DETENIENDO"
    ERROR = "ERROR"


# Definicion de los cuatro procesos.
PROCESOS = {
    "INFERENCIA_FACIAL": {
        "etiqueta": "Inferencia facial",
        "requiere_camara": True,
        "requiere_led": False,     # la inferencia facial no necesita flash
        "entrena": False,
        "descripcion": "Reconoce el rostro y muestra identidad y distancia.",
    },
    "ENTRENAMIENTO_FACIAL": {
        "etiqueta": "Entrenamiento facial",
        "requiere_camara": True,
        "requiere_led": True,      # capturar necesita iluminacion uniforme
        "entrena": True,
        "descripcion": "Captura fotos del rostro para el modelo facial.",
    },
    "INFERENCIA_EMOCIONAL": {
        "etiqueta": "Inferencia emocional",
        "requiere_camara": True,
        "requiere_led": False,
        "entrena": False,
        "descripcion": "Reconoce la emocion (alegre, triste, sorprendido).",
    },
    "ENTRENAMIENTO_EMOCIONAL": {
        "etiqueta": "Entrenamiento emocional",
        "requiere_camara": True,
        "requiere_led": True,
        "entrena": True,
        "descripcion": "Captura fotos de cada emocion para su modelo.",
    },
}

PROCESO_POR_DEFECTO = "NINGUNO"


@dataclass
class Proceso:
    nombre: str
    estado: EstadoProceso = EstadoProceso.INACTIVO
    frames: int = 0
    capturas: int = 0
    iniciado: str = ""
    pausado_en: str = ""
    error: str = ""
    avisos: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        meta = PROCESOS.get(self.nombre, {})
        return {
            "nombre": self.nombre,
            "etiqueta": meta.get("etiqueta", self.nombre),
            "estado": self.estado.value,
            "activo": self.estado in (EstadoProceso.ACTIVO, EstadoProceso.PAUSADO),
            "frames": self.frames,
            "capturas": self.capturas,
            "iniciado": self.iniciado,
            "pausado_en": self.pausado_en,
            "error": self.error,
            "requiere_camara": meta.get("requiere_camara", True),
            "requiere_led": meta.get("requiere_led", False),
            "descripcion": meta.get("descripcion", ""),
        }


class ProcessManager:
    """Un unico proceso activo a la vez. Exclusion mutua garantizada."""

    _instancia: "ProcessManager | None" = None
    _lock_clase = threading.Lock()

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.procesos: dict[str, Proceso] = {
            k: Proceso(nombre=k) for k in PROCESOS
        }
        self.activo: str = PROCESO_POR_DEFECTO
        self.eventos: list[dict] = []

    @classmethod
    def obtener(cls) -> "ProcessManager":
        with cls._lock_clase:
            if cls._instancia is None:
                cls._instancia = cls()
            return cls._instancia

    # ---- eventos --------------------------------------------------------
    def _evento(self, tipo: str, detalle: str) -> None:
        self.eventos.append({
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "tipo": tipo, "detalle": detalle,
        })
        if len(self.eventos) > 200:
            del self.eventos[:-200]

    # ---- operaciones ----------------------------------------------------
    def puede_iniciar(self, nombre: str) -> tuple[bool, str]:
        """Comprueba exclusion mutua ANTES de tocar el hardware."""
        if nombre not in PROCESOS:
            return False, f"proceso desconocido: {nombre}"
        with self.lock:
            if self.activo != PROCESO_POR_DEFECTO:
                if self.activo == nombre:
                    return False, f"{nombre} ya esta activo"
                otro = PROCESOS[self.activo]["etiqueta"]
                return False, (f"hay otro proceso activo ({otro}). "
                               "Detenlo antes de iniciar este.")
            return True, ""

    def iniciar(self, nombre: str) -> dict:
        ok, motivo = self.puede_iniciar(nombre)
        if not ok:
            return {"ok": False, "error": motivo}
        with self.lock:
            p = self.procesos[nombre]
            p.estado = EstadoProceso.INICIANDO
            p.error = ""
            p.iniciado = datetime.now().astimezone().isoformat(timespec="seconds")
            self.activo = nombre
            self._evento("iniciar", nombre)
            return {"ok": True, "proceso": nombre,
                    "etiqueta": PROCESOS[nombre]["etiqueta"],
                    "estado": p.estado.value}

    def marcar_activo(self, nombre: str) -> None:
        """Lo llama quien realmente arranco la captura."""
        with self.lock:
            if nombre in self.procesos:
                self.procesos[nombre].estado = EstadoProceso.ACTIVO

    def pausar(self, nombre: str) -> dict:
        with self.lock:
            p = self.procesos.get(nombre)
            if p is None or p.estado != EstadoProceso.ACTIVO:
                return {"ok": False, "error": f"{nombre} no esta activo"}
            p.estado = EstadoProceso.PAUSADO
            p.pausado_en = datetime.now().astimezone().isoformat(timespec="seconds")
            self._evento("pausar", nombre)
            return {"ok": True, "proceso": nombre, "estado": p.estado.value}

    def reanudar(self, nombre: str) -> dict:
        with self.lock:
            p = self.procesos.get(nombre)
            if p is None or p.estado != EstadoProceso.PAUSADO:
                return {"ok": False, "error": f"{nombre} no esta pausado"}
            p.estado = EstadoProceso.ACTIVO
            p.pausado_en = ""
            self._evento("reanudar", nombre)
            return {"ok": True, "proceso": nombre, "estado": p.estado.value}

    def detener(self, nombre: str) -> dict:
        with self.lock:
            p = self.procesos.get(nombre)
            if p is None:
                return {"ok": False, "error": f"proceso desconocido: {nombre}"}
            p.estado = EstadoProceso.DETENIENDO
            self._evento("detener", nombre)
            p.estado = EstadoProceso.INACTIVO
            p.pausado_en = ""
            if self.activo == nombre:
                self.activo = PROCESO_POR_DEFECTO
            return {"ok": True, "proceso": nombre, "estado": p.estado.value}

    def detener_todo(self, motivo: str = "") -> list[str]:
        """Se usa en desconexion: libera todos los procesos con orden."""
        detenidos = []
        with self.lock:
            for nombre, p in self.procesos.items():
                if p.estado != EstadoProceso.INACTIVO:
                    p.estado = EstadoProceso.INACTIVO
                    p.pausado_en = ""
                    detenidos.append(nombre)
            self.activo = PROCESO_POR_DEFECTO
            if detenidos:
                self._evento("detener_todo", f"{detenidos} {motivo}")
        return detenidos

    def error(self, nombre: str, detalle: str) -> None:
        with self.lock:
            p = self.procesos.get(nombre)
            if p is not None:
                p.estado = EstadoProceso.ERROR
                p.error = detalle
                self._evento("error", f"{nombre}: {detalle}")

    def contar_frame(self, nombre: str) -> None:
        with self.lock:
            p = self.procesos.get(nombre)
            if p is not None:
                p.frames += 1

    def contar_captura(self, nombre: str) -> None:
        with self.lock:
            p = self.procesos.get(nombre)
            if p is not None:
                p.capturas += 1

    # ---- consultas ------------------------------------------------------
    def snapshot(self) -> dict:
        with self.lock:
            return {
                "activo": self.activo,
                "activo_etiqueta": (PROCESOS[self.activo]["etiqueta"]
                                    if self.activo in PROCESOS else "Ninguno"),
                "procesos": {k: v.as_dict() for k, v in self.procesos.items()},
                "eventos": self.eventos[-12:],
            }