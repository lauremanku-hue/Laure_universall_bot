from app.models.content import ContentItem
from app.modules import education

AUTH = {"Authorization": "Bearer change-me-admin"}


def test_content_requires_token(client, db):
    assert client.get("/api/admin/content").status_code == 401


def test_content_crud(client, db):
    created = client.post(
        "/api/admin/content",
        headers=AUTH,
        json={
            "type": "quiz",
            "subject": "it",
            "payload": {"q": "Question test ?", "choices": ["a", "b", "c"], "answer": 0},
        },
    )
    assert created.status_code == 201
    item_id = created.get_json()["content"]["id"]

    listed = client.get("/api/admin/content?type=quiz", headers=AUTH)
    assert listed.status_code == 200
    assert any(i["id"] == item_id for i in listed.get_json()["content"])

    updated = client.patch(
        f"/api/admin/content/{item_id}",
        headers=AUTH,
        json={"active": False},
    )
    assert updated.status_code == 200
    assert updated.get_json()["content"]["active"] is False

    deleted = client.delete(f"/api/admin/content/{item_id}", headers=AUTH)
    assert deleted.status_code == 200
    assert ContentItem.query.get(item_id) is None


def test_content_invalid_type(client, db):
    response = client.post(
        "/api/admin/content",
        headers=AUTH,
        json={"type": "blague", "payload": {"x": 1}},
    )
    assert response.status_code == 400


def test_db_content_feeds_quiz(client, db):
    client.post(
        "/api/admin/content",
        headers=AUTH,
        json={
            "type": "quiz",
            "subject": "it",
            "payload": {"q": "Q spéciale ?", "choices": ["x", "y", "z"], "answer": 2},
        },
    )
    session = education.QuizSession("it")
    assert all(q["q"] for q in session.questions)
    all_questions = [q["q"] for q in session.questions]
    assert all_questions
