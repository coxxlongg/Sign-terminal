/*
 * Terminal station of the sign language translator (ESP32 + ILI9341 + HC-SR04 + LEDs).
 *
 *  - The ultrasonic sensor detects a visitor: the LEDs turn on (no network needed), the screen greets them,
 *    and terminal/<id>/presence is published. The laptop recognizes signs only while someone is here.
 *  - terminal/<id>/gesture (from the recognizer): the visitor's words appear on the screen.
 *  - terminal/<id>/reply   (from the staff website): the answer appears large, with a blinking frame.
 *  - terminal/<id>/status  "online" / "offline" (Last Will) tells the website whether the station is alive.
 *
 * All text is Russian (UTF-8). The message contract is in software-architecture.md.
 */
#include <Arduino.h>
#include <SPI.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ILI9341.h>
#include <U8g2_for_Adafruit_GFX.h>

#include "config.h"
#include "secrets.h"

// ======================================
// MQTT TOPICS
// ======================================

#define TOPIC(name) "terminal/" TERMINAL_ID "/" name
const char* TOPIC_PRESENCE = TOPIC("presence");
const char* TOPIC_STATUS = TOPIC("status");
const char* TOPIC_GESTURE = TOPIC("gesture");
const char* TOPIC_REPLY = TOPIC("reply");

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

// ======================================
// DISPLAY OBJECTS
// ======================================

Adafruit_ILI9341 tft(TFT_CS, TFT_DC, TFT_RST);

// Text is drawn into a one-line off-screen buffer and then copied to the TFT, optionally twice as large.
// This gives big Russian letters from the 10x20 Cyrillic font.
const int LINE_W = 320;
const int LINE_H = 20;
const int BASELINE = 15;
GFXcanvas1 lineBuffer(LINE_W, LINE_H);
U8G2_FOR_ADAFRUIT_GFX text;

const uint16_t COLOR_HEADER = 0x1230;
const uint16_t COLOR_GRAY = 0x8410;
const uint16_t COLOR_TEAL = 0x5F59;

// ======================================
// STATE
// ======================================

bool visitorPresent = false;
float distanceCm = -1.0f;
int nearCount = 0;
unsigned long lastNearAt = 0;
unsigned long lastMeasurement = 0;

const int MAX_WORDS = 6;
String words[MAX_WORDS];  // the visitor's latest recognized words
int wordCount = 0;
bool helpCalled = false;
String reply;             // the latest staff reply
bool replyHeld = false;   // a reply is shown although nobody is detected
unsigned long replyAt = 0;
bool flashing = false;

bool screenDirty = true;
String shownDistance;     // distance text currently on the idle screen (redrawn only when it changes)
bool wordsDirty = false;
bool replyDirty = false;

unsigned long lastWifiTry = 0;
unsigned long lastMqttTry = 0;

// ======================================
// TEXT
// ======================================

// The Cyrillic font has no «№», long dashes or angle quotes: replace them with plain characters
String printable(String s) {
    s.replace("№", "N");
    s.replace("«", "\"");
    s.replace("»", "\"");
    s.replace("—", "-");
    s.replace("–", "-");
    s.replace("…", "...");
    s.replace("\n", " ");
    return s;
}

int textWidth(const String& s) {
    return text.getUTF8Width(s.c_str());
}

// One line of text. y is the top of the line, scale 1 or 2. The line must already be cleared.
void drawLine(const String& s, int y, int scale, uint16_t color, bool centered) {
    lineBuffer.fillScreen(0);
    int limit = LINE_W / scale;
    int x = centered ? max(0, (limit - textWidth(s)) / 2) : 6 / scale;
    text.drawUTF8(x, BASELINE, s.c_str());

    tft.startWrite();
    for (int row = 0; row < LINE_H; row++) {
        int col = 0;
        while (col < limit) {
            if (!lineBuffer.getPixel(col, row)) {
                col++;
                continue;
            }
            int end = col + 1;  // copy a whole run of lit pixels at once: much faster than pixel by pixel
            while (end < limit && lineBuffer.getPixel(end, row)) end++;
            tft.writeFillRect(col * scale, y + row * scale, (end - col) * scale, scale, color);
            col = end;
        }
    }
    tft.endWrite();
}

