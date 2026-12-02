"""Resuelve iterativamente los -I necesarios para compilar el sketch.

Compila con xtensa-esp32-elf-g++, lee el 'fatal error: X: No such file' y
anade la carpeta que contiene X. Repite hasta compilar o agotar intentos.
NO flashea, NO toca la placa: solo invoca al compilador.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

A15 = Path(os.environ["LOCALAPPDATA"]) / "Arduino15"
LIBS = A15 / "packages/esp32/tools/esp32-libs/3.3.12"
CORE = A15 / "packages/esp32/hardware/esp32/3.3.12"
GPP = A15 / "packages/esp32/tools/esp-x32/2601/bin/xtensa-esp32-elf-g++.exe"
SKETCH = Path("firmware/esp32cam_dual/esp32cam_dual.ino")
INC = LIBS / "include"
RSP = Path(os.environ["TEMP"]) / "esp_iter.rsp"

# Rutas de partida
rutas = [CORE / "cores/esp32", CORE / "variants/esp32", LIBS / "qio_qspi/include"]
rutas += [p for p in INC.rglob("*") if p.is_dir() and p.name == "include"]
# Librerias incluidas en el core (WiFi, HTTPClient, etc.): el IDE las anade
# automaticamente cuando el sketch incluye sus cabeceras.
LIBDIR = CORE / "libraries"
if LIBDIR.is_dir():
    rutas += [p / "src" for p in LIBDIR.iterdir() if (p / "src").is_dir()]

DIRS_CON_H = [p for p in INC.rglob("*") if p.is_dir()]
DIRS_CON_H += [p / "src" for p in LIBDIR.iterdir() if (p / "src").is_dir()]


def generar_unidad(sketch: Path) -> Path:
    """Crea la unidad de compilacion como la arma el IDE de Arduino.

    El IDE concatena el .ino y le INSERTA los prototipos justo despues de los
    #include iniciales, no antes. Se replica asi para que los tipos
    (camera_fb_t, httpd_req_t) y las macros (FB_MUTEX_TIMEOUT_MS) ya esten
    declarados cuando aparecen los prototipos.
    """
    texto = sketch.read_text(encoding="utf-8", errors="replace")
    firmas = []
    # Firma de funcion de nivel superior: empieza en columna 0 y abre '{' en la
    # misma linea. Se aceptan 'static', 'const' y tipos con punteros/espacios.
    patron = re.compile(
        r"^((?:static\s+|inline\s+|const\s+)*"
        r"[A-Za-z_][\w:]*"                       # tipo base
        r"(?:\s*<[^;{}()]*>)?"                   # plantilla opcional
        r"(?:\s*[\*&]+)?"                        # puntero/referencia
        r"(?:\s+[A-Za-z_]\w*)*)"                 # resto del tipo
        r"\s+([A-Za-z_]\w*)\s*"                  # nombre de la funcion
        r"\(([^;{}()]*)\)\s*\{\s*$",             # argumentos y '{'
        re.MULTILINE)
    for m in patron.finditer(texto):
        tipo, nombre, args = m.group(1).strip(), m.group(2), m.group(3).strip()
        if nombre in {"setup", "loop", "if", "for", "while", "switch", "return"}:
            continue
        if "=" in tipo or tipo.endswith(")"):
            continue
        # Un argumento por defecto solo puede declararse UNA vez (en la
        # definicion). Se elimina del prototipo para evitar -fpermissive.
        args_limpios = re.sub(r"\s*=\s*[^,]+", "", args)
        firmas.append(f"{tipo} {nombre}({args_limpios});")

    bloque = ("\n// ---- Prototipos generados (equivalente al IDE Arduino) ----\n"
              + "\n".join(dict.fromkeys(firmas)) + "\n")

    # Punto de insercion: despues de CERRAR los bloques condicionales de includes.
    # Insertarlos tras el ultimo '#include' los metia dentro del
    # '#if __has_include("secrets.h") ... #else #endif' y quedaban en la rama
    # inactiva. Se busca el ultimo '#endif' de la zona de cabeceras.
    lineas = texto.splitlines(keepends=True)
    objetivo = 0
    for i, ln in enumerate(lineas[:200]):
        s = ln.strip()
        if s.startswith("#include") or s.startswith("#endif") or s.startswith("#define"):
            objetivo = i
    salida = "".join(lineas[:objetivo + 1]) + bloque + "".join(lineas[objetivo + 1:])
    destino = sketch.with_suffix(".ino.unidad.cpp")
    destino.write_text(salida, encoding="utf-8")
    return destino


def construir_rsp(rutas_actuales):
    lineas = ["-x", "c++", "-fsyntax-only", "-std=gnu++17", "-Wall", "-Wextra",
              "-Wno-unused-parameter", "-Wno-sign-compare"]
    # El IDE de Arduino inyecta Arduino.h al compilar un .ino; aqui se hace
    # lo mismo con -include para reproducir su comportamiento exacto.
    lineas.append("-include")
    lineas.append("Arduino.h")
    lineas.append("-DARDUINO=10607")
    for r in dict.fromkeys(rutas_actuales):
        lineas.append("-I" + str(r).replace("\\", "/"))
    lineas.append(str(UNIDAD).replace("\\", "/"))
    RSP.write_text("\n".join(lineas), encoding="ascii")


def compilar():
    construir_rsp(rutas)
    p = subprocess.run([str(GPP), "@" + str(RSP)],
                       capture_output=True, text=True, errors="replace")
    return p.stderr or ""


print(f"rutas iniciales: {len(list(dict.fromkeys(rutas)))}")

PROTOS = generar_unidad(SKETCH)
firmas = PROTOS.read_text(encoding="utf-8").count(";\n") - 1
print(f"prototipos generados: {firmas}")
UNIDAD = PROTOS

for intento in range(1, 41):
    err = compilar()
    if not err.strip():
        print(f"\n*** COMPILA SIN ERRORES NI AVISOS (intento {intento}) ***")
        print(f"rutas finales: {len(list(dict.fromkeys(rutas)))}")
        sys.exit(0)

    m = re.search(r"fatal error: ([^:]+): No such file", err)
    if not m:
        print(f"\n--- error no resoluble por -I (intento {intento}) ---")
        print("\n".join(err.splitlines()[:25]))
        sys.exit(1)

    faltante = m.group(1).strip()
    # Buscar la carpeta que contiene ese archivo
    objetivo = faltante.replace("/", os.sep)
    candidatos = []
    for d in DIRS_CON_H:
        if (d / objetivo).is_file():
            candidatos.append(d)
    if not candidatos:
        print(f"\nNo se encontro carpeta para '{faltante}'")
        print("\n".join(err.splitlines()[:15]))
        sys.exit(1)
    # Preferir la ruta mas corta (menos anidada)
    elegida = sorted(candidatos, key=lambda p: len(str(p)))[0]
    rutas.append(elegida)
    print(f"  [{intento:2d}] + {faltante:<32} <- {elegida.relative_to(INC) if INC in elegida.parents or elegida == INC else elegida}")

print("agotados los intentos")
sys.exit(1)