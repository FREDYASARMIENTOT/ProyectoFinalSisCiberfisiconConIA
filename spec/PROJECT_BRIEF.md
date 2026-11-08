# PROJECT BRIEF — Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital de Reconocimiento y Seguimiento Facial mediante Visión Artificial, ESP32-CAM y Comunicación Wi-Fi |
| Asignatura | Sistemas Ciberfísicos (Maestría en Ingeniería, Ciencia y Tecnología — Universidad del Rosario) |
| Autor | Fredy Alejandro Sarmiento Torres |
| Versión del documento | 0.1 (borrador de línea base) |
| Fecha | 2026-11-07 |
| Estado | **Fase 1 COMPLETA (VGA)** — respaldo 64/64, cámara OV3660 640×480 y foto del usuario; **Fase 2 (captura facial) en curso**, dataset pendiente; UXGA y modelo comercial no confirmados |
| Raíz del repositorio | `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA` |

> **Nota de procedencia.** Se dispone del **material de referencia del curso 2026-2E** (código Arduino/Python y enunciado de la práctica) transcrito en `references/teacher_code/` y `references/COURSE_PAGE_2026-2E.md`. La **rúbrica formal con criterios y ponderaciones no está disponible**: la página de e-Aulas requiere autenticación y el texto aportado no la incluye. Los requisitos se clasifican por fuente (`DOCENTE`, `ENCARGO`, `DERIVADO`) y lo que dependa de la rúbrica queda `PENDIENTE DE CONTRASTE`. Ver `spec/DECISIONS.md` (D-012, D-020).

---

## 1. Problema

Se requiere un prototipo académico de sistema ciberfísico que demuestre el ciclo completo:

```
mundo físico → captura → inferencia → decisión → actuación física → representación digital
```

La captura se hace con una ESP32-CAM; la inferencia (detección y reconocimiento facial) ocurre en un PC con Windows 11, Python y OpenCV; la decisión se envía de vuelta al dispositivo por Wi-Fi para activar indicadores físicos (LED y, si existe, servo); y una interfaz web representa el estado del sistema como **gemelo digital**, distinguiendo el estado *esperado* (orden enviada) del estado *físico confirmado* (ACK del dispositivo).

El valor académico no está en la exactitud biométrica, sino en demostrar: integración hardware–software, comunicación bidireccional tolerante a fallos, trazabilidad del estado y evidencia verificable de cada etapa.

## 2. Objetivos

### 2.1 Objetivo general

Construir y validar un gemelo digital funcional de reconocimiento y seguimiento facial que integre ESP32-CAM, visión artificial en Python/OpenCV y comunicación Wi-Fi bidireccional, con indicadores físicos y supervisión de estado en una interfaz web.

### 2.2 Objetivos específicos

1. Identificar y documentar el hardware real disponible (ESP32-CAM, adaptador USB, ESP32 DevKit auxiliar) y su configuración.
2. Compilar y cargar firmware reproducible en la ESP32-CAM desde CLI, con evidencia de compilación y de arranque.
3. Recuperar la captura de imagen de la ESP32-CAM (prioridad absoluta) y transmitirla al PC por Wi-Fi.
4. Detectar rostros y reconocer una identidad autorizada con un modelo LBPH y una política de umbral explícita.
5. Producir una decisión interpretable y enviarla al dispositivo por Wi-Fi.
6. Confirmar físicamente la actuación con **LEDs** (servo descartado en v1) y reflejarla en el gemelo digital.
7. Detectar pérdida de comunicación, reconectar y registrar los eventos.
8. Entregar especificaciones, pruebas, evidencias y documentación de sustentación alineadas con el material del docente.

## 3. Alcance

### 3.1 Dentro del alcance (v1)

- Captura MJPEG/JPEG desde ESP32-CAM por Wi-Fi.
- Detección facial con Haar Cascade.
- Reconocimiento facial con LBPH (OpenCV contrib) y umbral configurable.
- Motor de decisión con estados: `AUTHORIZED`, `UNKNOWN`, `NO_FACE`, `ERROR`.
- API HTTP de control en la ESP32 (LED; servo descartado en v1), estado y ping.
- Interfaz web local con vídeo, recuadros, identidad, confianza, estado de conexión, última orden, ACK físico y log de eventos.
- Watchdog de comunicación, reconexión y registro de eventos.
- Pruebas unitarias e integración; pruebas físicas cuando el hardware esté disponible.
- Scripts PowerShell reproducibles y evidencias.
- Diagnóstico de la cámara: revisión de cinta FFC, lectura de PID del sensor y firmware de diagnóstico (solo con autorización).

### 3.2 Fuera del alcance (v1)

