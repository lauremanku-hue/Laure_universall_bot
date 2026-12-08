import enum

from app.extensions import db
from app.models.user import utcnow


class ContentType(enum.Enum):
    QUIZ = "quiz"
    COURSE = "course"
    RIDDLE = "riddle"
    MOTIVATION = "motivation"


CONTENT_TYPES = {t.value for t in ContentType}


class ContentItem(db.Model):
    """Contenu éditorial administrable (quiz, cours, devinettes, citations).

    Les modules lisent d'abord ici, puis retombent sur les fichiers JSON
    d'origine si la table est vide pour ce type.
    """

    __tablename__ = "content_items"

    id = db.Column(db.Integer, primary_key=True)
    item_type = db.Column(db.String(20), nullable=False, index=True)
    subject = db.Column(db.String(20), index=True)
    payload = db.Column(db.JSON, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "type": self.item_type,
            "subject": self.subject,
            "payload": self.payload,
            "active": self.active,
        }
