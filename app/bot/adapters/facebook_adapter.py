import requests

from flask import current_app

from app.bot.adapters.base import BaseAdapter

GRAPH_URL = "https://graph.facebook.com/v19.0/me/messages"


class FacebookAdapter(BaseAdapter):
    platform_name = "facebook"

    def send_text(self, platform_user_id: str, text: str) -> bool:
        token = current_app.config["FACEBOOK_PAGE_TOKEN"]
        if not token:
            return False
        try:
            resp = requests.post(
                GRAPH_URL,
                params={"access_token": token},
                json={
                    "recipient": {"id": platform_user_id},
                    "message": {"text": text},
                    "messaging_type": "RESPONSE",
                },
                timeout=20,
            )
            return resp.status_code < 400
        except requests.RequestException:
            current_app.logger.exception("facebook send error")
            return False

    def send_file(self, platform_user_id: str, file_path: str, caption: str = "") -> bool:
        return self.send_text(platform_user_id, caption or "Fichier disponible sur demande.")
