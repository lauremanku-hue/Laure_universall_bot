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
    ADMIN_MSISDN = os.getenv("ADMIN_MSISDN", "")
    ADMIN_WHATSAPP = os.getenv("ADMIN_WHATSAPP", "")
    ADMIN_CHAT_IDS = [
        cid.strip() for cid in os.getenv("ADMIN_CHAT_IDS", "").split(",") if cid.strip()
    ]

    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "wassenger")
    WHATSAPP_CLOUD_TOKEN = os.getenv("WHATSAPP_CLOUD_TOKEN", "")
    WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    WASSENGER_API_KEY = os.getenv("WASSENGER_API_KEY", "")
    WASSENGER_DEVICE = os.getenv("WASSENGER_DEVICE", "")
    WHATSAPP_BOT_NUMBER = os.getenv("WHATSAPP_BOT_NUMBER", "")
    FACEBOOK_PAGE_TOKEN = os.getenv("FACEBOOK_PAGE_TOKEN", "")
    FACEBOOK_VERIFY_TOKEN = os.getenv("FACEBOOK_VERIFY_TOKEN", "laure-verify")

    PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "orange")

    ORANGE_BASE_URL = os.getenv("ORANGE_BASE_URL", "https://api.orange.com")
    ORANGE_CLIENT_ID = os.getenv("ORANGE_CLIENT_ID", "")
    ORANGE_CLIENT_SECRET = os.getenv("ORANGE_CLIENT_SECRET", "")
    ORANGE_MERCHANT_KEY = os.getenv("ORANGE_MERCHANT_KEY", "")
    ORANGE_ENV = os.getenv("ORANGE_ENV", "dev")
    ORANGE_CURRENCY = os.getenv("ORANGE_CURRENCY", "OUV")
    ORANGE_RETURN_URL = os.getenv("ORANGE_RETURN_URL", "https://exemple.com/paiement/retour")
    ORANGE_CANCEL_URL = os.getenv("ORANGE_CANCEL_URL", "https://exemple.com/paiement/annule")
    ORANGE_NOTIF_URL = os.getenv("ORANGE_NOTIF_URL", "")

    NOTCHPAY_BASE_URL = os.getenv("NOTCHPAY_BASE_URL", "https://api.notchpay.co")
    NOTCHPAY_PUBLIC_KEY = os.getenv("NOTCHPAY_PUBLIC_KEY", "")
    NOTCHPAY_PRIVATE_KEY = os.getenv("NOTCHPAY_PRIVATE_KEY", "")
    NOTCHPAY_WEBHOOK_SECRET = os.getenv("NOTCHPAY_WEBHOOK_SECRET", "")
    NOTCHPAY_CURRENCY = os.getenv("NOTCHPAY_CURRENCY", "XAF")
    NOTCHPAY_CALLBACK_URL = os.getenv("NOTCHPAY_CALLBACK_URL", "")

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
