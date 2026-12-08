import hashlib
import hmac
import json

from app.extensions import db as _db
from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.models.user import Platform, User
from app.services import notchpay, payments


def make_user(db, uid="np1"):
    user = User(platform=Platform.TELEGRAM, platform_user_id=uid, display_name="Laure")
    db.session.add(user)
    db.session.commit()
    return user


def enable_notchpay(app):
    app.config["PAYMENT_PROVIDER"] = "notchpay"
    app.config["NOTCHPAY_PUBLIC_KEY"] = "b.test-public"
    app.config["NOTCHPAY_PRIVATE_KEY"] = "test-private"
    app.config["NOTCHPAY_WEBHOOK_SECRET"] = "whsec-test"
    app.config["NOTCHPAY_CURRENCY"] = "XAF"
    app.config["NOTCHPAY_CALLBACK_URL"] = "https://exemple.com/retour"


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload)

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_create_payment_success(app, monkeypatch):
    enable_notchpay(app)

    def fake_post(url, headers=None, json=None, timeout=None):
        assert headers["Authorization"] == "b.test-public"
        assert json["reference"].startswith("LAURE-")
        assert json["amount"] == 2500
        assert json["currency"] == "XAF"
        return FakeResponse(
            {"transaction": {"reference": "tr_123"}, "authorization_url": "https://pay.notchpay.co/x"},
            status_code=201,
        )

    monkeypatch.setattr("app.services.notchpay.requests.post", fake_post)
    url, ref, error = notchpay.create_payment(2500, "LAURE-ABC123", "Abonnement", phone="237659867487")
    assert error is None
    assert url == "https://pay.notchpay.co/x"
    assert ref == "tr_123"


def test_create_payment_requires_key(app):
    enable_notchpay(app)
    app.config["NOTCHPAY_PUBLIC_KEY"] = ""
    url, ref, error = notchpay.create_payment(2500, "LAURE-ABC123", "desc")
    assert url is None and ref is None
    assert error == "config_notchpay_absente"


def test_get_payment_status_mapping(app, monkeypatch):
    enable_notchpay(app)
    for remote, expected in [
        ("complete", "SUCCESS"),
        ("failed", "FAILED"),
        ("canceled", "FAILED"),
        ("pending", "PENDING"),
    ]:
        monkeypatch.setattr(
            "app.services.notchpay.requests.get",
            lambda *a, status=remote, **k: FakeResponse({"transaction": {"status": status}}),
        )
        assert notchpay.get_payment_status("tr_123") == expected


def test_verify_webhook_signature(app):
    enable_notchpay(app)
    body = json.dumps({"event": "payment.complete"}).encode()
    good = hmac.new(b"whsec-test", body, hashlib.sha256).hexdigest()
    assert notchpay.verify_webhook_signature(body, good)
    assert notchpay.verify_webhook_signature(body, f"sha256={good}")
    assert not notchpay.verify_webhook_signature(body, "deadbeef")
    assert not notchpay.verify_webhook_signature(b"autre payload", good)
    assert not notchpay.verify_webhook_signature(body, "")


def test_initiate_notchpay_payment(db, app, monkeypatch):
    enable_notchpay(app)
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.notchpay.create_payment",
        lambda amount, reference, description, phone="": (
            "https://pay.notchpay.co/abc",
            "tr_abc",
            None,
        ),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "1m", "659867487")
    assert error is None
    assert payment.provider == "notchpay"
    assert payment.method == PaymentMethod.AUTO
    assert payment.provider_ref == "tr_abc"
    assert payment.payment_url == "https://pay.notchpay.co/abc"
    assert payment.currency == "XAF"
    assert payment.amount == payments.OM_PRICES["1m"]
    assert user.phone == "237659867487"


