"""Word list for the dynamic-sign model and dataset recording settings.

To add or remove a word, edit SIGNS.
Each entry: (id, name shown on screen, hint shown while recording).
The id is Latin (folder name for recordings and model class); the name and hint are Russian,
because the terminal and the recording window are used in Russian.
"""

SIGNS = [
    ("none", "НЕТ ЖЕСТА", "руки опущены, поправить волосы, почесаться, взять телефон — всё, что НЕ жест"),
    ("hello", "ЗДРАВСТВУЙТЕ", ""),
    ("thanks", "СПАСИБО", ""),
    ("yes", "ДА", ""),
    ("no", "НЕТ", ""),
    ("help", "ПОМОЩЬ", ""),
    ("unclear", "НЕ ПОНИМАЮ", ""),
    ("repeat", "ПОВТОРИТЕ", ""),
    ("where", "ГДЕ", ""),
    ("how", "КАК", ""),
    ("how_much", "СКОЛЬКО", ""),
    ("when", "КОГДА", ""),
    ("ticket", "ТАЛОН", ""),
    ("window", "ОКНО", ""),
    ("document", "ДОКУМЕНТ", ""),
    ("id_card", "УДОСТОВЕРЕНИЕ", ""),
    ("certificate", "СПРАВКА", ""),
    ("eds", "ЭЦП", ""),
    ("registration", "РЕГИСТРАЦИЯ", ""),
]

# One repeat: "get ready" -> "SIGN!" (recording) -> pause -> next repeat
READY_SECONDS = 1.0   # get ready, hands down
CLIP_SECONDS = 2.0    # length of one recorded sign
PAUSE_SECONDS = 0.8   # lower the hands before the next repeat

TARGET_PER_PERSON = 40  # repeats of each word needed from one person
MIN_HAND_RATIO = 0.35   # a repeat is discarded if hands are visible in less than 35% of frames
