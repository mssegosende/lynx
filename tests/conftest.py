import os

import pytest

from lynx import llm_client

LIVE_MARKER = "live"
API_KEY_VARIABLE = "GEMINI_API_KEY"


class GeminiBlockedError(RuntimeError):
    pass


def blocked_client(*args, **kwargs):
    raise GeminiBlockedError("Tests must not call Gemini. Mark the test with @pytest.mark.live to allow it.")


def pytest_configure(config):
    config.addinivalue_line("markers", f"{LIVE_MARKER}: calls the real Gemini API; skipped without {API_KEY_VARIABLE}")


def pytest_collection_modifyitems(config, items):
    if os.environ.get(API_KEY_VARIABLE):
        return
    skip_live = pytest.mark.skip(reason=f"{API_KEY_VARIABLE} is not set in the environment")
    for item in items:
        if LIVE_MARKER in item.keywords:
            item.add_marker(skip_live)


@pytest.fixture(autouse=True)
def block_gemini(request, monkeypatch):
    llm_client.get_client.cache_clear()
    if LIVE_MARKER not in request.keywords:
        monkeypatch.setattr(llm_client.genai, "Client", blocked_client)
    yield
    llm_client.get_client.cache_clear()
