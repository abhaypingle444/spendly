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
