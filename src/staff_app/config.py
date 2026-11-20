"""Настройки приложения сотрудника.

Всё, что может отличаться на разных компьютерах, берём из файла .env.
Всё, что хочется быстро поменять руками (готовые фразы), лежит ниже в этом файле.
"""
import os

from dotenv import load_dotenv

# Читаем .env из корня проекта (если файла нет, берутся значения по умолчанию)
load_dotenv()

# --- MQTT ---
MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
# Порт 8883 значит HiveMQ Cloud, там нужно шифрование TLS
MQTT_TLS = MQTT_PORT == 8883

# --- Терминал ---
TERMINAL_ID = os.getenv("TERMINAL_ID", "1")

# Названия топиков (контракт описан в software-architecture.md)
TOPIC_GESTURE = f"terminal/{TERMINAL_ID}/gesture"
TOPIC_TOUCH = f"terminal/{TERMINAL_ID}/touch"
TOPIC_PRESENCE = f"terminal/{TERMINAL_ID}/presence"
TOPIC_LIGHT = f"terminal/{TERMINAL_ID}/light"
TOPIC_STATUS = f"terminal/{TERMINAL_ID}/status"
TOPIC_REPLY = f"terminal/{TERMINAL_ID}/reply"  # сюда сайт публикует ответ сотрудника

# На что подписываемся
SUBSCRIBE_TOPICS = [TOPIC_GESTURE, TOPIC_TOUCH, TOPIC_PRESENCE, TOPIC_LIGHT, TOPIC_STATUS]

# --- Журнал ---
LOG_PATH = os.getenv("LOG_PATH", "data/log.csv")

# --- Видео ---
VIDEO_URL = os.getenv("VIDEO_URL", "http://localhost:8081/video")

# --- Готовые фразы сотрудника (кнопки на вкладке «Диалог») ---
# Чтобы добавить или убрать фразу, просто правьте этот список.
QUICK_REPLIES = [
    "Здравствуйте",
    "Подождите, пожалуйста",
    "Окно №3",
    "Нужен паспорт",
    "Документы готовы",
    "Повторите, пожалуйста",
]

# Слово жеста, которое считается тревогой
HELP_WORD = "помощь"
