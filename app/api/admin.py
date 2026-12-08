from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request

from app.extensions import db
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
