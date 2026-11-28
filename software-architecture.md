# Software architecture and the end-to-end scenario

The main document for development (together with `project-brief.md`). If something here disagrees with
other documents, this one is correct.

**No speech output** (team decision): a recognized word is only shown — on the website and on the terminal
screen. All on-screen text is in Russian: the terminal is built for service centers in Kazakhstan, where
communication is mostly in Russian.

## Scenario (end-to-end)

1. **Arrival.** The HC-SR04 on the terminal sees a person closer than `PRESENCE_CM` (80 cm by default) for
   several readings in a row → the terminal ESP32 turns on the light **by itself** (no network, no delay), the
   TFT shows «Здравствуйте! Покажите жест в камеру» ("Hello! Show a sign to the camera"), and `presence` = true
   is published. The staff website shows a "visitor at the terminal" notification with a sound. The
   recognition server recognizes signs only while `present = true`.
2. **Sign and video.** The ESP32-CAM serves MJPEG over Wi-Fi → the server on the laptop — the **only** camera
   client — reads the stream (OpenCV), MediaPipe finds the hands and shoulders, the classifier recognizes the
   sign. The server draws the points and the sign label on the frame and **relays** that frame as its own
   MJPEG stream (`http://<laptop>:8081/video`). The website shows this stream. The website does NOT connect to
   the camera directly: the ESP32-CAM supports one video stream at a time, and the server uses it.
3. **Word.** When a sign is recognized, the server publishes `gesture` → the word appears in the feed on the
   website and on the terminal TFT.
4. **Staff reply.** On the website: typed text, a quick-phrase button or voice (browser microphone → faster-whisper on the laptop → text the staff member can correct before sending). `reply` is published → the text
   appears on the terminal TFT (large, the screen flashes to draw attention) and in the website feed.
5. **Visitor reply by button.** Touch buttons on the TFT: «Да», «Нет», «Понятно», «Повторите», «Помощь»
   (Yes, No, Understood, Repeat, Help) → `touch` → into the website feed.
6. **Leaving.** No person for longer than `ABSENT_S` (5 s by default) → the light goes off, the TFT goes to
   idle, `presence` = false, the website shows "the visitor left".
7. **Help.** The help sign or the «Помощь» button → a red banner on the website + a Telegram message.

## Components

| # | Program | Where | Language and libraries |
| --- | --- | --- | --- |
| 1 | Camera | ESP32-CAM (AI-Thinker) | PlatformIO, the `CameraWebServer` example (AI_THINKER board), CIF |
| 2 | Terminal | ESP32 DevKit (ESP32-WROOM-32) | Arduino IDE (C++): TFT_eSPI, XPT2046_Touchscreen, PubSubClient, ArduinoJson |
| 3 | Recognition server | laptop | Python: opencv-python, mediapipe, scikit-learn, numpy, joblib, paho-mqtt |
| 4 | Staff website | laptop (opened from a phone or PC) | API: Python, FastAPI, paho-mqtt, faster-whisper; UI: React + Vite + Tailwind |
| — | MQTT broker | laptop or cloud | Mosquitto (`localhost:1883`) or HiveMQ Cloud |

Network: everything on one Wi-Fi network — a phone hotspot (university Wi-Fi may block device-to-device
traffic). Give the laptop a fixed IP or use its hostname.

## Video path

```
ESP32-CAM  --MJPEG over Wi-Fi-->  server (laptop)  --MJPEG :8081/video-->  website (<img>), any number of viewers
 :81/stream                       OpenCV reads a frame,
                                  MediaPipe + model,
                                  draws points and the word
```

- One thread reads the camera and processes frames and puts the latest annotated frame (JPEG) into a shared
  variable under a lock; the `/video` route in another thread serves it to every client as
  `multipart/x-mixed-replace` (MJPEG), ~10–15 frames/s.
- While there is no visitor the server still relays video (without recognition), so the staff member sees
  that the camera is alive.
- Camera unavailable → a placeholder frame saying the camera is not connected, reconnect every 2 s.
- Fallback video source: the laptop webcam or a phone (IP Webcam) — only the camera URL changes.

## MQTT contract

