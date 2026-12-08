from app.models.user import Platform, User


def make_user(db, uid="u1"):
    user = User(platform=Platform.TELEGRAM, platform_user_id=uid, display_name="Laure")
    db.session.add(user)
    db.session.commit()
    return user


AUTH = {"Authorization": "Bearer change-me-admin"}


def test_admin_requires_token(client, db):
    assert client.get("/api/admin/users").status_code == 401


def test_admin_list_users(client, db):
    make_user(db)
    response = client.get("/api/admin/users", headers=AUTH)
    assert response.status_code == 200
    assert len(response.get_json()["users"]) == 1


def test_grant_premium(client, db):
    user = make_user(db)
    response = client.post(
        f"/api/admin/users/{user.public_id}/premium",
        headers=AUTH,
        json={"period": "3m"},
    )
    assert response.status_code == 200
    assert response.get_json()["user"]["status"] == "premium"
    assert response.get_json()["user"]["days_left"] >= 89


def test_stats(client, db):
    make_user(db)
    response = client.get("/api/admin/stats", headers=AUTH)
    assert response.status_code == 200
    body = response.get_json()
    assert body["users"] == 1 and body["trial"] == 1


def test_telegram_webhook_creates_user_and_replies(client, db):
    update = {
        "message": {
            "chat": {"id": 42},
            "from": {"id": 42, "first_name": "Laure"},
            "text": "aide",
        }
    }
    response = client.post("/webhooks/telegram", json=update)
    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    assert any("LAURE-UNIVERSEL" in r for r in body["responses"])


def test_wassenger_webhook(client, db):
    event = {
        "event": "message:inbound",
        "data": {"from": "237600000000@s.whatsapp.net", "body": "motivation", "contact": {"name": "L"}},
    }
    response = client.post("/webhooks/wassenger", json=event)
    assert response.status_code == 200
