from flask import Blueprint, current_app, jsonify, request

from app.bot.adapters import IncomingMessage
from app.bot.core import BotCore

webhooks_bp = Blueprint("webhooks", __name__)
bot = BotCore()


@webhooks_bp.post("/webhooks/telegram")
def telegram_webhook():
    data = request.get_json(silent=True) or {}
    message = data.get("message") or data.get("edited_message")
    if not message:
        return jsonify(ok=True)
    from app.bot.adapters.telegram_adapter import get_bot_username
    from app.bot.groups import group_command_text

    chat = message.get("chat", {})
    text = group_command_text(
        message.get("text", "") or "",
        chat.get("type", "private"),
        get_bot_username(),
    )
    if text is None:
        return jsonify(ok=True, note="message de groupe ignore")
    from_user = message.get("from", {})
    incoming = IncomingMessage(
        platform="telegram",
        platform_user_id=str(chat.get("id")),
        display_name=from_user.get("first_name") or from_user.get("username"),
        text=text,
        raw=data,
    )
    responses = bot.handle(incoming)
    return jsonify(ok=True, responses=responses)


@webhooks_bp.post("/webhooks/wassenger")
def wassenger_webhook():
    data = request.get_json(silent=True) or {}
    events = data if isinstance(data, list) else [data]
    for event in events:
        payload = event.get("data", event)
        if event.get("event") not in (None, "message", "message:inbound"):
            continue
        chat = payload.get("chat") or {}
        chat_id = str(chat.get("id") or "")
        is_group = chat_id.endswith("@g.us") or chat.get("type") == "group"
        text = payload.get("body", "") or ""
        if is_group:
            # Dans un groupe : repondre au groupe, et uniquement si le bot
            # est mentionne (numero configure) ou qu'il s'agit d'une commande.
            bot_number = current_app.config.get("WHATSAPP_BOT_NUMBER", "")
            mentioned = bool(bot_number) and (
                bot_number in text or f"@{bot_number}" in text
            )
            if not (mentioned or text.strip().startswith("/")):
                continue
            if bot_number:
                text = text.replace(f"@{bot_number}", " ").replace(bot_number, " ")
            from_user = chat_id
        else:
            from_user = payload.get("from") or chat_id
        if not from_user:
            continue
        incoming = IncomingMessage(
            platform="whatsapp",
            platform_user_id=str(from_user).split("@")[0].replace("+", "")
            if not is_group
            else from_user,
            display_name=(payload.get("contact") or {}).get("name"),
            text=text,
            raw=event,
        )
        bot.handle(incoming)
    return jsonify(ok=True)


@webhooks_bp.get("/webhooks/facebook")
def facebook_verify():
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge", "")
    if token == current_app.config["FACEBOOK_VERIFY_TOKEN"]:
        return challenge, 200
    return "forbidden", 403


@webhooks_bp.post("/webhooks/facebook")
def facebook_webhook():
    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for messaging in entry.get("messaging", []):
            sender_id = (messaging.get("sender") or {}).get("id")
            message_text = ((messaging.get("message") or {}).get("text")) or ""
            if not sender_id or not message_text:
                continue
            incoming = IncomingMessage(
                platform="facebook",
                platform_user_id=sender_id,
                text=message_text,
                raw=data,
            )
            bot.handle(incoming)
    return jsonify(ok=True)


@webhooks_bp.post("/webhooks/tiktok")
def tiktok_webhook():
    data = request.get_json(silent=True) or {}
    comment = ((data.get("event") or {}).get("comment") or {})
    text = comment.get("text", "")
    if text:
        incoming = IncomingMessage(
            platform="tiktok",
            platform_user_id=str(comment.get("user_id", data.get("id", "unknown"))),
            display_name=comment.get("nickname"),
            text=text,
            raw=data,
        )
        bot.handle(incoming)
    return jsonify(ok=True, note="tiktok: envoi de messages indisponible via l'API publique")


@webhooks_bp.get("/webhooks/whatsapp")
def whatsapp_cloud_verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == current_app.config["FACEBOOK_VERIFY_TOKEN"]:
        return challenge or "", 200
    return jsonify(ok=False), 403


@webhooks_bp.post("/webhooks/whatsapp")
def whatsapp_cloud_webhook():
    """Messages entrants de l'API officielle WhatsApp Cloud (Meta)."""
    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {}) or {}
            contacts = value.get("contacts") or [{}]
            display_name = ((contacts[0] or {}).get("profile") or {}).get("name")
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue
                sender = msg.get("from")
                if not sender:
                    continue
                incoming = IncomingMessage(
                    platform="whatsapp",
                    platform_user_id=str(sender),
                    display_name=display_name,
                    text=(msg.get("text") or {}).get("body", "") or "",
                    raw=data,
                )
                bot.handle(incoming)
    return jsonify(ok=True)


@webhooks_bp.post("/webhooks/orange")
def orange_webhook():
    """Notification Orange Money (notif_url).

    Le payload n'est pas cru : on retrouve le paiement par notif_token puis
    on re-vérifie le statut côté API Orange (poll_orange_payment).
    """
    data = request.get_json(silent=True) or {}
    notif_token = data.get("notif_token") or data.get("notifToken")
    if not notif_token:
        return jsonify(ok=False, error="notif_token manquant"), 400
    from app.models.subscription import Payment
    from app.tasks.celery_app import poll_orange_payment

    payment = Payment.query.filter_by(notif_token=notif_token).first()
    if payment is None:
        return jsonify(ok=True, note="paiement inconnu")
    poll_orange_payment.delay(payment.public_id)
    return jsonify(ok=True)


@webhooks_bp.post("/webhooks/notchpay")
def notchpay_webhook():
    """Notification NotchPay (agregateur Orange Money/MTN).

    La signature HMAC-SHA256 (entete notchpay-signature) est verifiee avant
    traitement, puis le statut est re-confirme cote API (poll task).
    """
    from app.services import notchpay as notchpay_service

    raw = request.get_data() or b""
    signature = request.headers.get("notchpay-signature", "")
    if not notchpay_service.verify_webhook_signature(raw, signature):
        return jsonify(ok=False, error="signature invalide"), 400

    data = request.get_json(silent=True) or {}
    event = str(data.get("event") or data.get("type") or "").lower()
    transaction = data.get("transaction") or (data.get("data") or {}).get("transaction") or {}
    reference = transaction.get("reference") or data.get("reference")
    if not reference or event not in (
        "payment.complete",
        "payment.completed",
        "payment.success",
        "payment.failed",
        "payment.cancelled",
        "payment.canceled",
    ):
        return jsonify(ok=True, note="evenement ignore")

    from app.models.subscription import Payment
    from app.tasks.celery_app import poll_orange_payment

    payment = Payment.query.filter_by(provider_ref=str(reference)).first()
    if payment is None:
        payment = Payment.query.filter_by(reference=str(reference)).first()
    if payment is None:
        return jsonify(ok=True, note="paiement inconnu")
    poll_orange_payment.delay(payment.public_id)
    return jsonify(ok=True)
