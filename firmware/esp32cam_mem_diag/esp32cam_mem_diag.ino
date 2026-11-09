/*
 * Diagnóstico de memoria/PSRAM/framebuffer — NO CARGAR sin autorización.
 *
 * No transmite JPEG ni usa Wi-Fi. Solo imprime métricas de heap/PSRAM y
 * valida el framebuffer antes de devolverlo. Misma cámara/pines/VGA que el
 * firmware de recuperación.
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

static void print_heap(const char *tag) {
    Serial.printf(
        "%s HEAP free=%u largest=%u min=%u PSRAM_FREE=%u PSRAM_LARGEST=%u PSRAM_MIN=%u STACK=%u\n",
        tag,
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_8BIT),
        (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT),
        (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT),
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
        (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM),
        (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM),
        (unsigned)uxTaskGetStackHighWaterMark(NULL));
}

void setup() {
    Serial.begin(115200);
    delay(1200);
    Serial.println();
    Serial.println("=== ESP32-CAM MEM DIAG (NO CAPTURA) ===");
    Serial.printf("Chip: %s rev %d | Flash: %u | PSRAM: %d (%u)\n",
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
    Serial.printf("esp_camera_init(VGA) -> 0x%x (%s)\n", err, esp_err_to_name(err));
    if (err != ESP_OK) {
        Serial.println("CAMARA NO INICIALIZADA");
        return;
    }
    sensor_t *s = esp_camera_sensor_get();
    Serial.printf("Sensor: PID=0x%02X\n", s ? s->id.PID : 0);
    print_heap("INIT");

    for (int i = 1; i <= 10; i++) {
        print_heap("BEFORE");
        camera_fb_t *fb = esp_camera_fb_get();
        if (!fb) {
            Serial.printf("FRAME %d FB_NULL\n", i);
            print_heap("AFTER_NULL");
            delay(1000);
            continue;
        }
        Serial.printf("FRAME %d len=%u w=%u h=%u fmt=%d first=%02X%02X last=%02X%02X\n",
                      i, (unsigned)fb->len, fb->width, fb->height, (int)fb->format,
                      fb->len >= 2 ? fb->buf[0] : 0, fb->len >= 2 ? fb->buf[1] : 0,
                      fb->len >= 2 ? fb->buf[fb->len - 2] : 0,
                      fb->len >= 2 ? fb->buf[fb->len - 1] : 0);
        esp_camera_fb_return(fb);
        print_heap("AFTER");
        delay(1000);
    }
    Serial.println("MEM_DIAG_END");
}

void loop() {
    delay(1000);
}
