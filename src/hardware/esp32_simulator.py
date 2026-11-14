"""Dispositivo SIMULADO (SDD-P4.1 Fase 2).

Permite desarrollar, probar y demostrar TODA la aplicacion sin ESP32-CAM.

GARANTIA ANTI-ENGAÑO (leccion L1):
  Este objeto declara SIEMPRE `es_simulado = True` y su origen es SIMULATED.
  Nunca afirma haber encendido un LED fisico. Los frames que entrega son
  sinteticos y llevan la marca "SIMULADO" dibujada dentro de la imagen, de
  modo que una captura de pantalla no pueda confundirse con hardware real.

Simula ademas fallos que en la placa son reales e intermitentes:
  - La camara falla al inicializar ~50 % de las veces (como la OV3660 real).
  - El servidor HTTP puede fallar por memoria.
  - Timeouts y frames corruptos.
Asi el codigo de recuperacion se prueba de verdad sin la placa.
"""

from __future__ import annotations

import random
import time
from datetime import datetime

import cv2
import numpy as np

from src.hardware.interfaces import (
    EstadoCamara,
    EstadoLed,
    InfoDispositivo,
    Origen,
    Resultado,
)

# Mensajes de la placa REAL que el simulador reproduce para probar el parser.
BOOT_OK = [
    "=== ESP32-CAM DUAL (USB serie + Wi-Fi HTTP) ===",
    "FB_MUTEX=OK",
    "LED_APAGADO_POR_DEFECTO (seguridad termica)",
    "CAMERA_INIT=ESP_OK (0x0)",
    "SENSOR_PID=0x3660",
    "WIFI_CONNECTING ssid=Sarmiroa",
    "WIFI_CONNECTED",
    "IP=192.168.1.94",
    "HTTP_SERVER_READY",
    "READY",
]

BOOT_CAM_FAIL = [
    "=== ESP32-CAM DUAL (USB serie + Wi-Fi HTTP) ===",
    "FB_MUTEX=OK",
    "LED_APAGADO_POR_DEFECTO (seguridad termica)",
    "CAMERA_INIT=ESP_FAIL (0xffffffff)",
    "CAMARA NO INICIALIZADA",
    "WIFI_CONNECTING ssid=Sarmiroa",
    "WIFI_CONNECTED",
    "IP=192.168.1.94",
    "HTTP_SERVER_FAIL err=0x101 (ESP_ERR_NO_MEM)",
    "READY",
]


