import json
from datetime import datetime, timedelta, timezone

from celery import Celery
from celery.schedules import crontab
from flask import current_app

from config import Config

celery = Celery("laure_universel", broker=Config.CELERY_BROKER_URL, backend=Config.CELERY_RESULT_BACKEND)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    beat_schedule={
        "daily-trial-expiry-sweep": {
            "task": "app.tasks.celery_app.sweep_expired_trials",
            "schedule": crontab(hour=8, minute=0),
        },
        "pending-auto-payments-sweep": {
            "task": "app.tasks.celery_app.sweep_pending_auto_payments",
            "schedule": crontab(minute="*/5"),
        }
    },
)


def _flask_app():
    from app import create_app

    return create_app()


@celery.task(name="app.tasks.celery_app.schedule_auto_reply")
def schedule_auto_reply(platform: str, platform_user_id: str):
    """Programme l'auto-réponse après 2 minutes d'inactivité de l'utilisateur.

    Si l'utilisateur écrit à nouveau entre-temps, la clé d'activité est
    rafraîchie par le webhook et la réponse est annulée.
    """
    from app.extensions import get_redis

    app = _flask_app()
    with app.app_context():
        redis = get_redis()
        delay = app.config["AUTO_REPLY_DELAY_SECONDS"]
        key = f"auto_reply:{platform}:{platform_user_id}"
        redis.set(key, "pending", ex=delay)
        send_inactivity_reply.apply_async((platform, platform_user_id), countdown=delay)


@celery.task(name="app.tasks.celery_app.send_inactivity_reply")
def send_inactivity_reply(platform: str, platform_user_id: str):
    from app.extensions import get_redis
    from app.bot.core import BotCore

    app = _flask_app()
    with app.app_context():
        redis = get_redis()
        key = f"auto_reply:{platform}:{platform_user_id}"
        if redis.get(key) != b"pending":
            return f"annulé ({platform}:{platform_user_id})"
        redis.delete(key)
        message = (
            "👋 Toujours là ? Je peux t'aider : quiz, cours, devinettes, "
            "téléchargements... Tape *aide* pour découvrir tout ça !"
        )
        BotCore().send_message(platform, platform_user_id, message)
        return f"envoyé ({platform}:{platform_user_id})"


@celery.task(name="app.tasks.celery_app.notify_admin_payment")
def notify_admin_payment(user_public_id: str, payment_public_id: str, period_key: str, reference: str):
    """Notifie l'admin qu'un paiement manuel attend sa validation."""
    from app.models.user import User

    app = _flask_app()
    with app.app_context():
        from app.extensions import db

        user = User.query.filter_by(public_id=user_public_id).first()
        if user is None:
            return "utilisateur introuvable"
        text = (
            f"💸 *Nouveau paiement à valider*\n\n"
            f"Utilisateur : {user.display_name or user.public_id} ({user.platform.value})\n"
            f"Formule : {period_key}\n"
            f"Référence : {reference or '—'}\n"
            f"ID paiement : `{payment_public_id}`"
        )
        bot = _build_bot()
        for admin_id in current_app.config["ADMIN_CHAT_IDS"]:
            bot.send_message(user.platform.value, admin_id, text)
        db.session.commit()
        return "notifié"


@celery.task(name="app.tasks.celery_app.sweep_expired_trials")
def sweep_expired_trials():
    """Marque quotidiennement les essais arrivés à échéance (métriques/logs)."""
    from app.models.user import SubscriptionStatus, User

    app = _flask_app()
    with app.app_context():
        from app.extensions import db

        expired = 0
        for user in User.query.filter_by(status=SubscriptionStatus.TRIAL).all():
            if user.subscription_status == SubscriptionStatus.EXPIRED:
                expired += 1
        current_app.logger.info("sweep_expired_trials: %s expirés", expired)
        return expired


def _build_bot():
    from app.bot.core import BotCore

    return BotCore()


@celery.task(name="app.tasks.celery_app.poll_orange_payment")
def poll_orange_payment(payment_public_id: str, attempt: int = 0):
    """Interroge Orange Money et active/annule le premium selon le résultat."""
    from app.extensions import db
    from app.models.subscription import Payment, PaymentStatus
    from app.models.user import aware
    from app.services import notchpay, orange_money

    app = _flask_app()
    with app.app_context():
        payment = Payment.query.filter_by(public_id=payment_public_id).first()
        if payment is None or payment.status != PaymentStatus.PENDING:
            return f"ignor\u00e9 ({payment_public_id})"

        if payment.provider == "notchpay":
            status = notchpay.get_payment_status(payment.provider_ref)
        else:
            status = orange_money.get_transaction_status(
                order_id=payment.reference,
                amount=payment.amount,
                pay_token=payment.provider_ref,
            )
        if status == "SUCCESS":
            label = payment.approve()
            _notify_user(
                payment,
                f"\U0001f389 Paiement re\u00e7u ! Ton abonnement *{label}* est actif jusqu'au "
                f"{aware(payment.user.premium_until):%d/%m/%Y}. Bon amusement ! \U0001f680",
            )
            return "activ\u00e9"
        if status in ("FAILED", "EXPIRED", "CANCELLED"):
            payment.reject()
            _notify_user(
                payment,
                "\u274c Le paiement a \u00e9chou\u00e9 ou a \u00e9t\u00e9 annul\u00e9. "
                "R\u00e9essaie avec `payer <formule> om` ou passe par le paiement manuel.",
            )
            return "\u00e9chou\u00e9"

        if attempt < 3:
            poll_orange_payment.apply_async(
                (payment_public_id, attempt + 1), countdown=30
            )
            return f"en attente (essai {attempt + 1})"
        return "toujours en attente (le sweep prendra le relais)"


@celery.task(name="app.tasks.celery_app.sweep_pending_auto_payments")
def sweep_pending_auto_payments():
    """Expire les paiements auto restés sans réponse plus de 30 minutes."""
    from datetime import timedelta

    from app.extensions import db
    from app.models.subscription import Payment, PaymentMethod, PaymentStatus
    from app.models.user import aware, utcnow

    app = _flask_app()
    with app.app_context():
        cutoff = utcnow() - timedelta(minutes=30)
        expired = 0
        pending = Payment.query.filter_by(
            method=PaymentMethod.AUTO, status=PaymentStatus.PENDING
        ).all()
        for payment in pending:
            if aware(payment.created_at) < cutoff:
                payment.reject()
                _notify_user(
                    payment,
                    "⌛ Le lien de paiement a expiré sans confirmation. "
                    "Relance avec `payer <formule> om`.",
                )
                expired += 1
        return expired


def _notify_user(payment, text: str):
    from app.bot.core import BotCore

    BotCore().send_message(payment.user.platform.value, payment.user.platform_user_id, text)
