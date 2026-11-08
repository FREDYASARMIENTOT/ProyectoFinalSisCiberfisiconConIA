# RISKS — Registro de riesgos

| Campo | Valor |
|---|---|
| Escala probabilidad (P) | 1 = muy baja … 5 = muy alta |
| Escala impacto (I) | 1 = mínimo … 5 = crítico |
| Exposición | `P × I` (1–25) |
| Umbral de atención | ≥ 12 requiere plan de acción explícito |

---

## 1. Registro

| ID | Riesgo | P | I | Exp. | Mitigación / contingencia | Estado |
|---|---|---|---|---|---|---|
| R-01 | La guía docente no está disponible; los requisitos podrían no coincidir con la evaluación real | 4 | 4 | 16 | Marcar `PENDIENTE DE CONTRASTE`; solicitarla al estudiante; revisar specs al recibirla | Abierto |
| R-02 | La ESP32-CAM no está conectada o no enciende | 1 | 1 | 1 | **Cerrado:** detectada en COM11, identificada por `esptool` (ESP32-D0WD-V3, 4 MB, PSRAM OK) | Cerrado |
| R-03 | El adaptador USB no es compatible o no expone puerto COM | 1 | 1 | 1 | **Cerrado:** FTDI FT232R, driver OK, auto-reset funcional | Cerrado |
| R-04 | El modelo de placa no es AI-Thinker; el mapa de pines y la config de cámara son distintos | 2 | 4 | 8 | Identificar con fotos + silkscreen; no fijar pines hasta confirmar | Abierto |
| R-05 | Inestabilidad por alimentación insuficiente (reinicios al encender Wi-Fi/cámara) | 3 | 4 | 12 | Fuente 5 V ≥ 1 A; cable corto; capacitor de desacople; medir tensión | Abierto |
| R-06 | El sensor de cámara no es OV2640 o la cinta está mal conectada | 2 | 3 | 6 | Verificar modelo; reseatar FFC; probar `CameraWebServer` de ejemplo | Abierto |
| R-07 | Latencia alta o bloqueo del control durante el streaming | 3 | 3 | 9 | Resolución 640×480, JPEG moderado, handlers separados, medición p95 | Abierto |
| R-08 | Baja precisión de LBPH por iluminación/pose | 3 | 4 | 12 | Dataset variado; normalización; umbral conservador; documentar limitaciones | Abierto |
| R-09 | Falso positivo: un rostro no autorizado se clasifica como autorizado | 2 | 5 | 10 | Umbral conservador; pruebas con sujetos no autorizados; respuesta segura por defecto | Abierto |
| R-10 | Credenciales Wi-Fi o token filtrados en el repositorio | 2 | 5 | 10 | `.gitignore`, `secrets.example`, revisión previa a cada commit | Abierto |
| R-11 | Exposición accidental de la cámara a Internet | 1 | 5 | 5 | Sin port forwarding; bind a LAN; firewall; documentación | Abierto |
| R-12 | Python 3.14 y wheels de OpenCV incompatibles en un entorno limpio | 2 | 3 | 6 | `.venv` reproducible; probar instalación; fallback a Python 3.12 si falla | Abierto |
| R-13 | El núcleo ESP32 3.3.12 cambia APIs respecto a tutoriales | 3 | 3 | 9 | Compilar temprano; fijar versión; usar ejemplos oficiales | Abierto |
| R-14 | Pérdida de tiempo por ausencia de hardware | 4 | 3 | 12 | Modo simulación (webcam/video) para avanzar en visión y UI | Mitigado parcialmente |
| R-15 | El servo consume demasiado y reinicia la placa | 3 | 3 | 9 | Fuente externa 5 V, GND común, no alimentar desde 3.3 V | Abierto |
| R-16 | Evidencias insuficientes para la sustentación | 2 | 4 | 8 | Evidencia por fase; índice en `evidence/`; matriz de trazabilidad | Abierto |
| R-17 | **La cámara no inicializa** (`0x20004`): cinta FFC, sensor no soportado o módulo defectuoso | 5 | 4 | 20 | Reseatar la cinta; identificar el sensor; compilar firmware con la config correcta; si el módulo está dañado, reemplazarlo | **Abierto (bloqueante)** |
| R-18 | Lectura/escritura de flash inestable en bloques grandes (error SLIP / “Read more than expected”) | 4 | 3 | 12 | Leer en bloques de 64 KB (estable); revisar cable/alimentación; probar otro adaptador; no flashear hasta completar el respaldo | **Abierto** |

## 2. Riesgos prioritarios (exposición ≥ 12)

### R-17 — La cámara no inicializa (20) · **bloqueante**

- **Señal:** `camera_probe(): Detected camera not supported` y `Camera init failed with error 0x20004` en dos arranques.
- **Acción inmediata:** reseatar la cinta FFC; probar con otra cinta/módulo si hay repuesto; leer el PID del sensor con un sketch de diagnóstico.
- **Contingencia:** si el sensor o la cinta están dañados, conseguir un módulo OV2640 de repuesto (bajo costo) o documentar la limitación y demostrar el pipeline con la webcam del PC en modo simulación.

### R-01 — Guía docente ausente (16)

- **Señal:** solo hay bibliografía (Tao et al.) y un entregable de otra asignatura.
- **Acción:** solicitarla; mientras tanto, mantener requisitos marcados.
- **Contingencia:** si no aparece, entregar con base en el enunciado y declararlo.

### R-05 — Alimentación (12)

- **Señal:** reinicios al iniciar Wi-Fi, imagen corrupta, `Brownout detector was triggered`.
- **Acción:** fuente 5 V/1 A, cable corto, capacitor 470 µF cerca de 5 V/GND.
- **Contingencia:** usar el adaptador MB con alimentación estable; reducir resolución.

### R-08 — Precisión LBPH (12)

- **Señal:** distancias altas para el sujeto autorizado, confusión con otros.
- **Acción:** más muestras, luz frontal, rostro centrado, umbral calibrado con matriz de confusión.
- **Contingencia:** documentar tasa real; no prometer precisión.

## 3. Riesgos de seguridad y privacidad

| Riesgo | Control |
|---|---|
| Imágenes de terceros sin consentimiento | Solo el autor y colaboradores autorizados; borrar dataset al finalizar |
| Dataset en el repositorio | `datasets/` en `.gitignore`; cifrado/almacenamiento local |
| Endpoint de control abierto | Token opcional + solo LAN + validación de payload |
| Suplantación con foto | Se documenta como limitación; no es autenticación de seguridad |

## 4. Revisión

- Se revisa al cierre de cada fase.
- Un riesgo solo pasa a `Cerrado` con evidencia.
- Los riesgos con exposición ≥ 12 se mencionan en el informe de limitaciones.
