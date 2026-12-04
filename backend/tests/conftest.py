"""Shared test configuration.

Tests must never read or write the developer's local SQLite database or upload
directory, so an isolated temporary data directory is configured *before* the
application settings module is imported.
"""
import os
import sys
import tempfile

_TEST_DATA_DIR = tempfile.mkdtemp(prefix="savemyit-tests-")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DATA_DIR, 'test.db')}"
os.environ["DATA_DIR"] = _TEST_DATA_DIR
os.environ["UPLOADS_DIR"] = os.path.join(_TEST_DATA_DIR, "uploads")
os.makedirs(os.environ["UPLOADS_DIR"], exist_ok=True)
# Real provider credentials must never be used by the automated suite.
for _name in ("BRAVE_SEARCH_API_KEY", "JSEARCH_API_KEY", "RAPIDAPI_KEY", "SERPER_API_KEY", "TAVILY_API_KEY", "SMTP_PASSWORD", "S3_SECRET_ACCESS_KEY"):
    os.environ.pop(_name, None)

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_process_state():
    """Clear in-process caches and rate-limit counters between tests."""
    from app.core.rate_limit import reset_rate_limits
    from app.services.opportunity_discovery import clear_source_cache

    reset_rate_limits()
    clear_source_cache()
    yield
    reset_rate_limits()
    clear_source_cache()
