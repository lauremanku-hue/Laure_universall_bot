from app.extensions import db as _db
from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.models.user import Platform, User
from app.services import orange_money, payments


def make_user(db, uid="om1"):
    user = User(platform=Platform.TELEGRAM, platform_user_id=uid, display_name="Laure")
    db.session.add(user)
    db.session.commit()
    return user


def test_normalize_msisdn():
    assert orange_money.normalize_msisdn("659867487") == "237659867487"
    assert orange_money.normalize_msisdn("686683246") == "237686683246"
    assert orange_money.normalize_msisdn("+237 686 683 246") == "237686683246"
    assert orange_money.normalize_msisdn("") == ""


def test_initiate_auto_payment(db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.orange_money.create_web_payment",
        lambda amount, order_id, reference="LAURE-UNIVERSEL": (
            "https://pay.example/xyz",
            "pay-token-1",
            "notif-token-1",
            None,
        ),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "1m", "659867487")
    assert error is None
    assert payment.status == PaymentStatus.PENDING
    assert payment.method == PaymentMethod.AUTO
    assert payment.payment_url == "https://pay.example/xyz"
    assert payment.provider_ref == "pay-token-1"
    assert payment.notif_token == "notif-token-1"
    assert payment.reference.startswith("LAURE-")
    assert payment.amount == payments.OM_PRICES["1m"]
    assert user.phone == "237659867487"


def test_initiate_without_phone_still_works(db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.orange_money.create_web_payment",
        lambda amount, order_id, reference="LAURE-UNIVERSEL": (
            "https://pay.example/abc",
            "pt",
            "nt",
            None,
        ),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "2w", "")
    assert error is None
    assert payment.payer_phone is None


def test_initiate_requires_configured_orange(db, app, monkeypatch):
    monkeypatch.setattr(
        "app.services.orange_money.create_web_payment",
        lambda amount, order_id, reference="LAURE-UNIVERSEL": (
            None,
            None,
            None,
            "config_orange_absente",
        ),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "1m", "659867487")
    assert payment is None
    assert "manuel" in error


def test_initiate_invalid_period(db, app):
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "5y", "659867487")
    assert payment is None
    assert "Formule inconnue" in error


def test_notif_webhook_activates_premium(client, db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.orange_money.create_web_payment",
        lambda amount, order_id, reference="LAURE-UNIVERSEL": (
            "https://pay.example/ok",
            "pt-ok",
            "nt-ok",
            None,
        ),
    )
    user = make_user(db)
    payment, _ = payments.initiate_auto_payment(user, "1m", "686683246")

    monkeypatch.setattr(
        "app.services.orange_money.get_transaction_status", lambda **kwargs: "SUCCESS"
    )
    monkeypatch.setattr("app.tasks.celery_app._flask_app", lambda: app)
    response = client.post("/webhooks/orange", json={"notif_token": "nt-ok"})
    assert response.status_code == 200

    from app.tasks.celery_app import poll_orange_payment

    poll_orange_payment.run(payment.public_id)

    _db.session.expire_all()
    payment = Payment.query.filter_by(public_id=payment.public_id).first()
    assert user.is_premium
    assert payment.status == PaymentStatus.APPROVED
    assert payment.subscription is not None


def test_poll_failed_rejects(client, db, app, monkeypatch):
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.orange_money.create_web_payment",
        lambda amount, order_id, reference="LAURE-UNIVERSEL": (
            "https://pay.example/ko",
            "pt-ko",
            "nt-ko",
            None,
        ),
    )
    user = make_user(db)
    payment, _ = payments.initiate_auto_payment(user, "2w", "")

    monkeypatch.setattr(
        "app.services.orange_money.get_transaction_status", lambda **kwargs: "FAILED"
    )
    monkeypatch.setattr("app.tasks.celery_app._flask_app", lambda: app)
    from app.tasks.celery_app import poll_orange_payment

    poll_orange_payment.run(payment.public_id)

    _db.session.expire_all()
    payment = Payment.query.filter_by(public_id=payment.public_id).first()
    assert payment.status == PaymentStatus.REJECTED
    assert not user.is_premium


def test_orange_webhook_unknown_token(client, db):
    response = client.post("/webhooks/orange", json={"notif_token": "inconnu"})
    assert response.status_code == 200


def test_orange_webhook_missing_token(client, db):
    response = client.post("/webhooks/orange", json={})
    assert response.status_code == 400
