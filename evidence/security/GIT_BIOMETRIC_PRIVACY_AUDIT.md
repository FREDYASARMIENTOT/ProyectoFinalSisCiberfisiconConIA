# Auditoría de privacidad — fotografías faciales en Git — 2026-11-09

Sin datos biométricos en este documento: no se reproduce ni describe el contenido visual de las imágenes.

| Campo | Valor |
|---|---|
| Repositorio | `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA` |
| Rama | `master` (única) |
| Remotos configurados | **Ninguno** |
| Tags | **Ninguno** |
| Commits con `push` en reflog | **0** |
| Fotografías faciales versionadas | **2** |
| Estado | ✅ **Decisión tomada por el usuario: Opción A** |

---

## 0. Decisión del usuario (2026-11-09)

El usuario eligió la **Opción A — Conservar el historial actual**.

- No se reescribe Git.
- Las dos fotografías permanecen en el historial y en el estado actual.
- Se acepta conscientemente el riesgo, dado que **no existe remoto, ni tags, ni clones conocidos**.
- Se mantiene el bloqueo de `.gitignore` para que **no se añadan nuevas** fotografías al repositorio.

Acciones ejecutadas con esta decisión: **ninguna** sobre los archivos. No se borró nada, no se reescribió nada, no se tocaron objetos ni referencias.

Recomendación vigente si el repositorio se publica o comparte en el futuro: revisar esta decisión antes de añadir un remoto.

---

## 1. Archivos encontrados

| Archivo | Versionado | Duplicados |
|---|---|---|
| `evidence/camera/face_capture_2026-11-08_074743.jpg` | Sí | Ninguno |
| `evidence/camera/camera_vga_test_2026-11-08_074719.jpg` | Sí | Ninguno |

## 2. Commits afectados

Ambos archivos fueron introducidos por **un solo commit**:

```
30a0850  feat: fase 1 completa (VGA), respaldo 64/64 y captura real
```

- Cada archivo aparece en **1 commit** del historial.
- No hay otras copias en rutas versionadas (`git ls-files` solo devuelve estas dos).

## 3. Exposición real

| Vector | Estado |
|---|---|
| Remoto Git (GitHub/GitLab/etc.) | ❌ No existe remoto |
| Tags publicados | ❌ No hay tags |
| Otras ramas | ❌ Solo `master` |
| Pushes registrados | ❌ Ninguno |
| Servicios externos | ❌ No se subieron |
| Distribución del proyecto | ⚠️ Cualquier copia de la carpeta `.git` incluye las imágenes |

**Riesgo actual: local y contenido.** Las imágenes nunca salieron de este equipo, pero siguen dentro del historial y viajarían con cualquier copia, ZIP o clonación futura.

## 4. Bloqueo ya aplicado

`.gitignore` impide añadir nuevas fotografías:

```
evidence/camera/*.jpg
evidence/camera/*.jpeg
evidence/**/face_capture_*.jpg
```

Verificado: las nuevas capturas y las de la UI no se versionan.

## 5. Opciones

### Opción A — Conservar el historial
- No se reescribe Git; se acepta el riesgo conscientemente.
- Ventaja: cero riesgo operativo, historial íntegro.
- Inconveniente: las imágenes siguen en el `.git` y en cualquier copia futura.

### Opción B — Retirar de la rama actual (recomendada)
- Un commit que elimina los dos archivos del estado actual.
- **No** borra las imágenes de los commits históricos: siguen recuperables con `git log`/`git show`.
- Ventaja: sencillo, reversible, no rompe hashes ni requiere coordinar a nadie.
- Inconveniente: no elimina la exposición histórica.

### Opción C — Reescribir el historial
- Requiere `git filter-repo` o `filter-branch`, respaldo previo y verificación.
- Cambia los identificadores de **todos** los commits posteriores a `30a0850`.
- Advierte: quien tenga un clon deberá volver a clonar; nunca usar `--force` sin coordinación.
- Mitigación: como **no hay remotos ni tags ni clones conocidos**, el impacto es bajo y es el único método que elimina de verdad las imágenes.
- No se ha ejecutado nada de esto.

## 6. Recomendación

**Opción B** como paso inmediato (rápida, reversible, reduce la superficie), y evaluar **Opción C** si el repositorio se va a publicar o compartir.

Si se elige C, hacerlo **antes** de añadir remotos, porque una vez publicado el historial la reescritura se vuelve costosa.

## 7. Estado

- No se ha modificado ni eliminado ningún archivo.
- No se ha reescrito el historial.
- No se ha ejecutado `git push`, `git gc --prune`, ni borrado de objetos.
- Se requiere decisión expresa del usuario para A, B o C.