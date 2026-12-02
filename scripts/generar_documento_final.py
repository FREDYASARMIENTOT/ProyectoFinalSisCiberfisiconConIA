"""Genera el DOCUMENTO FINAL DE ENTREGA (.docx) con las imagenes de evidencia.

Usa python-docx del runtime empaquetado. NO toca hardware.
Las imagenes se generan antes con:
    scripts/generar_evidencias_entrega.py
    scripts/regen_estado_placa.py
    scripts/verificar_evidencias.py
"""
import subprocess
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

RAIZ = Path(__file__).resolve().parents[1]
IMG = RAIZ / "evidence" / "entrega_final"
DESTINO = RAIZ / "docs" / "ENTREGA_FINAL_ESP32CAM_2026-12-02.docx"

# Repositorio publico del proyecto (referenciado en portada y anexos).
REPO = "https://github.com/FREDYASARMIENTOT/ProyectoFinalSisCiberfisiconConIA"

AZUL = RGBColor(0x1F, 0x3B, 0x63)
GRIS = RGBColor(0x55, 0x5B, 0x66)
VERDE = RGBColor(0x1E, 0x7A, 0x3C)
ROJO = RGBColor(0xA8, 0x2A, 0x2A)
AMBAR = RGBColor(0xA6, 0x6A, 0x00)


# --------------------------------------------------------------------- utils
def diff_stat():
    """Lineas anadidas/quitadas por archivo (git)."""
    try:
        p = subprocess.run(
            ["git", "--no-pager", "diff", "--numstat", "--",
             "src/web/app.py", "src/web/network_state.py",
             "src/web/pipeline.py", "src/web/fuente_frames.py",
             "firmware/esp32cam_dual/esp32cam_dual.ino", ".gitignore"],
            cwd=RAIZ, capture_output=True, text=True, timeout=60)
        filas = []
        for ln in p.stdout.strip().splitlines():
            partes = ln.split("\t")
            if len(partes) >= 3:
                filas.append((partes[2], partes[0], partes[1]))
        return filas
    except Exception:
        return []


def sombrear(celda, hex_color):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def titulo(doc, texto, nivel=1):
    h = doc.add_heading(texto, level=nivel)
    for r in h.runs:
        r.font.name = "Calibri"
        r.font.color.rgb = AZUL
    return h


def parrafo(doc, texto="", negrita=False, tam=10.5, color=None,
            alineacion=None, espacio_antes=0, espacio_despues=6):
    p = doc.add_paragraph()
    if alineacion is not None:
        p.alignment = alineacion
    p.paragraph_format.space_before = Pt(espacio_antes)
    p.paragraph_format.space_after = Pt(espacio_despues)
    r = p.add_run(texto)
    r.bold = negrita
    r.font.size = Pt(tam)
    r.font.name = "Calibri"
    if color is not None:
        r.font.color.rgb = color
    return p


