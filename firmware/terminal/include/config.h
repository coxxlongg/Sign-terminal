// Pins and behaviour settings of the terminal station. Wi-Fi and broker settings are in secrets.h.
#pragma once

// --- TFT ILI9341 (SPI) ---
#define TFT_SCK     18
#define TFT_MOSI    23
#define TFT_CS      27
#define TFT_DC      26
#define TFT_RST     25

// --- Ultrasonic HC-SR04 (ECHO is 5 V: connect it through a voltage divider to 3.3 V) ---
#define TRIG_PIN    21
#define ECHO_PIN    22

// --- Two white LEDs (a GPIO gives about 20 mA at most: use a transistor for bright LEDs) ---
#define LED_PIN     14

// --- Visitor detection ---
const float PRESENCE_CM = 100.0f;           // a visitor is closer than this
const float PRESENCE_EXTRA_CM = 20.0f;      // once detected, they may step back this much further
const int NEAR_READINGS = 4;                // this many near readings in a row = visitor arrived
const unsigned long ABSENT_MS = 5000;       // no near reading for this long = visitor left
const unsigned long MEASURE_INTERVAL = 100;
const unsigned long ECHO_TIMEOUT_US = 30000;
const bool SHOW_DISTANCE = true;            // small distance reading on the idle screen, to tune the threshold

// --- Display ---
const unsigned long REPLY_HOLD_MS = 30000;  // keep a reply on screen this long even if nobody is detected
const unsigned long FLASH_MS = 2000;        // a new reply blinks a frame for this long
