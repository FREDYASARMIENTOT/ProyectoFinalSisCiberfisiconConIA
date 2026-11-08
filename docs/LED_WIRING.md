# Cableado de LEDs (sin protoboard, soldadura directa)

> **Estado:** diseño preliminar. **Los GPIO definitivos no se fijan** hasta confirmar el modelo de placa y los pines ocupados por cámara/SD/flash. El servo está descartado en la v1.

## 1. Materiales

| Elemento | Cantidad | Nota |
|---|---|---|
| LED rojo difuso de 2 patas | 1 | Vf típica ≈ 1.8–2.2 V |
| LED verde difuso de 2 patas | 1 | Vf típica ≈ 2.0–2.4 V |
| Resistencia 220 Ω (1/4 W) | 2 | Valor seguro para 3.3 V y 5–7 mA |
| Resistencia 330 Ω (1/4 W) | 2 | Alternativa, más conservadora (~4 mA) |
| Cable flexible | ~30 cm | Dos conductores por LED |
| Estaño y cautín | — | Punta fina |
| Termorretráctil o cinta aislante | — | Aislar uniones |
| Multímetro | 1 | Verificar polaridad y corriente |

## 2. Cálculo de la resistencia

Para un GPIO de **3.3 V**:

```
R = (3.3 V − Vf) / I
```

| LED | Vf | I deseada | R calculada | Resistencia comercial |
|---|---|---|---|---|
| Rojo | 2.0 V | 6 mA | 216 Ω | **220 Ω** |
| Verde | 2.1 V | 5.5 mA | 218 Ω | **220 Ω** |
| Rojo | 2.0 V | 4 mA | 325 Ω | 330 Ω |
| Verde | 2.1 V | 3.6 mA | 333 Ω | 330 Ω |

- Con 220 Ω la corriente es ≈ 5–6 mA: segura para el GPIO y visible.
- **Nunca** conectes un LED directo entre GPIO y GND sin resistencia: el GPIO puede entregar más de 40 mA y dañarse.
- No alimentes los LEDs desde 5 V si el GPIO es de 3.3 V; usa el propio GPIO (3.3 V) o un transistor si necesitas más corriente.

## 3. Diagrama de conexión

```
                 R = 220 Ω
GPIO_VERDE ─────/\/\/\/──────▶|────── GND
                              LED verde
                          (ánodo largo a la izquierda)

                 R = 220 Ω
GPIO_ROJO  ─────/\/\/\/──────▶|────── GND
                              LED rojo
                          (ánodo largo a la izquierda)
```

- **Ánodo**: pata larga del LED (y lado plano del encapsulado).
- **Cátodo**: pata corta (y lado con el bisel/chanfle).
- La resistencia puede ir antes o después del LED; el orden no cambia la corriente.
- Ambos cátodos van a **GND común** de la ESP32.

## 4. Montaje sin protoboard

1. Corta dos cables por LED (rojo/negro o colores distintos).
2. Suelda la resistencia a un extremo del cable del GPIO.
3. Suelda el otro extremo de la resistencia al **ánodo** del LED.
4. Suelda el cable de GND al **cátodo**.
5. Cubre cada unión con termorretráctil; aplica calor suave.
6. Fija los cables con una brida o cinta para que no tensionen la soldadura.
7. Verifica continuidad y polaridad con el multímetro **antes** de conectar a la placa.

> No sueldes con la placa alimentada. No uses el cautín cerca de la cinta de la cámara.

## 5. GPIO: candidatos y pines a evitar

> **No definir todavía.** La tabla es orientativa para AI-Thinker; debe confirmarse con el modelo real.

| GPIO | Uso en AI-Thinker | ¿Candidato para LED? |
|---|---|---|
| 12 | SD/strapping MTDI (voltaje de flash) | ❌ Evitar |
| 13 | SD (libre si no se usa SD) | ⚠️ Posible, confirmar |
| 14 | SD (libre si no se usa SD) | ⚠️ Posible, confirmar |
| 15 | SD/strapping MTDO | ❌ Evitar |
| 16 | Libre en AI-Thinker (PSRAM en WROVER) | ⚠️ Confirmar |
| 33 | LED rojo integrado | ✅ Si se usa el LED de la placa |
| 2 | SD/strapping | ❌ Evitar |
| 4 | LED flash / SD | ❌ Evitar |
| 0, 5 | Cámara / strapping | ❌ Evitar |
| 18, 19, 21, 36, 39, 34, 35 | Cámara | ❌ Ocupados |

Candidatos preliminares: **13, 14, 16, 33**. La asignación final se documentará aquí y en `firmware/` cuando se confirme la placa.

## 6. Prueba

1. Sin conectar a la ESP32: aplica 3.3 V (fuente de banco o dos pilas AA) con la resistencia en serie y verifica el color y el brillo.
2. Mide la corriente con el multímetro en serie; debe estar entre 3 y 8 mA.
3. Conecta a la placa **solo después** de que la cámara funcione.
4. Prueba de parpadeo con un sketch mínimo (cuando se autorice el flasheo).
5. Documenta con foto el montaje y la posición de ánodo/cátodo.

## 7. Seguridad

- Un LED invertido no enciende, pero no se daña; revísalo antes de soldar.
- Si el LED se calienta o el GPIO se reinicia, desconecta: probablemente falta la resistencia o hay un corto.
- No alimentes la ESP32-CAM desde el GPIO; usa su fuente de 5 V.
- Mantén los cables lejos de la antena Wi-Fi y de la cinta de la cámara.
