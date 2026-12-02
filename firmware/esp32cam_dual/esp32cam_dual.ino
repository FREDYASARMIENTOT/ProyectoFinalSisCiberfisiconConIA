/*
 * ESP32-CAM — Firmware DUAL: USB serie (P/C) + Wi-Fi HTTP (MJPEG).
 * ================================================================
 * SDD-P3-WIFI-01 · FASE 4: un UNICO propietario del sensor y del framebuffer.
 *
 * PROBLEMA QUE RESUELVE
 * ---------------------
 * El firmware Wi-Fi puro perdia el protocolo serie P/C: al flashearlo se
 * perdia la inferencia por USB y, si el Wi-Fi fallaba, no quedaba ninguna
 * fuente. Este sketch mantiene AMBAS interfaces sobre un solo gestor de
 * camara, para que la regla "USB primero" se aplique en la webapp sin
 * conflicto de recursos.
 *
 * ARQUITECTURA (requisito de FASE 4)
 * ----------------------------------
 *   - g_fbMutex protege TODA llamada a esp_camera_fb_get()/fb_return().
 *   - Nadie mas llama a la API de camara: solo acquireFrame()/releaseFrame().
 *   - El handler HTTP y el bucle serie compiten por el mismo mutex, con
 *     timeout corto: si uno esta capturando, el otro espera o se salta el
 *     turno (nunca hay doble get ni doble return).
 *   - Un solo frame en vuelo a la vez => sin bloqueos del sensor ni reinicios.
 *
 * COMPATIBILIDAD
 * --------------
 *   USB  : cmd P (preview) / C (captura) / S (estado) -> JPEG_BEGIN/END
 *   Wi-Fi: /mjpeg /stream /capture /health /api/status /api/control /control
 *   El protocolo serie es IDENTICO al de esp32cam_capture_recovery, asi que
 *   src/captura_facial.py y src/demo_inferencia.py siguen funcionando.
 *
 * Requiere config/secrets.h (no versionado).
 */

#include "esp_camera.h"
#include "sensor.h"
#include "esp_http_server.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/semphr.h"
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

// --- Pinout validado (no se cambia: la camara ya funciona) ---------------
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
#define FW_VERSION   "3.0.0-dual"
#define BOUNDARY     "frame"

// Timeout para tomar el mutex de camara. Corto a proposito: si la otra
// interfaz esta capturando, preferimos saltarnos el turno antes que bloquear.
#define FB_MUTEX_TIMEOUT_MS 1500

// SDD-LED-03: limite de reintentos del servidor HTTP. Sin esto, un fallo de
// httpd_start() inundaba la CPU y provocaba reinicios (que encienden el
// flash GPIO4). Con el limite, la placa queda estable aunque no haya HTTP.
#define HTTP_MAX_RETRIES 4

static sensor_t *g_sensor = nullptr;
static SemaphoreHandle_t g_fbMutex = nullptr;
static bool g_led = false;
static unsigned long g_boot_ms = 0;
static uint32_t g_frames_served = 0;   // frames entregados por HTTP
static uint32_t g_serial_frames = 0;   // frames entregados por serie
static uint32_t g_fb_busy_skips = 0;   // veces que se cedio el turno

// =========================================================================
//  GESTOR UNICO DE CAMARA
// =========================================================================

// Toma el mutex. Devuelve false si la otra interfaz lo tiene ocupado.
static bool fbLock(uint32_t timeout_ms = FB_MUTEX_TIMEOUT_MS) {
    if (g_fbMutex == nullptr) return false;
    if (xSemaphoreTake(g_fbMutex, pdMS_TO_TICKS(timeout_ms)) == pdTRUE) return true;
    g_fb_busy_skips++;
    return false;
}

static void fbUnlock() {
    if (g_fbMutex != nullptr) xSemaphoreGive(g_fbMutex);
}

// UNICO punto de acceso al framebuffer, compartido por serie y HTTP.
// El llamador DEBE liberar con releaseFrame().
static camera_fb_t *acquireFrame(uint32_t timeout_ms = FB_MUTEX_TIMEOUT_MS) {
    if (g_sensor == nullptr) return nullptr;
    if (!fbLock(timeout_ms)) return nullptr;
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb == nullptr) {
        fbUnlock();       // no dejamos el mutex tomado si no hubo frame
        return nullptr;
    }
    return fb;
}

