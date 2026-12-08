from flask_sqlalchemy import SQLAlchemy
from redis import Redis

db = SQLAlchemy()

_redis: Redis | None = None


def init_redis(app):
    global _redis
    _redis = Redis.from_url(app.config["REDIS_URL"])
    return _redis


def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis()
    return _redis
