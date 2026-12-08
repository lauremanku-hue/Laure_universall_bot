import requests

from flask import current_app

from app.bot.adapters.base import BaseAdapter

API_BASE = "https://api.telegram.org/bot{token}"


class TelegramAdapter(BaseAdapter):
    platform_name = "telegram"

    def _api(self, method: str, payload: dict) -> dict | None:
        token = current_app.config["TELEGRAM_BOT_TOKEN"]
        if not token:
            return None
        try:
            resp = requests.post(
                f"{API_BASE.format(token=token)}/{method}",
                json=payload,
                timeout=15,
            )
            return resp.json()
        except requests.RequestException:
            current_app.logger.exception("telegram api error")
            return None

    def send_text(self, platform_user_id: str, text: str) -> bool:
        result = self._api(
            "sendMessage",
            {"chat_id": platform_user_id, "text": text, "parse_mode": "Markdown"},
        )
        return bool(result and result.get("ok"))

    def send_file(self, platform_user_id: str, file_path: str, caption: str = "") -> bool:
        token = current_app.config["TELEGRAM_BOT_TOKEN"]
        if not token:
            return False
        try:
            with open(file_path, "rb") as fh:
                resp = requests.post(
                    f"{API_BASE.format(token=token)}/sendDocument",
                    data={"chat_id": platform_user_id, "caption": caption},
                    files={"document": fh},
                    timeout=120,
                )
            return resp.status_code == 200
        except (OSError, requests.RequestException):
            current_app.logger.exception("telegram send_file error")
            return False


_username_cache = {"value": None}


def get_bot_username() -> str | None:
    """Username public du bot (cache), via l'API getMe."""
    if _username_cache["value"] is not None:
        return _username_cache["value"] or None
    token = current_app.config.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        return None
    try:
        resp = requests.get(f"{API_BASE.format(token=token)}/getMe", timeout=10)
        username = (resp.json().get("result") or {}).get("username")
    except requests.RequestException:
        current_app.logger.exception("telegram getMe error")
        username = None
    _username_cache["value"] = username or ""
    return username
