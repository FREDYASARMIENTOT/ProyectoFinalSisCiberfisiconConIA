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
| R-04 | El modelo de placa no es AI-Thinker; el mapa de pines y la config de cámara son distintos | 2 | 4 | 8 | Pinout de cámara validado empíricamente en VGA; modelo comercial aún no confirmado | Mitigado |
| R-05 | Inestabilidad por alimentación insuficiente (reinicios al encender Wi-Fi/cámara) | 3 | 4 | 12 | Fuente 5 V ≥ 1 A; cable corto; capacitor de desacople; medir tensión | Abierto |
| R-06 | Sensor OV3660 detectado; riesgo de firmware que asuma OV2640 y de cinta/contacto | 2 | 3 | 6 | **Mitigado:** VGA 640×480 validado con OV3660 | Mitigado |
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
| R-17 | **La cámara no inicializa en UXGA**: OV3660 detectado, falla al configurar 1600×1200 (`0x20002`) | 5 | 4 | 20 | **VGA validado**: `ESP_OK`, frame 640×480; UXGA no retested; warning SCCB aislado | **Mitigado (VGA)** |
| R-18 | **Respaldo de flash incompleto** | 5 | 4 | 20 | **Resuelto:** 64/64, 4 MB, SHA-256 `254D91B5…61ADA` | **Resuelto** |
| R-19 | GPIO de LED en conflicto con SD/strapping (12, 13, 14, 15) | 3 | 3 | 9 | No fijar GPIO hasta confirmar placa; evitar 12/15; documentar en `docs/LED_WIRING.md` | Abierto |
| R-20 | La rúbrica podría exigir servo o webcam y no estar cubiertos | 3 | 3 | 9 | Mantener compatibilidad `/mjpeg` y `/control`; reevaluar servo solo si la rúbrica lo pide | Abierto |
| R-21 | Cierre inesperado de DSH durante comandos (`spawn UNKNOWN`) | 3 | 3 | 9 | Comandos cortos, salida a archivo, auditoría de recuperación; no reinstalar DSH sin diagnóstico | Abierto |
| R-22 | El script de respaldo reanuda por tamaño, no por hash; puede reutilizar un bloque corrupto y “bendecirlo” en un nuevo manifiesto | 3 | 4 | 12 | **Mitigado por `backup_flash_safe_v2.ps1`** (SHA-256 por bloque, sin sobrescritura, SelfTest 7/7); no ejecutado contra hardware | Mitigado |
| R-23 | El script borra el archivo final si existe y puede sobrescribir bloques sin `-Resume` | 2 | 4 | 8 | **Mitigado por v2**: aborta si el final existe sin `-Force` y si hay bloques sin `-Resume` | Mitigado |
| R-24 | La IDE guarda `board=nano` y `serial.port=COM9`; un Upload accidental podría apuntar al dispositivo equivocado | 3 | 3 | 9 | Preferencias corregidas a ESP32/COM11; verificar `Herramientas > Placa/Puerto` antes de cualquier Upload | Mitigado |
| R-25 | La lectura real con v2 reinicia la placa al entrar al bootloader y `-DoubleRead` duplica el tiempo | 3 | 3 | 9 | **Resuelto:** E1 completado con reintentos; NVS volátil documentada | Mitigado |
| R-26 | El sketch seguro no puede leer el PID si `esp_camera_init` falla antes | 3 | 2 | 6 | **Mitigado:** VGA init OK; el sketch leyó PID `0x3660` | Mitigado |
| R-27 | Declarar la Fase 1 completa sin 64/64 ni frame válido | 2 | 4 | 8 | Aplicar P1-01…P1-09; no rebajar criterios; estados BLOQUEADO/PENDIENTE | Mitigado por criterios |
| R-28 | Documentos históricos muestran `0x20004` y 13/64 y pueden confundir | 3 | 2 | 6 | `PHASE1_AUDIT_2026-11-08.md` distingue histórico vs. actual; no se borra historia | Mitigado |
| R-29 | Bloques 30/63/64 sin hash durante la recuperación | 4 | 3 | 12 | **Resuelto:** se preservaron y se releyeron; 64/64 final | **Resuelto** |
| R-30 | **Pinout no confirmado**: el mapa AI-Thinker era una hipótesis | 5 | 4 | 20 | **Validado empíricamente:** VGA 640×480 funciona; modelo comercial no confirmado | Mitigado |
| R-31 | Fotos faciales o modelo LBPH terminan en Git/nube | 3 | 5 | 15 | `.gitignore` para `Fotografias/**` y `modelos/lbph/*.yml`; captura local; sin servicios externos | Mitigado |
| R-32 | YuNet no detecta poses de 45° o luz lateral | 3 | 3 | 9 | Ajustar pose/luz; saltar y documentar; no relajar la detección sin revisar | Abierto |
| R-33 | Timeout/desconexión durante captura serial | 3 | 3 | 9 | `--check`, timeout, `--legacy-reset` como respaldo, detener y conservar | Abierto |
| R-34 | Dataset desbalanceado o con casi-duplicados | 2 | 3 | 6 | Split por sesión+pose; aHash; 3–5 por pose; revisar distribución | Mitigado |
| R-35 | **Upload estándar de Arduino IDE escribe bootloader/particiones**, no solo app0 | 4 | 4 | 16 | Compilar/exportar en IDE y escribir solo `0x10000` con operación auxiliar; no pulsar Subir | Mitigado (pendiente autorización) |
| R-36 | **FTDI no enumerado**: sin COM no hay diagnóstico ni captura | 3 | 4 | 12 | Cable de datos, puerto directo, LED, Administrador de dispositivos; no reinstalar driver a ciegas | Mitigado (COM11 recuperado) |
| R-37 | **OV3660 falla intermitentemente en SCCB/I2C** aun con USB estable | 4 | 4 | 16 | Reseatar FFC con placa apagada, verificar 5 V/3V3 y cable; una sola lectura; no cambiar pinout | **Parcial**: 10/10 validación; corrupción bajo UI; falta fuente 5 V |
| R-38 | **Dos procesos Python compiten por COM11** y corrompen frames | 3 | 4 | 12 | Mutex nombrado `Local\SisCiberfisicoCaptura_COM11`, log PID/estado, pruebas de bloqueo | Mitigado (verificado) |
| R-39 | **Frames JPEG corruptos de forma intermitente** (~10 %) | 4 | 4 | 16 | Filtro de tamaño anómalo rechaza los corruptos; falta causa raíz (P3/P6) | **Mitigado en dataset**: 10 rechazados, 86 limpios |
| R-41 | **Reconocimiento facial no validado**: una sola identidad, umbral sin calibrar | 4 | 3 | 12 | Documentado como limitación; requiere datos autorizados de otras personas | **Abierto**: no declarar reconocimiento validado |
| R-40 | **Fotografías faciales versionadas en Git** (`evidence/camera/`, commit `30a0850`) | 3 | 4 | 12 | `.gitignore` bloquea nuevas; auditoría en `GIT_BIOMETRIC_PRIVACY_AUDIT.md` | **Aceptado (Opción A)**: sin remotos ni tags; revisar antes de publicar |

