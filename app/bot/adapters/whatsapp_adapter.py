import requests

from flask import current_app

from app.bot.adapters.base import BaseAdapter

API_URL = "https://api.wassenger.com/v1/messages"


class WhatsAppAdapter(BaseAdapter):
    """Adaptateur WhatsApp via Wassenger."""

    platform_name = "whatsapp"

    def _headers(self) -> dict:
        return {
            "Token": current_app.config["WASSENGER_API_KEY"],
            "Device": current_app.config["WASSENGER_DEVICE"],
            "Content-Type": "application/json",
        }

    @staticmethod
    def _target(platform_user_id: str) -> dict:
        """Destinataire : chatId pour un groupe (@g.us), phone sinon."""
        if "@" in str(platform_user_id):
            return {"chatId": platform_user_id}
        return {"phone": platform_user_id}

    def send_text(self, platform_user_id: str, text: str) -> bool:
        if not current_app.config["WASSENGER_API_KEY"]:
            return False
        try:
            resp = requests.post(
                API_URL,
                headers=self._headers(),
                json={**self._target(platform_user_id), "message": text},
                timeout=20,
            )
            return resp.status_code < 400
        except requests.RequestException:
            current_app.logger.exception("wassenger send error")
            return False

    def send_file(self, platform_user_id: str, file_path: str, caption: str = "") -> bool:
        if not current_app.config["WASSENGER_API_KEY"]:
            return False
        try:
            with open(file_path, "rb") as fh:
                resp = requests.post(
                    API_URL + "/media",
                    headers=self._headers(),
                    data={**self._target(platform_user_id), "message": caption},
                    files={"file": fh},
                    timeout=120,
                )
            return resp.status_code < 400
        except (OSError, requests.RequestException):
            current_app.logger.exception("wassenger send_file error")
            return False
