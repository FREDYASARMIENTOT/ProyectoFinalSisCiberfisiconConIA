/*
 * ESP32-CAM — Servidor HTTP con stream MJPEG y control (SDD-WEB-01, Fase Wi-Fi).
 *
 * Reutiliza EXACTAMENTE la inicializacion de camara ya validada en
 * firmware/esp32cam_capture_recovery:
 *   - pulso de PWDN para reiniciar el sensor;
 *   - 9 pulsos de SCL + STOP para liberar el bus SCCB.
 * Esa recuperacion fue la que resolvio los fallos 0x20002 con el OV3660.
 *
 * Endpoints (compatibles con el material del docente):
 *   GET /mjpeg          multipart/x-mixed-replace (stream continuo)
 *   GET /stream         alias de /mjpeg
 *   GET /capture        un JPEG
 *   GET /health         200 OK texto
 *   GET /api/status     JSON (device_id, wifi, camara, heap)
 *   GET /api/control    JSON; requiere X-Device-Token
 *   GET /control?status=0|1   LED (compatible docente, sin token)
 *
 * El LED es el flash GPIO4 (activo en LOW en la mayoria de AI-Thinker).
 * Sin servo en v1.
 *
 * REQUIERE: config/secrets.h con WIFI_SSID y WIFI_PASSWORD.
 */

#include "esp_camera.h"
#include "sensor.h"
#include "esp_http_server.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include <WiFi.h>

// --- Secretos (no versionado) --------------------------------------------
#if __has_include("secrets.h")
  #include "secrets.h"
#elif __has_include("../../config/secrets.h")
  #include "../../config/secrets.h"
#else
  #error "Falta config/secrets.h. Copia config/secrets.example.h y rellena tus credenciales."
#endif

#ifndef DEVICE_ID
  #define DEVICE_ID "esp32cam"
#endif
#ifndef DEVICE_TOKEN
  #define DEVICE_TOKEN ""
#endif

// --- Pinout validado de la placa -----------------------------------------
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

#define LED_GPIO_NUM       4
#define SERIAL_BAUD   115200
#define WARMUP_FRAMES      4
#define FW_VERSION   "2.0.0-wifi"
#define BOUNDARY     "frame"

static sensor_t *g_sensor = nullptr;
static bool g_led = false;
static unsigned long g_boot_ms = 0;
static uint32_t g_frames_served = 0;

// --- Recuperacion de camara (identica al firmware validado) --------------
static void cameraPowerCycle() {
    pinMode(PWDN_GPIO_NUM, OUTPUT);
    digitalWrite(PWDN_GPIO_NUM, HIGH);
    delay(20);
    digitalWrite(PWDN_GPIO_NUM, LOW);
    delay(200);
}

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

static bool initCamera() {
    cameraPowerCycle();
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
    // Con Wi-Fi conviene 2 framebuffers para no bloquear el stream.
    config.fb_count = psramFound() ? 2 : 1;
    config.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
    config.grab_mode = CAMERA_GRAB_LATEST;

    esp_err_t err = esp_camera_init(&config);
    Serial.printf("esp_camera_init(VGA) -> 0x%x (%s)\n", err, esp_err_to_name(err));
    if (err != ESP_OK) return false;
    g_sensor = esp_camera_sensor_get();
    if (!g_sensor) return false;
    Serial.printf("Sensor: PID=0x%02X VER=0x%02X\n", g_sensor->id.PID, g_sensor->id.VER);
    return true;
}

static void warmup() {
    for (int i = 0; i < WARMUP_FRAMES; i++) {
        camera_fb_t *w = esp_camera_fb_get();
        if (w) esp_camera_fb_return(w);
        delay(40);
    }
}