static void releaseFrame(camera_fb_t *fb) {
    if (fb != nullptr) esp_camera_fb_return(fb);
    fbUnlock();
}

// =========================================================================
//  CAMARA: inicializacion (identica al firmware validado)
// =========================================================================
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
    config.frame_size = FRAMESIZE_VGA;      // VGA validado; no se cambia
    config.jpeg_quality = 12;

    // ---------------------------------------------------------------------
    //  FRAMEBUFFER — CORRECCION 2026-11-14 (SDD-P4 Fase 5)
    // ---------------------------------------------------------------------
    // ANTES: fb_count=2 + CAMERA_GRAB_LATEST.
    //   Con GRAB_LATEST el driver mantiene los dos framebuffers en vuelo
    //   de forma permanente. Al pedir uno con esp_camera_fb_get(), ambos
    //   pueden estar ocupados y devuelve NULL: el sintoma medido fue
    //     HTTP /capture -> 503 "camara ocupada"
    //     serie   'P'   -> FRAME BUSY
    //   de forma PERSISTENTE, con heap suficiente (165 KB) y fb_busy_skips=0.
    //
    // AHORA: fb_count=1 + CAMERA_GRAB_WHEN_EMPTY.
    //   Es EXACTAMENTE la configuracion del firmware serie
    //   esp32cam_capture_recovery, que capturaba correctamente:
    //     config.fb_count = 1;
    //     config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
    //   Con un solo framebuffer y GRAB_WHEN_EMPTY, fb_get() espera a que
    //   haya uno disponible en vez de competir con el driver.
    // ---------------------------------------------------------------------
    config.fb_count = 1;
    config.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
    config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

    esp_err_t err = esp_camera_init(&config);
    Serial.printf("CAMERA_INIT=%s (0x%x)\n", esp_err_to_name(err), err);
    if (err != ESP_OK) return false;
    g_sensor = esp_camera_sensor_get();
    if (g_sensor == nullptr) {
        Serial.println("SENSOR=NULL");
        return false;
    }
    Serial.printf("SENSOR_PID=0x%02X\n", g_sensor->id.PID);
    return true;
}

static void warmup() {
    for (int i = 0; i < WARMUP_FRAMES; i++) {
        camera_fb_t *w = acquireFrame();
        if (w) releaseFrame(w);
        delay(40);
    }
}

// =========================================================================
//  INTERFAZ SERIE (USB) — protocolo P/C/S identico al firmware validado
// =========================================================================
static void serialSendFrame() {
    if (g_sensor == nullptr) {
        Serial.println("CAMARA NO INICIALIZADA");
        return;
    }
    camera_fb_t *fb = acquireFrame(2500);
    if (fb == nullptr) {
        // El HTTP la tenia ocupada: no es un fallo de camara, es contencion.
        Serial.println("FRAME BUSY");
        return;
    }
    Serial.printf("FRAME %u %dx%d fmt=%d\n",
                  (unsigned)fb->len, fb->width, fb->height, (int)fb->format);
    Serial.printf("JPEG_BEGIN %u\n", (unsigned)fb->len);
    // CRITICO (diagnostico 2026-11-11): enviar el frame ENTERO sin ceder.
    // Un frame VGA son ~21 KB = ~1.8 s a 115200 baudios. Si el loop cede
    // CPU (yield/delay) a mitad de la escritura, el buffer UART de 256 B se
    // desborda y el frame llega TRUNCADO a la mitad (visto: 11551/21481).
    Serial.write(fb->buf, fb->len);
    Serial.flush();          // esperar a que salga TODO antes de continuar
    Serial.println();
    Serial.println("JPEG_END");
    g_serial_frames++;
    releaseFrame(fb);
}

