import enum
import math
import uuid
from datetime import datetime, timedelta, timezone

from config import Config
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


def aware(dt):
    """SQLite rend les datetimes naïves : on les ramène en UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class Platform(enum.Enum):
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    FACEBOOK = "facebook"
    TIKTOK = "tiktok"


class SubscriptionStatus(enum.Enum):
    TRIAL = "trial"
    PREMIUM = "premium"
    EXPIRED = "expired"
    BLOCKED = "blocked"


PREMIUM_PERIODS = {
    "2w": ("2 semaines", timedelta(days=14)),
    "1m": ("1 mois", timedelta(days=30)),
    "3m": ("3 mois", timedelta(days=90)),
    "6m": ("6 mois", timedelta(days=180)),
    "1y": ("1 an", timedelta(days=365)),
    "2y": ("2 ans", timedelta(days=730)),
}


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), default=lambda: str(uuid.uuid4()), unique=True)
    platform = db.Column(db.Enum(Platform), nullable=False)
    platform_user_id = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(255))
    email = db.Column(db.String(255))
    pseudo = db.Column(db.String(255))
    phone = db.Column(db.String(20))
    language = db.Column(db.String(5), default="fr")
    is_admin = db.Column(db.Boolean, default=False)
    status = db.Column(
        db.Enum(SubscriptionStatus), default=SubscriptionStatus.TRIAL, nullable=False
    )
    trial_started_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    premium_until = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    last_activity_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    subscriptions = db.relationship(
        "Subscription", back_populates="user", cascade="all, delete-orphan"
    )
    payments = db.relationship(
        "Payment", back_populates="user", cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.UniqueConstraint("platform", "platform_user_id", name="uq_platform_user"),
    )

    @property
    def subscription_status(self) -> SubscriptionStatus:
        if self.status == SubscriptionStatus.BLOCKED:
            return self.status
        if self.status == SubscriptionStatus.PREMIUM:
            if aware(self.premium_until) and aware(self.premium_until) < utcnow():
                return SubscriptionStatus.EXPIRED
            return SubscriptionStatus.PREMIUM
        if (
            aware(self.trial_started_at)
            and aware(self.trial_started_at) + timedelta(days=Config.TRIAL_DAYS) < utcnow()
        ):
            return SubscriptionStatus.EXPIRED
        return SubscriptionStatus.TRIAL

    @property
    def is_premium(self) -> bool:
        return self.subscription_status == SubscriptionStatus.PREMIUM

    @property
    def can_use_bot(self) -> bool:
        return self.subscription_status in (
            SubscriptionStatus.TRIAL,
            SubscriptionStatus.PREMIUM,
        )

    @property
    def days_left(self) -> int:
        end = aware(self.premium_until) if self.is_premium else None
        if end is None and self.subscription_status == SubscriptionStatus.TRIAL:
            end = aware(self.trial_started_at) + timedelta(days=Config.TRIAL_DAYS)
        if end is None:
            return 0
        remaining = end - utcnow()
        return max(0, math.ceil(remaining.total_seconds() / 86400))

    def activate_premium(self, period_key: str) -> str:
        label, delta = PREMIUM_PERIODS[period_key]
        base = max(aware(self.premium_until) or utcnow(), utcnow())
        self.premium_until = base + delta
        self.status = SubscriptionStatus.PREMIUM
        return label

    def touch(self):
        self.last_activity_at = utcnow()

    def to_dict(self):
        return {
            "public_id": self.public_id,
            "platform": self.platform.value,
            "platform_user_id": self.platform_user_id,
            "display_name": self.display_name,
            "email": self.email,
            "pseudo": self.pseudo,
            "phone": self.phone,
            "status": self.subscription_status.value,
            "days_left": self.days_left,
            "premium_until": self.premium_until.isoformat() if self.premium_until else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    @classmethod
    def get_or_create(
        cls, platform: Platform, platform_user_id: str, display_name: str | None = None
    ):
        user = cls.query.filter_by(
            platform=platform, platform_user_id=str(platform_user_id)
        ).first()
        if user is None:
            user = cls(
                platform=platform,
                platform_user_id=str(platform_user_id),
                display_name=display_name,
            )
            db.session.add(user)
            db.session.commit()
        elif display_name and user.display_name != display_name:
            user.display_name = display_name
            db.session.commit()
        return user