UTF-8 JSON, `ts` is ISO 8601. `{id}` = `TERMINAL_ID` (`1` by default). Words and texts are in Russian.

| Topic | Published by | Payload | Subscribers |
| --- | --- | --- | --- |
| `terminal/{id}/status` | terminal (retained + Last Will) | `"online"` / `"offline"` | website |
| `terminal/{id}/presence` | terminal | `{"present":true,"distance_cm":45}` | website, server |
| `terminal/{id}/light` | terminal (LM393) | `{"ts","dark":false}` | website |
| `terminal/{id}/gesture` | server | `{"ts","word":"здравствуйте","confidence":0.96,"is_help":false}` | website, terminal |
| `terminal/{id}/touch` | terminal | `{"ts","text":"Да"}` | website |
| `terminal/{id}/reply` | website | `{"ts","text":"Окно №3","source":"text|quick|voice"}` | terminal |

`presence` is published on change (arrived/left), not on every reading.

## 1. Camera (ESP32-CAM)

`firmware/camera/` is Espressif's `CameraWebServer` example (`CAMERA_MODEL_AI_THINKER`), Wi-Fi credentials in
`include/secrets.h`. Stream:
`http://<camera-ip>:81/stream`. CIF (400×296) by default, set in `src/app_httpd.cpp`. Power: a stable 5 V / 2 A. Only the recognition server
connects to the camera.

## 2. Terminal (ESP32 DevKit, Arduino)

- **Wiring:** ILI9341 TFT and XPT2046 touch over SPI; HC-SR04 (TRIG, ECHO — ECHO is 5 V → voltage divider to
  3.3 V!); buzzer; LM393 (digital output); light — white LED strip / 5 V USB lamp through the TO-220
  transistor from the kit (base through ~1 kΩ to a GPIO). Pin assignments go in `config.h`.
- **Code:** `firmware/terminal/` (PlatformIO). Ultrasonic reading every 100 ms; a visitor arrives after 4 near
  readings in a row and leaves after 5 s without one (closer than 100 cm by default).
- **Screen (landscape 320×240):** Wi-Fi/MQTT status at the top; in the middle the visitor's last word and the
  staff member's last reply in a large font with line wrapping; Cyrillic support (a Cyrillic font for
  TFT_eSPI, e.g. a generated smooth font); 5 touch buttons at the bottom.
- **MQTT:** reconnect Wi-Fi and the broker without hanging (non-blocking `loop`), Last Will `offline`.

## 3. Recognition server (Python)

Files in `server/`:

| File | What it does |
| --- | --- |
| `signs.py` | the word list (id + Russian name shown on screen) and recording timings |
| `landmarks.py` | MediaPipe: both hands + 7 pose points → a 150-number vector per frame |
| `record_dataset.py` | records 2-second clips per word and per person into `data/dataset/` |
| `import_dataset.py` | adds recordings made on another computer |
| `sign_features.py` | clip → feature vector (shoulder normalization, gap filling, time segments, statistics) |
| `train.py` | leave-one-person-out evaluation, trains `ExtraTreesClassifier`, saves `models/sign_model.joblib` |
| `recognize.py` | live recognition: sliding 2 s window, a word is accepted when the model is confident (≥ 0.65) twice in a row, then a 1.5 s pause; publishes `gesture`, serves video on `:8081/video`, pauses while `presence` = false |
| `stream.py` | relays annotated camera video on `:8081/video` |

The `none` ("no sign") class is required: it teaches the model what ordinary movement looks like.

## 4. Staff website

FastAPI backend (`src/staff_app/`) subscribed to MQTT + React frontend (`frontend/`). The UI is in Russian.
Features: live video (`<img src="http://<laptop>:8081/video">`), visitor-arrival notification, dialog feed,
reply by text, quick phrase or voice (`POST /api/transcribe`, Russian, offline after the first model download), terminal status, the "help" alarm, a history tab with past dialogs.

## Development order

1. Broker + website + `tools/fake_terminal.py` (works without hardware).
2. Recognition server on the laptop webcam → then on the ESP32-CAM.
3. Terminal firmware.
4. End-to-end run of the scenario, then the case.