static void handleSerial() {
    // NO bloquear: se llama solo cuando Serial.available() > 0.
    // Se acumula hasta el '\n' y se procesa el comando completo.
    static String buf;
    while (Serial.available()) {
        char c = (char)Serial.read();
        if (c == '\n' || c == '\r') {
            if (buf.length() == 0) continue;
            String cmd = buf;
            buf = "";
            cmd.trim();
            cmd.toUpperCase();
            if (cmd == "P" || cmd == "C") {
                serialSendFrame();
            } else if (cmd == "S") {
                Serial.printf("STATUS PID=0x%02X READY=1 FW=%s HTTP=%d\n",
                              g_sensor ? g_sensor->id.PID : 0, FW_VERSION,
                              (WiFi.status() == WL_CONNECTED) ? 1 : 0);
            } else if (cmd == "W") {
                // Diagnostico de red sin exponer secretos.
                Serial.printf("WIFI status=%d ip=%s rssi=%d heap=%u\n",
                              (int)WiFi.status(), WiFi.localIP().toString().c_str(),
                              WiFi.RSSI(), (unsigned)ESP.getFreeHeap());
            } else if (cmd.length() > 0) {
                Serial.println("CMD? P|C|S|W");
            }
        } else if (buf.length() < 16) {
            buf += c;      // comando corto: evita crecer sin limite
        }
    }
}

// =========================================================================
//  INTERFAZ HTTP (Wi-Fi)
// =========================================================================
static esp_err_t streamHandler(httpd_req_t *req) {
    static const char *hdr = "HTTP/1.1 200 OK\r\n"
                             "Content-Type: multipart/x-mixed-replace; boundary=" BOUNDARY "\r\n"
                             "Cache-Control: no-store\r\n"
                             "Connection: close\r\n\r\n";
    esp_err_t res = httpd_resp_send_chunk(req, hdr, strlen(hdr));
    if (res != ESP_OK) return res;

    char part[96];
    while (true) {
        camera_fb_t *fb = acquireFrame(800);   // espera corta: cede al serie
        if (fb == nullptr) {
            vTaskDelay(pdMS_TO_TICKS(30));
            continue;
        }
        size_t hl = snprintf(part, sizeof(part),
                             "--" BOUNDARY "\r\nContent-Type: image/jpeg\r\n"
                             "Content-Length: %u\r\n\r\n", (unsigned)fb->len);
        res = httpd_resp_send_chunk(req, part, hl);
        if (res == ESP_OK) res = httpd_resp_send_chunk(req, (const char *)fb->buf, fb->len);
        if (res == ESP_OK) res = httpd_resp_send_chunk(req, "\r\n", 2);
        g_frames_served++;
        releaseFrame(fb);
        if (res != ESP_OK) break;              // cliente desconectado
        vTaskDelay(pdMS_TO_TICKS(45));         // ~20 fps maximos
    }
    return ESP_OK;
}

static esp_err_t captureHandler(httpd_req_t *req) {
    camera_fb_t *fb = acquireFrame();
    if (fb == nullptr) {
        httpd_resp_set_status(req, "503 Service Unavailable");
        return httpd_resp_send(req, "camara ocupada", HTTPD_RESP_USE_STRLEN);
    }
    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
    releaseFrame(fb);
    return res;
}

static esp_err_t healthHandler(httpd_req_t *req) {
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_send(req, "OK", 2);
}

static esp_err_t statusHandler(httpd_req_t *req) {
    char json[900];
    wifi_ap_record_t ap{};
    int rssi = 0;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) rssi = ap.rssi;

    // Nivel de bateria: el ESP32-CAM no tiene ADC de bateria en la placa
    // estandar. Se lee el ADC1_CH0 (GPIO36/VP) por si el usuario conecta un
    // divisor de tension. Si no hay nada conectado, el valor es flotante y
    // se marca como NO disponible para no inventar un nivel.
    int adc_raw = analogRead(36);
    float vpin = (adc_raw / 4095.0f) * 3.3f;
    // Divisor tipico 100k/100k => Vbat = 2 * Vpin
    float vbat = vpin * 2.0f;
    bool bat_valid = (adc_raw > 40 && adc_raw < 4000);
    int bat_pct = 0;
    if (bat_valid) {
        // Li-ion: 3.3 V vacio, 4.2 V lleno
        float pct = (vbat - 3.3f) / (4.2f - 3.3f) * 100.0f;
        bat_pct = (int)(pct < 0 ? 0 : (pct > 100 ? 100 : pct));
    }

    snprintf(json, sizeof(json),
        "{\"device_id\":\"%s\",\"firmware\":\"%s\",\"transport\":\"dual\","
        "\"uptime_ms\":%lu,"
        "\"wifi\":{\"rssi\":%d,\"ip\":\"%s\",\"ssid\":\"%s\",\"connected\":%s},"
        "\"camera\":{\"initialized\":%s,\"sensor_pid\":%u,\"resolution\":\"640x480\"},"
        "\"led\":%s,\"servo\":null,\"heap_free\":%u,"
        "\"frames_http\":%lu,\"frames_serial\":%lu,\"fb_busy_skips\":%lu,"
        "\"battery\":{\"available\":%s,\"adc_raw\":%d,\"volts\":%.2f,\"percent\":%d},"
        "\"power\":{\"usb\":true}}",
        DEVICE_ID, FW_VERSION, (unsigned long)(millis() - g_boot_ms),
        rssi, WiFi.localIP().toString().c_str(), WiFi.SSID().c_str(),
        (WiFi.status() == WL_CONNECTED) ? "true" : "false",
        g_sensor ? "true" : "false", g_sensor ? (unsigned)g_sensor->id.PID : 0u,
        g_led ? "true" : "false", (unsigned)ESP.getFreeHeap(),
        (unsigned long)g_frames_served, (unsigned long)g_serial_frames,
        (unsigned long)g_fb_busy_skips,
        bat_valid ? "true" : "false", adc_raw, vbat, bat_pct);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, json, strlen(json));
}