- Clasificación de emociones (alegría, tristeza, enojo): **no** es requisito inicial; solo se añadiría si la guía docente lo exige (ver `spec/DECISIONS.md` D-009).
- **Servomotor**: descartado en v1 por decisión del propietario (2026-11-07); se reevalúa solo en una fase posterior.
- Autenticación biométrica de alta seguridad o control de acceso real.
- Exposición a Internet, multiusuario, nube.
- Entrenamiento de redes neuronales profundas (se prioriza LBPH por fidelidad a la orientación docente y bajo costo).
- Seguimiento con servomotores de precisión (se implementará solo si el hardware lo permite y con confirmación física).

### 3.3 Alineación con el material del docente

| Elemento | Estado | Ubicación |
|---|---|---|
| Curso 2026-2E (IA para Sistemas Ciberfísicos) | Identificado | `references/COURSE_PAGE_2026-2E.md` |
| Sketch ESP32 sin cámara (UDP + LEDs + servo) | Transcrito | `references/teacher_code/esp32_no_camera_udp.ino` |
| Sketch ESP32 con cámara (MJPEG + `/control`) | Transcrito | `references/teacher_code/esp32_cam_mjpeg.ino` |
| Entrenamiento LBPH | Transcrito | `references/teacher_code/train_lbph.py` |
| Reconocimiento + UDP | Transcrito | `references/teacher_code/recognize_udp.py` |
| Rúbrica con criterios/ponderaciones | **NO DISPONIBLE** (login requerido; no está en el texto aportado) | — |
| PDF “Gemelos digitales” del curso (15.3 MB) | Parcial: se tiene Tao et al. 2019 (6.8 MB), no coincide en tamaño | `references/digital_twins_Tao_2019.pdf` |

**Decisión de arquitectura:** el material del docente usa la **webcam del PC** para el reconocimiento y la ESP32 solo como actuador (UDP) o stream (HTTP). El proyecto usará la **ESP32-CAM como fuente de vídeo** (es el objeto del proyecto) y conservará la compatibilidad con los endpoints `/mjpeg` y `/control` del docente, añadiendo telemetría/ACK como extensión.

## 4. Interesados

| Interesado | Expectativa |
|---|---|
| Docente de Sistemas Ciberfísicos | Prototipo funcional, evidencia real, fidelidad a la guía |
| Estudiante (autor) | Proyecto reproducible, defendible y documentado |
| Jurado / evaluadores | Demostración física y trazabilidad de resultados |
| Usuarios de la demo | Sistema seguro ante rostros no autorizados |

## 5. Criterios de éxito

El proyecto se considera funcional cuando se demuestren los 14 criterios `CA-01`…`CA-14` de `spec/ACCEPTANCE_TESTS.md`, con evidencia archivada en `evidence/`. Ningún criterio se marca como cumplido sin evidencia reproducible.

## 6. Supuestos

- Existe una ESP32-CAM con sensor **OV3660 detectado** por el firmware (modelo/pinout pendientes de confirmar) y un adaptador USB de programación.
- Existe un ESP32 DevKit auxiliar, sin cámara, que puede usarse como actuador/indicador remoto o descartarse.
- El PC y la ESP32-CAM comparten una red LAN local con router Wi-Fi.
- El estudiante autoriza el uso de su rostro para entrenar y probar el modelo.
- El entorno Windows 11 permite instalar herramientas locales (Python venv, arduino-cli portátil) sin cambios globales.

## 7. Restricciones

- Solo se flashea un dispositivo cuando su identidad sea inequívoca; con más de un ESP32 conectado se exige confirmación humana.
- No se almacenan credenciales Wi-Fi en el repositorio.
- No se exponen la cámara ni los endpoints a Internet.
- No se recopilan imágenes de terceros sin autorización.
- No se ejecutan operaciones destructivas (borrado completo de flash) sin justificación.
- El proyecto no se presenta como sistema de seguridad biométrica.

## 8. Entregables

1. Repositorio organizado (código, specs, scripts, evidencias).
2. Firmware ESP32-CAM y, si aplica, firmware auxiliar.
3. Aplicación Python (captura, visión, reconocimiento, decisión, gemelo digital, web).
4. Modelo LBPH entrenado con datos autorizados.
5. Interfaz web de estado.
6. Scripts PowerShell (inventario, puertos, preflight, compilación, carga, monitor).
7. Documentos SDD y matriz de trazabilidad.
8. Pruebas unitarias e integración.
9. Evidencias de compilación, carga, cámara y aceptación.
10. Manual de instalación y de ejecución.
11. Guion de sustentación de 5 minutos.
12. Informe de limitaciones y trabajo futuro.

## 9. Glosario

- **Gemelo digital**: representación digital del estado operativo del sistema físico, actualizada con eventos reales.
- **ACK físico**: respuesta del dispositivo que confirma que una orden fue aplicada (no basta con que el PC la haya enviado).
- **LBPH**: Local Binary Patterns Histograms, algoritmo clásico de reconocimiento facial.
- **Haar Cascade**: detector de rostros basado en características Haar.
- **MJPEG**: flujo de vídeo compuesto por imágenes JPEG consecutivas.
- **Preflight**: verificación previa del entorno antes de compilar/ejecutar.
