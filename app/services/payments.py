import uuid

from flask import current_app

from app.extensions import db
from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.services import notchpay, orange_money


def initiate_auto_payment(user, period_key: str, phone: str = ""):
    """Cree une session de paiement auto (Orange Money ou agregateur). Retourne (payment, message_erreur)."""
    period_key = (period_key or "").lower().strip()
    if period_key not in OM_PRICES:
        return None, "Formule inconnue. Formules : 2w, 1m, 3m, 6m, 1y, 2y."

    msisdn = orange_money.normalize_msisdn(phone or user.phone or "")
    if msisdn:
        user.phone = msisdn

    order_id = f"LAURE-{uuid.uuid4().hex[:12].upper()}"
    provider = current_app.config.get("PAYMENT_PROVIDER", "orange")
    if provider == "notchpay":
        return _initiate_notchpay(user, period_key, order_id, msisdn)
    return _initiate_orange(user, period_key, order_id, msisdn)


def _initiate_orange(user, period_key: str, order_id: str, msisdn: str):
    payment_url, pay_token, notif_token, error = orange_money.create_web_payment(
        amount=OM_PRICES[period_key], order_id=order_id
    )
    if error == "config_orange_absente":
        return None, (
            "Le paiement automatique n'est pas encore activé. "
            "Utilise le paiement manuel : `payer <formule> <ta référence>`."
        )
    if payment_url is None:
        return None, "La demande Orange Money a échoué. Réessaie ou passe par le paiement manuel."

    payment = Payment(
        user=user,
        period_key=period_key,
        method=PaymentMethod.AUTO,
        status=PaymentStatus.PENDING,
        amount=OM_PRICES[period_key],
        currency=current_app.config["ORANGE_CURRENCY"],
        payer_phone=msisdn or None,
        provider_ref=pay_token,
        notif_token=notif_token,
        payment_url=payment_url,
        provider="orange",
        reference=order_id,
    )
    db.session.add(payment)
    db.session.commit()

    from app.tasks.celery_app import poll_orange_payment

    poll_orange_payment.apply_async((payment.public_id,), countdown=20)
    return payment, None


def _initiate_notchpay(user, period_key: str, order_id: str, msisdn: str):
    payment_url, txn_ref, error = notchpay.create_payment(
        amount=OM_PRICES[period_key],
        reference=order_id,
        description=f"Abonnement LAURE-UNIVERSEL {period_key}",
        phone=msisdn,
    )
    if error == "config_notchpay_absente":
        return None, (
            "Le paiement automatique n'est pas encore activé. "
            "Utilise le paiement manuel : `payer <formule> <ta référence>`."
        )
    if payment_url is None:
        return None, "La demande de paiement a échoué. Réessaie ou passe par le paiement manuel."

    payment = Payment(
        user=user,
        period_key=period_key,
        method=PaymentMethod.AUTO,
        status=PaymentStatus.PENDING,
        amount=OM_PRICES[period_key],
        currency=current_app.config["NOTCHPAY_CURRENCY"],
        payer_phone=msisdn or None,
        provider_ref=txn_ref,
        payment_url=payment_url,
        provider="notchpay",
        reference=order_id,
    )
    db.session.add(payment)
    db.session.commit()

    from app.tasks.celery_app import poll_orange_payment

    poll_orange_payment.apply_async((payment.public_id,), countdown=20)
    return payment, None


OM_PRICES = {
    "2w": 1500,
    "1m": 2500,
    "3m": 6000,
    "6m": 10000,
    "1y": 18000,
    "2y": 30000,
}
