# IoT-терминал перевода жестового языка

Терминал для ЦОН: посетитель показывает жест на камеру, терминал распознаёт слово и показывает его
сотруднику на сайте. Подробности — в [project-brief.md](project-brief.md) и
[software-architecture.md](software-architecture.md).

| Папка | Что там |
|---|---|
| `server/` | распознавание жестов: запись датасета, обучение, живая проверка, видеопоток |
| `src/staff_app/` | API для сайта сотрудника (FastAPI + MQTT) |
| `frontend/` | сайт сотрудника (React + Vite) |
| `tools/` | вспомогательное: проверка камеры, фейковый терминал, скачивание моделей |

## Установка

Нужны [uv](https://docs.astral.sh/uv/getting-started/installation/) и (для сайта) Node.js.

```bash
git clone <адрес репозитория>
cd <папка репозитория>
uv sync --group server
uv run --group server python tools/download_models.py
```

Последняя команда скачивает модели MediaPipe в `models/` — в git их нет.

На macOS команды с камерой запускайте из своего Терминала: при первом запуске система спросит доступ к камере.

## Запись жестов

```bash
uv run --group server python server/record_dataset.py --person p3
```

- `--person` — **код** человека, не имя. У каждого свой: p1, p2 уже заняты, дальше p3, p4… Один и тот же
  человек всегда записывается под одним кодом — тогда счёт продолжается.
- Стойте в 1–1,5 м от камеры, чтобы в кадре были плечи и обе руки.
- **A / D** — выбрать слово, **Пробел** — начать/остановить серию повторов, **X** — удалить последний повтор,
  **Q** — выход.
- По 40 повторов каждого слова; «НЕТ ЖЕСТА» — больше (обычные движения, которые не являются жестом).

Слова и время записи — в [server/signs.py](server/signs.py). Записи сохраняются в `data/dataset/`
(только точки рук и плеч, без видео). В git они **не попадают**.

## Как передать записи с другого компьютера

1. Тот, кто записывал, архивирует свою папку `data/dataset` и присылает.
2. У себя распакуйте и выполните:

   ```bash
   uv run --group server python server/import_dataset.py путь/к/dataset
   ```

   Записи добавятся к вашим, дубли пропустятся. Если код человека уже занят другим человеком — скрипт откажется.

## Обучение и проверка

```bash
uv run --group server python server/train.py       # обучить, результат — models/sign_model.joblib
uv run --group server python server/recognize.py   # проверить на камере (C — очистить, Q — выход)
```

`train.py` проверяет модель на человеке, которого она не видела (если людей ≥ 2), и печатает, какие слова путает.
Модель всегда обучается заново на всех записях — это занимает секунды.

## Сайт сотрудника

```bash
cp .env.example .env
uv run uvicorn staff_app.api:app --host 0.0.0.0 --port 8000   # API
uv run --group server python server/stream.py                 # видео с камеры, порт 8081
cd frontend && npm install && npm run dev                     # сайт, http://localhost:5173
uv run python tools/fake_terminal.py                          # проверка без железа
```

Нужен MQTT-брокер (Mosquitto на `localhost:1883` или HiveMQ Cloud — настройки в `.env`).
