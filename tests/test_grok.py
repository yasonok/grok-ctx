"""Tests for the API client. No real request ever leaves the machine."""
import json

import pytest

from grok_ctx import grok


class FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_missing_key_raises_a_clear_error(monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    with pytest.raises(grok.MissingApiKeyError) as excinfo:
        grok.chat([{"role": "user", "content": "hi"}])
    assert "XAI_API_KEY" in str(excinfo.value)


def test_defaults_follow_the_public_documentation(monkeypatch):
    monkeypatch.delenv("XAI_BASE_URL", raising=False)
    monkeypatch.delenv("XAI_MODEL", raising=False)
    assert grok.base_url() == "https://api.x.ai/v1"
    assert grok.model() == "grok-4"


def test_environment_can_override_base_url_and_model(monkeypatch):
    monkeypatch.setenv("XAI_BASE_URL", "https://example.invalid/v1/")
    monkeypatch.setenv("XAI_MODEL", "grok-mini")
    assert grok.base_url() == "https://example.invalid/v1"
    assert grok.model() == "grok-mini"


def test_chat_posts_to_the_completions_endpoint(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["headers"] = request.headers
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse({"choices": [{"message": {"content": "hello"}}]})

    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    answer = grok.chat([{"role": "user", "content": "hi"}])
    assert answer == "hello"
    assert captured["url"].endswith("/chat/completions")
    assert captured["body"]["messages"][0]["content"] == "hi"


def test_chat_reports_an_unexpected_response_shape(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda request, timeout=None: FakeResponse({}))
    with pytest.raises(grok.ApiError):
        grok.chat([{"role": "user", "content": "hi"}])
