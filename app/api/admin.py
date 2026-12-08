from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request

from app.extensions import db
from app.models.content import ContentItem
from app.models.subscription import Payment, PaymentStatus, Subscription
from app.models.user import User

admin_bp = Blueprint("admin", __name__)


def require_admin(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        token = auth.removeprefix("Bearer ").strip()
        if token != current_app.config["ADMIN_TOKEN"]:
            return jsonify(error="unauthorized"), 401
        return view(*args, **kwargs)

    return wrapped


@admin_bp.get("/users")
@require_admin
def list_users():
    users = User.query.order_by(User.created_at.desc()).limit(200).all()
    return jsonify(users=[u.to_dict() for u in users])


@admin_bp.get("/users/<public_id>")
@require_admin
def get_user(public_id):
    user = User.query.filter_by(public_id=public_id).first()
    if user is None:
        return jsonify(error="not found"), 404
    return jsonify(user=user.to_dict())


@admin_bp.patch("/users/<public_id>")
@require_admin
def update_user(public_id):
    user = User.query.filter_by(public_id=public_id).first()
    if user is None:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    if "email" in data:
        user.email = data["email"]
    if "pseudo" in data:
        user.pseudo = data["pseudo"]
    if "blocked" in data:
        from app.models.user import SubscriptionStatus

        user.status = SubscriptionStatus.BLOCKED if data["blocked"] else SubscriptionStatus.EXPIRED
    db.session.commit()
    return jsonify(user=user.to_dict())


@admin_bp.post("/users/<public_id>/premium")
@require_admin
def grant_premium(public_id):
    user = User.query.filter_by(public_id=public_id).first()
    if user is None:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    period_key = data.get("period", "1m")
    try:
        label = user.activate_premium(period_key)
    except KeyError:
        return jsonify(error=f"formule inconnue: {period_key}"), 400
    db.session.commit()
    return jsonify(user=user.to_dict(), granted=label)


@admin_bp.get("/payments")
@require_admin
def list_payments():
    status = request.args.get("status")
    query = Payment.query.order_by(Payment.created_at.desc())
    if status:
        query = query.filter_by(status=PaymentStatus(status))
    payments = query.limit(200).all()
    return jsonify(payments=[p.to_dict() for p in payments])


@admin_bp.post("/payments/<public_id>/approve")
@require_admin
def approve_payment(public_id):
    payment = Payment.query.filter_by(public_id=public_id).first()
    if payment is None:
        return jsonify(error="not found"), 404
    if payment.status != PaymentStatus.PENDING:
        return jsonify(error=f"paiement déjà traité: {payment.status.value}"), 409
    label = payment.approve()
    bot = _bot()
    bot.send_message(
        payment.user.platform.value,
        payment.user.platform_user_id,
        f"🎉 Paiement validé ! Ton abonnement *{label}* est actif jusqu'au "
        f"{payment.user.premium_until:%d/%m/%Y}. Bon amusement ! 🚀",
    )
    return jsonify(payment=payment.to_dict())


@admin_bp.post("/payments/<public_id>/reject")
@require_admin
def reject_payment(public_id):
    payment = Payment.query.filter_by(public_id=public_id).first()
    if payment is None:
        return jsonify(error="not found"), 404
    payment.reject()
    return jsonify(payment=payment.to_dict())


@admin_bp.get("/subscriptions")
@require_admin
def list_subscriptions():
    subs = Subscription.query.order_by(Subscription.started_at.desc()).limit(200).all()
    return jsonify(subscriptions=[s.to_dict() for s in subs])


@admin_bp.get("/stats")
@require_admin
def stats():
    from app.models.user import SubscriptionStatus

    total = User.query.count()
    trial = User.query.filter_by(status=SubscriptionStatus.TRIAL).count()
    premium = User.query.filter_by(status=SubscriptionStatus.PREMIUM).count()
    pending = Payment.query.filter_by(status=PaymentStatus.PENDING).count()
    return jsonify(users=total, trial=trial, premium=premium, pending_payments=pending)


def _bot():
    from app.bot.core import BotCore

    return BotCore()


CONTENT_TYPES = {"quiz", "course", "riddle", "motivation"}


@admin_bp.get("/content")
@require_admin
def list_content():
    query = ContentItem.query.order_by(ContentItem.id.desc())
    item_type = request.args.get("type")
    subject = request.args.get("subject")
    if item_type:
        query = query.filter_by(item_type=item_type)
    if subject:
        query = query.filter_by(subject=subject)
    items = query.limit(500).all()
    return jsonify(content=[i.to_dict() for i in items])


@admin_bp.post("/content")
@require_admin
def create_content():
    data = request.get_json(silent=True) or {}
    item_type = (data.get("type") or "").strip()
    if item_type not in CONTENT_TYPES:
        return jsonify(error=f"type invalide, valeurs: {sorted(CONTENT_TYPES)}"), 400
    payload = data.get("payload")
    if payload in (None, "", {}):
        return jsonify(error="payload requis"), 400
    item = ContentItem(
        item_type=item_type,
        subject=(data.get("subject") or None),
        payload=payload,
        active=bool(data.get("active", True)),
    )
    db.session.add(item)
    db.session.commit()
    return jsonify(content=item.to_dict()), 201


@admin_bp.patch("/content/<int:item_id>")
@require_admin
def update_content(item_id):
    item = ContentItem.query.get(item_id)
    if item is None:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    if "subject" in data:
        item.subject = data["subject"] or None
    if "payload" in data and data["payload"] not in (None, "", {}):
        item.payload = data["payload"]
    if "active" in data:
        item.active = bool(data["active"])
    db.session.commit()
    return jsonify(content=item.to_dict())


@admin_bp.delete("/content/<int:item_id>")
@require_admin
def delete_content(item_id):
    item = ContentItem.query.get(item_id)
    if item is None:
        return jsonify(error="not found"), 404
    db.session.delete(item)
    db.session.commit()
    return jsonify(ok=True)
