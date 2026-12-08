from flask import Flask

from config import Config
from app.extensions import db, init_redis


def create_app(config_object=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    db.init_app(app)
    init_redis(app)

    from app.api.webhooks import webhooks_bp
    from app.api.admin import admin_bp

    app.register_blueprint(webhooks_bp)
    app.register_blueprint(admin_bp, url_prefix="/api/admin")

    with app.app_context():
        db.create_all()
        try:
            from app.services.content_seed import seed_content_if_empty

            seed_content_if_empty()
        except Exception:
            app.logger.exception("seed content échoué (non bloquant)")

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "laure-universel"}

    return app
