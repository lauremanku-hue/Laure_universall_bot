import requests

from flask import current_app

from app.bot.adapters.base import BaseAdapter

GRAPH_BASE = "https://graph.facebook.com/v20.0"


class WhatsAppCloudAdapter(BaseAdapter):
    """WhatsApp via l'API officielle Meta Cloud API (gratuite).

    Alternative a Wassenger : pas de passerelle tierce, mais les groupes
    WhatsApp ne sont pas supportes par Meta (conversations privees uniquement).
    """

    platform_name = "whatsapp"

    def _credentials(self) -> tuple[str, str] | None:
        token = current_app.config.get("WHATSAPP_CLOUD_TOKEN", "")
        phone_id = current_app.config.get("WHATSAPP_PHONE_NUMBER_ID", "")
        if not (token and phone_id):
            return None
        return token, phone_id

    def send_text(self, platform_user_id: str, text: str) -> bool:
        creds = self._credentials()
        if creds is None:
            return False
        token, phone_id = creds
        try:
            resp = requests.post(
                f"{GRAPH_BASE}/{phone_id}/messages",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "messaging_product": "whatsapp",
                    "to": platform_user_id,
                    "type": "text",
                    "text": {"body": text},
                },
                timeout=20,
            )
            if resp.status_code >= 400:
                current_app.logger.error(
                    "whatsapp cloud %s: %s", resp.status_code, resp.text[:300]
                )
                return False
            return True
        except requests.RequestException:
            current_app.logger.exception("whatsapp cloud send_text error")
            return False

    def send_file(self, platform_user_id: str, file_path: str, caption: str = "") -> bool:
        creds = self._credentials()
        if creds is None:
            return False
        token, phone_id = creds
        try:
            with open(file_path, "rb") as fh:
                resp = requests.post(
                    f"{GRAPH_BASE}/{phone_id}/messages",
                    headers={"Authorization": f"Bearer {token}"},
                    data={
                        "messaging_product": "whatsapp",
                        "to": platform_user_id,
                        "type": "document",
                        "caption": caption,
                    },
                    files={"file": fh},
                    timeout=120,
                )
            return resp.status_code < 400
        except (OSError, requests.RequestException):
            current_app.logger.exception("whatsapp cloud send_file error")
            return False