class Esp32CamSimulator:
    """Implementacion simulada de `HardwareCamara`."""

    es_simulado = True

    def __init__(self, *, presente: bool = False,
                 puerto: str = "COM_SIM",
                 fallo_camara: float = 0.0,
                 entregar_frames: bool = True,
                 latencia_ms: float = 40.0,
                 seed: int = 1234):
        self.presente = presente
        self.puerto = puerto
        # Probabilidad de que la camara falle al inicializar (real ~50 %).
        self.fallo_camara = fallo_camara
        self.entregar_frames = entregar_frames
        self.latencia_ms = latencia_ms
        self.rng = random.Random(seed)

        self._validado = False
        self._estado_cam = EstadoCamara.INACTIVA
        self._led = EstadoLed(encendido=False, confirmado=True,
                              origen=Origen.SIMULATED,
                              detalle="LED simulado, apagado por defecto")
        self._frames = 0
        self._intentos_camara = 0
        self._lineas_arranque: list[str] = []
        self._t_inicio = time.time()

    # ---- dispositivo ----------------------------------------------------
    def detectar(self) -> InfoDispositivo:
        return InfoDispositivo(
            presente=self.presente,
            puerto=self.puerto if self.presente else "",
            vid="0403" if self.presente else "",
            pid="6001" if self.presente else "",
            firmware="3.0.0-dual-sim" if self._validado else "",
            ip="192.168.1.94" if self._validado else "",
            mac="20:50:0d:8d:0e:14" if self.presente else "",
            origen=Origen.SIMULATED,
            detalle=("dispositivo SIMULADO presente" if self.presente
                     else "dispositivo SIMULADO desconectado"),
        )

    def validar(self) -> Resultado:
        if not self.presente:
            return Resultado(False, "no hay dispositivo simulado conectado",
                             Origen.SIMULATED)
        time.sleep(self.latencia_ms / 1000.0)
        self._validado = True
        self._lineas_arranque = list(BOOT_OK)
        return Resultado(True, "ESP32-CAM simulada validada (FW 3.0.0-dual-sim)",
                         Origen.SIMULATED,
                         {"firmware": "3.0.0-dual-sim", "puerto": self.puerto})

    def info(self) -> InfoDispositivo:
        return self.detectar()

    def lineas_arranque(self) -> list[str]:
        """Salida de arranque simulada, para probar el parser sin la placa."""
        return list(self._lineas_arranque or BOOT_CAM_FAIL)

    # ---- camara ---------------------------------------------------------
    def iniciar_camara(self, timeout: float = 20.0) -> Resultado:
        if not self._validado:
            return Resultado(False, "dispositivo no validado", Origen.SIMULATED)
        self._intentos_camara += 1
        self._estado_cam = EstadoCamara.INICIALIZANDO
        time.sleep(self.latencia_ms / 1000.0)
        if self.rng.random() < self.fallo_camara:
            self._estado_cam = EstadoCamara.ERROR
            self._lineas_arranque = list(BOOT_CAM_FAIL)
            return Resultado(
                False,
                "CAMERA_INIT=ESP_FAIL (0xffffffff) [SIMULADO: fallo intermitente]",
                Origen.SIMULATED)
        self._estado_cam = EstadoCamara.LISTA
        self._lineas_arranque = list(BOOT_OK)
        return Resultado(True, "CAMERA_INIT=ESP_OK SENSOR_PID=0x3660",
                         Origen.SIMULATED)

    def detener_camara(self) -> Resultado:
        previo = self._estado_cam
        self._estado_cam = EstadoCamara.INACTIVA
        return Resultado(
            True,
            f"capturas detenidas (estaba {previo.value}). "
            "NO implica corte de alimentacion del sensor.",
            Origen.SIMULATED)

    def estado_camara(self) -> EstadoCamara:
        return self._estado_cam

    def capturar(self) -> tuple[bytes | None, Resultado]:
        if self._estado_cam != EstadoCamara.LISTA:
            return None, Resultado(False, "camara no LISTA", Origen.SIMULATED)
        if not self.entregar_frames:
            return None, Resultado(False, "timeout esperando JPEG_BEGIN",
                                   Origen.SIMULATED)
        time.sleep(max(0.0, self.latencia_ms / 1000.0))
        self._frames += 1
        jpg = self._frame_sintetico(self._frames)
        return jpg, Resultado(True, f"frame simulado #{self._frames}",
                              Origen.SIMULATED,
                              {"declarado": len(jpg), "recibido": len(jpg),
                               "soi": "ffd8", "eoi": "ffd9"})

    def _frame_sintetico(self, n: int) -> bytes:
        """Frame 640x480 con marca visible de SIMULADO.

        Se dibuja un rostro esquematico para que YuNet tenga algo que detectar
        en las pruebas del pipeline, y un aviso claro de que NO es real.
        """
        img = np.full((480, 640, 3), 32, np.uint8)
        # "Rostro" sintetico
        cv2.circle(img, (320, 240), 95, (150, 165, 185), -1)
        cv2.circle(img, (285, 215), 12, (60, 70, 85), -1)
        cv2.circle(img, (355, 215), 12, (60, 70, 85), -1)
        cv2.ellipse(img, (320, 285), (38, 18), 0, 0, 180, (60, 70, 85), 4)
        # Marca de simulacion
        cv2.rectangle(img, (0, 0), (640, 40), (0, 0, 0), -1)
        cv2.putText(img, "DISPOSITIVO SIMULADO - NO ES HARDWARE REAL",
                    (12, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.62,
                    (0, 200, 255), 2, cv2.LINE_AA)
        cv2.putText(img, f"frame {n}  {datetime.now().strftime('%H:%M:%S')}",
                    (12, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (140, 150, 165), 1, cv2.LINE_AA)
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        return buf.tobytes() if ok else b""

    # ---- LED (UNICA ruta de escritura) ---------------------------------
    def led(self, encender: bool) -> Resultado:
        self._led = EstadoLed(
            encendido=bool(encender), confirmado=True, origen=Origen.SIMULATED,
            detalle=("LED SIMULADO encendido" if encender
                     else "LED SIMULADO apagado"))
        return Resultado(True, self._led.detalle, Origen.SIMULATED,
                         {"led": self._led.encendido})

    def estado_led(self) -> EstadoLed:
        """SOLO LECTURA. No modifica nada."""
        return self._led

    # ---- utilidades -----------------------------------------------------
    def cerrar(self) -> None:
        self._estado_cam = EstadoCamara.INACTIVA
        self._validado = False

    def uptime_ms(self) -> int:
        return int((time.time() - self._t_inicio) * 1000)

    def conectar(self) -> None:
        """Simula que el usuario conecta la placa."""
        self.presente = True

    def desconectar(self) -> None:
        """Simula que el usuario retira la placa."""
        self.presente = False
        self._validado = False
        self._estado_cam = EstadoCamara.INACTIVA
        self._led = EstadoLed(encendido=False, confirmado=False,
                              origen=Origen.SIMULATED,
                              detalle="desconectado: estado del LED desconocido")