// Number of bytes of the UTF-8 character that starts with this byte
int utf8Length(uint8_t first) {
    if (first < 0x80) return 1;
    if ((first & 0xE0) == 0xC0) return 2;
    if ((first & 0xF0) == 0xE0) return 3;
    return 4;
}

// Word wrap. Returns the number of lines used, or maxLines + 1 if the text does not fit.
int wrapText(const String& s, int maxWidth, String lines[], int maxLines) {
    int count = 0;
    String line;
    int start = 0;
    while (start < (int)s.length()) {
        int space = s.indexOf(' ', start);
        if (space < 0) space = s.length();
        String word = s.substring(start, space);
        start = space + 1;
        if (word.length() == 0) continue;

        String candidate = line.length() ? line + " " + word : word;
        if (textWidth(candidate) <= maxWidth) {
            line = candidate;
            continue;
        }
        if (line.length()) {
            if (count == maxLines) return maxLines + 1;
            lines[count++] = line;
            line = "";
        }
        // A word longer than the whole line is split between characters
        while (textWidth(word) > maxWidth) {
            int cut = 0;
            while (cut < (int)word.length()) {
                int next = cut + utf8Length(word[cut]);
                if (textWidth(word.substring(0, next)) > maxWidth) break;
                cut = next;
            }
            if (count == maxLines) return maxLines + 1;
            lines[count++] = word.substring(0, cut);
            word = word.substring(cut);
        }
        line = word;
    }
    if (line.length()) {
        if (count == maxLines) return maxLines + 1;
        lines[count++] = line;
    }
    return count;
}

// ======================================
// SCREENS
// ======================================

void drawHeader() {
    tft.fillRect(0, 0, 320, 30, COLOR_HEADER);
    drawLine("Терминал N" TERMINAL_ID, 5, 1, ILI9341_WHITE, false);

    bool wifi = WiFi.status() == WL_CONNECTED;
    bool broker = wifi && mqtt.connected();
    // Small status labels on the right, drawn with the built-in Latin font
    tft.setTextSize(1);
    tft.setTextColor(wifi ? ILI9341_GREEN : ILI9341_RED);
    tft.setCursor(230, 11);
    tft.print("Wi-Fi");
    tft.setTextColor(broker ? ILI9341_GREEN : ILI9341_RED);
    tft.setCursor(280, 11);
    tft.print("MQTT");
}

void drawDistance() {
    if (!SHOW_DISTANCE || visitorPresent || replyHeld) return;
    String s = "расстояние: --";
    if (distanceCm >= 0) s = String("расстояние: ") + String((int)distanceCm) + " см";
    if (s == shownDistance) return;
    shownDistance = s;
    tft.fillRect(0, 215, 320, LINE_H, ILI9341_BLACK);
    drawLine(s, 215, 1, COLOR_GRAY, true);
}

void drawWords() {
    tft.fillRect(0, 54, 320, 42, ILI9341_BLACK);
    if (wordCount == 0) {
        drawLine("Покажите жест", 54, 2, ILI9341_WHITE, true);
        return;
    }
    // Show as many of the latest words as fit on one large line
    String shown = words[wordCount - 1];
    for (int i = wordCount - 2; i >= 0; i--) {
        String longer = words[i] + " " + shown;
        if (textWidth(longer) > LINE_W / 2 - 6) break;
        shown = longer;
    }
    drawLine(shown, 54, 2, helpCalled ? ILI9341_RED : COLOR_TEAL, false);
}

void drawReply() {
    tft.fillRect(4, 128, 312, 108, ILI9341_BLACK);
    if (reply.length() == 0) return;

    String lines[5];
    int scale = 2;
    int count = wrapText(reply, LINE_W / 2 - 8, lines, 2);
    if (count > 2) {  // too long for large letters: use the normal size, up to 5 lines
        scale = 1;
        count = wrapText(reply, LINE_W - 16, lines, 5);
        if (count > 5) {
            count = 5;
            lines[4] += "...";
        }
    }
    for (int i = 0; i < count; i++) {
        drawLine(lines[i], 132 + i * LINE_H * scale, scale, ILI9341_YELLOW, false);
    }
}

