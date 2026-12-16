import os
import sys

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Point database.db at a temporary file so tests never touch the real DB."""
    import database.db as db

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    return db


@pytest.fixture
def app(tmp_db):
    """Flask app whose import-time init/seed runs against the temporary DB."""
    import importlib

    import app as app_module

    app_module = importlib.reload(app_module)
    app_module.app.config.update(TESTING=True)
    return app_module.app


@pytest.fixture
def client(app):
    return app.test_client()