// Control compatible con el material del docente (sin token).
static esp_err_t controlCompatHandler(httpd_req_t *req) {
    char query[64];
    char value[16] = {0};
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK) {
        if (httpd_query_key_value(query, "status", value, sizeof(value)) == ESP_OK) {
            ledWrite(atoi(value) != 0);
        }
    }
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_send(req, "OK", 2);
}

// Verifica Authorization: Bearer <token> o X-Device-Token.
// El token NUNCA viaja en la URL ni se registra en logs.
static bool tokenOk(httpd_req_t *req) {
    char hdr[160] = {0};
    if (httpd_req_get_hdr_value_str(req, "Authorization", hdr, sizeof(hdr)) == ESP_OK) {
        const char *prefix = "Bearer ";
        if (strncmp(hdr, prefix, strlen(prefix)) == 0) {
            if (strcmp(hdr + strlen(prefix), DEVICE_TOKEN) == 0) return true;
        }
    }
    memset(hdr, 0, sizeof(hdr));
    if (httpd_req_get_hdr_value_str(req, "X-Device-Token", hdr, sizeof(hdr)) == ESP_OK) {
        if (strcmp(hdr, DEVICE_TOKEN) == 0) return true;
    }
    return false;
}

static esp_err_t controlApiHandler(httpd_req_t *req) {
    if (!tokenOk(req)) {
        httpd_resp_set_status(req, "401 Unauthorized");
        httpd_resp_set_type(req, "application/json");
        httpd_resp_set_hdr(req, "WWW-Authenticate", "Bearer");
        return httpd_resp_send(req, "{\"error\":\"no autorizado\"}", HTTPD_RESP_USE_STRLEN);
    }
    char query[64];
    char value[16] = {0};
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK) {
        if (httpd_query_key_value(query, "led", value, sizeof(value)) == ESP_OK) {
            ledWrite(atoi(value) != 0);
        }
        // 'angle' se acepta y se ignora (sin servo en v1).
    }
    char json[200];
    snprintf(json, sizeof(json),
        "{\"accepted\":true,\"applied\":{\"led\":%s},\"device_id\":\"%s\",\"ts\":%lu}",
        g_led ? "true" : "false", DEVICE_ID, (unsigned long)(millis() / 1000));
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, json, strlen(json));
}

// Reinicio remoto (medida drastica contra la saturacion). Requiere token.
// NO borra flash ni configuracion: solo reinicia el programa.
static esp_err_t rebootHandler(httpd_req_t *req) {
    if (!tokenOk(req)) {
        httpd_resp_set_status(req, "401 Unauthorized");
        httpd_resp_set_type(req, "application/json");
        return httpd_resp_send(req, "{\"error\":\"no autorizado\"}", HTTPD_RESP_USE_STRLEN);
    }
    httpd_resp_set_type(req, "application/json");
    httpd_resp_send(req, "{\"rebooting\":true}", HTTPD_RESP_USE_STRLEN);
    Serial.println("REBOOT solicitado por la web");
    delay(300);            // dar tiempo a que salga la respuesta
    ESP.restart();
    return ESP_OK;         // no se alcanza
}

