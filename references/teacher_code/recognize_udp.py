"""
Reconocimiento en tiempo real + envío UDP — código de referencia del docente.
Transcrito del material del curso 2026-2E (Inteligencia Artificial para Sistemas Ciberfísicos).
NO modificar: se conserva como referencia. La versión del proyecto se implementará en python/.

Nota del proyecto: este código usa la webcam del PC (cv2.VideoCapture(0)) y envía un paquete
binario '<Ihb' a la ESP32 por UDP. La variante del proyecto usará la ESP32-CAM como fuente
de vídeo y HTTP para el control (ver spec/ARCHITECTURE.md y spec/DECISIONS.md).
"""

import cv2
import numpy as np
import socket
import struct

# Configuración de Red UDP
ESP32_IP = "192.168.1.150"  # Reemplazar con la IP asignada a la ESP32
ESP32_PORT = 5005
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# Cargar Clasificador de Detección y Modelo de Reconocimiento
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
face_recognizer = cv2.face.LBPHFaceRecognizer_create()
face_recognizer.read("modelo_creador.xml")

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

FRAME_CENTER_X = 320
CONFIDENCE_THRESHOLD = 70.0  # Menor valor en LBPH significa mayor similitud
sequence_id = 0

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(100, 100))

    error_x = 0
    status = 0  # 0: Desconocido / Sin Rostro, 1: Creador Reconocido

    for (x, y, w, h) in faces:
        face_roi = gray[y:y+h, x:x+w]
        face_roi = cv2.resize(face_roi, (150, 150))

        # Predicción LBPH
        label, confidence = face_recognizer.predict(face_roi)

        cx = x + (w // 2)
        cy = y + (h // 2)

        # Verificación del Creador (ID == 0 y Confianza bajo el umbral)
        if label == 0 and confidence < CONFIDENCE_THRESHOLD:
            status = 1
            error_x = cx - FRAME_CENTER_X

            # Bounding Box Verde (Acceso Autorizado)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(frame, f"Creador ({int(confidence)})", (x, y-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.circle(frame, (cx, cy), 5, (0, 255, 0), -1)
            cv2.line(frame, (FRAME_CENTER_X, 240), (cx, cy), (0, 255, 0), 2)
            break  # Priorizar la primera detección válida del creador
        else:
            # Bounding Box Rojo (Desconocido / No Creador)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 0, 255), 2)
            cv2.putText(frame, "Desconocido", (x, y-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

    # Empaquetado Binario (Little-Endian: uint32, int16, uint8)
    sequence_id += 1
    payload = struct.pack('<Ihb', sequence_id, error_x, status)
    sock.sendto(payload, (ESP32_IP, ESP32_PORT))

    # Interfaz de Control
    cv2.line(frame, (FRAME_CENTER_X, 0), (FRAME_CENTER_X, 480), (255, 255, 255), 1)
    cv2.imshow("Nodo Biometrico CPS", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
sock.close()
