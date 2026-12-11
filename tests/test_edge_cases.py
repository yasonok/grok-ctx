"""Edge cases: wrong input, dropped or timed out connections, empty data.

Nothing in this file talks to a real service. Model calls are mocked, and the
two socket level cases use a throwaway listener on 127.0.0.1 with a random
port.
"""
import http.client
import json
import socket
import threading
import urllib.parse

import pytest

from grok_ctx import answering, cli, context, grok, server, store

EMPTY_CORPUS = {"docs": [], "memories": []}


@pytest.fixture(autouse=True)
def _clean_cache():
    context.clear_cache()
    yield
    context.clear_cache()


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


def call(base_url, path, method="GET", raw_body=None):
    """Send a request, optionally with a raw body that is not valid JSON."""
    host, port = base_url.split("//")[1].split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=10)
    body = None
    headers = {}
    if raw_body is not None:
        body = raw_body.encode("utf-8")
        headers = {"Content-Type": "application/json",
                   "Content-Length": str(len(body))}
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    payload = json.loads(response.read().decode("utf-8"))
    status = response.status
    conn.close()
    return status, payload


def query_path(route, **params):
    return route + "?" + urllib.parse.urlencode(params)


class RawResponse:
    """A response object whose body is whatever bytes the test hands over."""

    def __init__(self, raw: bytes):
        self._raw = raw

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class BrokenResponse:
    """A response that dies while the body is being read."""

    def read(self):
        raise http.client.IncompleteRead(b"")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def no_network(monkeypatch):
    """Make any outgoing request an explicit test failure."""

    def boom(*args, **kwargs):
        raise AssertionError("this test must not reach the network")

    monkeypatch.setattr("urllib.request.urlopen", boom)


# ------------------------------------------------------------ wrong input --
def test_ctx_endpoint_without_a_query_returns_an_empty_block(base_url):
    status, body = call(base_url, "/ctx")
    assert status == 200
    assert body["query"] == ""
    assert body["chars"] == 0
    assert body["text"] == ""


def test_ctx_endpoint_with_a_budget_that_is_not_a_number_uses_the_default(base_url):
    status, body = call(base_url, query_path("/ctx", query="HL-01", budget="abc"))
    assert status == 200
    assert body["budget"] == context.DEFAULT_BUDGET
    assert body["chars"] <= context.DEFAULT_BUDGET


def test_ctx_endpoint_clamps_a_budget_that_is_too_small(base_url):
    status, body = call(base_url, query_path("/ctx", query="HL-01 濾網", budget=1))
    assert status == 200
    assert body["chars"] <= context.MIN_BUDGET


def test_ctx_with_a_budget_that_is_not_a_number_raises():
    with pytest.raises(ValueError):
        context.ctx("HL-01 濾網", budget="abc")


def test_search_endpoint_without_a_query_returns_no_hits(base_url):
    status, body = call(base_url, "/search")
    assert status == 200
    assert body["count"] == 0
    assert body["results"] == []


def test_search_endpoint_with_a_non_numeric_k_uses_the_default(base_url):
    status, body = call(base_url, query_path("/search", query="配送", k="abc"))
    assert status == 200
    assert body["k"] == 5


def test_search_endpoint_with_a_broken_filter_string_ignores_the_filter(base_url):
    status, body = call(base_url, query_path("/search", query="配送",
                                             filters="not-json"))
    assert status == 200
    assert body["filters"] == {}
    assert body["count"] >= 1


def test_search_with_an_unknown_filter_key_ignores_it():
    hits = store.search("配送", k=5, filters={"nonsense": "x"})
    assert hits


def test_search_with_an_empty_query_returns_nothing():
    assert store.search("") == []
    assert store.search("   ") == []
    assert store.search_memories("") == []


def test_expand_endpoint_without_a_ref_reports_an_empty_reference(base_url):
    status, body = call(base_url, "/expand")
    assert status == 200
    assert body["text"] == "empty reference"


def test_expand_rejects_references_in_an_unknown_format():
    assert "unsupported" in context.expand("bogus:1")
    assert "unsupported" in context.expand("HL-01")
    assert "empty reference" == context.expand("")


def test_expand_rejects_a_rag_reference_without_a_document_id():
    assert "bad reference format" in context.expand("rag:#0")


