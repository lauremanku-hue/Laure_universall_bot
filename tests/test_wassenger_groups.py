from app.models.user import Platform, User


GROUP_CHAT_ID = "120363021234567890@g.us"


def _post(client, data):
    return client.post(
        "/webhooks/wassenger",
        json={"event": "message:inbound", "data": data},
    )


def test_group_message_replies_to_group(client, db, app, monkeypatch):
    import app.api.webhooks as webhooks_module

    sent = []

    class RecordingAdapter:
        platform_name = "whatsapp"

        def send_text(self, platform_user_id, text):
            sent.append((platform_user_id, text))
            return True

        def send_file(self, platform_user_id, file_path, caption=""):
            return False

    monkeypatch.setattr(webhooks_module.bot, "_adapters", {})
    monkeypatch.setattr(
        "app.bot.core.get_adapter", lambda platform: RecordingAdapter()
    )
    app.config["WHATSAPP_BOT_NUMBER"] = "237686683246"

    response = _post(
        client,
        {
            "from": "237659867487",
            "chat": {"id": GROUP_CHAT_ID, "type": "group"},
            "body": "237686683246 aide svp",
            "contact": {"name": "Serge"},
        },
    )
    assert response.status_code == 200
    assert sent and sent[0][0] == GROUP_CHAT_ID
    assert any("LAURE-UNIVERSEL" in text for _, text in sent)

    user = User.query.filter_by(
        platform=Platform.WHATSAPP, platform_user_id=GROUP_CHAT_ID
    ).first()
    assert user is not None


def test_group_message_ignored_without_mention(client, db, app):
    app.config["WHATSAPP_BOT_NUMBER"] = "237686683246"
    before = User.query.count()
    response = _post(
        client,
        {
            "from": "237659867487",
            "chat": {"id": GROUP_CHAT_ID, "type": "group"},
            "body": "salut tout le monde",
        },
    )
    assert response.status_code == 200
    assert User.query.count() == before


def test_group_command_slash_replies(client, db, app, monkeypatch):
    import app.api.webhooks as webhooks_module

    sent = []

    class RecordingAdapter:
        platform_name = "whatsapp"

        def send_text(self, platform_user_id, text):
            sent.append((platform_user_id, text))
            return True

        def send_file(self, platform_user_id, file_path, caption=""):
            return False

    monkeypatch.setattr(webhooks_module.bot, "_adapters", {})
    monkeypatch.setattr(
        "app.bot.core.get_adapter", lambda platform: RecordingAdapter()
    )
    app.config["WHATSAPP_BOT_NUMBER"] = "237686683246"

    response = _post(
        client,
        {
            "from": "237659867487",
            "chat": {"id": GROUP_CHAT_ID, "type": "group"},
            "body": "/aide",
        },
    )
    assert response.status_code == 200
    assert sent and sent[0][0] == GROUP_CHAT_ID


def test_wassenger_target_uses_chatid_for_groups():
    from app.bot.adapters.whatsapp_adapter import WhatsAppAdapter

    assert WhatsAppAdapter._target(GROUP_CHAT_ID) == {"chatId": GROUP_CHAT_ID}
    assert WhatsAppAdapter._target("237686683246") == {"phone": "237686683246"}
