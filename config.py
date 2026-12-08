import os
from datetime import timedelta

from sqlalchemy.pool import StaticPool

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")

    DATABASE_URL = os.getenv(
        "DATABASE_URL", "postgresql://laure:laure@localhost:5432/laure_universel"
    )
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)

    AUTO_REPLY_DELAY_SECONDS = int(os.getenv("AUTO_REPLY_DELAY_SECONDS", "120"))
    TRIAL_DAYS = int(os.getenv("TRIAL_DAYS", "3"))

    ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "change-me-admin")
    ADMIN_CHAT_IDS = [
        cid.strip() for cid in os.getenv("ADMIN_CHAT_IDS", "").split(",") if cid.strip()
    ]

    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    WASSENGER_API_KEY = os.getenv("WASSENGER_API_KEY", "")
    WASSENGER_DEVICE = os.getenv("WASSENGER_DEVICE", "")
    FACEBOOK_PAGE_TOKEN = os.getenv("FACEBOOK_PAGE_TOKEN", "")
    FACEBOOK_VERIFY_TOKEN = os.getenv("FACEBOOK_VERIFY_TOKEN", "laure-verify")

    MOMO_BASE_URL = os.getenv("MOMO_BASE_URL", "https://sandbox.momodeveloper.mtn.com")
    MOMO_SUBSCRIPTION_KEY = os.getenv("MOMO_SUBSCRIPTION_KEY", "")
    MOMO_API_USER = os.getenv("MOMO_API_USER", "")
    MOMO_API_KEY = os.getenv("MOMO_API_KEY", "")
    MOMO_TARGET_ENV = os.getenv("MOMO_TARGET_ENV", "sandbox")
    MOMO_CALLBACK_URL = os.getenv("MOMO_CALLBACK_URL", "")
    MOMO_CURRENCY = os.getenv("MOMO_CURRENCY", "EUR")

    STICKER_UPLOAD_DIR = os.getenv("STICKER_UPLOAD_DIR", "/tmp/laure_stickers")
    DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", "/tmp/laure_downloads")

    MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "50"))


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }
    CELERY_TASK_ALWAYS_EAGER = True