void drawScreen() {
    tft.fillRect(0, 30, 320, 210, ILI9341_BLACK);
    shownDistance = "";
    if (!visitorPresent && !replyHeld) {
        drawLine("Здравствуйте!", 70, 2, ILI9341_WHITE, true);
        drawLine("Подойдите ближе", 130, 2, COLOR_TEAL, true);
        drawDistance();
        return;
    }
    drawLine("Вы:", 33, 1, COLOR_GRAY, false);
    drawWords();
    tft.drawFastHLine(15, 100, 290, COLOR_GRAY);
    drawLine("Сотрудник:", 106, 1, COLOR_GRAY, false);
    drawReply();
}

// Blinking frame around the reply, to draw the visitor's attention
void updateFlash() {
    if (!flashing) return;
    unsigned long age = millis() - replyAt;
    bool on = age < FLASH_MS && (age / 250) % 2 == 0;
    static bool shown = false;
    if (on != shown) {
        shown = on;
        tft.drawRect(1, 126, 318, 112, on ? ILI9341_YELLOW : ILI9341_BLACK);
        tft.drawRect(2, 127, 316, 110, on ? ILI9341_YELLOW : ILI9341_BLACK);
    }
    if (age >= FLASH_MS) flashing = false;
}

// ======================================
// MQTT
// ======================================

void publishPresence() {
    if (!mqtt.connected()) return;
    JsonDocument doc;
    doc["present"] = visitorPresent;
    doc["distance_cm"] = distanceCm < 0 ? 0 : (int)distanceCm;
    char body[80];
    serializeJson(doc, body, sizeof(body));
    mqtt.publish(TOPIC_PRESENCE, body);
}

void onMessage(char* topic, byte* payload, unsigned int length) {
    JsonDocument doc;
    if (deserializeJson(doc, payload, length)) {
        Serial.println("MQTT: message is not JSON, ignored");
        return;
    }
    if (strcmp(topic, TOPIC_GESTURE) == 0) {
        String word = printable(doc["word"] | "");
        if (word.length() == 0) return;
        if (wordCount == MAX_WORDS) {
            for (int i = 1; i < MAX_WORDS; i++) words[i - 1] = words[i];
            wordCount--;
        }
        words[wordCount++] = word;
        helpCalled = doc["is_help"] | false;
        wordsDirty = true;
        Serial.println("Gesture: " + word);
    } else if (strcmp(topic, TOPIC_REPLY) == 0) {
        reply = printable(doc["text"] | "");
        if (reply.length() == 0) return;
        replyAt = millis();
        flashing = true;
        if (!visitorPresent) {
            if (!replyHeld) screenDirty = true;
            replyHeld = true;
        }
        replyDirty = true;
        Serial.println("Reply: " + reply);
    }
}

// Keeps Wi-Fi and the broker connected without stopping the sensor and the screen for long
void keepConnected() {
    unsigned long now = millis();
    if (WiFi.status() != WL_CONNECTED) {
        if (now - lastWifiTry >= 10000) {
            lastWifiTry = now;
            Serial.println("Wi-Fi: connecting...");
            WiFi.disconnect();
            WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
        }
        return;
    }
    if (mqtt.connected() || now - lastMqttTry < 5000) return;
    lastMqttTry = now;

    // Open the TCP connection ourselves with a 1 s limit: an unreachable laptop must not freeze the station
    if (!wifiClient.connected() && !wifiClient.connect(MQTT_HOST, MQTT_PORT, 1000)) {
        Serial.println("MQTT: broker " MQTT_HOST " is not reachable");
        return;
    }
    String clientId = "terminal-" TERMINAL_ID "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
    const char* user = strlen(MQTT_USER) ? MQTT_USER : nullptr;
    const char* password = strlen(MQTT_USER) ? MQTT_PASSWORD : nullptr;
    if (!mqtt.connect(clientId.c_str(), user, password, TOPIC_STATUS, 1, true, "offline")) {
        Serial.printf("MQTT: connection refused, state %d\n", mqtt.state());
        wifiClient.stop();
        return;
    }
    Serial.println("MQTT: connected");
    mqtt.publish(TOPIC_STATUS, "online", true);
    mqtt.subscribe(TOPIC_GESTURE, 1);
    mqtt.subscribe(TOPIC_REPLY, 1);
    publishPresence();
}

// ======================================
// ULTRASONIC SENSOR AND PRESENCE
// ======================================

