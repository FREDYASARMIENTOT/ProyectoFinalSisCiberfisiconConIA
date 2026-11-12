# Lecciones aprendidas — desarrollo de funcionalidades en el proyecto ESP32-CAM

Skill con las trampas reales encontradas en este proyecto, con su síntoma exacto,
la causa raíz y la corrección. **Todas se descubrieron depurando fallos reales.**

## Cuándo usar esta skill

Al añadir o modificar cualquier funcionalidad en
`D:\Proyectos\ProyectoFinalSisCiberfisiconConIA`: web, firmware, captura,
inferencia, o al diagnosticar que "la web no muestra nada".

---

## 1. TRAMPA CRÍTICA: un `\n` en el JS rompe TODA la página

### Síntoma
- La web muestra los paneles pero **todos los valores salen `—`**
- El video está **negro**
- Los **botones no hacen nada**
- Consola del navegador: `Uncaught SyntaxError: Invalid or unexpected token`
  seguido de `X is not defined` para **cada** función

### Causa raíz
El HTML se construye con un string triple de Python:

```python
INDEX_HTML = """<!doctype html>
...
<script>
  if (!confirm('¿Reiniciar?\n\n' + 'más texto')) return;
</script>
"""
```

Python convierte `\n` en un **salto de línea real**. El literal de JavaScript
queda abierto y **un solo `SyntaxError` invalida el `<script>` completo**.
Como el script entero falla, **ninguna** función se define: de ahí la cascada
de `ReferenceError`.

### Regla
- Dentro de `INDEX_HTML`, escribe `\\n` (doble barra) si quieres un `\n` en JS.
- **Nunca** uses `\'` para escapar comillas en un `onclick` generado por
  concatenación: el escape se pierde. Usa `&quot;`.

```js
// MAL  →  rompe la sintaxis
'onclick="f(\'' + e + '\')"'
// BIEN
'onclick="f(&quot;' + e + '&quot;)"'
```

### Verificación OBLIGATORIA (hacerla siempre tras tocar el JS)
```powershell
.\.venv\Scripts\python.exe -c "import sys,re; sys.path.insert(0,'.'); from src.web.app import INDEX_HTML; open('logs/_v.js','w',encoding='utf-8').write(re.search(r'<script>(.*?)</script>', INDEX_HTML, re.S).group(1))"
node --check logs\_v.js
```
`node --check` no imprime nada y devuelve 0 si el JS es válido.
**Validar el Python no basta**: `py_compile` pasa aunque el JS esté roto.

---

## 2. Referencias a IDs inexistentes

### Síntoma
Funciones que no hacen nada, sin error visible.

### Regla
Tras cambiar el HTML, comprobar que **todo `getElementById` tenga su `id`**:

```powershell
.\.venv\Scripts\python.exe -c "import re,sys; sys.path.insert(0,'.'); from src.web.app import INDEX_HTML; js=re.search(r'<script>(.*?)</script>',INDEX_HTML,re.S).group(1); d=set(re.findall(r'id=\"([^\"]+)\"',INDEX_HTML)); u=set(re.findall(r'getElementById\(.([^\x27\")]+).\)',js)); print('ROTOS:', sorted(u-d-{'video'}) or 'ninguno')"
```

Y que el helper `set()` sea tolerante:
```js
const set = (id, txt, cls) => {
  const el = document.getElementById(id);
  if (!el) return;          // <- imprescindible
  ...
};
```

---

## 3. El servidor se cae y nada lo reinicia

### Síntoma
"Perdí la funcionalidad": video negro, botones muertos, todos los valores `—`.
La consola muestra `ERR_CONNECTION_REFUSED`.

### Causa
El proceso murió (job killed, cierre de terminal, excepción no capturada).
La página abierta quedó apuntando a un servidor inexistente.

### Regla
- Arrancar SIEMPRE con `scripts/servir.py`, que **verifica** que
  `/api/status` responde de verdad (no solo que el puerto abra).
- La UI debe distinguir "sin conexión al servidor local" de un estado real y
  avisar de que **el video mostrado está congelado**.

---

## 4. El lanzador se mata a sí mismo

### Síntoma
El script de arranque imprime "liberando COM11: terminando 1 proceso(s)"
y **muere inmediatamente**.

### Causa
Filtrar procesos Python por la ruta del proyecto hace que **el propio
lanzador coincida** con el filtro y se termine a sí mismo.

### Regla
- `os.getpid()` siempre excluido.
- La liberación de COM11 debe ser **opt-in** (`--free-com11`), nunca por defecto.

---

## 5. La cámara falla al inicializar (~50 % de arranques)