// Devuelve true SOLO si el servidor quedo escuchando de verdad.
// SDD-LED-03: antes devolvia void y el loop() marcaba server_started=true
// aunque httpd_start() hubiera fallado, provocando un bucle de reintentos
// que inundaba la CPU con "HTTP_SERVER_FAIL" miles de veces por segundo
// (error in listen 112 = ENOMEM). Esa saturacion causaba los reinicios que,
// a su vez, encendian el flash GPIO4 en cada arranque.
static bool startServer() {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = 80;
    config.ctrl_port = 32768;
    config.max_open_sockets = 2;      // menos sockets = menos presion de memoria
    config.lru_purge_enable = true;   // cierra el socket mas viejo si hace falta
    // Timeouts largos: la placa compite con la captura de camara y el serie.
    // Con 5 s el HTTPD abortaba peticiones legitimas (visto 2026-11-11).
    config.recv_wait_timeout = 15;
    config.send_wait_timeout = 15;

    httpd_handle_t server = nullptr;
    esp_err_t err = httpd_start(&server, &config);
    if (err != ESP_OK) {
        // UNA sola linea, sin bucle. Se informa y se deja que el llamador
        // decida con calma (reintento lento y limitado).
        Serial.printf("HTTP_SERVER_FAIL err=0x%x (%s)\n", err, esp_err_to_name(err));
        return false;
    }
    static const httpd_uri_t root = {"/", HTTP_GET, [](httpd_req_t *r) {
        httpd_resp_set_type(r, "text/plain");
        return httpd_resp_send(r, "ESP32-CAM dual. /mjpeg /capture /api/status",
                               HTTPD_RESP_USE_STRLEN);
    }, nullptr};
    static const httpd_uri_t mjpeg = {"/mjpeg", HTTP_GET, streamHandler, nullptr};
    static const httpd_uri_t stream = {"/stream", HTTP_GET, streamHandler, nullptr};
    static const httpd_uri_t capture = {"/capture", HTTP_GET, captureHandler, nullptr};
    static const httpd_uri_t health = {"/health", HTTP_GET, healthHandler, nullptr};
    static const httpd_uri_t status = {"/api/status", HTTP_GET, statusHandler, nullptr};
    static const httpd_uri_t apictl = {"/api/control", HTTP_GET, controlApiHandler, nullptr};
    static const httpd_uri_t ctl = {"/control", HTTP_GET, controlCompatHandler, nullptr};
    static const httpd_uri_t reboot = {"/api/reboot", HTTP_GET, rebootHandler, nullptr};

    httpd_register_uri_handler(server, &root);
    httpd_register_uri_handler(server, &mjpeg);
    httpd_register_uri_handler(server, &stream);
    httpd_register_uri_handler(server, &capture);
    httpd_register_uri_handler(server, &health);
    httpd_register_uri_handler(server, &status);
    httpd_register_uri_handler(server, &apictl);
    httpd_register_uri_handler(server, &ctl);
    httpd_register_uri_handler(server, &reboot);
    Serial.println("HTTP_SERVER_READY");
    return true;
}

// =========================================================================
//  WIFI: intento de conexion al arrancar
// =========================================================================
static void connectWifiOnce() {
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);                // menos latencia en el stream
    WiFi.setHostname(DEVICE_ID);

    IPAddress ip, gw, sn;
    if (strlen(STATIC_IP) > 0 && ip.fromString(STATIC_IP)) {
        gw.fromString(STATIC_GATEWAY);
        sn.fromString(STATIC_SUBNET);
        WiFi.config(ip, gw, sn);
    }

    Serial.printf("WIFI_CONNECTING ssid=%s\n", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < 25000) {
        delay(400);
        Serial.print(".");
    }
    Serial.println();
    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("WIFI_CONNECTED");
        Serial.printf("SSID=%s\n", WiFi.SSID().c_str());
        Serial.printf("IP=%s\n", WiFi.localIP().toString().c_str());
        Serial.printf("GATEWAY=%s\n", WiFi.gatewayIP().toString().c_str());
        Serial.printf("RSSI=%d\n", WiFi.RSSI());
    } else {
        Serial.printf("WIFI_FAILED status=%d\n", (int)WiFi.status());
    }
}

