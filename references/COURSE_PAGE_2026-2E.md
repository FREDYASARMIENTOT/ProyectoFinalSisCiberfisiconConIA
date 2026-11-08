# Material del curso 2026-2E — extracción y estado

**Fuente:** texto pegado por el estudiante desde e-Aulas UR el 2026-11-07.
**URL:** https://e-aulas.urosario.edu.co/course/view.php?id=194503
**Acceso:** la URL redirige a `login/index.php`; no fue posible leer la página sin credenciales.

## Identificación del curso

| Campo | Valor |
|---|---|
| Curso | 2026-2E_32310021_Grp 1 — INTELIGENCIA ARTIFICIAL PARA SISTEMAS CIBERFÍSICOS |
| Periodo | 2026-2E |
| Departamento | Escuela de Ciencias e Ingeniería |
| Nivel | Posgrado |
| Área | Maestría en Matemáticas Aplicadas y Ciencias de la Computación |

## Secciones y recursos identificados en el texto pegado

| Sección / recurso | Contenido | ¿Disponible en el repositorio? |
|---|---|---|
| Generalidades del curso | Anuncios, foro, zoom, bibliografía | No (requiere login) |
| `programa esp32 sin camara` | Sketch UDP + LEDs + servo | Sí: `references/teacher_code/esp32_no_camera_udp.ino` |
| `Gemelos digitales` (PDF, 15.3 MB, subido 17/10/2026) | Material de gemelos digitales | Parcial: `references/digital_twins_Tao_2019.pdf` (6.8 MB, Tao et al. 2019) — **no coincide en tamaño**, puede ser otro documento |
| `programa esp32 con cámara integrada` | Sketch MJPEG + `/control` + LEDs + servo | Sí: `references/teacher_code/esp32_cam_mjpeg.ino` |
| `página de internet donde se encuentra la imagen` | `http://<IP_ESP32_CAM>/mjpeg` | Referencia en el README del código |
| `entrenamiento de imagen` | Script de captura + LBPH | Sí: `references/teacher_code/train_lbph.py` |
| `modelo ya entrenado` | Script de reconocimiento + UDP | Sí: `references/teacher_code/recognize_udp.py` |
| `para programar el bash` | `pip install opencv-contrib-python numpy` | Documentado en `docs/INSTALLATION` (pendiente) |

## Requisitos que el material sí permite inferir

1. Captura de imagen desde la ESP32-CAM y visualización en `/mjpeg`.
2. Detección facial con Haar Cascade.
3. Reconocimiento con LBPH y umbral (70 en el ejemplo).
4. Envío de una decisión a la ESP32 (UDP o HTTP).
5. Activación de LEDs verde/rojo según el estado.
6. Watchdog de comunicación (300 ms en el ejemplo UDP).
7. Uso de `opencv-contrib-python` + `numpy`.

## Requisitos que **no** están en el material

- Rúbrica con criterios y porcentajes.
- Lista formal de entregables (documento, demo, código, informe).
- Fechas y formato de sustentación.
- Exigencia explícita de gemelo digital, interfaz web, ACK o telemetría.
- Exigencia explícita de servo (el material lo incluye, pero el propietario lo descartó).
- Modelo de placa y sensor exactos.

> **Conclusión:** el material del docente describe una **arquitectura de referencia y código funcional**, no una rúbrica. Cualquier requisito adicional (gemelo digital, UI, ACK) proviene del encargo del estudiante y debe marcarse como tal en `spec/REQUIREMENTS.md`.

## Servo

El material incluye servo en ambos sketches. El propietario decidió **descartarlo en la v1** ("no vamos a hacer lo del servomotor, queda descartado; si llegamos, sería hasta fase 2"). Por tanto no es dependencia obligatoria ni se define GPIO de servo.
