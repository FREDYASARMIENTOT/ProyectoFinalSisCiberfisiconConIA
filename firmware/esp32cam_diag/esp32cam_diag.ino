/*
 * Diagnóstico de cámara ESP32-CAM — SOLO LECTURA.
 *
 * Objetivo:
 *   1. Inicializar la cámara con el mapa de pines candidato (AI-Thinker).
 *   2. Imprimir el PID/VER del sensor para identificar el modelo real.
 *   3. Capturar un frame de prueba (QVGA) y reportar tamaño.
 *   4. No conecta Wi-Fi, no escribe en flash ni en SD.
 *
 * Este sketch NO se ha flasheado. Requiere autorización expresa y respaldo verificado.
 * Si la placa no es AI-Thinker, el mapa de pines debe cambiarse antes de usarlo.
 */

#include "esp_camera.h"
#include "sensor.h"

// Mapa candidato AI-Thinker (NO confirmado para esta placa)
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

static const char *sensorName(uint16_t pid) {
    switch (pid) {
        case 0x26: return "OV2640";
        case 0x3660: return "OV3660";
        case 0x5640: return "OV5640";
        case 0x7725: return "OV7725";
        case 0x0: return "sin respuesta SCCB";
        default: return "desconocido";
    }
}

void setup() {
    Serial.begin(115200);
    delay(1500);
    Serial.println();
    Serial.println("=== DIAGNOSTICO ESP32-CAM (solo lectura) ===");
    Serial.printf("Chip: %s rev %d\n", ESP.getChipModel(), ESP.getChipRevision());
    Serial.printf("Flash: %u bytes\n", (unsigned)ESP.getFlashChipSize());
    Serial.printf("PSRAM found: %d, size: %u bytes\n", (int)psramFound(), (unsigned)ESP.getPsramSize());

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
    config.frame_size = FRAMESIZE_QVGA;   // 320x240, bajo consumo de memoria
    config.jpeg_quality = 12;
    config.fb_count = 1;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

    esp_err_t err = esp_camera_init(&config);
    Serial.printf("esp_camera_init -> 0x%x (%s)\n", err, esp_err_to_name(err));

    if (err != ESP_OK) {
        Serial.println("RESULTADO: CAMARA NO INICIALIZADA");
        Serial.println("Posibles causas: cinta FFC, sensor no soportado, pines incorrectos o alimentacion.");
        return;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s == nullptr) {
        Serial.println("RESULTADO: sensor NULL tras init");
        return;
    }

    Serial.printf("Sensor: PID=0x%02X VER=0x%02X MIDH=0x%02X MIDL=0x%02X (%s)\n",
                  s->id.PID, s->id.VER, s->id.MIDH, s->id.MIDL, sensorName(s->id.PID));
    Serial.printf("Framesize actual: %d\n", s->status.framesize);

    camera_fb_t *fb = esp_camera_fb_get();
    if (fb != nullptr) {
        Serial.printf("RESULTADO: FRAME OK (%u bytes, %dx%d)\n", (unsigned)fb->len, fb->width, fb->height);
        esp_camera_fb_return(fb);
    } else {
        Serial.println("RESULTADO: FRAME FAIL (init OK, captura fallida)");
    }
}

void loop() {
    delay(5000);
}
