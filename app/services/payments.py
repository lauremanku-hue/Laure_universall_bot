import uuid

from flask import current_app

from app.extensions import db
from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.services import momo


def initiate_auto_payment(user, period_key: str, phone: str):
    """Lance un encaissement MoMo. Retourne (payment, message_erreur)."""
    period_key = (period_key or "").lower().strip()
    if period_key not in current_app.config.get("MOMO_PRICES", MOMO_PRICES):
        return None, "Formule inconnue. Formules : 2w, 1m, 3m, 6m, 1y, 2y."

    msisdn = momo.normalize_msisdn(phone or user.phone or "")
    if not msisdn:
        return None, "Envoie `payer <formule> momo <ton numéro>` (ex : payer 1m momo 6XXXXXXXX)."

    amount = MOMO_PRICES[period_key]
    currency = current_app.config["MOMO_CURRENCY"]
    external_id = str(uuid.uuid4())

    reference_id, error = momo.request_to_pay(amount=amount, payer_msisdn=msisdn, external_id=external_id)
    if error == "config_momo_absente":
        return None, (
            "Le paiement automatique n'est pas encore activé. "
            "Utilise le paiement manuel : `payer <formule> <ta référence>`."
        )
    if reference_id is None:
        return None, "La demande MoMo a échoué. Réessaie ou passe par le paiement manuel."

    payment = Payment(
        user=user,
        period_key=period_key,
        method=PaymentMethod.AUTO,
        status=PaymentStatus.PENDING,
        amount=amount,
        currency=currency,
        payer_phone=msisdn,
        provider_ref=reference_id,
        reference=external_id,
    )
    user.phone = msisdn
    db.session.add(payment)
    db.session.commit()

    from app.tasks.celery_app import poll_momo_payment

    poll_momo_payment.apply_async((payment.public_id,), countdown=15)
    return payment, None


MOMO_PRICES = {
    "2w": 1500,
    "1m": 2500,
    "3m": 6000,
    "6m": 10000,
    "1y": 18000,
    "2y": 30000,
}
