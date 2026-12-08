import json
from pathlib import Path

from flask import current_app

DATA_DIR = Path(__file__).parent.parent / "modules" / "data"


def seed_content_if_empty():
    """Alimente la table content_items depuis les JSON livrés (une seule fois)."""
    from app.extensions import db
    from app.models.content import ContentItem

    if ContentItem.query.first() is not None:
        return 0

    added = 0
    quizzes = json.loads((DATA_DIR / "quizzes.json").read_text(encoding="utf-8"))
    for subject, questions in quizzes.items():
        for question in questions:
            db.session.add(
                ContentItem(item_type="quiz", subject=subject, payload=question)
            )
            added += 1

    courses = json.loads((DATA_DIR / "courses.json").read_text(encoding="utf-8"))
    for subject, items in courses.items():
        for course in items:
            db.session.add(ContentItem(item_type="course", subject=subject, payload=course))
            added += 1

    riddles = json.loads((DATA_DIR / "riddles.json").read_text(encoding="utf-8"))
    for subject, items in riddles.items():
        for riddle in items:
            db.session.add(ContentItem(item_type="riddle", subject=subject, payload=riddle))
            added += 1

    motivations = json.loads((DATA_DIR / "motivations.json").read_text(encoding="utf-8"))
    for quote in motivations:
        db.session.add(ContentItem(item_type="motivation", payload=quote))
        added += 1

    db.session.commit()
    current_app.logger.info("content seed: %s éléments", added)
    return added
