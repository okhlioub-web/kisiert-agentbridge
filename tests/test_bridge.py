import copy
import json
import os
import threading
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from errno import EPERM
import unittest
from kisiert_agentbridge.core import complete, BridgeError
from kisiert_agentbridge.server import create_server, check_url, backend


def request():
    return {"model":"test", "messages":[{"role":"user","content":"Öffne Beispiel"}], "tools":[{"type":"function","function":{"name":"browser_open","parameters":{"type":"object","properties":{"url":{"type":"string"}},"required":["url"],"additionalProperties":False}}}],"tool_choice":"required"}


def answer(name="browser_open", args='{"url":"https://example.com"}'):
    return {"choices":[{"finish_reason":"tool_calls","message":{"role":"assistant","tool_calls":[{"id":"call_1","type":"function","function":{"name":name,"arguments":args}}]}}]}



class BridgeTests(unittest.TestCase):

    def test_valid_unchanged(self):
        a = answer()
        assert complete(request(), lambda _: a) == (a, 0)

    def test_retry(self):
        for bad in [answer("web"), answer(args="{broken"), answer(args='{"url":12}'), answer(args='{"url":"a","url":"b"}'), answer(args='{"url":"x","extra":1}'), answer(args='{"url":NaN}'), answer(args='{"url":1e999}')]:
            with self.subTest(case=bad):
                calls = []
                r = request()
                before = copy.deepcopy(r)
                def upstream(p):
                    calls.append(p)
                    return bad if len(calls) == 1 else answer()
                assert complete(r, upstream) == (answer(), 1)
                assert r == before
                assert len(calls[1]["messages"]) == len(r["messages"]) + 1
                assert calls[1]["tools"] == r["tools"]

    def test_repeated_failure(self):
        with self.assertRaises(BridgeError) as err:
            complete(request(), lambda _: answer("web"), retries=2)
        assert err.exception.status == 502

    def test_invalid_request(self):
        for update in [{"stream":"true"}, {"n":2}, {"tool_choice":"wrong"}, {"tools":None}]:
            with self.subTest(case=update):
                r = request(); r.update(update)
                with self.assertRaises(BridgeError) as err:
                    complete(r, lambda _: self.fail("Backend darf nicht aufgerufen werden"))
                assert err.exception.status == 400

    def test_parallel_tool_calls_requires_boolean(self):
        r = request()
        r["parallel_tool_calls"] = "false"
        with self.assertRaises(BridgeError):
            complete(r, lambda _: self.fail("Backend must not be called"))

    def test_no_tools_and_required(self):
        text = {"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"Hallo"}}]}
        r = request(); r["tool_choice"] = "none"
        assert complete(r, lambda _: text) == (text, 0)
        with self.assertRaises(BridgeError):
            complete(request(), lambda _: text, retries=0)
        with self.assertRaises(BridgeError):
            complete(r, lambda _: answer(), retries=0)

    def test_no_parallel_and_unique_ids(self):
        a = answer(); a["choices"][0]["message"]["tool_calls"].append(copy.deepcopy(a["choices"][0]["message"]["tool_calls"][0]))
        with self.assertRaises(BridgeError):
            complete(request(), lambda _: a, retries=0)
        a["choices"][0]["message"]["tool_calls"][1]["id"] = "call_2"
        r = request(); r["parallel_tool_calls"] = False
        with self.assertRaises(BridgeError):
            complete(r, lambda _: a, retries=0)

    def test_external_ref_rejected(self):
        r = request(); r["tools"][0]["function"]["parameters"] = {"$ref":"https://example.com/schema.json"}
        with self.assertRaises(BridgeError):
            complete(r, lambda _: self.fail("Externe Referenz"))

    def test_only_loopback(self):
        for url in ["https://example.com/v1", "http://localhost:8000/v1", "http://127.0.0.1:8000/other", "http://user@127.0.0.1:8000/v1", "http://127.0.0.1:8000/v1?x=1"]:
            with self.subTest(case=url):
                with self.assertRaises(BridgeError):
                    check_url(url)

    def test_http_integration(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        calls = []
        class Mock(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def send_obj(self, data):
                raw = json.dumps(data).encode(); self.send_response(200); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
            def do_GET(self): self.send_obj({"data":[{"id":"test"}]})
            def do_POST(self):
                calls.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                assert self.headers.get("Authorization") == "Bearer mock-key"
                self.send_obj(answer("web") if len(calls) == 1 else answer())
        try:
            upstream = ThreadingHTTPServer(("127.0.0.1", 0), Mock)
        except PermissionError as error:
            if error.errno == EPERM and os.getenv("KISIERT_SKIP_LOOPBACK") == "1":
                self.skipTest("Loopback sockets disabled by the test environment")
            raise
        bridge = create_server(0, backend(f"http://127.0.0.1:{upstream.server_port}/v1", 5, "mock-key"))
        servers = [upstream, bridge]
        for server in servers: threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{bridge.server_port}"
        try:
            with urlopen(base+"/health", timeout=5) as res: assert json.load(res)["status"] == "ok"
            with urlopen(base+"/v1/models", timeout=5) as res: assert json.load(res)["data"][0]["id"] == "test"
            req = Request(base+"/v1/chat/completions", data=json.dumps(request()).encode(), headers={"Content-Type":"application/json"})
            with urlopen(req, timeout=5) as res:
                assert res.headers["X-KIsiert-Retries"] == "1"
                assert json.load(res) == answer()
            assert len(calls) == 2
            stream_req = Request(
                base + "/v1/chat/completions",
                data=json.dumps({**request(), "stream": True}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(stream_req, timeout=5) as res:
                self.assertEqual(res.headers.get_content_type(), "text/event-stream")
                self.assertTrue(res.read().endswith(b"data: [DONE]\n\n"))
            self.assertIs(calls[-1]["stream"], False)
            with self.assertRaises(HTTPError) as err: urlopen(Request(base+"/health",headers={"Origin":"https://example.com"}),timeout=5)
            assert err.exception.code == 403
        finally:
            for server in servers: server.shutdown(); server.server_close()

    def test_missing_local_reference_fails_closed(self):
        r = request(); r["tools"][0]["function"]["parameters"] = {"$ref":"#/$defs/missing"}
        with self.assertRaises(BridgeError) as err:
            complete(r, lambda _: answer(), retries=0)
        assert err.exception.status == 502

    def test_buffered_stream_validates_before_encoding(self):
        from kisiert_agentbridge.sse import encode

        payload = {**request(), "stream": True, "stream_options": {"include_usage": True}}
        calls = []

        def generate(upstream_request):
            calls.append(upstream_request)
            response = answer("web" if len(calls) == 1 else "browser_open")
            return {**response, "usage": {"total_tokens": 9}}

        response, retries = complete(payload, generate)
        assert retries == 1
        assert all(call["stream"] is False and "stream_options" not in call for call in calls)
        events = encode(response, True).decode().split("\n\n")
        chunks = [json.loads(event[6:]) for event in events[:3]]
        assert chunks[0]["choices"][0]["delta"]["tool_calls"][0]["index"] == 0
        assert chunks[1]["choices"][0]["finish_reason"] == "tool_calls"
        assert chunks[2]["usage"]["total_tokens"] == 9
        assert events[3] == "data: [DONE]"
