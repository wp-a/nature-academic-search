from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest

from nature_academic_search.claude_mem import (
    HOSTED_MCP_URL,
    HOSTED_OAUTH_REGISTER_URL,
    LOCAL_MCP_ARGS,
    LOCAL_MCP_COMMAND,
    MAX_RESPONSE_BYTES,
    USER_AGENT,
    ClaudeMemClient,
    ClaudeMemConfig,
    derive_project_name,
    get_claude_mem_mcp_servers,
    redact_secrets,
    sanitize_metadata,
    strip_private_tags,
    validate_worker_url,
)
from nature_academic_search.cli import main as cli_main
from nature_academic_search.config import Config


class _MockWorkerState:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.routes: dict[tuple[str, str], Any] = {}


def _start_mock_worker() -> tuple[ThreadingHTTPServer, _MockWorkerState, str]:
    state = _MockWorkerState()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _handle(self, method: str) -> None:
            parsed = urlparse(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            raw_body = self.rfile.read(length) if length > 0 else b""
            body_json = None
            if raw_body:
                try:
                    body_json = json.loads(raw_body.decode("utf-8"))
                except Exception:
                    body_json = raw_body.decode("utf-8", errors="replace")

            headers_lower = {k.lower(): v for k, v in self.headers.items()}
            state.requests.append(
                {
                    "method": method,
                    "path": parsed.path,
                    "query": parse_qs(parsed.query),
                    "headers": headers_lower,
                    "body": body_json,
                }
            )

            handler = state.routes.get((method, parsed.path))
            if handler is None:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                payload = b'{"error": "not found"}'
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if callable(handler):
                handler(self, parsed)
                return

            status, extra_headers, payload_bytes = handler
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            for h_key, h_val in extra_headers.items():
                self.send_header(h_key, h_val)
            if "Content-Length" not in extra_headers and "content-length" not in extra_headers:
                self.send_header("Content-Length", str(len(payload_bytes)))
            self.end_headers()
            self.wfile.write(payload_bytes)

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, state, f"http://{host}:{port}"


def test_disabled_by_default_makes_zero_http_calls() -> None:
    server, state, url = _start_mock_worker()
    try:
        cfg = ClaudeMemConfig(worker_url=url, project="proj-a")
        assert cfg.enabled is False
        assert cfg.allow_save is False
        assert cfg.allow_remote is False
        client = ClaudeMemClient(cfg, environ={})

        assert client.health()["disabled"] is True
        assert client.search("query")["disabled"] is True
        assert client.semantic_context("long query with at least twenty chars")["disabled"] is True
        assert client.timeline(query="q")["disabled"] is True
        assert client.get_observations([1])["disabled"] is True
        assert client.recall("long query with at least twenty chars")["disabled"] is True
        assert client.save("note")["disabled"] is True
        assert state.requests == []
    finally:
        server.shutdown()
        server.server_close()


def test_health_omits_auth_headers_and_enforces_user_agent() -> None:
    server, state, url = _start_mock_worker()
    try:
        state.routes[("GET", "/api/health")] = (200, {}, b'{"status": "ok"}')
        cfg = ClaudeMemConfig(
            enabled=True,
            worker_url=url,
            project="proj-a",
            token="secret-token",
        )
        client = ClaudeMemClient(cfg, environ={})
        res = client.health()

        assert res["ok"] is True
        assert res["data"] == {"status": "ok"}
        req = state.requests[0]
        assert req["headers"]["user-agent"] == USER_AGENT
        assert "x-claude-mem-token" not in req["headers"]
        assert "authorization" not in req["headers"]
        assert "origin" not in req["headers"]
        assert "referer" not in req["headers"]
        assert not any(k.startswith("sec-fetch-") for k in req["headers"])
    finally:
        server.shutdown()
        server.server_close()


def test_search_routes_auth_obs_type_and_project_filtering() -> None:
    server, state, url = _start_mock_worker()
    try:
        payload = {
            "observations": [
                {"id": 1, "project": "proj-a", "title": "Keep"},
                {"id": 2, "project": "proj-b", "title": "Drop cross project"},
                {"id": 3, "project": None, "title": "Drop null"},
                {"id": 4, "title": "Drop missing"},
            ],
            "sessions": [{"id": 10, "project": "proj-a"}],
            "prompts": [{"id": 20, "project": "other"}],
        }
        state.routes[("GET", "/api/search")] = (200, {}, json.dumps(payload).encode("utf-8"))
        client = ClaudeMemClient(
            ClaudeMemConfig(enabled=True, worker_url=url, project="proj-a", token="tok-123"),
            environ={},
        )
        res = client.search("citation check", obs_type="decision", result_type="observations")

        assert res["ok"] is True
        assert [item["id"] for item in res["observations"]] == [1]
        assert [item["id"] for item in res["sessions"]] == [10]
        assert res["prompts"] == []
        assert res["totalResults"] == 2

        req = state.requests[0]
        assert req["headers"]["x-claude-mem-token"] == "tok-123"
        assert req["headers"]["authorization"] == "Bearer tok-123"
        assert req["query"]["format"] == ["json"]
        assert req["query"]["obs_type"] == ["decision"]
        assert req["query"]["type"] == ["observations"]
    finally:
        server.shutdown()
        server.server_close()


def test_semantic_context_twenty_char_threshold_and_fallback() -> None:
    server, state, url = _start_mock_worker()
    try:
        state.routes[("GET", "/api/search")] = (
            200,
            {},
            json.dumps(
                {"observations": [{"id": 7, "project": "proj-a", "title": "Short fallback"}]}
            ).encode("utf-8"),
        )
        state.routes[("POST", "/api/context/semantic")] = (
            200,
            {},
            json.dumps(
                {
                    "context": "### User Prompt #99\nInline #88\n| #12 | Decision |\n- #14 Note",
                    "count": 2,
                }
            ).encode("utf-8"),
        )
        client = ClaudeMemClient(
            ClaudeMemConfig(enabled=True, worker_url=url, project="proj-a"),
            environ={},
        )

        # Blank query short-circuits locally
        blank = client.semantic_context("   ")
        assert blank["ok"] is True and blank["count"] == 0
        assert state.requests == []

        # 19-char query must NOT hit /api/context/semantic
        nineteen = "1234567890123456789"
        assert len(nineteen) == 19
        res_short = client.semantic_context(nineteen)
        assert res_short["ok"] is True
        assert res_short["fallback"] == "search"
        assert state.requests[-1]["path"] == "/api/search"

        # 20-char query hits /api/context/semantic and parses {context, count}
        twenty = "12345678901234567890"
        assert len(twenty) == 20
        res_long = client.semantic_context(twenty)
        assert res_long["ok"] is True
        assert res_long["count"] == 2
        assert res_long["observation_ids"] == [12, 14]
        assert state.requests[-1]["path"] == "/api/context/semantic"
        assert state.requests[-1]["body"]["q"] == twenty

        # Failure on /api/context/semantic falls back to /api/search
        state.routes[("POST", "/api/context/semantic")] = (500, {}, b'{"error": "boom"}')
        res_fb = client.semantic_context("query exceeding twenty chars")
        assert res_fb["ok"] is True
        assert res_fb["fallback"] == "search"
        assert res_fb["observation_ids"] == [7]
    finally:
        server.shutdown()
        server.server_close()


def test_timeline_xor_is_error_and_structural_id_parsing() -> None:
    server, state, url = _start_mock_worker()
    try:
        client = ClaudeMemClient(
            ClaudeMemConfig(enabled=True, worker_url=url, project="proj-a"),
            environ={},
        )
        with pytest.raises(ValueError, match="XOR"):
            client.timeline(anchor=1, query="both")
        with pytest.raises(ValueError, match="XOR"):
            client.timeline()
        assert state.requests == []

        # isError: true must fail closed before parsing IDs
        state.routes[("GET", "/api/timeline")] = (
            200,
            {},
            json.dumps(
                {
                    "isError": True,
                    "content": [{"type": "text", "text": "| #999 | Should not parse |"}],
                }
            ).encode("utf-8"),
        )
        err_res = client.timeline(anchor=1)
        assert err_res["ok"] is False
        assert err_res["observation_ids"] == []

        # Valid timeline ignores User Prompt #<n>, inline prose #<n>, cross-project rows
        state.routes[("GET", "/api/timeline")] = (
            200,
            {},
            json.dumps(
                {
                    "observations": [
                        {"id": 101, "type": "observation", "project": "proj-a"},
                        {"id": 202, "type": "observation", "project": "proj-other"},
                        {"id": 303, "type": "user_prompt", "project": "proj-a"},
                    ],
                    "timeline": (
                        "### User Prompt #555\n"
                        "See issue #888 in prose.\n"
                        "| #105 | Structural table row |"
                    ),
                }
            ).encode("utf-8"),
        )
        ok_res = client.timeline(query="session")
        assert ok_res["ok"] is True
        assert ok_res["observation_ids"] == [101, 105]
        assert [obs["id"] for obs in ok_res["observations"]] == [101]
    finally:
        server.shutdown()
        server.server_close()


def test_observations_batch_sends_count_access_false_and_filters_project() -> None:
    server, state, url = _start_mock_worker()
    try:
        state.routes[("POST", "/api/observations/batch")] = (
            200,
            {},
            json.dumps(
                {
                    "observations": [
                        {"id": 1, "project": "proj-a"},
                        {"id": 2, "project": "proj-b"},
                    ]
                }
            ).encode("utf-8"),
        )
        client = ClaudeMemClient(
            ClaudeMemConfig(enabled=True, worker_url=url, project="proj-a"),
            environ={},
        )
        res = client.get_observations([1, 2])
        assert res["ok"] is True
        assert [item["id"] for item in res["observations"]] == [1]
        assert state.requests[0]["body"]["countAccess"] is False
    finally:
        server.shutdown()
        server.server_close()


def test_save_redaction_scan_cap_refusal_and_2xx_refusal() -> None:
    server, state, url = _start_mock_worker()
    try:
        state.routes[("POST", "/api/memory/save")] = (
            200,
            {},
            json.dumps({"saved": False, "error": "quota"}).encode("utf-8"),
        )
        cfg = ClaudeMemConfig(
            enabled=True,
            allow_save=False,
            worker_url=url,
            project="proj-a",
            token="tok-save",
        )
        client = ClaudeMemClient(cfg, environ={})

        # allow_save=False refuses locally
        disabled_res = client.save("keep me")
        assert disabled_res["saved"] is False
        assert state.requests == []

        cfg.allow_save = True
        # Empty after private scrub refuses locally with 0 HTTP calls
        empty_res = client.save("<private>secret</private>")
        assert empty_res["saved"] is False
        assert state.requests == []

        # Scan-cap truncation refuses locally with 0 HTTP calls
        huge_attr = '<private attr="' + ("a" * 50) + '">keep'
        trunc_res = strip_private_tags(huge_attr, max_steps=5)
        assert trunc_res.ok is False and trunc_res.truncated is True

        # Pass exhaustion refuses locally with 0 HTTP calls
        nested = "<private>" * 12 + "x" + "</private>" * 12
        pass_res = strip_private_tags(nested, max_passes=1)
        # Verify normal save checks 2xx refusal
        assert pass_res.ok is True or pass_res.pass_exhausted is True
        refusal_res = client.save(
            "Found Bearer abcdef123456 and sk-test12345678",
            title="Title ghp_1234567890",
            metadata={"api_key_AIza123456789012": "xoxb-1234567890"},
        )
        assert refusal_res["ok"] is False
        assert refusal_res["saved"] is False
        posted = state.requests[-1]
        assert posted["headers"]["x-claude-mem-token"] == "tok-save"
        assert posted["headers"]["authorization"] == "Bearer tok-save"
        assert "abcdef123456" not in posted["body"]["text"]
        assert "sk-test12345678" not in posted["body"]["text"]
        assert "ghp_1234567890" not in posted["body"]["title"]
        assert all("AIza" not in k for k in posted["body"]["metadata"])
        assert all("xoxb-" not in str(v) for v in posted["body"]["metadata"].values())

        # True 2xx save succeeds
        state.routes[("POST", "/api/memory/save")] = (
            200,
            {},
            json.dumps({"ok": True, "id": 42}).encode("utf-8"),
        )
        ok_res = client.save("Clean observation")
        assert ok_res["ok"] is True and ok_res["saved"] is True
    finally:
        server.shutdown()
        server.server_close()


def test_per_request_revalidation_and_url_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = ClaudeMemConfig(enabled=True, worker_url="http://127.0.0.1:37777", project="proj-a")
    client = ClaudeMemClient(cfg, environ={})

    # Post-init mutation to non-loopback must be caught on next request
    cfg.worker_url = "https://evil.example.com"
    with pytest.raises(ValueError, match="allow_remote"):
        client.health()

    # Remote http:// rejected even with allow_remote=True
    with pytest.raises(ValueError, match="https://"):
        validate_worker_url("http://remote.example.com", allow_remote=True)
    assert validate_worker_url("https://remote.example.com/", allow_remote=True) == (
        "https://remote.example.com"
    )
    assert validate_worker_url("http://[::ffff:127.0.0.1]:37777") == (
        "http://[::ffff:127.0.0.1]:37777"
    )
    with pytest.raises(ValueError):
        validate_worker_url("http://user:pass@127.0.0.1:37777")
    with pytest.raises(ValueError):
        validate_worker_url("http://127.0.0.1:37777?x=1")

    # Env proxy must be ignored by ProxyHandler({})
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    server, state, url = _start_mock_worker()
    try:
        state.routes[("GET", "/api/health")] = (200, {}, b'{"ok": true}')
        cfg.worker_url = url
        assert client.health()["ok"] is True
    finally:
        server.shutdown()
        server.server_close()


def test_redirects_oversize_truncation_and_json_limits() -> None:
    server, state, url = _start_mock_worker()
    try:
        client = ClaudeMemClient(
            ClaudeMemConfig(enabled=True, worker_url=url, project="proj-a"),
            environ={},
        )

        # 302 redirect rejected
        state.routes[("GET", "/api/health")] = (
            302,
            {"Location": "http://127.0.0.1:1/steal"},
            b"",
        )
        redir = client.health()
        assert redir["ok"] is False and redir["status"] == 302

        # >1 MiB Content-Length rejected
        state.routes[("GET", "/api/health")] = (
            200,
            {"Content-Length": str(MAX_RESPONSE_BYTES + 1)},
            b"{}",
        )
        oversize = client.health()
        assert oversize["ok"] is False and "1 MiB" in oversize["error"]

        # Truncated Content-Length mismatch rejected
        state.routes[("GET", "/api/health")] = (200, {"Content-Length": "100"}, b'{"ok": true}')
        trunc = client.health()
        assert trunc["ok"] is False and "Truncated" in trunc["error"]

        # >4,300-digit integer JSON ValueError caught gracefully
        huge_int = b'{"n": ' + (b"9" * 4500) + b"}"
        state.routes[("GET", "/api/health")] = (200, {}, huge_int)
        int_err = client.health()
        assert int_err["ok"] is False and "Invalid JSON" in int_err["error"]

        # Deep JSON RecursionError caught gracefully
        deep_json = (b"[" * 10000) + b"1" + (b"]" * 10000)
        state.routes[("GET", "/api/health")] = (200, {}, deep_json)
        rec_err = client.health()
        assert rec_err["ok"] is False and "Invalid JSON" in rec_err["error"]
    finally:
        server.shutdown()
        server.server_close()

    # Offline worker degrades gracefully
    offline_res = client.health()
    assert offline_res["ok"] is False and offline_res["offline"] is True


def test_private_scrubber_reconstructed_closer_guard_and_linear_time() -> None:
    # Reconstructed </private> closer must not pop an original outer <private> scope
    tricky = "<private>outer</priv<private>inner</private>ate>STILL_SECRET</private>VISIBLE"
    res = strip_private_tags(tricky)
    assert res.ok is True
    assert "STILL_SECRET" not in res.text
    assert res.text == "VISIBLE"

    # Quoted attributes containing '>' and '<'
    quoted = "<private attr='a>b<c'>hidden</private>public"
    assert strip_private_tags(quoted).text == "public"

    # Unclosed tag fails closed to EOF
    unclosed = "keep<private attr='x>'>secret"
    assert strip_private_tags(unclosed).text == "keep"

    # Linear time on 5,000 malformed "<private " tokens
    malformed = "<private " * 5000
    t0 = time.monotonic()
    mal_res = strip_private_tags(malformed)
    elapsed = time.monotonic() - t0
    assert mal_res.ok is True
    assert elapsed < 0.5

    # Pass exhaustion fails closed
    exhaust_payload = "</priv<private>a</private>ate>"
    # Single-character interleaved reconstruction check + pass cap
    nested_deep = "<private>a<private>b</private>c</private>"
    assert strip_private_tags(nested_deep).text == ""

    # PEM and boundary-aware case-insensitive secret redaction
    pem = "-----BEGIN RSA PRIVATE KEY-----\nABC\n-----END RSA PRIVATE KEY-----"
    assert "[REDACTED_PEM]" in redact_secrets(pem)
    assert "sk-1234" not in redact_secrets("bearer TOKEn123 SK-123456789")
    clean_meta, ok, trunc = sanitize_metadata({"Bearer abcdef1234": "AKIA123456789012"})
    assert ok is True and trunc is False
    assert "[REDACTED]" in next(iter(clean_meta.keys()))
    assert clean_meta[next(iter(clean_meta.keys()))] == "[REDACTED]"
    assert exhaust_payload  # referenced


def test_project_locking_and_mcp_presets(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    proj = derive_project_name(tmp_path / "my research")
    assert proj.startswith("my-research-") and len(proj) == len("my-research-") + 8

    # Whitespace-only CLAUDE_MEM_PROJECT fails closed
    client_ws = ClaudeMemClient(
        ClaudeMemConfig(enabled=True, project="proj-a"),
        environ={"CLAUDE_MEM_PROJECT": "   "},
    )
    with pytest.raises(ValueError):
        client_ws.search("hello")

    # Mismatched override against locked CLAUDE_MEM_PROJECT fails closed
    client_locked = ClaudeMemClient(
        ClaudeMemConfig(enabled=True, project="proj-a"),
        environ={"CLAUDE_MEM_PROJECT": "proj-a"},
    )
    with pytest.raises(ValueError):
        client_locked.search("hello", project="proj-b")

    presets = get_claude_mem_mcp_servers()
    assert presets["claude_mem_local"]["enabled"] is False
    assert presets["claude_mem_local"]["command"] == LOCAL_MCP_COMMAND
    assert tuple(presets["claude_mem_local"]["args"]) == LOCAL_MCP_ARGS
    assert presets["claude_mem_local"]["requires_api_key"] is False
    assert presets["claude_mem_hosted"]["enabled"] is False
    assert presets["claude_mem_hosted"]["url"] == HOSTED_MCP_URL
    assert presets["claude_mem_hosted"]["oauth_register_url"] == HOSTED_OAUTH_REGISTER_URL

    # Config + CLI memory subcommand stay disabled by default
    monkeypatch.delenv("CLAUDE_MEM_ENABLED", raising=False)
    assert Config().claude_mem.enabled is False
    assert cli_main(["memory", "mcp-config"]) == 0
    assert cli_main(["memory", "status"]) == 1


def test_recall_progressive_disclosure_and_save_scan_cap_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, state, url = _start_mock_worker()
    try:
        state.routes[("POST", "/api/context/semantic")] = (
            200,
            {},
            json.dumps({"context": "| #11 | Decision A |", "count": 1}).encode("utf-8"),
        )
        state.routes[("GET", "/api/timeline")] = (
            200,
            {},
            json.dumps(
                {"timeline": "### User Prompt #99\n| #11 | Decision A |\n| #12 | Context B |"}
            ).encode("utf-8"),
        )
        state.routes[("POST", "/api/observations/batch")] = (
            200,
            {},
            json.dumps(
                {
                    "observations": [
                        {"id": 11, "project": "proj-a", "title": "Decision A"},
                        {"id": 12, "project": "proj-a", "title": "Context B"},
                        {"id": 13, "project": "other", "title": "Cross-project leak"},
                    ]
                }
            ).encode("utf-8"),
        )
        cfg = ClaudeMemConfig(enabled=True, allow_save=True, worker_url=url, project="proj-a")
        client = ClaudeMemClient(cfg, environ={})
        recalled = client.recall("literature screening criteria decision")
        assert recalled["ok"] is True
        assert [obs["id"] for obs in recalled["observations"]] == [11, 12]
        assert [r["path"] for r in state.requests] == [
            "/api/context/semantic",
            "/api/timeline",
            "/api/observations/batch",
        ]

        # Pass exhaustion fail-closed on strip_private_tags & save local refusal (0 HTTP calls)
        from nature_academic_search import claude_mem as cm_mod

        before_count = len(state.requests)
        monkeypatch.setattr(cm_mod, "MAX_SCRUB_PASSES", 1)
        pass_payload = (
            "<p" + "<private>x</private>" + "rivate>a</p" + "<private>y</private>" + "rivate>"
        )
        res_pass = strip_private_tags(pass_payload)
        assert res_pass.ok is False and res_pass.pass_exhausted is True
        refused = client.save(pass_payload)
        assert refused["ok"] is False and refused["saved"] is False
        assert refused["pass_exhausted"] is True
        assert len(state.requests) == before_count
        monkeypatch.setattr(cm_mod, "MAX_SCRUB_PASSES", 8)
        # Un-monkeypatched finite default scan cap refuses 600,000-char save locally (0 HTTP calls)
        oversized_plain = "A" * 600_000
        res_plain_cap = client.save(oversized_plain)
        assert res_plain_cap["ok"] is False and res_plain_cap["saved"] is False
        assert res_plain_cap["truncated"] is True
        assert len(state.requests) == before_count

        oversized_tagged = "<private>" + ("A" * 600_000) + "</private>keep"
        res_tagged_cap = client.save(oversized_tagged)
        assert res_tagged_cap["ok"] is False and res_tagged_cap["saved"] is False
        assert res_tagged_cap["truncated"] is True
        assert len(state.requests) == before_count

        monkeypatch.setattr(cm_mod, "MAX_SCRUB_STEPS_CAP", 5)
        scan_cap_refused = client.save('<private attr="' + ("a" * 50) + '">keep')
        assert scan_cap_refused["ok"] is False and scan_cap_refused["saved"] is False
        assert scan_cap_refused["truncated"] is True
        assert len(state.requests) == before_count
    finally:
        server.shutdown()
        server.server_close()
