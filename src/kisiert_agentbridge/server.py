"""HTTP-Brücke für lokale OpenAI-kompatible Server."""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from . import __version__
from .sse import encode
from .core import BridgeError, complete, strict_json

LIMIT = 16 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def check_url(url):
    try:
        p = urlsplit(url)
        if p.scheme != "http" or p.hostname not in ("127.0.0.1", "::1") or p.username or p.password or p.query or p.fragment or p.path.rstrip("/") != "/v1" or not p.port:
            raise ValueError
    except ValueError as e:
        raise BridgeError("Backend muss http://127.0.0.1:PORT/v1 oder http://[::1]:PORT/v1 sein.") from e
    return url.rstrip("/")


def backend(url, timeout, token):
    base = check_url(url)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    def fetch(path, payload=None):
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        if payload is not None:
            headers["Content-Type"] = "application/json"
        try:
            req = Request(base + path, data=None if payload is None else json.dumps(payload, allow_nan=False).encode(), headers=headers)
            with opener.open(req, timeout=timeout) as response:
                raw = response.read(LIMIT + 1)
            if len(raw) > LIMIT:
                raise BridgeError("Backend-Antwort zu groß.", 502)
            return strict_json(raw)
        except HTTPError as e:
            raise BridgeError(f"Backend meldet HTTP {e.code}.", 502) from e
        except (URLError, TimeoutError, OSError, ValueError, RecursionError) as e:
            raise BridgeError("Backend nicht erreichbar oder Antwort ungültig.", 502) from e
    return fetch


def create_server(port, fetch, retries=1):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # Keine Prompts, Argumente oder Zugangsdaten protokollieren.
        def setup(self):
            super().setup()
            self.connection.settimeout(30)
        def send_json(self, status, body, attempts=None):
            data = json.dumps(body, allow_nan=False).encode()
            self.send_body(status, data, "application/json; charset=utf-8", attempts)
        def send_body(self, status, data, content_type, attempts=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if attempts is not None:
                self.send_header("X-KIsiert-Retries", str(attempts))
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass
        def fail(self, error):
            self.send_json(error.status, {"error": {"message": str(error), "type": "agentbridge_error"}})
        def safe_origin(self):
            hosts = self.headers.get_all("Host", [])
            host = hosts[0] if len(hosts) == 1 else ""
            if host not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}") or self.headers.get("Origin") is not None:
                raise BridgeError("Nur direkte lokale Anfragen sind erlaubt.", 403)
        def do_GET(self):
            try:
                self.safe_origin()
                if self.path == "/health":
                    self.send_json(200, {"status": "ok", "version": __version__})
                elif self.path == "/v1/models":
                    self.send_json(200, fetch("/models"))
                else:
                    raise BridgeError("Endpunkt nicht gefunden.", 404)
            except BridgeError as e:
                self.fail(e)
        def do_POST(self):
            try:
                self.safe_origin()
                if self.path != "/v1/chat/completions":
                    raise BridgeError("Endpunkt nicht gefunden.", 404)
                if self.headers.get_content_type() != "application/json" or self.headers.get_all("Transfer-Encoding"):
                    raise BridgeError("Nur JSON-Anfragen mit Content-Length sind erlaubt.", 415)
                try:
                    lengths = self.headers.get_all("Content-Length", [])
                    if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                        raise BridgeError("Genau ein gültiger Content-Length-Header ist erforderlich.")
                    length = int(lengths[0])
                    if not 0 < length <= LIMIT:
                        raise BridgeError("Ungültige Anfragegröße.", 413)
                    request = strict_json(self.rfile.read(length))
                except TimeoutError as e:
                    raise BridgeError("Zeitlimit beim Lesen der Anfrage erreicht.", 408) from e
                except (ValueError, RecursionError) as e:
                    raise BridgeError("Ungültige JSON-Anfrage.") from e
                response, attempts = complete(request, lambda p: fetch("/chat/completions", p), retries)
                if request.get("stream"):
                    data = encode(response, request.get("stream_options", {}).get("include_usage", False))
                    self.send_body(200, data, "text/event-stream", attempts)
                else:
                    self.send_json(200, response, attempts)
            except BridgeError as e:
                self.fail(e)
            except (RecursionError, ValueError, TypeError):
                self.fail(BridgeError("Anfrage oder Antwort konnte nicht verarbeitet werden.", 400))
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="Lokale KIsiert AgentBridge")
    parser.add_argument("--backend", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--retries", type=int, choices=range(3), default=1)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or not 1 <= args.timeout <= 600:
        parser.error("Ungültiger Port oder Zeitlimit.")
    try:
        fetch = backend(args.backend, args.timeout, os.getenv("KISIERT_BACKEND_API_KEY"))
    except BridgeError as e:
        parser.error(str(e))
    with create_server(args.port, fetch, args.retries) as server:
        print(f"KIsiert AgentBridge: http://127.0.0.1:{args.port}/v1", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
