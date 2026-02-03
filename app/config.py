"""
Конфигурация news-agent через переменные окружения.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Загружаем .env файл
load_dotenv()


def get_env(key: str, default: str | None = None, required: bool = False) -> str | None:
    """Получить переменную окружения."""
    value = os.getenv(key, default)
    if required and not value:
        raise ValueError(f"Обязательная переменная окружения {key} не задана")
    return value


# WordPress
WP_BASE_URL = get_env("WP_BASE_URL", required=True)
WP_USER = get_env("WP_USER", required=True)
WP_APP_PASSWORD = get_env("WP_APP_PASSWORD", required=True)
POST_STATUS = get_env("POST_STATUS", "draft")
INTAKE_SECRET = get_env("INTAKE_SECRET", required=True)

# Telegram
TG_BOT_TOKEN = get_env("TG_BOT_TOKEN", required=True)
TG_CHAT_ID = get_env("TG_CHAT_ID", required=True)

# VK
VK_ACCESS_TOKEN = get_env("VK_ACCESS_TOKEN", required=True)
VK_OWNER_ID = get_env("VK_OWNER_ID", required=True)  # Для группы — отрицательное число
VK_API_VERSION = get_env("VK_API_VERSION", "5.131")

# MAX (заглушка)
MAX_ENABLED = get_env("MAX_ENABLED", "false").lower() == "true"

# HTTP клиент
USER_AGENT = get_env(
    "USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# Пути к файлам
MEDIA_DIR = Path(get_env("MEDIA_DIR", "/var/lib/news-agent/media"))
DEFAULT_IMAGE_PATH = Path(get_env("DEFAULT_IMAGE_PATH", "/opt/news-agent/default.jpg"))
DB_PATH = Path(get_env("DB_PATH", "/var/lib/news-agent/jobs.db"))

# Алтай-специфичные данные для эвристики
ALTAI_GEO_WORDS = {
    "алтай", "горный алтай", "горно-алтайск", "республика алтай",
    "телецкое", "белуха", "чемал", "катунь", "бия", "чуйский",
    "семинский", "акташ", "онгудай", "усть-кокса", "турочак",
    "артыбаш", "манжерок", "ая", "бирюзовая катунь", "чулышман",
    "кату-ярык", "гейзерное", "марс", "актру", "шавлинские",
    "мультинские", "каракольские", "шамбала", "уймонская"
}

# Ключевые слова для ранжирования предложений
PRIORITY_KEYWORDS = {
    "как", "где", "сколько", "важно", "впервые", "уникальный",
    "рекорд", "новый", "открыт", "запущен", "построен", "создан",
    "туристы", "маршрут", "сезон", "отдых", "путешествие"
}

# Базовые хэштеги
BASE_HASHTAGS = ["#Алтай", "#РеспубликаАлтай", "#04travel"]

# Минимальная длина HTML для повторного скачивания
MIN_HTML_LENGTH = 500

# Лимиты текста
CONTENT_MIN_LENGTH = 1200
CONTENT_MAX_LENGTH = 1800
BULLET_MIN_LENGTH = 80
BULLET_MAX_LENGTH = 220
BULLETS_COUNT = 5

# CTA текст
CTA_TEXT = "Хочешь маршрут/подбор тура по Алтаю — напиши в сообщения!"
