from app.bot.adapters.base import BaseAdapter, IncomingMessage
from app.bot.adapters.facebook_adapter import FacebookAdapter
from app.bot.adapters.telegram_adapter import TelegramAdapter
from app.bot.adapters.tiktok_adapter import TikTokAdapter
from app.bot.adapters.whatsapp_adapter import WhatsAppAdapter
from app.bot.adapters.whatsapp_cloud_adapter import WhatsAppCloudAdapter

ADAPTERS: dict[str, type[BaseAdapter]] = {
    TelegramAdapter.platform_name: TelegramAdapter,
    WhatsAppAdapter.platform_name: WhatsAppAdapter,
    FacebookAdapter.platform_name: FacebookAdapter,
    TikTokAdapter.platform_name: TikTokAdapter,
}


def get_adapter(platform: str) -> BaseAdapter:
    adapter_cls = ADAPTERS.get(platform)
    if adapter_cls is None:
        raise ValueError(f"Plateforme inconnue: {platform}")
    if platform == "whatsapp":
        from flask import current_app

        provider = current_app.config.get("WHATSAPP_PROVIDER", "wassenger")
        if provider == "cloud":
            return WhatsAppCloudAdapter()
    return adapter_cls()


__all__ = [
    "ADAPTERS",
    "BaseAdapter",
    "IncomingMessage",
    "get_adapter",
    "FacebookAdapter",
    "TelegramAdapter",
    "TikTokAdapter",
    "WhatsAppAdapter",
    "WhatsAppCloudAdapter",
]
