from app.models.user import Platform, User
from app.polling import process_update


def test_process_update_creates_user_and_replies(db):
    responses = process_update(
        {
            "update_id": 1,
            "message": {
                "chat": {"id": 555},
                "from": {"first_name": "Paul"},
                "text": "aide",
            },
        }
    )
    assert any("LAURE-UNIVERSEL" in r for r in responses)
    user = User.query.filter_by(
        platform=Platform.TELEGRAM, platform_user_id="555"
    ).first()
    assert user is not None
    assert user.display_name == "Paul"


def test_process_update_ignores_non_message(db):
    assert process_update({"update_id": 2}) == []