## 2. Riesgos prioritarios (exposición ≥ 12)

### R-17 — La cámara no inicializa en UXGA (20) · **mitigado en VGA**

- **Señal:** el firmware original detecta OV3660 y falla al configurar 1600×1200 (`0x20002`).
- **Resultado:** con core 3.3.12 y VGA, `esp_camera_init` devuelve `ESP_OK`, PID `0x3660` y frame 640×480. El problema original era UXGA/driver, no un sensor muerto.
- **Pendiente:** UXGA no se volvió a probar; warning SCCB aislado (`0x503d`).

### R-18 — Respaldo de flash incompleto (20) · **resuelto**

- **Resultado:** 64/64 bloques, 4 194 304 bytes, SHA-256 `254D91B5…61ADA`; cabecera/particiones válidas.
- **Salvedad:** NVS cambió 2 482 bytes por arranque; app/boot/particiones coinciden.
- **Regla:** la restauración está documentada y no se ejecutó.

### R-30 — Pinout no confirmado (20) · **mitigado**

- **Resultado:** el mapa AI-Thinker funcionó en VGA; el pinout de cámara queda validado empíricamente.
- **Pendiente:** modelo comercial no confirmado por fotos; no afecta la cámara.

### R-29 — Bloques sin hash durante la recuperación (12) · **resuelto**

- **Resultado:** los bloques 30, 63 y 64 se preservaron y se releyeron; el respaldo final es 64/64.
- **Regla:** un bloque sin hash no cuenta hasta que una lectura coincida.

### R-22 — Script de respaldo sin verificación por hash (12) · **mitigado**

- **Señal:** la auditoría del 22:00 encontró que `-Resume` solo comparaba tamaño.
- **Acción:** se usó `backup_flash_safe_v2.ps1` con SHA-256 por bloque, MAC, doble lectura y ensamblado condicionado; completó 64/64.
- **Consecuencia:** el riesgo residual es la NVS volátil, documentada.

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
