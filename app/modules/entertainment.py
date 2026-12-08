import json
import random
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

RIDDLES = json.loads((DATA_DIR / "riddles.json").read_text(encoding="utf-8"))
MOTIVATIONS = json.loads((DATA_DIR / "motivations.json").read_text(encoding="utf-8"))


def roll_dice(count: int = 1, faces: int = 6) -> str:
    count = max(1, min(count, 6))
    faces = max(2, min(faces, 20))
    rolls = [random.randint(1, faces) for _ in range(count)]
    detail = " + ".join(str(r) for r in rolls)
    total = sum(rolls)
    emoji = "🎲" if faces == 6 else "🎯"
    if count == 1:
        return f"{emoji} {total}"
    return f"{emoji} {detail} = *{total}*"


def riddle(category: str = "afrique") -> tuple[str, str]:
    category = category.lower().strip()
    pool = RIDDLES.get(category) or random.choice(list(RIDDLES.values()))
    item = random.choice(pool)
    message = (
        f"🧠 *Devinette ({category or 'hasard'})*\n\n{item['q']}\n\n"
        "_Réponds quand tu veux, ou tape `reponse` pour la solution._"
    )
    return message, item["a"]


def reveal_riddle(last_answer: str | None) -> str:
    if not last_answer:
        return "Pas de devinette en cours. Tape `devinette` pour en avoir une !"
    return f"💡 La réponse était : *{last_answer}*"


def motivation() -> str:
    return f"✨ {random.choice(MOTIVATIONS)}"
