"""
Global pytest isolation fixture (v4.3.6):
Forces ALL tests to use a fresh temporary SQLite DB under `tmp_path_factory`
so `pytest` NEVER writes dummy rows into production `woojin-blog-studio/data/studio.db`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

STUDIO_DIR = Path(__file__).resolve().parent.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import core.db as core_db


@pytest.fixture(scope="session", autouse=True)
def isolate_test_database(tmp_path_factory: pytest.TempPathFactory):
    tmp_dir = tmp_path_factory.mktemp("woojin_pytest_db")
    test_db = str(tmp_dir / "studio_test.db")
    orig_db_path = core_db.DB_PATH
    core_db.DB_PATH = test_db
    core_db.bootstrap_database()
    yield test_db
    core_db.DB_PATH = orig_db_path
