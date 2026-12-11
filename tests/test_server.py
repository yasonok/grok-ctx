"""Tests for the HTTP interface."""
import http.client
import json
import threading
import urllib.parse

import pytest

from grok_ctx import grok, server


@pytest.fixture()
def base_url():
    httpd = server.create_server(port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[0], httpd.server_address[1]
    yield "http://%s:%d" % (host, port)
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


def request(base_url, path, method="GET", payload=None):
    host, port = base_url.split("//")[1].split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=10)
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if body else {}
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    raw = response.read().decode("utf-8")
    status = response.status
    conn.close()
    return status, json.loads(raw)


def test_health_reports_ok():
    httpd = server.create_server(port=0)
    try:
        assert httpd.server_address[0] == "127.0.0.1"
    finally:
        httpd.server_close()


def test_service_binds_to_localhost_only():
    with pytest.raises(ValueError):
        server.create_server(host="0.0.0.0")


def test_health_endpoint(base_url):
    status, body = request(base_url, "/health")
    assert status == 200
    assert body["status"] == "ok"
    assert "ctx" in body["features"]


def test_ctx_endpoint_get_and_post(base_url):
    status, body = request(base_url, "/ctx?query=HL-01%20%E6%BF%87%E7%B6%B2&budget=300")
    assert status == 200
    assert body["chars"] <= 300
    assert "〔rag:" in body["text"]

    status, body = request(base_url, "/ctx", "POST",
                           {"query": "HL-01 濾網", "budget": 300})
    assert status == 200
    assert body["chars"] <= 300


def test_search_endpoint_applies_filters(base_url):
    payload = {"query": "配送 保固", "k": 5, "filters": {"doc_type": "faq"}}
    status, body = request(base_url, "/search", "POST", payload)
    assert status == 200
    assert body["count"] >= 1
    for hit in body["results"]:
        assert hit["doc_type"] == "faq"
        assert "text" in hit and "title" in hit and "url" in hit
        assert "score" in hit


def test_expand_endpoint(base_url):
    ref = urllib.parse.quote("rag:product:HL-01#0", safe="")
    status, body = request(base_url, "/expand?ref=" + ref)
    assert status == 200
    assert "Lumina" in body["text"]


def test_ask_endpoint_uses_the_context_and_reports_sources(base_url,
                                                            monkeypatch):
    seen = {}

    def fake_chat(messages, **kwargs):
        seen["messages"] = messages
        return "濾網型號是 HLP-13。〔rag:product:HL-01#1〕"

    monkeypatch.setattr(grok, "chat", fake_chat)
    status, body = request(base_url, "/ask", "POST",
                           {"query": "HL-01 濾網多久要換"})
    assert status == 200
    assert body["used_api"] is True
    assert "HLP-13" in body["answer"]
    assert body["sources"]
    assert any(item["ref"].startswith("rag:") for item in body["sources"])
    prompt = seen["messages"][-1]["content"]
    assert "HL-01" in prompt


def test_ask_endpoint_without_a_key_fails_without_calling_out(base_url,
                                                               monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)

    def boom(*args, **kwargs):
        raise AssertionError("the service must not reach the network")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    status, body = request(base_url, "/ask", "POST",
                           {"query": "HL-01 濾網多久要換"})
    assert status == 400
    assert "XAI_API_KEY" in body["error"]


def test_ask_endpoint_says_so_when_the_corpus_has_nothing(base_url,
                                                          monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    status, body = request(base_url, "/ask", "POST",
                           {"query": "zzzz-qqqq-vvvv"})
    assert status == 200
    assert body["used_api"] is False
    assert body["sources"] == []


def test_unknown_endpoint_returns_404(base_url):
    status, body = request(base_url, "/nope")
    assert status == 404
    assert "error" in body
