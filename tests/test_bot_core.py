from unittest.mock import patch

from app.bot.adapters import IncomingMessage
from app.bot.core import BotCore
from app.models.user import Platform, User


def handle_text(db, text, platform="telegram", uid="111"):
    core = BotCore()
    message = IncomingMessage(
        platform=platform, platform_user_id=uid, display_name="Laure", text=text
    )
    return core, core.handle(message)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_unknown_user_gets_welcome_flow(db):
    _, responses = handle_text(db, "aide")
    assert any("LAURE-UNIVERSEL" in r for r in responses)
    user = User.query.filter_by(
        platform=Platform.TELEGRAM, platform_user_id="111"
    ).first()
    assert user is not None
    assert user.subscription_status.value == "trial"


def test_quiz_flow(db, app):
    core = BotCore()
    core._adapters["telegram"] = _RecordingAdapter()
    message = IncomingMessage("telegram", "222", "Laure", "quiz sciences")
    responses = core.handle(message)
    assert any("Quiz" in r for r in responses)

    state = core._state(_user(db, "222"))
    assert state["quiz"]["subject"] == "sciences"
    assert state["quiz"]["index"] == 0

    response = core.handle(IncomingMessage("telegram", "222", "Laure", "1"))[0]
    assert ("Bonne réponse" in response) or ("Mauvaise réponse" in response)


def test_riddle_reveal(db):
    _, responses = handle_text(db, "devinette afrique")
    assert any("Devinette" in r for r in responses)
    _, reveal = handle_text(db, "reponse", uid="111")
    assert any("réponse était" in r for r in reveal)


def test_dice(db):
    core, responses = handle_text(db, "de 2")
    assert responses and "🎲" in responses[0]


def test_premium_gate_for_trial_user(db):
    _, responses = handle_text(db, "sticker hello")
    assert any("Premium" in r for r in responses)


def test_premium_user_can_use_sticker(db, app, tmp_path):
    app.config["STICKER_UPLOAD_DIR"] = str(tmp_path)
    core = BotCore()
    core._adapters["telegram"] = _RecordingAdapter()
    user = User.get_or_create(Platform.TELEGRAM, "555", "L")
    user.activate_premium("1m")
    from app.extensions import db as _db

    _db.session.commit()
    responses = core.handle(IncomingMessage("telegram", "555", "L", "sticker bonjour"))
    assert any("Sticker" in r for r in responses)
    created = list(tmp_path.glob("sticker_*.png"))
    assert created


def test_expired_user_blocked(db, app):
    from datetime import timedelta

    from app.extensions import db as _db
    from app.models.user import utcnow

    user = User.get_or_create(Platform.TELEGRAM, "777", "L")
    user.trial_started_at = utcnow() - timedelta(days=5)
    _db.session.commit()
    responses = BotCore().handle(IncomingMessage("telegram", "777", "L", "aide"))
    assert any("gratuit" in r.lower() for r in responses)


def test_unknown_command_schedules_auto_reply(db, app):
    with patch("app.tasks.celery_app.schedule_auto_reply.delay") as mock:
        _, responses = handle_text(db, "blabla")
        mock.assert_called_once()
        assert any("aide" in r for r in responses)


def _user(db, platform_user_id):
    user = User.query.filter_by(platform=Platform.TELEGRAM, platform_user_id=platform_user_id).first()
    assert user is not None
    return user


class _RecordingAdapter:
    platform_name = "telegram"

    def send_text(self, platform_user_id, text):
        return True

    def send_file(self, platform_user_id, file_path, caption=""):
        return True


def test_payer_without_reference_shows_manual_instructions(db, app, monkeypatch):
    from app.models.subscription import Payment, PaymentMethod, PaymentStatus

    monkeypatch.setattr(
        "app.tasks.celery_app.notify_admin_payment.delay", lambda *a, **k: None
    )
    app.config["ADMIN_MSISDN"] = "237686683246"
    _, responses = handle_text(db, "payer 1m", uid="payer1")
    text = " ".join(responses)
    assert "237686683246" in text
    assert "2500 XAF" in text
    payment = Payment.query.filter_by(
        user=User.query.filter_by(platform_user_id="payer1").first()
    ).first()
    assert payment is not None
    assert payment.method == PaymentMethod.MANUAL
    assert payment.status == PaymentStatus.PENDING
    assert len(payment.reference) == 6
    assert payment.reference in text
