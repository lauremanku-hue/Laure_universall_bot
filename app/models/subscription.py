import enum
import uuid
from datetime import datetime, timezone

from app.extensions import db
from app.models.user import PREMIUM_PERIODS, User, utcnow


class PaymentMethod(enum.Enum):
    MANUAL = "manual"
    AUTO = "auto"


class PaymentStatus(enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Subscription(db.Model):
    __tablename__ = "subscriptions"

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), default=lambda: str(uuid.uuid4()), unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    period_key = db.Column(db.String(8), nullable=False)
    period_label = db.Column(db.String(64), nullable=False)
    amount = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(8), default="USD")
    started_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    expires_at = db.Column(db.DateTime(timezone=True))
    active = db.Column(db.Boolean, default=True)

    user = db.relationship("User", back_populates="subscriptions")
    payments = db.relationship(
        "Payment", back_populates="subscription", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "public_id": self.public_id,
            "user": self.user.public_id if self.user else None,
            "period_key": self.period_key,
            "period_label": self.period_label,
            "amount": self.amount,
            "currency": self.currency,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "active": self.active,
        }


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), default=lambda: str(uuid.uuid4()), unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subscription_id = db.Column(db.Integer, db.ForeignKey("subscriptions.id"))
    period_key = db.Column(db.String(8), nullable=False)
    amount = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(8), default="USD")
    payer_phone = db.Column(db.String(20))
    provider_ref = db.Column(db.String(64), index=True)
    payment_url = db.Column(db.String(512))
    notif_token = db.Column(db.String(128), index=True)
    method = db.Column(db.Enum(PaymentMethod), default=PaymentMethod.MANUAL, nullable=False)
    status = db.Column(db.Enum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False)
    provider = db.Column(db.String(16), default="orange", nullable=False)
    reference = db.Column(db.String(255))
    note = db.Column(db.String(500))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    decided_at = db.Column(db.DateTime(timezone=True))

    user = db.relationship("User", back_populates="payments")
    subscription = db.relationship("Subscription", back_populates="payments")

    @property
    def price(self) -> float:
        return PERIOD_PRICES.get(self.period_key, 0.0)

    def approve(self):
        self.status = PaymentStatus.APPROVED
        self.decided_at = datetime.now(timezone.utc)
        label = self.user.activate_premium(self.period_key)
        if self.subscription is None:
            sub = Subscription(
                user=self.user,
                period_key=self.period_key,
                period_label=label,
                amount=self.amount or self.price,
                expires_at=self.user.premium_until,
            )
            db.session.add(sub)
            self.subscription = sub
        else:
            self.subscription.expires_at = self.user.premium_until
        db.session.commit()
        return label

    def reject(self):
        self.status = PaymentStatus.REJECTED
        self.decided_at = datetime.now(timezone.utc)
        db.session.commit()

    def to_dict(self):
        return {
            "public_id": self.public_id,
            "user": self.user.public_id if self.user else None,
            "period_key": self.period_key,
            "period_label": PREMIUM_PERIODS[self.period_key][0],
            "method": self.method.value,
            "status": self.status.value,
            "provider": self.provider,
            "price": self.price,
            "amount": self.amount,
            "currency": self.currency,
            "payer_phone": self.payer_phone,
            "payment_url": self.payment_url,
            "reference": self.reference,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


PERIOD_PRICES = {
    "2w": 3.0,
    "1m": 5.0,
    "3m": 12.0,
    "6m": 20.0,
    "1y": 35.0,
    "2y": 60.0,
}