// --- Handlers HTTP -------------------------------------------------------
static esp_err_t streamHandler(httpd_req_t *req) {
    static const char *hdr = "HTTP/1.1 200 OK\r\n"
                             "Content-Type: multipart/x-mixed-replace; boundary=" BOUNDARY "\r\n"
                             "Cache-Control: no-store\r\n"
                             "Connection: close\r\n\r\n";
    esp_err_t res = httpd_resp_send_chunk(req, hdr, strlen(hdr));
    if (res != ESP_OK) return res;

    char part[96];
    while (true) {
        camera_fb_t *fb = esp_camera_fb_get();
        if (!fb) {
            Serial.println("stream: fb_get fallo");
            vTaskDelay(pdMS_TO_TICKS(50));
            continue;
        }
        size_t hl = snprintf(part, sizeof(part),
                             "--" BOUNDARY "\r\nContent-Type: image/jpeg\r\n"
                             "Content-Length: %u\r\n\r\n", (unsigned)fb->len);
        res = httpd_resp_send_chunk(req, part, hl);
        if (res == ESP_OK) res = httpd_resp_send_chunk(req, (const char *)fb->buf, fb->len);
        if (res == ESP_OK) res = httpd_resp_send_chunk(req, "\r\n", 2);
        esp_camera_fb_return(fb);
        g_frames_served++;
        if (res != ESP_OK) break;   // cliente desconectado
        // ~20 fps como maximo para no saturar el Wi-Fi.
        vTaskDelay(pdMS_TO_TICKS(45));
    }
    return ESP_OK;
}

static esp_err_t captureHandler(httpd_req_t *req) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
        httpd_resp_send_500(req);
        return ESP_FAIL;
    }
    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
    return res;
}

static esp_err_t healthHandler(httpd_req_t *req) {
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_send(req, "OK", 2);
}

static esp_err_t statusHandler(httpd_req_t *req) {
    char json[512];
    wifi_ap_record_t ap{};
    int rssi = 0;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) rssi = ap.rssi;

    snprintf(json, sizeof(json),
        "{\"device_id\":\"%s\",\"firmware\":\"%s\",\"uptime_ms\":%lu,"
        "\"wifi\":{\"rssi\":%d,\"ip\":\"%s\",\"ssid\":\"%s\"},"
        "\"camera\":{\"initialized\":%s,\"sensor_pid\":%u,\"resolution\":\"640x480\"},"
        "\"led\":%s,\"servo\":null,\"heap_free\":%u,\"frames_served\":%lu}",
        DEVICE_ID, FW_VERSION, (unsigned long)(millis() - g_boot_ms),
        rssi, WiFi.localIP().toString().c_str(), WiFi.SSID().c_str(),
        g_sensor ? "true" : "false",
        g_sensor ? (unsigned)g_sensor->id.PID : 0u,
        g_led ? "true" : "false",
        (unsigned)ESP.getFreeHeap(), (unsigned long)g_frames_served);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, json, strlen(json));
}

// Control compatible con el docente: /control?status=0|1 (sin token).
static esp_err_t controlCompatHandler(httpd_req_t *req) {
    char query[64];
    char value[16] = {0};
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK) {
        if (httpd_query_key_value(query, "status", value, sizeof(value)) == ESP_OK) {
            g_led = (atoi(value) != 0);
            digitalWrite(LED_GPIO_NUM, g_led ? LOW : HIGH);
        }
    }
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_send(req, "OK", 2);
}

// Control extendido JSON: requiere X-Device-Token.
static esp_err_t controlApiHandler(httpd_req_t *req) {
    char token[96] = {0};
    if (httpd_req_get_hdr_value_str(req, "X-Device-Token", token, sizeof(token)) != ESP_OK ||
        strcmp(token, DEVICE_TOKEN) != 0) {
        httpd_resp_set_status(req, "401 Unauthorized");
        httpd_resp_send(req, "{\"error\":\"token invalido\"}", HTTPD_RESP_USE_STRLEN);
        return ESP_FAIL;
    }
    char query[64];
    char value[16] = {0};
    bool applied = false;
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK) {
        if (httpd_query_key_value(query, "led", value, sizeof(value)) == ESP_OK) {
            g_led = (atoi(value) != 0);
            digitalWrite(LED_GPIO_NUM, g_led ? LOW : HIGH);
            applied = true;
        }
        // 'angle' se acepta y se ignora (sin servo en v1).
    }
    char json[192];
    snprintf(json, sizeof(json),
        "{\"accepted\":true,\"applied\":{\"led\":%s},\"device_id\":\"%s\",\"ts\":%lu}",
        g_led ? "true" : "false", DEVICE_ID, (unsigned long)(millis() / 1000));
    httpd_resp_set_type(req, "application/json");
    (void)applied;
    return httpd_resp_send(req, json, strlen(json));
}