float readDistance() {
    digitalWrite(TRIG_PIN, LOW);
    delayMicroseconds(2);
    digitalWrite(TRIG_PIN, HIGH);
    delayMicroseconds(10);
    digitalWrite(TRIG_PIN, LOW);

    unsigned long duration = pulseIn(ECHO_PIN, HIGH, ECHO_TIMEOUT_US);
    if (duration == 0) return -1.0f;
    float cm = duration * 0.0343f / 2.0f;
    if (cm < 2.0f || cm > 400.0f) return -1.0f;
    return cm;
}

void setPresence(bool present) {
    visitorPresent = present;
    digitalWrite(LED_PIN, present ? HIGH : LOW);
    if (!present) {  // the next visitor starts with a clean screen
        wordCount = 0;
        helpCalled = false;
        reply = "";
        flashing = false;
    }
    replyHeld = false;
    screenDirty = true;
    publishPresence();
    Serial.println(present ? "Visitor arrived" : "Visitor left");
}

// A single odd reading must not switch anything: arriving needs several near readings in a row,
// leaving needs ABSENT_MS without any
void updatePresence() {
    float limit = visitorPresent ? PRESENCE_CM + PRESENCE_EXTRA_CM : PRESENCE_CM;
    bool isNear = distanceCm >= 0 && distanceCm <= limit;
    if (isNear) {
        lastNearAt = millis();
        if (nearCount < NEAR_READINGS) nearCount++;
        if (!visitorPresent && nearCount >= NEAR_READINGS) setPresence(true);
    } else {
        nearCount = 0;
        if (visitorPresent && millis() - lastNearAt >= ABSENT_MS) setPresence(false);
    }
}

// ======================================
// SETUP AND LOOP
// ======================================

void setup() {
    Serial.begin(115200);

    pinMode(TRIG_PIN, OUTPUT);
    pinMode(ECHO_PIN, INPUT);
    pinMode(LED_PIN, OUTPUT);
    digitalWrite(TRIG_PIN, LOW);
    digitalWrite(LED_PIN, LOW);

    SPI.begin(TFT_SCK, -1, TFT_MOSI, TFT_CS);
    tft.begin(20000000);
    tft.setRotation(1);  // landscape 320 x 240
    tft.setTextWrap(false);
    tft.fillScreen(ILI9341_BLACK);

    text.begin(lineBuffer);
    text.setFont(u8g2_font_10x20_t_cyrillic);
    text.setFontMode(1);  // transparent background
    text.setForegroundColor(1);

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    lastWifiTry = millis();

    mqtt.setServer(MQTT_HOST, MQTT_PORT);
    mqtt.setBufferSize(2048);  // long Russian replies do not fit the default 256 bytes
    mqtt.setSocketTimeout(2);
    mqtt.setCallback(onMessage);

    drawHeader();
    Serial.println("Terminal started");
}

void loop() {
    keepConnected();
    mqtt.loop();

    if (millis() - lastMeasurement >= MEASURE_INTERVAL) {
        lastMeasurement = millis();
        distanceCm = readDistance();
        updatePresence();
    }

    if (replyHeld && millis() - replyAt >= REPLY_HOLD_MS) {
        replyHeld = false;
        reply = "";
        screenDirty = true;
    }

    // Redraw the header only when a connection status changes
    static int shownLinks = -1;
    int links = (WiFi.status() == WL_CONNECTED ? 1 : 0) + (mqtt.connected() ? 2 : 0);
    if (links != shownLinks) {
        shownLinks = links;
        drawHeader();
    }

    // Redraw only what changed
    if (screenDirty) {
        screenDirty = wordsDirty = replyDirty = false;
        drawScreen();
    }
    if (wordsDirty) {
        wordsDirty = false;
        if (visitorPresent || replyHeld) drawWords();
    }
    if (replyDirty) {
        replyDirty = false;
        drawReply();
    }
    updateFlash();

    static unsigned long lastDistanceDraw = 0;
    if (millis() - lastDistanceDraw >= 500) {
        lastDistanceDraw = millis();
        drawDistance();
        Serial.printf("Distance: %.0f cm, visitor: %s\n", distanceCm, visitorPresent ? "yes" : "no");
    }

    delay(1);
}
