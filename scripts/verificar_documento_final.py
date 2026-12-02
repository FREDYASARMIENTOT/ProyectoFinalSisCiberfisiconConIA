"""Verificacion estructural del DOCX final (sin LibreOffice).

Comprueba: saltos de pagina, orden de imagenes, tablas, titulos y que el
texto clave este presente con acentos correctos.
"""
import re
import zipfile
from pathlib import Path

from docx import Document

P = Path(__file__).resolve().parents[1] / "docs" / "ENTREGA_FINAL_ESP32CAM_2026-12-02.docx"

print("=" * 74)
print(" VERIFICACION ESTRUCTURAL DEL DOCUMENTO FINAL")
print("=" * 74)

with zipfile.ZipFile(P) as z:
    xml = z.read("word/document.xml").decode("utf-8")
    media = sorted(n for n in z.namelist() if n.startswith("word/media/"))

# Saltos de pagina explicitos
saltos = xml.count('w:type="page"')
print(f"  saltos de pagina explicitos : {saltos}")

# Imagenes y su orden en el documento
refs = re.findall(r'r:embed="(rId\d+)"', xml)
rels = z.read("word/_rels/document.xml.rels").decode("utf-8") if False else None
with zipfile.ZipFile(P) as z:
    rels = z.read("word/_rels/document.xml.rels").decode("utf-8")
mapa = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="media/([^"]+)"', rels))
orden = [mapa.get(r, "?") for r in refs]
print(f"  imagenes referenciadas      : {len(refs)}")
for i, n in enumerate(orden, 1):
    print(f"    {i}. {n}")

d = Document(str(P))
print(f"  parrafos                    : {len(d.paragraphs)}")
print(f"  tablas                      : {len(d.tables)}")
h1 = [p.text for p in d.paragraphs if p.style.name == "Heading 1"]
h2 = [p.text for p in d.paragraphs if p.style.name == "Heading 2"]
print(f"  titulos nivel 1             : {len(h1)}")
print(f"  titulos nivel 2             : {len(h2)}")
print()
print("  SECCIONES (nivel 1):")
for t in h1:
    print(f"    - {t}")

print()
print("  VERIFICACION DE ACENTOS (texto exacto en el .docx)")
texto = "\n".join(p.text for p in d.paragraphs)
for t in d.tables:
    for row in t.rows:
        for c in row.cells:
            texto += "\n" + c.text
pruebas = ["Diagnóstico", "física", "Compilación", "técnico", "causa raíz",
           "reinicio", "alimentación", "verificado", "NO VERIFICADO"]
for w in pruebas:
    print(f"    {w:<16} {'OK' if w in texto else 'FALTA'}")

print()
print("  CONTENIDO DE TABLAS CLAVE")
print(f"    tabla 1 encabezados: "
      f"{[c.text for c in d.tables[0].rows[0].cells] if d.tables else 'sin tablas'}")
if len(d.tables) > 1:
    print(f"    tabla 2 encabezados: {[c.text for c in d.tables[1].rows[0].cells]}")

print()
print(f"  tamano del archivo          : {P.stat().st_size:,} B")
print("=" * 74)