def test_expand_reports_an_id_or_a_chunk_that_does_not_exist():
    assert "not found" in context.expand("mem:no-such-note")
    assert "not found" in context.expand("rag:product:HL-01#99")


def test_load_corpus_of_a_path_that_does_not_exist_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        store.load_corpus(tmp_path / "missing.json")


def test_load_corpus_of_a_file_that_is_not_json_raises(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        store.load_corpus(broken)


def test_unknown_endpoint_is_404_for_post_as_well(base_url):
    status, body = call(base_url, "/nope", "POST", "{}")
    assert status == 404
    assert body["error"] == "unknown endpoint"


def test_a_post_body_that_is_not_json_is_ignored(base_url):
    status, body = call(base_url, "/ctx", "POST", '{"query": ')
    assert status == 200
    assert body["query"] == ""
    assert body["text"] == ""


def test_a_post_body_that_is_not_a_json_object_is_ignored(base_url):
    status, body = call(base_url, "/search", "POST", "[1, 2, 3]")
    assert status == 200
    assert body["count"] == 0


def test_cli_without_a_query_and_without_expand_exits_with_an_error():
    with pytest.raises(SystemExit) as excinfo:
        cli.main([])
    assert excinfo.value.code == 2


def test_cli_expand_of_an_unknown_reference_prints_the_message(capsys):
    assert cli.main(["--expand", "bogus:1"]) == 0
    assert "unsupported" in capsys.readouterr().out


# ------------------------------------- timeouts and dropped connections --
def test_chat_reports_a_timeout(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")

    def slow(request, timeout=None):
        raise TimeoutError("timed out")

    monkeypatch.setattr("urllib.request.urlopen", slow)
    with pytest.raises(grok.ApiError) as excinfo:
        grok.chat([{"role": "user", "content": "hi"}], timeout=1)
    assert "timed out" in str(excinfo.value)


def test_chat_reports_a_dropped_connection(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")

    def dropped(request, timeout=None):
        raise http.client.RemoteDisconnected("remote end closed")

    monkeypatch.setattr("urllib.request.urlopen", dropped)
    with pytest.raises(grok.ApiError) as excinfo:
        grok.chat([{"role": "user", "content": "hi"}])
    assert "API" in str(excinfo.value)


def test_chat_reports_a_connection_reset(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")

    def reset(request, timeout=None):
        raise ConnectionResetError("connection reset")

    monkeypatch.setattr("urllib.request.urlopen", reset)
    with pytest.raises(grok.ApiError):
        grok.chat([{"role": "user", "content": "hi"}])


def test_chat_reports_a_body_that_dies_while_it_is_read(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda request, timeout=None: BrokenResponse())
    with pytest.raises(grok.ApiError) as excinfo:
        grok.chat([{"role": "user", "content": "hi"}])
    assert "API" in str(excinfo.value)


def test_chat_reports_a_body_that_is_not_json(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda request, timeout=None: RawResponse(b"<html>"))
    with pytest.raises(grok.ApiError) as excinfo:
        grok.chat([{"role": "user", "content": "hi"}])
    assert "not JSON" in str(excinfo.value)


def test_chat_times_out_against_an_endpoint_that_never_answers(monkeypatch):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    accepted = []
    stop = threading.Event()

    def hang():
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        accepted.append(conn)
        stop.wait(10)

    thread = threading.Thread(target=hang, daemon=True)
    thread.start()
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setenv("XAI_BASE_URL", "http://127.0.0.1:%d/v1" % port)
    try:
        with pytest.raises(grok.ApiError) as excinfo:
            grok.chat([{"role": "user", "content": "hi"}], timeout=1)
    finally:
        stop.set()
        thread.join(timeout=5)
        listener.close()
        for conn in accepted:
            conn.close()
    assert "timed out" in str(excinfo.value)


def test_chat_reports_an_endpoint_that_closes_without_answering(monkeypatch):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    accepted = []
    done = threading.Event()

    def drop():
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        accepted.append(conn)
        conn.close()
        done.set()

    thread = threading.Thread(target=drop, daemon=True)
    thread.start()
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setenv("XAI_BASE_URL", "http://127.0.0.1:%d/v1" % port)
    try:
        with pytest.raises(grok.ApiError) as excinfo:
            grok.chat([{"role": "user", "content": "hi"}], timeout=5)
    finally:
        thread.join(timeout=5)
        listener.close()
        for conn in accepted:
            conn.close()
    assert "API" in str(excinfo.value)


def test_ask_endpoint_reports_a_dropped_model_call(base_url, monkeypatch):
    def dropped(messages, **kwargs):
        raise grok.ApiError("the API connection dropped")

    monkeypatch.setattr(grok, "chat", dropped)
    status, body = call(base_url, "/ask", "POST", '{"query": "HL-01 濾網"}')
    assert status == 400
    assert body["type"] == "ApiError"
    assert "dropped" in body["error"]


# ------------------------------------------------------------ empty data --
def test_search_on_an_empty_corpus_returns_nothing():
    assert store.search("HL-01 濾網", corpus=EMPTY_CORPUS) == []


def test_search_memories_on_an_empty_memory_list_returns_nothing():
    assert store.search_memories("配送", corpus=EMPTY_CORPUS) == []


def test_ctx_on_an_empty_corpus_is_empty():
    assert context.ctx("HL-01 濾網", corpus=EMPTY_CORPUS) == ""


def test_expand_on_an_empty_corpus_says_not_found():
    assert "not found" in context.expand("mem:note-0001", corpus=EMPTY_CORPUS)
    assert "not found" in context.expand("rag:product:HL-01#0",
                                         corpus=EMPTY_CORPUS)


def test_a_corpus_without_docs_or_memories_does_not_crash():
    assert store.search("HL-01 濾網", corpus={}) == []
    assert store.search_memories("HL-01 濾網", corpus={}) == []
    assert context.ctx("HL-01 濾網", corpus={}) == ""
    assert context.expand("mem:note-0001", corpus={}) == "memory not found: note-0001"


def test_sources_for_an_empty_context_is_empty():
    assert context.sources_for("") == []
    assert context.collect_references("") == []


def test_an_empty_query_result_never_calls_the_model():
    def boom(messages, **kwargs):
        raise AssertionError("the model must not be called")

    result = answering.answer("HL-01 濾網", corpus=EMPTY_CORPUS, chat_fn=boom)
    assert result["used_api"] is False
    assert result["sources"] == []
    assert result["answer"] == answering.NOT_FOUND


def test_an_empty_model_answer_is_returned_as_an_empty_string(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    raw = json.dumps({"choices": [{"message": {"content": None}}]}).encode("utf-8")
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda request, timeout=None: RawResponse(raw))
    assert grok.chat([{"role": "user", "content": "hi"}]) == ""


def test_a_document_with_a_broken_chunk_index_does_not_crash():
    corpus = {"docs": [{"doc_id": "x", "chunk_index": "not-a-number",
                        "title": "t", "url": "", "text": "HL-01 濾網"}],
              "memories": []}
    assert context.expand("rag:x#0", corpus=corpus) == "HL-01 濾網"
    text = context.ctx("HL-01 濾網", corpus=corpus)
    assert context.sources_for(text, corpus=corpus) == [
        {"ref": "rag:x#not-a-number", "title": "t", "url": ""}
    ]


# -------------------------------------------------- no API key configured --
def test_chat_with_a_blank_key_raises_without_touching_the_network(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "   ")
    no_network(monkeypatch)
    with pytest.raises(grok.MissingApiKeyError) as excinfo:
        grok.chat([{"role": "user", "content": "hi"}])
    assert "XAI_API_KEY" in str(excinfo.value)


def test_answer_without_a_key_raises_before_any_request(monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    no_network(monkeypatch)
    with pytest.raises(grok.MissingApiKeyError):
        answering.answer("HL-01 濾網多久要換")


def test_cli_ask_without_a_key_returns_an_error_code(monkeypatch, capsys):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    no_network(monkeypatch)
    assert cli.main(["--ask", "HL-01 濾網多久要換"]) == 2
    assert "XAI_API_KEY" in capsys.readouterr().err


def test_ask_endpoint_with_a_broken_body_and_no_key_stays_offline(base_url,
                                                                  monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    no_network(monkeypatch)
    status, body = call(base_url, "/ask", "POST", "{oops")
    assert status == 200
    assert body["used_api"] is False
    assert body["sources"] == []
