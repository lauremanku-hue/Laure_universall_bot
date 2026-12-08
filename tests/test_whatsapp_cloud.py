from app.extensions import db as _db
from app.models.user import Platform, User


VERIFY_TOKEN = "laure-verify"


def test_whatsapp_cloud_verify_ok(client):
    response = client.get(
        "/webhooks/whatsapp",
        query_string={
            "hub.mode": "subscribe",
            "hub.verify_token": VERIFY_TOKEN,
            "hub.challenge": "CHALLENGE123",
        },
    )
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "CHALLENGE123"


def test_whatsapp_cloud_verify_ko(client):
    response = client.get(
        "/webhooks/whatsapp",
        query_string={"hub.mode": "subscribe", "hub.verify_token": "faux"},
    )
    assert response.status_code == 403


def test_whatsapp_cloud_message_creates_user_and_replies(client, db, monkeypatch):
    sent = []

    class RecordingAdapter:
        platform_name = "whatsapp"

        def send_text(self, platform_user_id, text):
            sent.append((platform_user_id, text))
            return True

        def send_file(self, platform_user_id, file_path, caption=""):
            return False

    import app.api.webhooks as webhooks_module

    monkeypatch.setattr(webhooks_module.bot, "_adapters", {})
    monkeypatch.setattr(
        "app.bot.core.get_adapter", lambda platform: RecordingAdapter()
    )

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"profile": {"name": "Serge"}}],
                            "messages": [
                                {
                                    "from": "237659867487",
                                    "type": "text",
                                    "text": {"body": "aide"},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }
    response = client.post("/webhooks/whatsapp", json=payload)
    assert response.status_code == 200

    user = User.query.filter_by(
        platform=Platform.WHATSAPP, platform_user_id="237659867487"
    ).first()
    assert user is not None
    assert user.display_name == "Serge"
    assert any("LAURE-UNIVERSEL" in text for _, text in sent)


def test_whatsapp_cloud_non_text_ignored(client, db):
    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {"from": "237659867487", "type": "image"}
                            ]
                        }
                    }
                ]
            }
        ]
    }
    response = client.post("/webhooks/whatsapp", json=payload)
    assert response.status_code == 200
    assert User.query.count() == 0


def test_registry_returns_cloud_adapter_when_configured(app):
    from app.bot.adapters import WhatsAppCloudAdapter, get_adapter

    app.config["WHATSAPP_PROVIDER"] = "cloud"
    assert isinstance(get_adapter("whatsapp"), WhatsAppCloudAdapter)
    app.config["WHATSAPP_PROVIDER"] = "wassenger"
    assert not isinstance(get_adapter("whatsapp"), WhatsAppCloudAdapter)
