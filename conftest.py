import pytest

from app import create_app
from app.extensions import db as _db
from config import TestConfig


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    import fakeredis

    fake = fakeredis.FakeStrictRedis()
    monkeypatch.setattr("app.extensions.get_redis", lambda: fake)
    monkeypatch.setattr("app.bot.core.get_redis", lambda: fake)
    yield fake

@pytest.fixture
def app():
    app = create_app(TestConfig)
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    with app.app_context():
        _db.create_all()
        yield _db
        _db.session.remove()
        _db.drop_all()