// =========================================================================
//  GUARDIA TERMICO DEL LED
// =========================================================================
// El flash se calienta. Si por cualquier motivo (reinicio, brownout, orden
// perdida, pin flotante) el LED queda encendido SIN que el usuario lo haya
// pedido, se apaga automaticamente.
//
// Regla: el LED solo puede estar encendido si g_led==true, y g_led solo se
// pone a true desde el endpoint de control. Ademas, si lleva encendido mas
// de LED_MAX_ON_MS seguidos, se apaga por proteccion.
#define LED_MAX_ON_MS 300000UL   // 5 minutos de encendido continuo maximo

static unsigned long g_led_on_since = 0;

static void ledWrite(bool on) {
    // CORRECCION 2026-11-14 (v2): se REAFIRMA pinMode(OUTPUT) en cada
    // escritura. Motivo: el driver de camara configura el XCLK con LEDC y en
    // algunas placas ESP32-CAM reasigna funciones de pin al inicializar el
    // sensor; si GPIO4 quedara controlado por un periferico, digitalWrite no
    // tendria efecto fisico aunque g_led y la respuesta JSON dijeran
    // "apagado". Reafirmar el modo antes de escribir garantiza que el pin
    // este bajo control del GPIO en el momento de la orden.
    pinMode(LED_GPIO_NUM, OUTPUT);
    digitalWrite(LED_GPIO_NUM, on ? LOW : HIGH);
    g_led = on;
    g_led_on_since = on ? millis() : 0;
    // Traza para diagnostico: se puede observar por serie sin ambiguedad.
    Serial.printf("LED_GPIO4=%s (nivel=%s)\n", on ? "ON" : "OFF",
                  on ? "LOW" : "HIGH");
}

static void ledGuard() {
    static unsigned long last = 0;
    if (millis() - last < 500) return;      // revisar 2 veces por segundo
    last = millis();

    // CORRECCION 2026-11-12 — el LED parpadeaba cada 5-10 s y el usuario no
    // tenia control. Causa: aqui habia un `digitalRead(LED_GPIO_NUM)` para
    // "corregir" el pin si estaba en LOW. En el ESP32-CAM el GPIO4 es el
    // flash, con carga capacitiva y resistencias externas: digitalRead puede
    // devolver LOW aunque el latch este en HIGH, asi que el guardia creia
    // que estaba encendido y reescribia el pin DOS VECES POR SEGUNDO,
    // produciendo el parpadeo.
    //
    // Regla nueva: g_led es la UNICA fuente de verdad. Nunca se lee el pin.
    // El unico ajuste permitido es por TIEMPO (proteccion termica).

    if (g_led && g_led_on_since > 0 &&
        (millis() - g_led_on_since) > LED_MAX_ON_MS) {
        ledWrite(false);
        Serial.println("LED apagado por proteccion termica (5 min)");
    }
}

// =========================================================================
void setup() {
    // =====================================================================
    //  1) LED APAGADO LO PRIMERO DE TODO (seguridad termica)
    // =====================================================================
    // El flash GPIO4 se CALIENTA y es activo en LOW. Si se deja flotante
    // aunque sea unos milisegundos, puede quedar encendido. Por eso se
    // configura y se apaga ANTES de cualquier delay(), Serial.begin() o
    // inicializacion de camara.
    //   Nota de hardware: el bootloader enciende brevemente el flash al
    //   arrancar; eso no lo controla el sketch. Lo que SI controlamos es
    //   apagarlo en cuanto toma el control y no volver a encenderlo salvo
    //   orden explicita desde la web.
    pinMode(LED_GPIO_NUM, OUTPUT);
    digitalWrite(LED_GPIO_NUM, HIGH);   // HIGH = apagado en esta placa
    g_led = false;

    Serial.begin(SERIAL_BAUD);
    Serial.setTimeout(100);
    delay(800);
    Serial.println();
    Serial.println("=== ESP32-CAM DUAL (USB serie + Wi-Fi HTTP) ===");
    Serial.printf("FW=%s chip=%s rev=%d\n", FW_VERSION, ESP.getChipModel(), ESP.getChipRevision());
    Serial.printf("Flash=%u PSRAM=%d (%u)\n", (unsigned)ESP.getFlashChipSize(),
                  (int)psramFound(), (unsigned)ESP.getPsramSize());
    g_boot_ms = millis();

    // Mutex ANTES de cualquier acceso a la camara.
    g_fbMutex = xSemaphoreCreateMutex();
    if (g_fbMutex == nullptr) {
        Serial.println("MUTEX_FAIL");
    } else {
        Serial.println("FB_MUTEX=OK");
    }

    // Reafirmar el apagado tras los delays de arranque.
    pinMode(LED_GPIO_NUM, OUTPUT);
    digitalWrite(LED_GPIO_NUM, HIGH);
    g_led = false;
    Serial.println("LED_APAGADO_POR_DEFECTO (seguridad termica)");

    if (!initCamera()) {
        Serial.println("CAMARA NO INICIALIZADA");
    } else {
        warmup();
    }

    // Wi-Fi es OPCIONAL: si falla, el USB sigue funcionando.
    connectWifiOnce();
    if (WiFi.status() == WL_CONNECTED) {
        // Si falla en el arranque NO se insiste aqui: el loop() lo reintenta
        // con limite y espera creciente (SDD-LED-03).
        if (!startServer()) {
            Serial.println("HTTP no disponible en el arranque; se reintentara");
        }
    } else {
        Serial.println("HTTP_SERVER_SKIPPED (sin Wi-Fi; USB sigue activo)");
    }

    Serial.println("READY");
}