def test_initiate_notchpay_requires_config(db, app, monkeypatch):
    enable_notchpay(app)
    monkeypatch.setattr(
        "app.services.notchpay.create_payment",
        lambda amount, reference, description, phone="": (None, None, "config_notchpay_absente"),
    )
    user = make_user(db)
    payment, error = payments.initiate_auto_payment(user, "1m", "659867487")
    assert payment is None
    assert "manuel" in error


def test_notchpay_webhook_activates_premium(client, db, app, monkeypatch):
    enable_notchpay(app)
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.notchpay.create_payment",
        lambda amount, reference, description, phone="": (
            "https://pay.notchpay.co/ok",
            "tr_ok",
            None,
        ),
    )
    user = make_user(db)
    payment, _ = payments.initiate_auto_payment(user, "1m", "686683246")

    monkeypatch.setattr(
        "app.services.notchpay.get_payment_status", lambda ref: "SUCCESS"
    )
    monkeypatch.setattr("app.tasks.celery_app._flask_app", lambda: app)

    body = json.dumps(
        {"event": "payment.complete", "transaction": {"reference": "tr_ok"}}
    ).encode()
    signature = hmac.new(b"whsec-test", body, hashlib.sha256).hexdigest()
    response = client.post(
        "/webhooks/notchpay",
        data=body,
        content_type="application/json",
        headers={"notchpay-signature": signature},
    )
    assert response.status_code == 200

    from app.tasks.celery_app import poll_orange_payment

    poll_orange_payment.run(payment.public_id)

    _db.session.expire_all()
    payment = Payment.query.filter_by(public_id=payment.public_id).first()
    assert user.is_premium
    assert payment.status == PaymentStatus.APPROVED
    assert payment.subscription is not None


def test_notchpay_webhook_bad_signature(client, db, app, monkeypatch):
    enable_notchpay(app)
    monkeypatch.setattr(
        "app.tasks.celery_app.poll_orange_payment.apply_async", lambda *a, **k: None
    )
    monkeypatch.setattr(
        "app.services.notchpay.get_payment_status", lambda ref: "PENDING"
    )
    monkeypatch.setattr("app.tasks.celery_app._flask_app", lambda: app)
    monkeypatch.setattr(
        "app.services.notchpay.create_payment",
        lambda amount, reference, description, phone="": (
            "https://pay.notchpay.co/bad",
            "tr_bad",
            None,
        ),
    )
    user = make_user(db)
    payment, _ = payments.initiate_auto_payment(user, "2w", "")

    body = json.dumps(
        {"event": "payment.complete", "transaction": {"reference": "tr_bad"}}
    ).encode()
    response = client.post(
        "/webhooks/notchpay",
        data=body,
        content_type="application/json",
        headers={"notchpay-signature": "signature-fausse"},
    )
    assert response.status_code == 400

    from app.tasks.celery_app import poll_orange_payment

    poll_orange_payment.run(payment.public_id)
    _db.session.expire_all()
    payment = Payment.query.filter_by(public_id=payment.public_id).first()
    assert payment.status == PaymentStatus.PENDING
    assert not user.is_premium


def test_notchpay_webhook_unknown_reference(client, db, app):
    enable_notchpay(app)
    body = json.dumps(
        {"event": "payment.complete", "transaction": {"reference": "tr_inconnu"}}
    ).encode()
    signature = hmac.new(b"whsec-test", body, hashlib.sha256).hexdigest()
    response = client.post(
        "/webhooks/notchpay",
        data=body,
        content_type="application/json",
        headers={"notchpay-signature": signature},
    )
    assert response.status_code == 200


def test_notchpay_webhook_ignored_event(client, db, app):
    enable_notchpay(app)
    body = json.dumps({"event": "payout.completed", "transaction": {"reference": "x"}}).encode()
    signature = hmac.new(b"whsec-test", body, hashlib.sha256).hexdigest()
    response = client.post(
        "/webhooks/notchpay",
        data=body,
        content_type="application/json",
        headers={"notchpay-signature": signature},
    )
    assert response.status_code == 200
