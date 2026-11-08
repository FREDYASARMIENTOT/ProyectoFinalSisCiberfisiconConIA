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
| R-06 | Sensor OV3660 detectado; riesgo de firmware que asuma OV2640 y de cinta/contacto | 2 | 3 | 6 | Adaptar firmware a OV3660; reseatar FFC; leer PID; probar VGA | Abierto |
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
| R-17 | **La cámara no inicializa**: OV3660 detectado, falla al configurar 1600×1200 (`0x20002`) por escrituras SCCB fallidas | 5 | 4 | 20 | Reseatar la cinta; repetir arranques; medir 3.3 V/2.8 V; compilar con esp32-camera 2.x y VGA/SVGA; si el módulo está dañado, reemplazarlo | **Abierto (bloqueante)** |
| R-18 | **Respaldo de flash incompleto**: E1 se detuvo en el bloque 30; 30/64 archivos, 29 verificados y 1 sin hash | 5 | 4 | 20 | **Diferido (ADR D-035)**; se retomará después de la cámara; no se borra ni sobrescribe | **Diferido** |
| R-19 | GPIO de LED en conflicto con SD/strapping (12, 13, 14, 15) | 3 | 3 | 9 | No fijar GPIO hasta confirmar placa; evitar 12/15; documentar en `docs/LED_WIRING.md` | Abierto |
| R-20 | La rúbrica podría exigir servo o webcam y no estar cubiertos | 3 | 3 | 9 | Mantener compatibilidad `/mjpeg` y `/control`; reevaluar servo solo si la rúbrica lo pide | Abierto |
| R-21 | Cierre inesperado de DSH durante comandos (`spawn UNKNOWN`) | 3 | 3 | 9 | Comandos cortos, salida a archivo, auditoría de recuperación; no reinstalar DSH sin diagnóstico | Abierto |
| R-22 | El script de respaldo reanuda por tamaño, no por hash; puede reutilizar un bloque corrupto y “bendecirlo” en un nuevo manifiesto | 3 | 4 | 12 | **Mitigado por `backup_flash_safe_v2.ps1`** (SHA-256 por bloque, sin sobrescritura, SelfTest 7/7); no ejecutado contra hardware | Mitigado |
| R-23 | El script borra el archivo final si existe y puede sobrescribir bloques sin `-Resume` | 2 | 4 | 8 | **Mitigado por v2**: aborta si el final existe sin `-Force` y si hay bloques sin `-Resume` | Mitigado |
| R-24 | La IDE guarda `board=nano` y `serial.port=COM9`; un Upload accidental podría apuntar al dispositivo equivocado | 3 | 3 | 9 | Preferencias corregidas a ESP32/COM11; verificar `Herramientas > Placa/Puerto` antes de cualquier Upload | Mitigado |
| R-25 | La lectura real con v2 reinicia la placa al entrar al bootloader y `-DoubleRead` duplica el tiempo | 3 | 3 | 9 | Ejecutar solo con autorización y cable estable; detenerse si COM11 desaparece | Abierto |
| R-26 | El sketch seguro no puede leer el PID si `esp_camera_init` falla antes | 3 | 2 | 6 | Documentar el error; revisar cinta/alimentación/pines antes de concluir | Abierto |
| R-27 | Declarar la Fase 1 completa sin 64/64 ni frame válido | 2 | 4 | 8 | Aplicar P1-01…P1-09; no rebajar criterios; estados BLOQUEADO/PENDIENTE | Mitigado por criterios |
| R-28 | Documentos históricos muestran `0x20004` y 13/64 y pueden confundir | 3 | 2 | 6 | `PHASE1_AUDIT_2026-11-08.md` distingue histórico vs. actual; no se borra historia | Mitigado |
| R-29 | Bloque 30 (`0x1D0000`) sin hash por fallo de doble lectura; no puede reutilizarse | 4 | 3 | 12 | Cuarentenar el archivo no verificado y releer; no adoptar sin verificación | **Abierto** |
| R-30 | **Pinout no confirmado**: el mapa AI-Thinker es una hipótesis; flashear podría no inicializar la cámara | 5 | 4 | 20 | Fotos de la placa + confirmación; no flashear hasta entonces | **Abierto (bloqueante para cámara)** |

## 2. Riesgos prioritarios (exposición ≥ 12)

### R-17 — La cámara no inicializa (20) · **bloqueante**

- **Señal:** primero `0x20004` (sensor no detectado); tras reconectar, el driver detecta **OV3660** e intenta 1600×1200, pero falla con `0x20002` por escrituras SCCB (`0x5825`, `0x3802`).
- **Acción inmediata:** reseatar la cinta FFC (`docs/CAMERA_RIBBON_CHECK.md`); repetir 3 arranques para ver si la detección es intermitente; medir 3.3 V/2.8 V; probar VGA/SVGA en firmware nuevo.
- **Contingencia:** si el sensor o la cinta están dañados, conseguir un módulo de repuesto o documentar la limitación y demostrar el pipeline con la webcam en modo simulación.

### R-18 — Respaldo de flash incompleto (20) · **diferido**

- **Señal:** en E1 del 2026-11-07 se leyeron los bloques 14–29; en el bloque 30 (`0x1D0000`) falló la **segunda lectura**. Quedaron 30/64 archivos: 29 verificados y el bloque 30 sin hash.
- **Acción:** **no se continúa E1 en esta misión** (ADR D-035). Los bloques se preservan; se retomará después de la cámara.
- **Regla:** el respaldo no bloquea la cámara; el pinout confirmado sí es obligatorio antes de flashear.

### R-30 — Pinout no confirmado (20) · **bloqueante para cámara**

- **Señal:** no hay fotos de la placa; el mapa AI-Thinker es una hipótesis. El sensor se detectó, pero los pines de datos no están confirmados.
- **Acción:** obtener fotos frontal/trasera, del módulo de cámara y del conector FFC; confirmar el pinout antes de compilar/cargar.
- **Regla:** no se flashea ni se captura hasta confirmar el pinout y recibir autorización de escritura.

### R-29 — Bloque 30 sin hash (12)

- **Señal:** `chunk_029_001D0000.bin` mide 65 536 bytes, pero no está en el manifiesto; la doble lectura falló a las 22:43:57.
- **Acción:** no reutilizarlo; preservarlo como `.unverified_2026-11-08` y releerlo con doble lectura.
- **Regla:** un bloque sin hash no cuenta para 64/64.

### R-22 — Script de respaldo sin verificación por hash (12)

- **Señal:** la auditoría del 22:00 encontró que `-Resume` solo compara tamaño; no verifica SHA-256 ni la MAC del chip. El manifiesto se regenera desde los mismos chunks.
- **Acción:** no reanudar con el script actual; corregir D1–D7 y añadir un modo `-VerifyOnly` que valide los 13 bloques contra un manifiesto inmutable sin abrir COM11.
- **Consecuencia si no se corrige:** un bloque corrupto de 64 KB podría pasar como válido y producir un respaldo “completo” pero incorrecto.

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
