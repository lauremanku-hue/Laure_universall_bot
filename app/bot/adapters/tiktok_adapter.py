from app.bot.adapters.base import BaseAdapter


class TikTokAdapter(BaseAdapter):
    """L'API TikTok n'offre pas de messagerie bot publique ouverte.

    L'envoi passe par l'API Business / Messaging (accès sur demande).
    Ce stub journalise et prépare l'intégration future.
    """

    platform_name = "tiktok"

    def send_text(self, platform_user_id: str, text: str) -> bool:
        return False

    def send_file(self, platform_user_id: str, file_path: str, caption: str = "") -> bool:
        return False
