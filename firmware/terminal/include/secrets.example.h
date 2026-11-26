// Copy this file to secrets.h (same folder) and fill in your values. secrets.h is not stored in git.
#pragma once

#define WIFI_SSID     "your-hotspot-name"
#define WIFI_PASSWORD "your-hotspot-password"

// The laptop running the MQTT broker. Find its address with: ipconfig getifaddr en0
#define MQTT_HOST     "192.168.1.10"
#define MQTT_PORT     1883
#define MQTT_USER     ""   // empty = no login (local Mosquitto)
#define MQTT_PASSWORD ""

#define TERMINAL_ID   "1"  // part of the topic names terminal/<id>/..., same as in .env on the laptop
