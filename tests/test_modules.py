from app.modules import education, entertainment, stickers
from app.modules.downloader import is_supported_url


def test_dice_output():
    result = entertainment.roll_dice(2, 6)
    assert "🎲" in result and "=" in result


def test_motivation_output():
    assert entertainment.motivation().startswith("✨")


def test_riddle_returns_answer():
    message, answer = entertainment.riddle("monde")
    assert "Devinette" in message
    assert answer


def test_quiz_answer_right_and_wrong():
    session = education.QuizSession("it")
    first = session.current()
    correct_index = first["answer"]
    good = session.answer(str(correct_index + 1))
    assert "Bonne réponse" in good
    other = education.QuizSession("it")
    wrong = other.answer("999")
    assert "numéro" in wrong or "Mauvaise" in wrong


def test_quiz_finish():
    session = education.QuizSession("sciences")
    for _ in range(len(session.questions)):
        session.answer("1")
    assert session.current() is None


def test_courses():
    listing = education.list_courses("it")
    assert "HTML" in listing
    reading = education.read_course("it", 1)
    assert "HTML" in reading


def test_url_detection():
    assert is_supported_url("telecharger https://youtu.be/x")
    assert not is_supported_url("telecharger blabla")


def test_sticker_creation(tmp_path, app):
    app.config["STICKER_UPLOAD_DIR"] = str(tmp_path)
    path = stickers.create_text_sticker("Salut Laure")
    assert path.exists()
    assert path.stat().st_size > 0
