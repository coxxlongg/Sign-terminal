# IoT Sign Language Communication Terminal

A terminal for public service centers (ЦОН) in Kazakhstan that lets a deaf visitor talk to a staff member.
The visitor signs in front of the camera, the terminal recognizes the word and shows it to the staff member
on a web page; the staff member answers with text, and the answer appears on the terminal screen.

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
On the website press «Камера сервера».

**Voice reply.** The microphone button records the staff member's answer, the API recognizes Russian speech with
faster-whisper on the laptop and puts the text in the reply field to check before sending. The first API start
downloads the speech model (~0.5 GB; choose another size with `WHISPER_MODEL=base|small|medium` in `.env`).
