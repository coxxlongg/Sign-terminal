# IoT Sign Language Communication Terminal

A terminal for public service centers (ЦОН) in Kazakhstan that lets a deaf visitor talk to a staff member.
The visitor signs in front of the camera, the terminal recognizes the word and shows it to the staff member
on a web page; the staff member answers with text, and the answer appears on the terminal screen.

![The staff website with a recognized sign, next to the terminal showing the same word](docs/photos/demo.jpg)

<p align="center">
  <img src="docs/photos/terminal.jpg" width="49%" alt="The terminal asking the visitor to show a sign">
  <img src="docs/photos/setup.jpg" width="49%" alt="The terminal and the staff website on a desk">
</p>

**Language.** The terminal is built for Kazakhstan, where most service-center communication happens in
Russian, so everything people see — the recognized words, the terminal screen, the staff website and the
recording window — is in **Russian** (the first and default option). Code, comments and documentation are
in English.

More details: [project-brief.md](project-brief.md) and [software-architecture.md](software-architecture.md).

| Folder | Contents |
|---|---|
| `server/` | sign recognition: dataset recording, training, live check, video stream |
| `src/staff_app/` | API for the staff website (FastAPI + MQTT) |
| `frontend/` | staff website (React + Vite) |
| `tools/` | helpers: camera check, fake terminal, model download |
| `firmware/terminal/` | ESP32 station: TFT screen, ultrasonic sensor, LEDs (PlatformIO) |
| `firmware/camera/` | ESP32-CAM video stream (PlatformIO) |
| `hardware/enclosure/` | 3D model of the terminal box (STEP and STL) |
| `docs/` | project photos and the design mockup of the staff website |

## How recognition works

- MediaPipe finds both hands and the upper body (shoulders, elbows, wrists) on every frame.
- One sign is a 2-second clip. Points are normalized to the shoulders (center = between the shoulders,
  unit = shoulder width), so it does not matter where the person stands or how far from the camera.
- The clip is summarized into a feature vector (positions over 5 time segments + mean, spread, min, max and
  speed of every point) and classified with an `ExtraTreesClassifier` (scikit-learn).
- Live recognition looks at the last 2 seconds of video several times per second; a word is accepted when
  the model is confident twice in a row.

## Setup

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and (for the website) Node.js.

```bash
git clone https://github.com/coxxlongg/Sign-terminal.git
cd Sign-terminal
uv sync --group server
uv run --group server python tools/download_models.py
```

The last command downloads the MediaPipe models into `models/` — they are not stored in git.

On macOS, run camera programs from your own Terminal app: the system asks for camera access on the first run.

## Recording signs

```bash
uv run --group server python server/record_dataset.py --person p3
```

- `--person` is a person **code**, not a name. Each person has their own: p1, p2, p3 are taken, next are
  p4, p5… The same person always records under the same code, so their counts continue.
- Stand 1–1.5 m from the camera so that your shoulders and both hands are in the frame.
- **A / D** — choose the word, **Space** — start/stop a series of repeats, **X** — delete the last repeat,
  **Q** — quit.
- 40 repeats of each word; more for «НЕТ ЖЕСТА» ("no sign": ordinary movements that are not a sign).
- A repeat is not saved if the hands are visible in less than 35% of its frames.

The word list and recording timings are in [server/signs.py](server/signs.py). Recordings are saved to
`data/dataset/` (only hand and shoulder points, no video) and are **not** stored in git.

## Moving recordings from another computer

1. The person who recorded zips their `data/dataset` folder and sends it.
2. Unzip it and run:

   ```bash
   uv run --group server python server/import_dataset.py path/to/dataset
   ```

   The recordings are added to yours; duplicates are skipped. If a person code is already used by someone
   else, the script refuses.

## Training and live check

```bash
uv run --group server python server/train.py       # train, result: models/sign_model.joblib
uv run --group server python server/recognize.py   # check on the camera (C — clear, Q — quit)
```

When there are 2 or more people, `train.py` tests the model on a person it has not seen (leave-one-person-out)
and prints which words it confuses. The model is always retrained from scratch on all recordings — it takes
seconds.

## Terminal station (ESP32)

1. In VS Code with the PlatformIO extension open the folder `firmware/terminal`.
2. Copy `include/secrets.example.h` to `include/secrets.h` and enter the Wi-Fi name and password and the
   laptop's address (`ipconfig getifaddr en0`). `secrets.h` is not stored in git.
3. Connect the ESP32 by USB, press **Upload** (→), then open the **Serial Monitor** (115200).

The laptop, the station and the camera must be on the same network (a phone hotspot works).
To watch all messages: `mosquitto_sub -h localhost -v -t 'terminal/#'`.
Pins and the visitor distance are in `include/config.h`.

## Camera (ESP32-CAM)

1. Open the folder `firmware/camera` in VS Code with PlatformIO.
2. Copy `include/secrets.example.h` to `include/secrets.h` and enter the Wi-Fi name and password.
3. Upload (the ESP32-CAM needs the ESP32-CAM-MB board, or GPIO0 connected to GND while uploading) and open
   the Serial Monitor: it prints the stream address.
4. The camera serves one viewer at a time, so close the browser tab with the stream before running
   `uv run --group server python server/recognize.py --camera http://<camera-ip>:81/stream`.

## Staff website

```bash
cp .env.example .env
uv run uvicorn staff_app.api:app --host 0.0.0.0 --port 8000   # API
uv run --group server python server/stream.py                 # camera video, port 8081
cd frontend && npm install && npm run dev                     # website, http://localhost:5173
uv run python tools/fake_terminal.py                          # test without hardware
```

An MQTT broker is required (Mosquitto on `localhost:1883` or HiveMQ Cloud — settings in `.env`).

To see live recognition on the website, run `server/recognize.py` instead of `server/stream.py`: it serves the same
video on port 8081 and publishes every recognized word to MQTT (only one program can use the camera).
While the station's ultrasonic sensor reports nobody (`terminal/1/presence` = false), recognition pauses;
without a station it recognizes all the time (`--ignore-presence` forces that). With the ESP32-CAM add
`--camera http://<camera-ip>:81/stream`.
On the website press «Камера сервера».

**Voice reply.** The microphone button records the staff member's answer, the API recognizes Russian speech with
faster-whisper on the laptop and puts the text in the reply field to check before sending. The first API start
downloads the speech model (~0.5 GB; choose another size with `WHISPER_MODEL=base|small|medium` in `.env`).

## Enclosure and design

- [3D model of the terminal box](hardware/enclosure/): body and lid, STEP to edit and STL to print.
- [Staff website design mockup](docs/staff-site-design.pdf) (the «Диалог» tab, with sample data; the final
  website differs in places).

## License

The project's own code is released under the [MIT License](LICENSE).

Third-party files keep their own licenses:

- `firmware/camera/` is based on Espressif's `CameraWebServer` example (`src/app_httpd.cpp` is under the
  [Apache License 2.0](http://www.apache.org/licenses/LICENSE-2.0), see its header).
- `frontend/public/hand_landmarker.task` and `frontend/public/mediapipe-wasm/` come from Google's
  [MediaPipe](https://github.com/google-ai-edge/mediapipe) (Apache License 2.0).
