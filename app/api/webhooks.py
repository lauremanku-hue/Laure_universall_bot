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
    chat = message.get("chat", {})
    from_user = message.get("from", {})
    incoming = IncomingMessage(
        platform="telegram",
        platform_user_id=str(chat.get("id")),
        display_name=from_user.get("first_name") or from_user.get("username"),
        text=message.get("text", "") or "",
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
        from_user = payload.get("from") or payload.get("chat", {}).get("id")
        if not from_user:
            continue
        incoming = IncomingMessage(
            platform="whatsapp",
            platform_user_id=str(from_user).split("@")[0].replace("+", ""),
            display_name=(payload.get("contact") or {}).get("name"),
            text=payload.get("body", "") or "",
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


@webhooks_bp.post("/webhooks/momo")
def momo_webhook():
    """Callback MTN MoMo : on relance immédiatement la vérification du statut.

    Le payload de l'opérateur n'est pas cru : le statut est toujours
    re-vérifié côté API MoMo (poll_momo_payment).
    """
    data = request.get_json(silent=True) or {}
    reference_id = data.get("referenceId") or data.get("reference_id")
    if not reference_id:
        return jsonify(ok=False, error="referenceId manquant"), 400
    from app.models.subscription import Payment
    from app.tasks.celery_app import poll_momo_payment

    payment = Payment.query.filter_by(provider_ref=reference_id).first()
    if payment is None:
        return jsonify(ok=True, note="paiement inconnu")
    poll_momo_payment.delay(payment.public_id)
    return jsonify(ok=True)