static void startServer() {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = 80;
    config.ctrl_port = 32768;
    config.max_open_sockets = 4;
    config.lru_purge_enable = true;

    httpd_handle_t server = nullptr;
    if (httpd_start(&server, &config) != ESP_OK) {
        Serial.println("ERROR: httpd_start fallo");
        return;
    }
    httpd_uri_t routes[] = {
        {"/",         HTTP_GET, [](httpd_req_t *r) {
            httpd_resp_set_type(r, "text/plain");
            return httpd_resp_send(r, "ESP32-CAM OK. Usa /mjpeg /capture /api/status", HTTPD_RESP_USE_STRLEN);
        }, nullptr},
        {"/mjpeg",    HTTP_GET, streamHandler,        nullptr},
        {"/stream",   HTTP_GET, streamHandler,        nullptr},
        {"/capture",  HTTP_GET, captureHandler,       nullptr},
        {"/health",   HTTP_GET, healthHandler,        nullptr},
        {"/api/status",  HTTP_GET, statusHandler,        nullptr},
        {"/api/control", HTTP_GET, controlApiHandler,    nullptr},
        {"/control",  HTTP_GET, controlCompatHandler, nullptr},
    };
    for (auto &r : routes) httpd_register_uri_handler(server, &r);
    Serial.println("Servidor HTTP en puerto 80");
}

static void connectWifi() {
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);           // menos latencia en el stream
    WiFi.setHostname(DEVICE_ID);

    IPAddress ip, gw, sn;
    if (strlen(STATIC_IP) > 0 && ip.fromString(STATIC_IP)) {
        gw.fromString(STATIC_GATEWAY);
        sn.fromString(STATIC_SUBNET);
        WiFi.config(ip, gw, sn);
        Serial.printf("IP fija solicitada: %s\n", STATIC_IP);
    }

    Serial.printf("Conectando a Wi-Fi '%s' ...\n", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < 30000) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();
    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("Wi-Fi OK. IP: %s  RSSI: %d dBm\n",
                      WiFi.localIP().toString().c_str(), WiFi.RSSI());
        Serial.printf("Stream:  http://%s/mjpeg\n", WiFi.localIP().toString().c_str());
        Serial.printf("Estado:  http://%s/api/status\n", WiFi.localIP().toString().c_str());
    } else {
        Serial.println("ERROR: no se pudo conectar al Wi-Fi (revisa SSID/contrasena; debe ser 2.4 GHz)");
    }
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    Serial.setTimeout(100);
    delay(600);
    Serial.println();
    Serial.println("=== ESP32-CAM WIFI STREAM (VGA) ===");
    Serial.printf("Chip: %s rev %d\n", ESP.getChipModel(), ESP.getChipRevision());
    Serial.printf("Flash: %u | PSRAM: %d (%u)\n", (unsigned)ESP.getFlashChipSize(),
                  (int)psramFound(), (unsigned)ESP.getPsramSize());
    g_boot_ms = millis();

    pinMode(LED_GPIO_NUM, OUTPUT);
    digitalWrite(LED_GPIO_NUM, HIGH);   // LED apagado (activo en LOW)

    if (!initCamera()) {
        Serial.println("CAMARA NO INICIALIZADA");
    }
    warmup();

    connectWifi();
    startServer();
    Serial.println("READY");
}

void loop() {
    // Si se cae el Wi-Fi, reintentar sin bloquear el servidor.
    static unsigned long last_check = 0;
    if (millis() - last_check > 10000) {
        last_check = millis();
        if (WiFi.status() != WL_CONNECTED) {
            Serial.println("Wi-Fi caido; reconectando...");
            WiFi.disconnect();
            WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
        }
    }
    delay(100);
}