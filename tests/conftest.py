"""Global pytest configuration: isolate tests from live .env Neon Auth / Postgres / PIN."""
from __future__ import annotations

import os
import pytest

# Set empty strings before test modules import app.web.db / app.web.neon_auth so
# load_dotenv(..., override=False) cannot pull live production creds into tests.
for _var in ("DATABASE_URL", "NEON_AUTH_BASE_URL", "APP_PIN"):
    os.environ[_var] = ""


@pytest.fixture(autouse=True)
def _isolate_test_env(monkeypatch):
    """Default every test to open local SQLite mode unless the test explicitly opts in."""
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "")
    monkeypatch.setenv("APP_PIN", "")
