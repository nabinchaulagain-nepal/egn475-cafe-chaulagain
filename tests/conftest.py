import pytest

from app import app as flask_app
from db import init_db_command


@pytest.fixture
def app(tmp_path):
    flask_app.config.update(TESTING=True, DATABASE=str(tmp_path / "test.sqlite"))
    with flask_app.app_context():
        # Runs the same code as "flask init-db": fresh tables from schema.sql
        # plus the seed data: users "staff" (staffpass123) and "marta"
        # (martapass123), the menu and three orders.
        init_db_command.callback()
    yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password})
