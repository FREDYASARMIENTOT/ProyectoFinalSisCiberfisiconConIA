# Revisión segura de la cinta flexible (FFC) de la cámara

> **Objetivo:** comprobar si los fallos `0x20004` (sensor no detectado) o `0x20002` (fallo al configurar 1600×1200 con OV3660) se deben a la cinta o al conector, **sin flashear** y sin dañar la placa.

## Antes de empezar

1. **Desconecta la alimentación**: quita el cable USB del PC y cualquier fuente externa.
2. Espera **10 segundos** a que se descarguen los condensadores.
3. Toca una superficie metálica conectada a tierra (por ejemplo, la carcasa del PC) para descargar electricidad estática.
4. Trabaja sobre una mesa limpia y seca; no uses líquidos ni aire comprimido cerca del conector.
5. Haz una **foto de la posición actual** de la cinta y del conector. Si algo no encaja, esa foto es la referencia.

## Herramientas

- Tus dedos (uñas limpias) o un **spudger de plástico**.
- Pinzas de plástico (opcional).
- Lupa o cámara del teléfono para ver los contactos.
- **No** uses destornilladores metálicos, cuchillos ni alicates.

## Procedimiento

1. Localiza el conector FFC de la cámara en la placa. Tiene una **pestaña/latch** (normalmente marrón o negra) que gira hacia arriba.
2. Levanta la pestaña **con suavidad**, solo unos milímetros, con la uña o el spudger. **No la arranques.**
3. Retira la cinta **tirando recto**, sin doblarla ni torcerla.
4. Inspecciona:
   - contactos dorados limpios y sin rasguños,
   - cinta sin pliegues ni cortes,
   - conector sin pines doblados ni residuos.
5. Vuelve a insertar la cinta **hasta el fondo**, recta y con los contactos orientados igual que en la foto original (normalmente hacia el lado de la PCB).
6. Baja la pestaña hasta que encaje. Debe quedar firme; **no fuerces**.
7. Revisa que la cinta no quede atrapada por la carcasa ni doblada en el borde.

## Después de la revisión

1. Conecta el USB y **no toques la placa mientras esté alimentada**.
2. Captura el arranque (sin flashear):

   ```powershell
   python -c "import serial,time; s=serial.Serial('COM11',115200,timeout=0.3); s.dtr=False; s.rts=True; time.sleep(0.15); s.rts=False; time.sleep(0.1); print(s.read(4000).decode('utf-8','replace')); s.close()"
   ```

   Si el puerto cambió, usa `.\scripts\detect_ports.ps1` para encontrarlo.

   > Esta captura abre el puerto y reinicia la placa. Hazla solo con autorización expresa.

3. Busca en el log:
   - `PSRAM OK` → la placa sigue viva.
   - `camera_probe(): Detected camera not supported` → persiste el problema (`0x20004`).
   - `Camera init failed with error 0x20004` → persiste.
   - `ov3660.c` + `0x20002` → el sensor se detecta, pero falla la resolución.
   - Si aparece `Camera initialized` o similar → **avance importante**.

## Si el error persiste

No sigas forzando el conector. Las siguientes causas posibles son:

- sensor distinto al que espera el firmware (OV3660/OV5640 vs OV2640),
- configuración de pines distinta (placa no AI-Thinker),
- módulo de cámara o cinta defectuosos,
- alimentación inestable.

El siguiente paso es un **firmware de diagnóstico que lea el PID del sensor por SCCB**, pero eso **requiere autorización de flasheo** y un respaldo previo. No se hará en esta fase.

## Señales de alarma (detente)

- La pestaña se siente rígida o cruje.
- La cinta no entra recta o se dobla.
- Hay olor a quemado o la placa se calienta mucho.
- El puerto USB desaparece al conectar (posible corto o consumo excesivo).

En cualquiera de esos casos, desconecta y documenta con fotos.
