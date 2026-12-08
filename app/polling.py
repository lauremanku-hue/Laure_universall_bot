"""Mode polling Telegram : aucun domaine ni HTTPS requis.

Le bot interroge Telegram (getUpdates) au lieu de recevoir des webhooks.
Lancement : python -m app.polling
"""
import time

import requests

from app import create_app
from app.bot.adapters import IncomingMessage
from app.bot.core import BotCore
from app.bot.groups import group_command_text


def process_update(
    data: dict, bot: BotCore | None = None, bot_username: str | None = None
) -> list[str]:
    message = data.get("message") or data.get("edited_message")
    if not message:
        return []
    chat = message.get("chat", {})
    text = group_command_text(
        message.get("text", "") or "", chat.get("type", "private"), bot_username
    )
    if text is None:
        return []
    from_user = message.get("from", {})
    incoming = IncomingMessage(
        platform="telegram",
        platform_user_id=str(chat.get("id")),
        display_name=from_user.get("first_name") or from_user.get("username"),
        text=text,
        raw=data,
    )
    bot = bot or BotCore()
    return bot.handle(incoming)


def run_polling() -> None:
    app = create_app()
    token = app.config["TELEGRAM_BOT_TOKEN"]
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN manquant : renseigne-le dans .env")

    api = f"https://api.telegram.org/bot{token}"
    try:
        requests.post(f"{api}/deleteWebhook", json={"drop_pending_updates": False}, timeout=15)
    except requests.RequestException:
        pass

    from app.bot.adapters.telegram_adapter import get_bot_username

    bot = BotCore()
    offset = 0
    with app.app_context():
        bot_username = get_bot_username()
        print("LAURE-UNIVERSEL a l'ecoute (Telegram polling). Ctrl+C pour arreter.")
        while True:
            try:
                resp = requests.post(
                    f"{api}/getUpdates",
                    json={"offset": offset, "timeout": 30},
                    timeout=40,
                )
                data = resp.json()
            except requests.RequestException:
                time.sleep(5)
                continue
            if not data.get("ok"):
                print("Erreur Telegram :", str(data)[:200])
                time.sleep(5)
                continue
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                try:
                    process_update(update, bot, bot_username)
                except Exception:
                    app.logger.exception("polling update error")


if __name__ == "__main__":
    run_polling()
