from unittest.mock import patch

from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.models.user import Platform, User
from app.services import momo, payments


def make_user(db, uid="momo1"):
    user = User(platform=Platform.TELEGRAM, platform_user_id=uid, display_name="Laure")
    db.session.add(user)
    db.session.commit()
    return user


def test_normalize_msisdn():
    assert momo.normalize_msisdn("686683246") == "237686683246"
    assert momo.normalize_msisdn("+237 686 683 246") == "237686683246"
    assert momo.normalize_msisdn("") == ""


def test_initiate_auto_payment(db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_momo_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.momo.request_to_pay",
        lambda amount, payer_msisdn, external_id: ("ref-123", None),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "1m", "686683246")
    assert error is None
    assert payment.status == PaymentStatus.PENDING
    assert payment.method == PaymentMethod.AUTO
    assert payment.payer_phone == "237686683246"
    assert payment.provider_ref == "ref-123"
    assert payment.amount == payments.MOMO_PRICES["1m"]
    assert user.phone == "237686683246"


def test_initiate_requires_configured_momo(db, app, monkeypatch):
    monkeypatch.setattr(
        "app.services.momo.request_to_pay",
        lambda amount, payer_msisdn, external_id: (None, "config_momo_absente"),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "1m", "686683246")
    assert payment is None
    assert "manuel" in error


def test_initiate_invalid_period(db, app):
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "5y", "686683246")
    assert payment is None
    assert "Formule inconnue" in error


def test_webhook_activates_premium(client, db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_momo_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.momo.request_to_pay",
        lambda amount, payer_msisdn, external_id: ("ref-ok", None),
    )
    user = make_user(db)
    payment, _ = payments.initiate_auto_payment(user, "1m", "686683246")

    monkeypatch.setattr("app.services.momo.get_status", lambda ref: "SUCCESSFUL")
    monkeypatch.setattr("app.tasks.celery_app._flask_app", lambda: app)
    response = client.post("/webhooks/momo", json={"referenceId": "ref-ok"})
    assert response.status_code == 200

    from app.tasks.celery_app import poll_momo_payment

    poll_momo_payment.run(payment.public_id)

    from app.extensions import db as _db

    _db.session.expire_all()
    payment = Payment.query.filter_by(public_id=payment.public_id).first()
    assert user.is_premium
    assert payment.status == PaymentStatus.APPROVED
    assert payment.subscription is not None


def test_poll_failed_rejects(client, db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_momo_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.momo.request_to_pay",
        lambda amount, payer_msisdn, external_id: ("ref-ko", None),
    )
    user = make_user(db)
    payment, _ = payments.initiate_auto_payment(user, "2w", "686683246")

    monkeypatch.setattr("app.services.momo.get_status", lambda ref: "FAILED")
    monkeypatch.setattr("app.tasks.celery_app._flask_app", lambda: app)
    from app.tasks.celery_app import poll_momo_payment

    poll_momo_payment.run(payment.public_id)

    from app.extensions import db as _db

    _db.session.expire_all()
    payment = Payment.query.filter_by(public_id=payment.public_id).first()
    assert payment.status == PaymentStatus.REJECTED
    assert not user.is_premium


def test_momo_webhook_unknown_reference(client, db):
    response = client.post("/webhooks/momo", json={"referenceId": "inconnu"})
    assert response.status_code == 200


def test_momo_webhook_missing_reference(client, db):
    response = client.post("/webhooks/momo", json={})
    assert response.status_code == 400
