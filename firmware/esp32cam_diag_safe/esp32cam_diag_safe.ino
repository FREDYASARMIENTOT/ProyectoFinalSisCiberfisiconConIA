/*
 * ESP32-CAM — Diagnóstico seguro de cámara (solo lectura, sin Wi-Fi).
 *
 * Objetivo:
 *   1. Inicializar la cámara con un mapa de pines CANDIDATO.
 *   2. Leer e imprimir PID/VER/MIDH/MIDL del sensor.
 *   3. Capturar un frame en VGA; si funciona, probar SVGA; si funciona, UXGA.
 *   4. Detenerse en el primer fallo y explicar el error.
 *
 * NO hace:
 *   - Wi-Fi, SD, servos, LEDs, escritura en flash.
 *   - No desactiva brownout ni watchdogs.
 *
 * ADVERTENCIA:
 *   El mapa de pines es una HIPÓTESIS basada en el sketch del docente y en que
 *   el firmware original detectó un OV3660. NO está confirmado que la placa sea
 *   AI-Thinker. Si la inicialización falla, el siguiente paso es identificar la
 *   placa con fotos y confirmar el mapa antes de cambiar pines al azar.
 *
 * Compilar para ESP32 Dev Module (esp32:esp32:esp32) con PSRAM Enabled.
 * NO SUBIR sin autorización expresa y respaldo verificado.
 */

#include "esp_camera.h"
#include "sensor.h"

// ---------------------------------------------------------------------------
// Mapa de pines candidato (AI-Thinker). Cambiar solo con evidencia.
// ---------------------------------------------------------------------------
#define USE_AI_THINKER_CANDIDATE 1

#if USE_AI_THINKER_CANDIDATE
  #define PWDN_GPIO_NUM     32
  #define RESET_GPIO_NUM    -1
  #define XCLK_GPIO_NUM      0
  #define SIOD_GPIO_NUM     26
  #define SIOC_GPIO_NUM     27
  #define Y9_GPIO_NUM       35
  #define Y8_GPIO_NUM       34
  #define Y7_GPIO_NUM       39
  #define Y6_GPIO_NUM       36
  #define Y5_GPIO_NUM       21
  #define Y4_GPIO_NUM       19
  #define Y3_GPIO_NUM       18
  #define Y2_GPIO_NUM        5
  #define VSYNC_GPIO_NUM    25
  #define HREF_GPIO_NUM     23
  #define PCLK_GPIO_NUM     22
#else
  #error "Defina un mapa de pines confirmado antes de compilar."
#endif

// ---------------------------------------------------------------------------
// Configuración de la prueba
// ---------------------------------------------------------------------------
// 0 = solo VGA; 1 = VGA + SVGA; 2 = VGA + SVGA + UXGA.
// Cambiar esta constante para limitar la prueba.
#define TEST_STAGE_MAX 2

#define SERIAL_BAUD 115200
#define STARTUP_DELAY_MS 1500

static const char *sensorName(uint16_t pid) {
    switch (pid) {
        case 0x26:   return "OV2640";
        case 0x3660: return "OV3660";
        case 0x5640: return "OV5640";
        case 0x7725: return "OV7725";
        case 0x0000: return "sin respuesta SCCB";
        default:     return "desconocido";
    }
}

static const char *frameName(framesize_t f) {
    switch (f) {
        case FRAMESIZE_VGA:  return "VGA (640x480)";
        case FRAMESIZE_SVGA: return "SVGA (800x600)";
        case FRAMESIZE_UXGA: return "UXGA (1600x1200)";
        default:             return "otra";
    }
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    delay(STARTUP_DELAY_MS);
    Serial.println();
    Serial.println("=== ESP32-CAM DIAGNOSTICO SEGURO (sin Wi-Fi) ===");
    Serial.println("Mapa de pines: AI-Thinker CANDIDATO (no confirmado).");
    Serial.printf("Chip: %s rev %d\n", ESP.getChipModel(), ESP.getChipRevision());
    Serial.printf("Flash: %u bytes | PSRAM: %d (%u bytes)\n",
                  (unsigned)ESP.getFlashChipSize(), (int)psramFound(),
                  (unsigned)ESP.getPsramSize());
    Serial.printf("Etapa maxima: %d (0=VGA, 1=+SVGA, 2=+UXGA)\n", TEST_STAGE_MAX);

    camera_config_t config = {};
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 12;
    config.fb_count = 1;
    config.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
    config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

    esp_err_t err = esp_camera_init(&config);
    Serial.printf("esp_camera_init -> 0x%x (%s)\n", err, esp_err_to_name(err));

    if (err != ESP_OK) {
        Serial.println("RESULTADO: CAMARA NO INICIALIZADA");
        Serial.println("No se puede leer el PID por este sketch cuando init falla.");
        Serial.println("Revise cinta, alimentacion y mapa de pines antes de reintentar.");
        return;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s == nullptr) {
        Serial.println("RESULTADO: sensor NULL tras init");
        return;
    }

    Serial.printf("Sensor: PID=0x%02X VER=0x%02X MIDH=0x%02X MIDL=0x%02X (%s)\n",
                  s->id.PID, s->id.VER, s->id.MIDH, s->id.MIDL, sensorName(s->id.PID));

    framesize_t stages[3] = { FRAMESIZE_VGA, FRAMESIZE_SVGA, FRAMESIZE_UXGA };
    int last = TEST_STAGE_MAX;
    if (last > 2) { last = 2; }

    for (int i = 0; i <= last; i++) {
        if (i > 0) {
            int rc = s->set_framesize(s, stages[i]);
            Serial.printf("set_framesize(%s) -> %d\n", frameName(stages[i]), rc);
            if (rc != 0) {
                Serial.println("RESULTADO: FALLO al cambiar resolucion; se detiene la escalada.");
                return;
            }
        }

        Serial.printf("Capturando un frame en %s...\n", frameName(stages[i]));
        camera_fb_t *fb = esp_camera_fb_get();
        if (fb == nullptr) {
            Serial.println("RESULTADO: FRAME FAIL (init OK, captura fallida).");
            return;
        }
        Serial.printf("RESULTADO: FRAME OK en %s: %u bytes, %dx%d, formato %d\n",
                      frameName(stages[i]), (unsigned)fb->len, fb->width, fb->height,
                      (int)fb->format);
        esp_camera_fb_return(fb);
        delay(300);
    }

    Serial.println("RESULTADO: todas las etapas probadas OK.");
}

void loop() {
    delay(5000);
}
