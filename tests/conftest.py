import secrets
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from flask_jwt_extended import create_access_token


TEST_DATABASE_URL = "sqlite:///:memory:"


def pytest_configure(config):
    # Configure the test process before pytest imports any test modules.
    env = pytest.MonkeyPatch()
    config.add_cleanup(env.undo)
    nfs_directory = tempfile.TemporaryDirectory(prefix="danceconnect-test-nfs-")
    config.add_cleanup(nfs_directory.cleanup)

    env.setenv("PYTHON_DOTENV_DISABLED", "1")
    env.setenv("DATABASE_URL", TEST_DATABASE_URL)
    env.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
    env.setenv("NFS_PATH", str(Path(nfs_directory.name) / "datos"))


@pytest.fixture(scope="session")
def app():
    from app import app as flask_app

    if flask_app.config["SQLALCHEMY_DATABASE_URI"] != TEST_DATABASE_URL:
        pytest.fail("The Flask app must use in-memory SQLite during tests.")
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture
def db(app):
    from database import db as database

    with app.app_context():
        database.create_all()

    try:
        yield database
    finally:
        with app.app_context():
            database.session.remove()
            database.drop_all()


@pytest.fixture
def client(app, db):
    return app.test_client()


@pytest.fixture
def users(app, db):
    from database import Usuario

    users_by_role = {
        "owner": Usuario(
            id="test-owner",
            email="owner@example.invalid",
            name="Test Owner",
            username="test_owner",
            role="instructor",
        ),
        "other": Usuario(
            id="test-other",
            email="other@example.invalid",
            name="Test Other",
            username="test_other",
            role="student",
        ),
    }
    with app.app_context():
        db.session.add_all(users_by_role.values())
        db.session.commit()
        for user in users_by_role.values():
            db.session.refresh(user)
            db.session.expunge(user)
    return users_by_role


@pytest.fixture
def guardar_clase(app, db):
    from database import Clase

    def guardar(publicador):
        clase = Clase(
            id=str(uuid4()),
            publisherId=publicador.id,
            name="Clase de salsa",
            description="Pasos básicos y vueltas.",
            style="Salsa",
            discipline="Danza",
            subdiscipline="Salsa",
            startTime="10:00",
            endTime="11:00",
            difficulty="Principiante",
            thumbnailUrl="https://images.example.invalid/salsa.png",
            videoUrl="https://videos.example.invalid/salsa.mp4",
            duration=60,
            publishDate=datetime(2026, 1, 15, tzinfo=timezone.utc),
        )
        with app.app_context():
            db.session.add(clase)
            db.session.commit()
            db.session.refresh(clase)
            db.session.expunge(clase)
        return clase

    return guardar


@pytest.fixture
def auth_header(app):
    def make_auth_header(user):
        with app.app_context():
            token = create_access_token(identity=user.id)
        return {"Authorization": f"Bearer {token}"}

    return make_auth_header
