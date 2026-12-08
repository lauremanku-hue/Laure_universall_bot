from datetime import timedelta

from app.models.subscription import Payment, PaymentMethod, PaymentStatus
from app.models.user import Platform, SubscriptionStatus, User
from app.models.user import utcnow


def make_user(db, uid="u1", platform=Platform.TELEGRAM):
    user = User(platform=platform, platform_user_id=uid, display_name="Laure")
    db.session.add(user)
    db.session.commit()
    return user


def test_trial_status_and_days(db):
    user = make_user(db)
    assert user.subscription_status == SubscriptionStatus.TRIAL
    assert user.can_use_bot
    assert user.days_left == 3


def test_trial_expiry(db):
    user = make_user(db)
    user.trial_started_at = utcnow() - timedelta(days=4)
    db.session.commit()
    assert user.subscription_status == SubscriptionStatus.EXPIRED
    assert not user.can_use_bot


def test_activate_premium(db):
    user = make_user(db)
    label = user.activate_premium("1m")
    assert label == "1 mois"
    assert user.is_premium
    assert 29 <= user.days_left <= 30
    user.premium_until = utcnow() - timedelta(days=1)
    assert user.subscription_status == SubscriptionStatus.EXPIRED


def test_premium_accumulates(db):
    user = make_user(db)
    user.activate_premium("1m")
    first_end = user.premium_until
    user.activate_premium("2w")
    assert user.premium_until > first_end


def test_manual_payment_flow(db):
    user = make_user(db)
    payment = Payment(user=user, period_key="1y", method=PaymentMethod.MANUAL)
    db.session.add(payment)
    db.session.commit()

    assert payment.status == PaymentStatus.PENDING
    assert payment.price == 35.0

    label = payment.approve()
    assert label == "1 an"
    assert payment.status == PaymentStatus.APPROVED
    assert payment.subscription is not None
    assert user.is_premium
