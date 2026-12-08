import json
import random
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

QUIZZES = json.loads((DATA_DIR / "quizzes.json").read_text(encoding="utf-8"))
COURSES = json.loads((DATA_DIR / "courses.json").read_text(encoding="utf-8"))

SUBJECTS = {"it", "sciences"}


def _content(item_type: str, subject: str | None = None) -> list:
    try:
        from app.models.content import ContentItem

        query = ContentItem.query.filter_by(item_type=item_type, active=True)
        if subject:
            query = query.filter_by(subject=subject)
        return [item.payload for item in query.all()]
    except Exception:
        return []


class QuizSession:
    def __init__(self, subject: str):
        self.subject = subject
        pool = _content("quiz", subject) or QUIZZES.get(subject, [])
        self.questions = random.sample(pool, k=min(3, len(pool)))
        self.index = 0
        self.score = 0

    def current(self) -> dict | None:
        if self.index >= len(self.questions):
            return None
        return self.questions[self.index]

    def render_question(self) -> str:
        q = self.current()
        choices = "\n".join(f"{i + 1}. {c}" for i, c in enumerate(q["choices"]))
        return f"📚 Quiz *{self.subject}* ({self.index + 1}/{len(self.questions)})\n\n{q['q']}\n\n{choices}"

    def answer(self, text: str) -> str | None:
        q = self.current()
        if q is None:
            return None
        try:
            choice = int(text.strip()) - 1
        except ValueError:
            return "Réponds avec le numéro de ta réponse (1, 2 ou 3)."
        if choice == q["answer"]:
            self.score += 1
            feedback = "✅ Bonne réponse !"
        else:
            correct = q["choices"][q["answer"]]
            feedback = f"❌ Mauvaise réponse. C'était : *{correct}*"
        self.index += 1
        nxt = self.current()
        if nxt is None:
            return f"{feedback}\n\n🏁 Quiz terminé ! Score : *{self.score}/{len(self.questions)}*"
        return f"{feedback}\n\n{self.render_question()}"

    def to_state(self) -> dict:
        return {
            "subject": self.subject,
            "questions": self.questions,
            "index": self.index,
            "score": self.score,
        }

    @classmethod
    def from_state(cls, state: dict) -> "QuizSession":
        session = cls.__new__(cls)
        session.subject = state["subject"]
        session.questions = state["questions"]
        session.index = state["index"]
        session.score = state["score"]
        return session


def start_quiz(subject: str) -> tuple[str, QuizSession] | None:
    subject = subject.lower().strip()
    if subject not in SUBJECTS:
        return None
    session = QuizSession(subject)
    return session.render_question(), session


def list_courses(subject: str) -> str:
    subject = subject.lower().strip()
    pool = _content("course", subject) or COURSES.get(subject, [])
    if not pool:
        return "Matières disponibles : *it*, *sciences*. Exemple : `cours it`"
    lines = [f"📖 Cours *{subject}* disponibles :"]
    for i, course in enumerate(pool, start=1):
        lines.append(f"{i}. {course['titre']}")
    lines.append("\nPour lire : `cours it 1`")
    return "\n".join(lines)


def read_course(subject: str, number: int) -> str:
    subject = subject.lower().strip()
    courses = _content("course", subject) or COURSES.get(subject, [])
    if not courses or not 1 <= number <= len(courses):
        return "Cours introuvable. Essaie `cours it` pour la liste."
    course = courses[number - 1]
    return f"📖 *{course['titre']}*\n\n{course['contenu']}"
