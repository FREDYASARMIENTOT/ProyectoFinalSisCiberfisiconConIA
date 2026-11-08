/*
 * ESP32 con cámara integrada — streaming MJPEG + control HTTP + LEDs + servo.
 * Código de referencia del docente (curso 2026-2E, Inteligencia Artificial para Sistemas Ciberfísicos).
 * Transcrito del material del curso. NO modificar: se conserva como referencia.
 *
 * Nota del proyecto: el servo está descartado en la v1. Además, este sketch:
 *   - usa nombres de campo antiguos (pin_sscb_sda/scl) que pueden no compilar con esp32-camera 2.x;
 *   - desactiva el detector de brownout (WRITE_PERI_REG), práctica que el proyecto NO adoptará;
 *   - bloquea el servidor HTTP durante el streaming (bucle en handle_mjpeg()).
 * La versión del proyecto usará esp_http_server y no deshabilitará protecciones.
 */

#include "esp_camera.h"
#include <WiFi.h>
#include <WebServer.h>
#include <ESP32Servo.h>
#include "soc/soc.h"           // Para desactivar detectores de Brownout
#include "soc/rtc_cntl_reg.h"

// -------------------------------------------------------------------
// CONFIGURACIÓN DE RED Y HARDWARE
// -------------------------------------------------------------------
const char* ssid = "TU_RED_WIFI";
const char* password = "TU_PASSWORD";

// Pines de Actuación libres en AI-Thinker
#define PIN_SERVO      13
#define PIN_LED_VERDE  12
#define PIN_LED_ROJO   14

Servo trackerServo;
WebServer server(80);

// Configuración de Pines del Módulo AI-Thinker OV2640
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

// -------------------------------------------------------------------
// MANEJADOR HTTP: STREAMING MJPEG
// -------------------------------------------------------------------
void handle_mjpeg() {
    WiFiClient client = server.client();
    String response = "HTTP/1.1 200 OK\r\n";
    response += "Content-Type: multipart/x-mixed-replace; boundary=frame\r\n\r\n";
    server.sendContent(response);

    while (client.connected()) {
        camera_fb_t * fb = esp_camera_fb_get();
        if (!fb) {
            Serial.println("[ERROR] Fallo en captura de cámara");
            break;
        }

        client.write("--frame\r\n", 9);
        client.write("Content-Type: image/jpeg\r\n\r\n", 25);
        client.write(fb->buf, fb->len);
        client.write("\r\n", 2);

        esp_camera_fb_return(fb);

        // Evita alimentar el perro de guardia del sistema
        vTaskDelay(10 / portTICK_PERIOD_MS);
    }
}

// -------------------------------------------------------------------
// API ENDPOINT: COMANDO DE ACTUACIÓN CIBERFÍSICA
// -------------------------------------------------------------------
// Permite que el motor o LEDs respondan a comandos directos: http://<IP>/control?status=1&angle=110
void handle_control() {
    if (server.hasArg("status")) {
        int status = server.arg("status").toInt();
        int angle = server.hasArg("angle") ? server.arg("angle").toInt() : 90;

        if (status == 1) {
            // Acceso Concedido / Rostro Reconocido
            digitalWrite(PIN_LED_VERDE, HIGH);
            digitalWrite(PIN_LED_ROJO, LOW);
            angle = constrain(angle, 20, 160);
            trackerServo.write(angle);
        } else {
            // Acceso Denegado / Búsqueda
            digitalWrite(PIN_LED_VERDE, LOW);
            digitalWrite(PIN_LED_ROJO, HIGH);
            trackerServo.write(90); // Posición Central
        }
        server.send(200, "text/plain", "OK");
    } else {
        server.send(400, "text/plain", "Bad Request");
    }
}

// -------------------------------------------------------------------
// SETUP E INICIALIZACIÓN DE HARDWARE
// -------------------------------------------------------------------
void setup() {
    // 1. Desactivar detector de caídas de tensión (Brownout)
    WRITE_PERI_REG(RTC_CNTL_BROWNOUT_REG, 0);

    Serial.begin(115200);

    // 2. Configurar Pines de Actuación
    pinMode(PIN_LED_VERDE, OUTPUT);
    pinMode(PIN_LED_ROJO, OUTPUT);
    digitalWrite(PIN_LED_VERDE, LOW);
    digitalWrite(PIN_LED_ROJO, HIGH); // Estado inicial: Bloqueado

    trackerServo.attach(PIN_SERVO);
    trackerServo.write(90);

    // 3. Configuración del Sensor de Cámara OV2640
    camera_config_t config;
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
    config.pin_sscb_sda = SIOD_GPIO_NUM;
    config.pin_sscb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;

    // Validación de PSRAM para alta resolución
    if (psramFound()) {
        config.frame_size = FRAMESIZE_VGA; // 640x480
        config.jpeg_quality = 12;
        config.fb_count = 2;
    } else {
        config.frame_size = FRAMESIZE_CIF; // 400x296
        config.jpeg_quality = 15;
        config.fb_count = 1;
    }

    // Inicializar Cámara
    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("[ERROR] Fallo al iniciar cámara: 0x%x", err);
        return;
    }

    // 4. Conexión Wi-Fi
    WiFi.begin(ssid, password);
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }

    Serial.println("\n[ESP32-CAM] Conectado exitosamente");
    Serial.print("[INFO] URL Stream Celular: http://");
    Serial.print(WiFi.localIP());
    Serial.println("/mjpeg");

    // 5. Servidor Web Endpoints
    server.on("/mjpeg", HTTP_GET, handle_mjpeg);
    server.on("/control", HTTP_GET, handle_control);
    server.begin();
}

void loop() {
    server.handleClient();
}
