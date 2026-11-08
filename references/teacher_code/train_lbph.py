"""
Entrenamiento LBPH — código de referencia del docente.
Transcrito del material del curso 2026-2E (Inteligencia Artificial para Sistemas Ciberfísicos).
NO modificar: se conserva como referencia. La versión del proyecto se implementará en python/recognition/.
"""

import cv2
import os
import numpy as np

# Configuración
DATA_PATH = "dataset_creador"
if not os.path.exists(DATA_PATH):
    os.makedirs(DATA_PATH)

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

count = 0
print("[INFO] Enfoca tu rostro a la cámara. Capturando 50 muestras...")

while count < 50:
    ret, frame = cap.read()
    if not ret:
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5)

    for (x, y, w, h) in faces:
        count += 1
        face_roi = gray[y:y+h, x:x+w]
        face_roi = cv2.resize(face_roi, (150, 150))

        # Guardar imagen procesada
        cv2.imwrite(f"{DATA_PATH}/rostra_{count}.jpg", face_roi)

        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
        cv2.putText(frame, f"Muestra: {count}/50", (x, y-10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    cv2.imshow("Registro Biometrico del Creador", frame)
    if cv2.waitKey(50) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()

# Entrenamiento del Clasificador LBPH
print("[INFO] Entrenando reconocedor LBPH...")
faces_data = []
labels = []

for file_name in os.listdir(DATA_PATH):
    if file_name.endswith(".jpg"):
        image_path = os.path.join(DATA_PATH, file_name)
        image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        faces_data.append(image)
        labels.append(0)  # ID 0 reservado para el estudiante creador

face_recognizer = cv2.face.LBPHFaceRecognizer_create()
face_recognizer.train(faces_data, np.array(labels))
face_recognizer.write("modelo_creador.xml")

print("[EXITO] Modelo biométrico guardado en 'modelo_creador.xml'")
