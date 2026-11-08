/*
 * ESP32-CAM — Prueba mínima VGA (640x480), un solo frame.
 *
 * ESTADO: PLANTILLA. NO COMPILAR NI CARGAR HASTA CONFIRMAR EL PINOUT.
 *
 * Este sketch solo hace:
 *   1. init de cámara
 *   2. PID/VER/MIDH/MIDL si init OK
 *   3. VGA 640x480
 *   4. un frame JPEG
 *   5. envía el JPEG por Serial con el protocolo:
 *        JPEG_BEGIN <bytes>\n
 *        <bytes binarios>
 *        \nJPEG_END\n
 *
 * No usa Wi-Fi, Bluetooth, SD, servo, LEDs ni reconocimiento facial.
 * No desactiva brownout.
 *
 * Para compilar:
 *   - Confirmar el pinout real de la placa con fotos.
 *   - Completar los #define de pines.
 *   - Cambiar PIN_MAP_CONFIRMED a 1.
 *   - Compilar con ESP32 Dev Module, PSRAM Enabled, Huge APP.
 */

#include "esp_camera.h"
#include "sensor.h"

// ---------------------------------------------------------------------------
// BLOQUEO DE SEGURIDAD: no compilar con un pinout no confirmado.
// ---------------------------------------------------------------------------
#define PIN_MAP_CONFIRMED 0

#if PIN_MAP_CONFIRMED
  // COMPLETAR SOLO CON EL PINOUT CONFIRMADO.
  // Los valores de abajo son un ejemplo de AI-Thinker, NO una confirmación.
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
  #error "Pinout no confirmado. Complete el mapa y cambie PIN_MAP_CONFIRMED a 1."
#endif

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

void setup() {
    Serial.begin(SERIAL_BAUD);
    delay(STARTUP_DELAY_MS);
    Serial.println();
    Serial.println("=== ESP32-CAM VGA MIN (sin Wi-Fi) ===");
    Serial.printf("Chip: %s rev %d\n", ESP.getChipModel(), ESP.getChipRevision());
    Serial.printf("Flash: %u bytes | PSRAM: %d (%u bytes)\n",
                  (unsigned)ESP.getFlashChipSize(), (int)psramFound(),
                  (unsigned)ESP.getPsramSize());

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
    Serial.printf("esp_camera_init(VGA) -> 0x%x (%s)\n", err, esp_err_to_name(err));
    if (err != ESP_OK) {
        Serial.println("RESULTADO: CAMARA NO INICIALIZADA");
        Serial.println("No se puede leer el PID por este sketch cuando init falla.");
        return;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s == nullptr) {
        Serial.println("RESULTADO: sensor NULL tras init");
        return;
    }
    Serial.printf("Sensor: PID=0x%02X VER=0x%02X MIDH=0x%02X MIDL=0x%02X (%s)\n",
                  s->id.PID, s->id.VER, s->id.MIDH, s->id.MIDL, sensorName(s->id.PID));

    camera_fb_t *fb = esp_camera_fb_get();
    if (fb == nullptr) {
        Serial.println("RESULTADO: FRAME VGA FAIL");
        return;
    }

    Serial.printf("FRAME VGA: %u bytes, %dx%d, formato %d\n",
                  (unsigned)fb->len, fb->width, fb->height, (int)fb->format);

    if (fb->format != PIXFORMAT_JPEG) {
        Serial.println("ADVERTENCIA: el frame no es JPEG.");
    }

    Serial.printf("JPEG_BEGIN %u\n", (unsigned)fb->len);
    Serial.write(fb->buf, fb->len);
    Serial.println();
    Serial.println("JPEG_END");

    esp_camera_fb_return(fb);
    Serial.println("RESULTADO: FRAME VGA ENVIADO");
}

void loop() {
    delay(5000);
}