void loop() {
    // 1) Atender el puerto serie. IMPORTANTE: solo si hay datos, y sin
    //    bloquear. Un `readStringUntil` con el buffer vacio cede CPU, pero
    //    el `delay()` del final ahogaba las tareas del HTTPD: con COM11
    //    abierto, el puerto 80 dejaba de aceptar conexiones (defecto
    //    detectado el 2026-11-11 y corregido aqui).
    if (Serial.available()) {
        handleSerial();
        // handleSerial() ya hace flush del frame completo. NO se cede CPU
        // aqui a mitad de una transferencia serie.
    } else {
        // Solo ceder cuando NO hay trabajo serie pendiente. Asi el envio de
        // un frame no se interrumpe nunca (era la causa del truncado).
        yield();
    }

    // Guardia termico: nunca dejar el flash encendido sin permiso.
    ledGuard();

    // 2) Reintento de Wi-Fi y de servidor, con LIMITE ESTRICTO.
    //    SDD-LED-03: antes se reintentaba cada 15 s sin limite y sin
    //    comprobar si startServer() habia funcionado. Si fallaba, el bucle
    //    inundaba la CPU con HTTP_SERVER_FAIL miles de veces por segundo,
    //    lo que provocaba reinicios y, con ellos, el encendido del flash.
    //    Ahora: maximo HTTP_MAX_RETRIES intentos, con espera creciente, y
    //    si se agotan se deja de intentar (la placa queda estable sin HTTP).
    static unsigned long last_check = 0;
    static bool server_started = false;
    static uint8_t http_retries = 0;
    static uint32_t retry_delay_ms = 15000;

    unsigned long now = millis();
    if (!server_started && http_retries < HTTP_MAX_RETRIES &&
        (now - last_check) > retry_delay_ms) {
        last_check = now;

        if (WiFi.status() != WL_CONNECTED) {
            // Se intenta reconectar el Wi-Fi, pero SIN reiniciar el contador
            // de reintentos de HTTP de forma indefinida.
            Serial.println("WIFI_RETRY");
            WiFi.disconnect();
            WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
        } else {
            http_retries++;
            if (startServer()) {
                server_started = true;
                Serial.printf("HTTP activo tras %u intento(s)\n", http_retries);
            } else {
                // Espera creciente: 15 s, 30 s, 60 s, 120 s. Sin inundar.
                Serial.printf("HTTP reintento %u/%u; proximo en %u ms\n",
                              http_retries, HTTP_MAX_RETRIES, retry_delay_ms);
                retry_delay_ms = retry_delay_ms * 2;
                if (retry_delay_ms > 120000UL) retry_delay_ms = 120000UL;
            }
        }
    }

    // 3) Ceder CPU sin penalizar la red ni el serie.
    //    Diagnostico 2026-11-11: /health tardaba 446-680 ms con delay(1).
    //    Ahora el yield() vive en el else del bloque serie, arriba.
}