def vineta(doc, texto, negrita_hasta=None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    if negrita_hasta:
        r1 = p.add_run(negrita_hasta)
        r1.bold = True
        r1.font.size = Pt(10.5)
        r1.font.name = "Calibri"
        r2 = p.add_run(texto)
        r2.font.size = Pt(10.5)
        r2.font.name = "Calibri"
    else:
        r = p.add_run(texto)
        r.font.size = Pt(10.5)
        r.font.name = "Calibri"
    return p


def imagen(doc, nombre, pie, ancho_cm=16.2):
    ruta = IMG / nombre
    if not ruta.exists():
        parrafo(doc, f"[FALTA LA IMAGEN: {nombre}]", color=ROJO, negrita=True)
        return
    doc.add_picture(str(ruta), width=Cm(ancho_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(pie)
    r.italic = True
    r.font.size = Pt(9)
    r.font.name = "Calibri"
    r.font.color.rgb = GRIS


def tabla(doc, encabezados, filas, anchos=None, tam=9):
    t = doc.add_table(rows=1, cols=len(encabezados))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, e in enumerate(encabezados):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        r = p.add_run(e)
        r.bold = True
        r.font.size = Pt(tam)
        r.font.name = "Calibri"
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        sombrear(hdr[i], "1F3B63")
    for fila in filas:
        celdas = t.add_row().cells
        for i, v in enumerate(fila):
            celdas[i].text = ""
            p = celdas[i].paragraphs[0]
            r = p.add_run(str(v))
            r.font.size = Pt(tam)
            r.font.name = "Calibri"
    if anchos:
        for i, w in enumerate(anchos):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    return t


def nota(doc, texto, color=AMBAR):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(texto)
    r.font.size = Pt(10)
    r.font.name = "Calibri"
    r.font.color.rgb = color
    r.italic = True
    return p


# ------------------------------------------------------------------ documento
doc = Document()

# Margenes y hoja A4
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.left_margin = Cm(2.2)
sec.right_margin = Cm(2.2)
sec.top_margin = Cm(2.0)
sec.bottom_margin = Cm(2.0)

# Estilo base
estilo = doc.styles["Normal"]
estilo.font.name = "Calibri"
estilo.font.size = Pt(10.5)

# ---------------------------------------------------------------- PORTADA
for _ in range(4):
    doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("PROYECTO FINAL\nSISTEMAS CIBERFÍSICOS CON IA")
r.bold = True
r.font.size = Pt(15)
r.font.name = "Calibri"
r.font.color.rgb = GRIS

doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("ESP32-CAM + Inferencia Facial")
r.bold = True
r.font.size = Pt(30)
r.font.name = "Calibri"
r.font.color.rgb = AZUL

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Documento final de entrega")
r.font.size = Pt(17)
r.font.name = "Calibri"
r.font.color.rgb = GRIS

for _ in range(3):
    doc.add_paragraph()

imagen(doc, "02_arquitectura.png", "Figura 1. Arquitectura general del sistema.", 16.5)

for _ in range(2):
    doc.add_paragraph()

t = doc.add_table(rows=0, cols=2)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
datos_portada = [
    ("Integrante", "Fredy Alejandro Sarmiento Torres"),
    ("Proyecto", "ESP32-CAM · inferencia facial · portal local"),
    ("Hardware", "ESP32-D0WD-V3 · sensor OV3660 · FTDI FT232R"),
    ("Firmware", "esp32cam_dual 3.0.0-dual"),
    ("Software", "Python 3 · FastAPI · OpenCV · YuNet · LBPH"),
    ("Fecha", date.today().strftime("%d de %B de %Y")),
]
for k, v in datos_portada:
    c = t.add_row().cells
    c[0].text = ""
    r = c[0].paragraphs[0].add_run(k)
    r.bold = True
    r.font.size = Pt(10.5)
    r.font.name = "Calibri"
    r.font.color.rgb = AZUL
    c[1].text = ""
    r = c[1].paragraphs[0].add_run(v)
    r.font.size = Pt(10.5)
    r.font.name = "Calibri"
    c[0].width = Cm(4.2)
    c[1].width = Cm(12.0)

# Repositorio del proyecto, visible en la portada.
doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Repositorio del proyecto")
r.font.size = Pt(9)
r.font.name = "Calibri"
r.font.color.rgb = GRIS
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run(REPO)
r.font.name = "Consolas"
r.font.size = Pt(9)
r.font.color.rgb = AZUL

doc.add_page_break()

# ------------------------------------- LECCIONES APRENDIDAS Y AGRADECIMIENTO
titulo(doc, "Lecciones aprendidas y agradecimiento", 1)

parrafo(doc,
        "Este proyecto cerró un recorrido que empezó lejos de mi zona de "
        "confort. Soy psicólogo y también ingeniero informático; aun así, buena "
        "parte de los campos que atraviesa la asignatura —la electrónica del "
        "sensor, el bus SCCB, la gestión de energía de un microcontrolador, el "
        "despliegue de un portal local y los gemelos digitales— quedaba fuera "
        "de lo que dominaba. Eso terminó siendo, precisamente, el mayor valor "
        "del curso: me obligó a aprender con método y a aceptar que un problema "
        "real no se resuelve desde una sola disciplina.")

parrafo(doc, "Algunas lecciones concretas que me llevo:", negrita=True)
vineta(doc, "el error 0x20002 parecía un fallo de firmware, pero la "
            "evidencia mostró que el mismo binario funcionaba a veces y fallaba "
            "otras. Aprendí a separar hechos de hipótesis antes de tocar una "
            "línea de código.",
       "Un síntoma no es una causa. ")
vineta(doc, "medir el uptime, leer /api/status, contar fotogramas corruptos: "
            "cada dato cambió el diagnóstico. Sin esa trazabilidad habría "
            "seguido corrigiendo el lugar equivocado.",
       "La instrumentación vale más que la intuición. ")
vineta(doc, "los reinicios de la placa no se resolvían con código: eran "
            "brownout por alimentación insuficiente. Reconocer el límite de lo "
            "que uno controla también es ingeniería.",
       "El software no puede compensar el hardware. ")
vineta(doc, "el portal ahora distingue «sin imagen» de «sin rostro», y «no "
            "verificado» de «apagado». Un sistema que no inventa estados es más "
            "útil que uno que siempre responde algo.",
       "Diseñar para la honestidad. ")
vineta(doc, "la bitácora, los scripts de prueba y este documento no son un "
            "trámite: son lo que permite que otro —o yo mismo dentro de un "
            "mes— entienda qué se probó y qué no.",
       "La documentación es parte del producto. ")

parrafo(doc,
        "En el plano académico, la asignatura me mostró áreas del conocimiento "
        "que no había explorado y me dejó un interés concreto: los gemelos "
        "digitales como puente entre un sistema físico y su representación "
        "viva. Es una línea que pienso seguir explorando por mi cuenta.")

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(8)
p.paragraph_format.space_after = Pt(6)
r1 = p.add_run("Agradecimiento. ")
r1.bold = True
r1.font.size = Pt(10.5)
r1.font.name = "Calibri"
r1.font.color.rgb = AZUL
r2 = p.add_run(
    "Gracias al profesor por la exigencia y por el rigor. Un curso que no se "
    "conforma con que el prototipo «más o menos funcione» es el que deja "
    "aprendizaje, y esa exigencia se nota en cada decisión de este documento. "
    "Agradezco también la paciencia frente a un proyecto que, como todo "
    "sistema ciberfísico real, se resistió más de lo previsto. La asignatura "
    "fue reveladora y me dejó, además de conocimiento, ganas de seguir.")
r2.font.size = Pt(10.5)
r2.font.name = "Calibri"

parrafo(doc,
        "El resto del documento recoge el estado real del hardware, las "
        "correcciones aplicadas al software, la compilación del firmware y las "
        "pruebas ejecutadas, con su evidencia. Se distingue en todo momento "
        "entre lo verificado y lo pendiente: el software es correcto y la "
        "limitación que persiste es eléctrica.",
        espacio_antes=8)

doc.add_page_break()

# ------------------------------------------------------- 1. ESTADO DEL PORTAL
titulo(doc, "1. Estado del portal local", 1)

parrafo(doc,
        "El portal es una aplicación FastAPI que sirve una única página y "
        "arranca siempre en reposo. No abre la cámara, no inicia inferencia y "
        "no activa el flash hasta que el usuario lo pide.")

imagen(doc, "01_portal_principal.png",
       "Figura 2. Portal local en reposo (IDLE): ningún modo activo, sin "
       "captura y con el flash apagado.", 15.0)

parrafo(doc, "Comportamiento verificado del arranque:", negrita=True)
tabla(doc,
      ["Elemento", "Estado observado", "Resultado"],
      [("Estado del proceso", "IDLE", "Correcto"),
       ("Modo activo", "NINGUNO", "Correcto"),
       ("Inferencia facial", "Detenida", "Correcto"),
       ("Inferencia emocional", "Detenida", "Correcto"),
       ("Consumidor de cámara", "Ninguno", "Correcto"),
       ("Flash GPIO4", "Sin orden de encendido", "Correcto"),
       ("Reintentos de cámara", "0", "Correcto")],
      anchos=[5.5, 6.0, 4.0])

doc.add_page_break()

# -------------------------------------------------------- 2. ESTADO DE PLACA
titulo(doc, "2. Estado real de la ESP32-CAM", 1)

parrafo(doc,
        "La placa responde por Wi-Fi y su firmware reporta identidad, red, "
        "cámara y LED. La siguiente figura recoge la última lectura válida del "
        "firmware junto con una medición en vivo del momento de generar este "
        "documento.")

imagen(doc, "03_estado_placa.png",
       "Figura 3. Última lectura válida del firmware y medición en vivo "
       "(ICMP responde, HTTP no).", 16.2)

titulo(doc, "Datos del firmware", 2)
tabla(doc,
      ["Campo", "Valor", "Interpretación"],
      [("device_id", "esp32cam-fredy", "Identidad del dispositivo"),
       ("firmware", "3.0.0-dual", "Firmware dual (USB + Wi-Fi)"),
       ("transport", "dual", "Dos vías disponibles"),
       ("wifi.ip", "192.168.1.94", "Dirección en la LAN"),
       ("wifi.rssi", "-68 dBm", "Señal aceptable"),
       ("camera.resolution", "640x480", "VGA"),
       ("led", "false", "Flash apagado según el firmware")],
      anchos=[4.5, 4.5, 7.0])

nota(doc,
     "El campo camera.initialized alterna entre True y False según el momento "
     "del ciclo de reinicio. No es un fallo del firmware: es consecuencia de "
     "que la placa se reinicia.", GRIS)

doc.add_page_break()

# --------------------------------------------------------- 3. DIAGNÓSTICO
titulo(doc, "3. Diagnóstico del flash GPIO4", 1)

parrafo(doc,
        "El usuario reportó que la luz blanca junto a la lente no se apagaba: "
        "permanecía encendida unos segundos, se apagaba y volvía a encenderse. "
        "Se auditó el recorrido completo de la orden de apagado.")

imagen(doc, "06_diagnostico_flash.png",
       "Figura 4. Recorrido de la orden de apagado, lectura posterior y causa "
       "raíz medida.", 16.2)

titulo(doc, "3.1 La orden de apagado funciona", 2)
parrafo(doc, "Captura real de la petición y su respuesta:")
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(0.5)
r = p.add_run('GET /api/control?led=0     Authorization: Bearer <token>     '
              'Connection: close\n'
              'HTTP/1.1 200 OK\n'
              '{"accepted":true,"applied":{"led":false},'
              '"device_id":"esp32cam-fredy","ts":272}')
r.font.name = "Consolas"
r.font.size = Pt(8.5)
r.font.color.rgb = VERDE

parrafo(doc,
        "La lectura posterior de /api/status devolvió led=false, igual que "
        "antes de la orden. El firmware aplica y publica el apagado: el "
        "software es coherente (escenario D del protocolo de auditoría).")

titulo(doc, "3.2 Por qué la luz sigue encendida", 2)
parrafo(doc,
        "El bootloader del ESP32 enciende el flash GPIO4 al arrancar; es "
        "comportamiento del chip, no del sketch. El firmware lo apaga en "
        "cuanto toma el control, pero cada reinicio lo vuelve a encender. La "
        "secuencia observada —encendida unos segundos, apagada, encendida de "
        "nuevo— es exactamente el ciclo de reinicio.")

parrafo(doc, "Medición del uptime en el tiempo:", negrita=True)
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(0.5)
r = p.add_run("uptime=7 s  ->  sin respuesta (12 s)  ->  sin respuesta (15 s)\n"
              "->  sin respuesta (15 s)  ->  uptime=3 s  ->  uptime=21 s")
r.font.name = "Consolas"
r.font.size = Pt(9)
r.font.color.rgb = ROJO

parrafo(doc,
        "El uptime no crece de forma monótona: la placa se reinicia cada pocos "
        "segundos y, durante 12 a 15 segundos, no responde a nada.")

nota(doc,
     "No es un GPIO4 dañado. La luz blanca es el flash del bootloader "
     "repitiéndose en cada reinicio.", ROJO)

doc.add_page_break()

# ---------------------------------------------- 4. VISTA PREVIA E INFERENCIA
titulo(doc, "4. Inferencia facial y vista previa", 1)

parrafo(doc,
        "Al activar la inferencia facial la vista previa seguía detenida. No "
        "es un fallo: son tres acciones distintas.")

imagen(doc, "07_vista_previa.png",
       "Figura 5. Los tres botones y su efecto; corrección del estado "
       "seleccionado.", 16.2)

tabla(doc,
      ["Acción del usuario", "Endpoint", "Qué ocurre"],
      [("Seleccionar Inferencia facial", "POST /api/modo",
        "Se elige el modo. Panel: SELECCIONADO (sin iniciar)"),
       ("Pulsar INICIAR", "POST /api/resume",
        "Arranca el hilo de captura e inferencia. Panel: ACTIVA"),
       ("Pulsar Fotogramas", "GET /video",
        "Enciende la vista previa (independiente de la inferencia)")],
      anchos=[4.6, 4.0, 7.4])

titulo(doc, "4.1 Corrección aplicada", 2)
parrafo(doc,
        "Antes, si el pipeline no estaba en marcha, el backend forzaba el modo "
        "a NINGUNO: el usuario elegía «Inferencia facial» y el panel seguía "
        "diciendo «Ninguno», como si su clic no hiciera nada. Ahora se "
        "distinguen tres estados —ACTIVA, SELECCIONADO (sin iniciar) e "
        "INACTIVA— mediante el nuevo campo modo.ejecutando.")

titulo(doc, "4.2 Regla del veredicto", 2)
parrafo(doc,
        "Sin fotograma válido el portal nunca afirma «sin rostro». Publica el "
        "motivo real: «Esperando imagen de cámara», «Fotograma inválido» o "
        "«Cámara no disponible».")

# ------------------------------------- 5. MAPA DE ENTRENAMIENTO EMOCIONAL
# Se compone en pagina HORIZONTAL: el mapa es denso y necesita anchura para
# que sus etiquetas sean legibles al imprimir.
_horiz = doc.add_section(WD_SECTION.NEW_PAGE)
_horiz.orientation = WD_ORIENT.LANDSCAPE
_horiz.page_width = Cm(29.7)
_horiz.page_height = Cm(21.0)
_horiz.left_margin = Cm(1.5)
_horiz.right_margin = Cm(1.5)
_horiz.top_margin = Cm(1.5)
_horiz.bottom_margin = Cm(1.5)

titulo(doc, "5. Mapa de entrenamiento emocional", 1)

parrafo(doc,
        "El sistema contempla un segundo modelo, independiente del "
        "reconocimiento facial: el clasificador de emociones. El siguiente "
        "mapa de clases y métodos documenta cómo se relacionan el firmware, el "
        "backend y el frontend para capturar un dataset emocional, entrenarlo "
        "y cargarlo después.")

imagen(doc, "08_mapa_entrenamiento_emocional.png",
       "Figura 6. Mapa de clases y métodos del entrenamiento emocional: "
       "captura, dataset, entrenamiento y modelo.", 26.5)

parrafo(doc, "El mapa se organiza en tres capas y una columna de salidas.",
        negrita=True)
tabla(doc,
      ["Capa", "Responsabilidad", "Elementos principales"],
      [("Firmware ESP32-CAM",
        "Capturar y entregar fotogramas. No entrena.",
        "Sensor OV3660, captura JPEG, framebuffer, transporte USB/serie, "
        "GPIO4 para iluminación"),
       ("Backend Python/FastAPI",
        "Procesar, capturar, organizar y entrenar.",
        "Endpoint de captura, pipeline.ultimo_frame(), capturar_emociones.py, "
        "validación del frame, dataset, manifest.csv, lanzar_entrenamiento(), "
        "recargar_emociones()"),
       ("Frontend web (HTML/JS)",
        "Interfaz de usuario y control del proceso.",
        "Selección de emoción (+20), progreso de captura, vista previa, "
        "entrenar, recargar modelo"),
       ("Salidas",
        "Resultados del proceso.",
        "JPEG por clase, manifest.csv, modelo en modelos/emociones/, "
        "métricas de entrenamiento")],
      anchos=[4.3, 5.6, 18.3], tam=8.5)

nota(doc,
     "El mapa marca varios puntos como «por verificar en código fuente»: la "
     "ruta exacta del endpoint de captura y algunos nombres internos de "
     "métodos. Se presentan como diseño documentado, no como funcionalidad "
     "confirmada. El modelo emocional todavía NO está entrenado: el sistema lo "
     "informa así y no simula resultados.", ROJO)

parrafo(doc, "El mapa confirma dos decisiones de arquitectura del proyecto:",
        negrita=True)
vineta(doc, "el firmware solo captura y entrega fotogramas; nunca entrena.",
       "Separación de responsabilidades: ")
vineta(doc, "el modelo emocional es independiente y no altera el LBPH facial "
            "existente.", "Independencia de modelos: ")

# Volver a VERTICAL para el resto del documento.
_vert = doc.add_section(WD_SECTION.NEW_PAGE)
_vert.orientation = WD_ORIENT.PORTRAIT
_vert.page_width = Cm(21.0)
_vert.page_height = Cm(29.7)
_vert.left_margin = Cm(2.2)
_vert.right_margin = Cm(2.2)
_vert.top_margin = Cm(2.0)
_vert.bottom_margin = Cm(2.0)

# ------------------------------------------------------- 6. COMPILACIÓN
titulo(doc, "6. Compilación del firmware", 1)

parrafo(doc,
        "El firmware se compiló con el toolchain real de Arduino instalado en "
        "el equipo. No se reprodujo con un compilador genérico: se usó "
        "xtensa-esp32-elf-g++ del core ESP32 3.3.12, con las rutas y defines "
        "reales del SDK.")

imagen(doc, "04_compilacion.png",
       "Figura 7. Configuración y resultado de la compilación.", 16.2)

tabla(doc,
      ["Métrica", "Resultado"],
      [("Compilador", "xtensa-esp32-elf-g++ (core ESP32 3.3.12)"),
       ("Sketch", "firmware/esp32cam_dual/esp32cam_dual.ino"),
       ("Errores", "0"),
       ("Avisos", "28 (27 de httpd_uri_t, normales en ESP-IDF)"),
       ("Flasheo", "NO realizado (requiere autorización)")],
      anchos=[4.5, 11.5])

nota(doc,
     "El script reproduce el comportamiento del IDE: inyecta Arduino.h, "
     "genera los prototipos automáticos que el IDE añade al concatenar los "
     ".ino, y respeta la configuración de placa y PSRAM.", GRIS)

doc.add_page_break()

# ------------------------------------------------------------ 6. PRUEBAS
titulo(doc, "7. Pruebas ejecutadas", 1)

parrafo(doc,
        "Todas las pruebas se ejecutaron sin abrir el puerto serie, sin "
        "reiniciar la placa y sin usar DTR/RTS. Son reproducibles con los "
        "scripts incluidos.")

imagen(doc, "05_pruebas.png",
       "Figura 8. Resumen de las pruebas y su resultado.", 16.2)

titulo(doc, "7.1 Scripts de prueba", 2)
tabla(doc,
      ["Script", "Qué verifica"],
      [("test_aceptacion_demo.py", "Pruebas A–E: IDLE, modos, sin-rostro, sin resets"),
       ("test_led_boton.py", "Orden al hardware real y timeout → NO VERIFICADO"),
       ("test_led_portal.py", "Flujo completo del botón contra el portal"),
       ("test_seguridad_led.py", "Nada enciende el flash ni reinicia la placa"),
       ("trazabilidad_captura_facial.py", "Modo → INICIAR → vista previa → captura → placa"),
       ("detectar_reinicios.py", "Reinicios por uptime no monótono"),
       ("auditar_apagado_led.py", "Recorrido APAGAR y escenarios A–E")],
      anchos=[6.2, 9.8], tam=8.5)

titulo(doc, "7.2 Regresión", 2)
parrafo(doc,
        "El modelo LBPH, el detector YuNet y el dataset facial no se "
        "modificaron. Git no reporta cambios en esos archivos y las fechas de "
        "modificación siguen siendo del 8 y 10 de noviembre.")

doc.add_page_break()

# ------------------------------------------------- 7. CORRECCIONES APLICADAS
titulo(doc, "8. Correcciones aplicadas", 1)

filas = diff_stat()
filas_doc = []
for archivo, mas, menos in filas:
    filas_doc.append((archivo, f"+{mas}", f"−{menos}"))
if not filas_doc:
    filas_doc = [("(sin datos de git)", "", "")]

tabla(doc, ["Archivo", "Líneas añadidas", "Líneas quitadas"], filas_doc,
      anchos=[9.0, 3.5, 3.5])

titulo(doc, "8.1 Detalle de las correcciones", 2)
tabla(doc,
      ["Área", "Problema", "Corrección"],
      [("Arranque",
        "El modo interno nacía como INFERENCIA_FACIAL y el panel mostraba "
        "inferencia activa desde el inicio",
        "Modo inicial NINGUNO; el panel deriva del estado real"),
       ("Reinicios",
        "Se pulsaba RESET por DTR/RTS en cada reintento, incluso con fuente "
        "Wi-Fi",
        "El reset solo ocurre si la fuente no es Wi-Fi"),
       ("Reintentos",
        "El lector de stream podía girar millones de veces por segundo",
        "Tope de iteraciones, corte si el stream se cierra y espera de "
        "cortesía"),
       ("Veredicto",
        "El portal podía decir «sin rostro» sin fotograma",
        "Estado de imagen explícito: sin_imagen, frame_invalido, "
        "camara_no_disp"),
       ("Botón LED",
        "La orden se derivaba de una variable interna, no de lo que el botón "
        "mostraba",
        "La intención se decide por la etiqueta visible; el apagado nunca se "
        "convierte en encendido"),
       ("Estado del LED",
        "Se afirmaba «apagado» sin confirmación de la placa",
        "Se relee /api/status y se muestra NO VERIFICADO si no se confirma"),
       ("HTTP a la placa",
        "El keep-alive contra un HTTPD mono-tarea perdía la confirmación",
        "Connection: close explícito"),
       ("IP de la placa",
        "Con el pipeline en IDLE no se resolvía la IP y el botón fallaba",
        "Resolución robusta: IP conocida, URL Wi-Fi o --device-ip")],
      anchos=[3.0, 6.5, 6.5], tam=8.5)

doc.add_page_break()

# ------------------------------------------------ 8. PENDIENTES Y CAUSA RAÍZ
titulo(doc, "9. Pendientes y causa raíz", 1)

titulo(doc, "9.1 Causa raíz del bloqueo", 2)
parrafo(doc,
        "La ESP32-CAM se alimenta de los 5 V del adaptador FTDI. Ese puerto no "
        "sostiene el pico de corriente del Wi-Fi y la cámara, lo que provoca "
        "una caída de tensión (brownout) y el reinicio de la placa. Es "
        "coherente con el heap estable, con que camera.initialized alterne y "
        "con que la placa entregue un fotograma bueno y luego se caiga.")

tabla(doc,
      ["Escenario de alimentación", "Resultado esperado"],
      [("5 V desde el FTDI (actual)",
        "Reinicios por brownout; sin captura sostenida"),
       ("Fuente de 5 V / 2 A dedicada",
        "Uptime creciente; captura estable"),
       ("Condensador de 470–1000 µF entre 5 V y GND",
        "Amortigua el pico; reduce reinicios")],
      anchos=[7.5, 8.5])

nota(doc,
     "No existe corrección de software para un brownout. El software ya hace "
     "todo lo que puede: apaga el flash, evita resets innecesarios y no satura "
     "la placa.", ROJO)

titulo(doc, "9.2 Qué queda pendiente de verificación física", 2)
vineta(doc, "la luz blanca junto a la lente no se apagó: el "
            "software hace todo lo posible, pero la placa se reinicia antes de "
            "que el apagado sea estable.",
       "Flash GPIO4: ")
vineta(doc, "no se ha confirmado visualmente la captura del "
            "rostro, porque la placa no entrega fotogramas de forma sostenida.",
       "Captura de rostro: ")
vineta(doc, "no se ha verificado físicamente el apagado tras "
            "estabilizar la alimentación.",
       "Verificación definitiva: ")

doc.add_page_break()

# --------------------------------------------------------- 9. CÓMO EJECUTAR
titulo(doc, "10. Cómo ejecutar y demostrar", 1)

titulo(doc, "10.1 Comando del portal", 2)
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(0.5)
r = p.add_run('.venv\\Scripts\\python.exe -m src.web.app --http-port 8000 '
              '--preferred wifi \\\n'
              '  --wifi-url http://192.168.1.94/mjpeg '
              '--wifi-ssid <SSID> --max-attempts 3')
r.font.name = "Consolas"
r.font.size = Pt(8.5)
r.font.color.rgb = AZUL

titulo(doc, "10.2 Comandos de prueba", 2)
for cmd, desc in [
    (".venv\\Scripts\\python.exe scripts\\test_aceptacion_demo.py",
     "Pruebas A–E de aceptación (sin tocar la cámara)"),
    (".venv\\Scripts\\python.exe scripts\\test_led_portal.py",
     "Flujo del botón LED contra el portal"),
    (".venv\\Scripts\\python.exe scripts\\trazabilidad_captura_facial.py",
     "Trazabilidad de la captura facial"),
    (".venv\\Scripts\\python.exe scripts\\detectar_reinicios.py",
     "Detección de ciclos de reinicio"),
    (".venv\\Scripts\\python.exe scripts\\_compilar_firmware.py",
     "Compilación del firmware (no flashea)"),
]:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(cmd)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    r.font.color.rgb = AZUL
    parrafo(doc, desc, tam=9, color=GRIS, espacio_antes=0, espacio_despues=8)

titulo(doc, "10.3 Guion para la demostración", 2)
pasos = [
    ("Paso 1.", "Alimentar la placa con una fuente de 5 V / 2 A dedicada. "
                "Es la condición previa: sin ella la captura no es estable."),
    ("Paso 2.", "Abrir una sola pestaña en http://127.0.0.1:8000/. "
                "El portal debe mostrar EN ESPERA, sin modo y con el flash apagado."),
    ("Paso 3.", "Seleccionar Inferencia facial. El panel mostrará "
                "SELECCIONADO (sin iniciar)."),
    ("Paso 4.", "Pulsar INICIAR. El modo pasa a ACTIVA."),
    ("Paso 5.", "Pulsar Fotogramas para encender la vista previa."),
    ("Paso 6.", "Si la placa entrega imagen, se verá el rostro con el recuadro "
                "de YuNet y la distancia de LBPH. Si no, el portal dirá "
                "«Esperando imagen de cámara»."),
    ("Paso 7.", "Pulsar DETENER: el sistema vuelve a IDLE y solicita el "
                "apagado del flash."),
]
for etiqueta, texto in pasos:
    vineta(doc, texto, etiqueta + " ")

titulo(doc, "10.4 Clonar el proyecto desde GitHub", 2)
parrafo(doc,
        "El repositorio es público y contiene el código, los scripts de "
        "prueba, la evidencia y este documento.")
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(0.5)
r = p.add_run(f"git clone {REPO}.git")
r.font.name = "Consolas"
r.font.size = Pt(8.5)
r.font.color.rgb = AZUL
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(0.5)
r = p.add_run("cd ProyectoFinalSisCiberfisiconConIA")
r.font.name = "Consolas"
r.font.size = Pt(8.5)
r.font.color.rgb = AZUL

parrafo(doc, "Los secretos NO están en el repositorio:", negrita=True)
vineta(doc, "config/secrets.h y firmware/*/secrets.h están excluidos por "
            ".gitignore y nunca se versionaron.")
vineta(doc, "Para ejecutar hay que copiar config/secrets.example.h a "
            "config/secrets.h y rellenar WIFI_SSID, WIFI_PASSWORD y "
            "DEVICE_TOKEN.")
vineta(doc, "El archivo models/ contiene el detector YuNet; el modelo LBPH "
            "entrenado se genera con el flujo de entrenamiento facial.")

doc.add_page_break()

# ------------------------------------------------------------ 10. ANEXO
titulo(doc, "Anexo A. Evidencia y trazabilidad", 1)

parrafo(doc,
        "Todos los datos de este documento proceden de consultas HTTP reales "
        "o de la compilación del firmware. Los scripts de evidencia están en "
        "scripts/ y las imágenes en evidence/entrega_final/.")

tabla(doc,
      ["Documento / archivo", "Contenido"],
      [("docs/TRAZABILIDAD_CAPTURA_FACIAL.md",
        "Trazabilidad paso a paso (T0–T6) con evidencia"),
       ("docs/CAMERA_ERROR_0x20002.md",
        "Diagnóstico causal del error de cámara y plan por etapas"),
       ("docs/DISCREPANCIA_ENDPOINTS_FIRMWARE_SERVIDOR.md",
        "Rutas reales del firmware frente a las del servidor"),
       ("evidence/entrega_final/",
        "Las ocho figuras de este documento"),
       ("logs/camera/camera_activity.jsonl",
        "Bitácora de actividad de la cámara"),
       ("Repositorio GitHub", REPO + " — código, evidencia y documento")],
      anchos=[7.5, 8.5], tam=9)

titulo(doc, "Anexo B. Glosario técnico", 2)
tabla(doc,
      ["Término", "Significado"],
      [("GPIO4", "Pin del ESP32 que controla el flash blanco; activo en LOW"),
       ("Brownout", "Caída de tensión que reinicia el microcontrolador"),
       ("SCCB / I2C", "Bus de control del sensor de cámara"),
       ("YuNet", "Detector de rostros basado en red neuronal"),
       ("LBPH", "Reconocimiento facial por patrones binarios locales"),
       ("IDLE", "Estado de reposo: sin captura ni inferencia"),
       ("Uptime", "Tiempo desde el último arranque; si baja, hubo reinicio")],
      anchos=[4.0, 12.0], tam=9)

# --------------------------------------------------------------- pie
doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("— Fin del documento —")
r.italic = True
r.font.size = Pt(9)
r.font.color.rgb = GRIS

DESTINO.parent.mkdir(parents=True, exist_ok=True)
doc.save(str(DESTINO))

print("Documento generado:")
print(f"  {DESTINO}")
print(f"  {DESTINO.stat().st_size:,} bytes")
print()
print("Contenido:")
for p in doc.paragraphs:
    if p.style.name.startswith("Heading"):
        nivel = p.style.name.replace("Heading ", "")
        print(f"  {'  ' * (int(nivel) - 1)}{p.text}")
