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


def test_group_message_ignored_without_mention(db):
    responses = process_update(
        {
            "update_id": 3,
            "message": {
                "chat": {"id": -100999, "type": "supergroup"},
                "from": {"first_name": "Paul"},
                "text": "bonjour tout le monde",
            },
        },
        bot_username="LaureBot",
    )
    assert responses == []


def test_group_message_answered_with_command_or_mention(db):
    base = {
        "update_id": 4,
        "message": {
            "chat": {"id": -100999, "type": "supergroup"},
            "from": {"first_name": "Paul"},
        },
    }
    mention = dict(base, message=dict(base["message"], text="@LaureBot aide"))
    responses = process_update(mention, bot_username="LaureBot")
    assert any("LAURE-UNIVERSEL" in r for r in responses)

    command = dict(base, message=dict(base["message"], text="/aide"))
    responses = process_update(command, bot_username="LaureBot")
    assert any("LAURE-UNIVERSEL" in r for r in responses)


def test_slash_commands_accepted_in_private(db):
    responses = process_update(
        {
            "update_id": 5,
            "message": {
                "chat": {"id": 777, "type": "private"},
                "from": {"first_name": "Paul"},
                "text": "/aide",
            },
        }
    )
    assert any("LAURE-UNIVERSEL" in r for r in responses)
