/*
 * Diagnóstico de memoria, PSRAM y framebuffer — NO CARGAR sin autorización.
 *
 * Responde una sola pregunta: ¿el JPEG ya está corrupto DENTRO de la ESP32,
 * antes de transmitirlo por UART?
 *
 * No transmite bytes JPEG ni usa Wi-Fi. Solo líneas de texto cortas.
 * Misma cámara, pines, XCLK 20 MHz, VGA, JPEG, PSRAM y fb_count=1 que el
 * firmware de recuperación instalado. No toca bootloader ni particiones.
 */

#include "esp_camera.h"
#include "esp_heap_caps.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define PWDN_GPIO_NUM 32
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM 0
#define SIOD_GPIO_NUM 26
#define SIOC_GPIO_NUM 27
#define Y9_GPIO_NUM 35
#define Y8_GPIO_NUM 34
#define Y7_GPIO_NUM 39
#define Y6_GPIO_NUM 36
#define Y5_GPIO_NUM 21
#define Y4_GPIO_NUM 19
#define Y3_GPIO_NUM 18
#define Y2_GPIO_NUM 5
#define VSYNC_GPIO_NUM 25
#define HREF_GPIO_NUM 23
#define PCLK_GPIO_NUM 22

#define DIAG_CYCLES 10
#define CYCLE_DELAY_MS 800

static uint32_t heap_free_prev = 0;
static uint32_t psram_free_prev = 0;

static void print_heap(const char *tag) {
    uint32_t heap_free = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_8BIT);
    uint32_t heap_largest = (uint32_t)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT);
    uint32_t heap_min = (uint32_t)heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT);
    uint32_t psram_free = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    uint32_t psram_largest = (uint32_t)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM);
    uint32_t psram_min = (uint32_t)heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM);
    uint32_t stack_free = (uint32_t)uxTaskGetStackHighWaterMark(NULL);

    Serial.printf("%s HEAP_FREE=%u HEAP_LARGEST=%u HEAP_MIN=%u "
                  "PSRAM_FREE=%u PSRAM_LARGEST=%u PSRAM_MIN=%u STACK_FREE=%u\n",
                  tag, heap_free, heap_largest, heap_min,
                  psram_free, psram_largest, psram_min, stack_free);
}

/* Comprueba marcadores JPEG sin copiar el buffer. */
static bool jpeg_soi(const camera_fb_t *fb) {
    return fb->len >= 2 && fb->buf[0] == 0xFF && fb->buf[1] == 0xD8;
}

static bool jpeg_eoi(const camera_fb_t *fb) {
    return fb->len >= 2 && fb->buf[fb->len - 2] == 0xFF && fb->buf[fb->len - 1] == 0xD9;
}

void setup() {
    Serial.begin(115200);
    delay(1200);
    Serial.println();
    Serial.println("MEM_DIAG_START");
    Serial.printf("CHIP=%s REV=%d FLASH=%u PSRAM_FOUND=%d PSRAM_SIZE=%u\n",
                  ESP.getChipModel(), ESP.getChipRevision(),
                  (unsigned)ESP.getFlashChipSize(),
                  (int)psramFound(), (unsigned)ESP.getPsramSize());
    print_heap("BOOT");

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
    Serial.printf("CAMERA_INIT=0x%x (%s)\n", err, esp_err_to_name(err));
    if (err != ESP_OK) {
        Serial.println("CAMARA_NO_INICIALIZADA");
        Serial.println("MEM_DIAG_END");
        return;
    }
    sensor_t *s = esp_camera_sensor_get();
    Serial.printf("SENSOR_PID=0x%02X\n", s ? s->id.PID : 0);
    print_heap("INIT");

    int ok_frames = 0;
    int bad_frames = 0;

    for (int i = 1; i <= DIAG_CYCLES; i++) {
        Serial.printf("CYCLE=%d\n", i);

        print_heap("BEFORE_GET");
        heap_free_prev = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_8BIT);
        psram_free_prev = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_SPIRAM);

        camera_fb_t *fb = esp_camera_fb_get();
        if (!fb) {
            Serial.printf("FB_GET=NULL\n");
            print_heap("AFTER_GET_NULL");
            bad_frames++;
            delay(CYCLE_DELAY_MS);
            continue;
        }
        Serial.printf("FB_GET=OK\n");
        print_heap("AFTER_GET");

        bool soi = jpeg_soi(fb);
        bool eoi = jpeg_eoi(fb);
        bool dims_ok = (fb->width == 640 && fb->height == 480);

        Serial.printf("FB_LEN=%u W=%u H=%u FMT=%d\n",
                      (unsigned)fb->len, (unsigned)fb->width,
                      (unsigned)fb->height, (int)fb->format);
        Serial.printf("JPEG_SOI=%s JPEG_EOI=%s DIMS_640x480=%s\n",
                      soi ? "PASS" : "FAIL", eoi ? "PASS" : "FAIL",
                      dims_ok ? "PASS" : "FAIL");
        Serial.printf("FB_FIRST=%02X%02X FB_LAST=%02X%02X\n",
                      fb->len >= 2 ? fb->buf[0] : 0,
                      fb->len >= 2 ? fb->buf[1] : 0,
                      fb->len >= 2 ? fb->buf[fb->len - 2] : 0,
                      fb->len >= 2 ? fb->buf[fb->len - 1] : 0);

        if (soi && eoi && dims_ok && fb->len > 0) {
            ok_frames++;
            Serial.println("FB_VALID=YES");
        } else {
            bad_frames++;
            Serial.println("FB_VALID=NO");
        }

        esp_camera_fb_return(fb);
        Serial.println("FB_RETURN=CALLED");
        print_heap("AFTER_RETURN");

        uint32_t heap_now = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_8BIT);
        uint32_t psram_now = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
        Serial.printf("DELTA_HEAP_VS_BEFORE=%d DELTA_PSRAM_VS_BEFORE=%d\n",
                      (int)heap_now - (int)heap_free_prev,
                      (int)psram_now - (int)psram_free_prev);

        delay(CYCLE_DELAY_MS);
    }

    Serial.printf("SUMMARY OK_FRAMES=%d BAD_FRAMES=%d\n", ok_frames, bad_frames);
    print_heap("FINAL");
    Serial.println("MEM_DIAG_END");
}

void loop() {
    delay(1000);
}