"""Staff app settings.

Everything that may differ between computers comes from the .env file.
Things you may want to edit by hand (quick phrases) are below in this file.
"""
import os

from dotenv import load_dotenv

# Read .env from the project root (defaults are used if the file is missing)
load_dotenv()

# --- MQTT ---
MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
# Port 8883 means HiveMQ Cloud, which requires TLS
MQTT_TLS = MQTT_PORT == 8883

# --- Terminal ---
TERMINAL_ID = os.getenv("TERMINAL_ID", "1")

# Topic names (the contract is described in software-architecture.md)
TOPIC_GESTURE = f"terminal/{TERMINAL_ID}/gesture"
TOPIC_TOUCH = f"terminal/{TERMINAL_ID}/touch"
TOPIC_PRESENCE = f"terminal/{TERMINAL_ID}/presence"
TOPIC_LIGHT = f"terminal/{TERMINAL_ID}/light"
TOPIC_STATUS = f"terminal/{TERMINAL_ID}/status"
TOPIC_REPLY = f"terminal/{TERMINAL_ID}/reply"  # the website publishes staff replies here

# Topics we subscribe to
SUBSCRIBE_TOPICS = [TOPIC_GESTURE, TOPIC_TOUCH, TOPIC_PRESENCE, TOPIC_LIGHT, TOPIC_STATUS]

# --- Event log ---
LOG_PATH = os.getenv("LOG_PATH", "data/log.csv")

# --- Video ---
VIDEO_URL = os.getenv("VIDEO_URL", "http://localhost:8081/video")

# --- Staff quick phrases (buttons on the dialog tab; Russian, shown on the terminal) ---
# To add or remove a phrase, edit this list.
QUICK_REPLIES = [
    "Здравствуйте",
    "Подождите, пожалуйста",
    "Окно №3",
    "Нужен паспорт",
    "Документы готовы",
    "Повторите, пожалуйста",
]

# The sign word that raises the help alarm
HELP_WORD = "помощь"