### Síntoma
```
CAMERA_INIT=ESP_FAIL (0xffffffff)
```
o `Timeout esperando JPEG_BEGIN`.

### Causa
Fallo intermitente **de hardware** (documentado en el proyecto desde
2026-11-08): alimentación (P3 sin medir) o conector FFC (P6 sin hacer).
No es del software.

### Regla
- **Reintentar el arranque con un pulso de reset**, no solo reabrir el puerto.
- Poner un **límite de intentos** (10) y parar con aviso, sin bucles infinitos.
- **No** subir umbrales ni cambiar configuración de cámara para "que pase".

---

## 6. Truncado del frame por la UART

### Síntoma
```
JPEG_BEGIN 21481  →  recibidos 11551 bytes, EOI inválido
```

### Causa
Un frame VGA son ~21 KB = **1.8 s a 115200 baudios**. Si el `loop()` cede CPU
(`yield`/`delay`) a mitad de la escritura, el buffer UART de 256 B se desborda.

### Regla
- Enviar el frame **completo** y hacer `Serial.flush()` antes de ceder.
- En el host, leer con `ser.read(n)` en bucle hasta completar `n`.

---

## 7. El `delay()` del loop ahoga el servidor HTTP

### Síntoma
`/health` tarda 446–680 ms; `/api/control` da timeout.

### Causa
`delay(1)` en cada vuelta del `loop()` de Arduino bloquea la tarea que
alimenta el HTTPD de ESP-IDF.

### Regla
- `yield()` en vez de `delay()`, y **solo cuando no hay trabajo serie pendiente**.
- Subir `recv_wait_timeout`/`send_wait_timeout` a 15 s y bajar
  `max_open_sockets` a 2 cuando la placa compite con cámara + USB + HTTP.

---

## 8. El LED se queda encendido (riesgo térmico real)

### Síntoma
El flash GPIO4 sigue encendido tras reiniciar o reconectar la placa.

### Causa
El GPIO queda **flotante** entre el arranque y la primera línea del sketch
(~800 ms de `delay()`). El flash es activo en LOW, así que se enciende solo.
Además el **bootloader** lo enciende brevemente: eso no lo controla el sketch.

### Regla
- Apagar el LED **lo primero de `setup()`**, antes de `Serial.begin` y de
  cualquier `delay()`.
- **Guardia continuo** en el loop: si el pin está en LOW sin que `g_led` lo
  pida, corregirlo; y límite de tiempo encendido (5 min).
- Centralizar en `ledWrite()` para que nadie escriba el pin directamente.

---

## 9. Dos procesos compitiendo por la cámara

### Síntoma
`PermissionError(13, 'Acceso denegado')` al abrir COM11, o bloqueos al azar.

### Causa
Dos procesos Python (o un proceso y el monitor serie de Arduino IDE) abren
COM11 a la vez. Con la ESP32 pasa lo mismo con el framebuffer.

### Regla
- Usar `CaptureInstance` (mutex nombrado de Windows) para COM11.
- La **captura desde la web reutiliza el frame del pipeline**
  (`pipeline.ultimo_frame()`), no abre la cámara por su cuenta.
- Cerrar el Monitor Serie de Arduino IDE antes de arrancar la web.

---

## 10. Verificar, no suponer

Estas afirmaciones **requieren prueba real**, nunca inspección del código:

| Afirmación | Prueba obligatoria |
|---|---|
| "La web funciona" | `GET /` → 200 + `node --check` del JS |
| "El video se ve" | Leer un JPEG del stream y **decodificarlo**; comprobar brillo ≠ 0 |
| "La ESP32 está en Wi-Fi" | IP privada + TCP:80 + HTTP 200 reales |
| "El botón funciona" | Ejecutar el endpoint y leer el estado resultante |
| "El LED está apagado" | `GET /api/status` → `led: false` |

---

## 11. Proteger lo que ya funciona

- El modelo facial (`modelos/lbph/modelo_lbph.yml`, SHA `B043DDEF…`) y su
  dataset son **intocables**. Todo lo nuevo va en rutas separadas.
- Tras cualquier cambio, comprobar:
  - SHA-256 del modelo sin cambios
  - Conteo del dataset sin cambios (86 fotos)

---

## 12. Lista de comprobación antes de decir "listo"

1. `node --check` sobre el JS servido → sin errores
2. Cero referencias rotas de IDs
3. `/api/status` responde y `running=true`
4. `/video` entrega un JPEG **decodificable** y no negro
5. Cada botón nuevo: probar su endpoint y leer el resultado
6. Modelo facial y dataset intactos
7. Sin secretos en Git (`git check-ignore`)
8. Frames leídos del dispositivo, no inventados