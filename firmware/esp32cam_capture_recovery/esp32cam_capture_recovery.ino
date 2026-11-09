/*
 * ESP32-CAM — Captura VGA con recuperacion de bus SCCB.
 *
 * Correccion de software (un solo cambio de hipotesis):
 *   - pulso de PWDN para reiniciar el sensor;
 *   - 9 pulsos de SCL + STOP para liberar SDA/SCL antes de esp_camera_init.
 * No cambia pines, XCLK, resolucion, alimentacion ni cableado.
 *
 * Protocolo igual al firmware de captura:
 *   Host -> ESP32:  P\n  (preview)   C\n (captura)   S\n (estado)
 *   ESP32 -> Host:  JPEG_BEGIN <bytes>\n + <bytes> + \nJPEG_END\n
 *
 * COMPILADO PERO NO FLASHEADO: requiere autorizacion explicita.
 */

#include "esp_camera.h"
#include "sensor.h"

#define PIN_MAP_CONFIRMED 1

#if PIN_MAP_CONFIRMED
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
  #error "Pinout no confirmado."
#endif

#define SERIAL_BAUD 115200
#define WARMUP_FRAMES 4

static sensor_t *g_sensor = nullptr;

// Pulso de PWDN: deja el sensor en un estado conocido antes de SCCB.
static void cameraPowerCycle() {
    pinMode(PWDN_GPIO_NUM, OUTPUT);
    digitalWrite(PWDN_GPIO_NUM, HIGH);
    delay(20);
    digitalWrite(PWDN_GPIO_NUM, LOW);
    delay(200);
}

// Recuperacion I2C: 9 pulsos de SCL y STOP, con lineas open-drain.
// No cambia la configuracion de pines usada luego por esp_camera_init.
static void sccbBusRecovery() {
    pinMode(SIOD_GPIO_NUM, INPUT_PULLUP);
    pinMode(SIOC_GPIO_NUM, INPUT_PULLUP);
    delay(2);
    for (int i = 0; i < 9; i++) {
        pinMode(SIOC_GPIO_NUM, OUTPUT_OPEN_DRAIN);
        digitalWrite(SIOC_GPIO_NUM, LOW);
        delayMicroseconds(5);
        digitalWrite(SIOC_GPIO_NUM, HIGH);
        delayMicroseconds(5);
    }
    // STOP: SDA sube con SCL alto.
    pinMode(SIOD_GPIO_NUM, OUTPUT_OPEN_DRAIN);
    digitalWrite(SIOD_GPIO_NUM, LOW);
    delayMicroseconds(5);
    digitalWrite(SIOC_GPIO_NUM, HIGH);
    delayMicroseconds(5);
    digitalWrite(SIOD_GPIO_NUM, HIGH);
    delayMicroseconds(5);
    pinMode(SIOD_GPIO_NUM, INPUT_PULLUP);
    pinMode(SIOC_GPIO_NUM, INPUT_PULLUP);
    delay(2);
}

static void sendFrame() {
    if (g_sensor == nullptr) {
        Serial.println("CAMARA NO INICIALIZADA");
        return;
    }
    // Descartar frames iniciales para que la exposicion se estabilice.
    for (int i = 0; i < WARMUP_FRAMES; i++) {
        camera_fb_t *w = esp_camera_fb_get();
        if (w) esp_camera_fb_return(w);
        delay(40);
    }

    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
        Serial.println("FRAME FAIL");
        return;
    }
    Serial.printf("FRAME %u %dx%d fmt=%d\n", (unsigned)fb->len, fb->width, fb->height, (int)fb->format);
    Serial.printf("JPEG_BEGIN %u\n", (unsigned)fb->len);
    Serial.write(fb->buf, fb->len);
    Serial.println();
    Serial.println("JPEG_END");
    esp_camera_fb_return(fb);
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    Serial.setTimeout(100);
    delay(1200);
    Serial.println();
    Serial.println("=== ESP32-CAM CAPTURE RECOVERY (VGA) ===");
    Serial.printf("Chip: %s rev %d\n", ESP.getChipModel(), ESP.getChipRevision());
    Serial.printf("Flash: %u | PSRAM: %d (%u)\n", (unsigned)ESP.getFlashChipSize(),
                  (int)psramFound(), (unsigned)ESP.getPsramSize());

    Serial.println("SCCB: power-cycle del sensor");
    cameraPowerCycle();
    Serial.println("SCCB: recuperacion de bus (9 SCL + STOP)");
    sccbBusRecovery();
    delay(100);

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
    g_sensor = esp_camera_sensor_get();
    if (g_sensor == nullptr) {
        Serial.println("SENSOR NULL");
        return;
    }
    Serial.printf("Sensor: PID=0x%02X VER=0x%02X\n", g_sensor->id.PID, g_sensor->id.VER);
    Serial.println("READY");
}

void loop() {
    if (!Serial.available()) {
        delay(20);
        return;
    }
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();
    if (cmd == "P" || cmd == "C") {
        sendFrame();
    } else if (cmd == "S") {
        Serial.printf("STATUS PID=0x%02X READY=1\n", g_sensor ? g_sensor->id.PID : 0);
    } else if (cmd.length() > 0) {
        Serial.println("CMD? P|C|S");
    }
    delay(30);
}
