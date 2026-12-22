"""Isolated synthetic Notes comparison server. Never use on a production bind."""
import json
import os
from pathlib import Path
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PREFIX = "/apps/notes"
PUBLIC_ORIGIN = "https://notes-comparison.fixture.invalid"
OWNER = "owner@example.test"


class FixtureProxy:
    """Simulate prefix stripping, HTTPS termination and verified proxy headers.

    Only this loopback test mount supplies synthetic identity. The bare app
    remains protected and exercises the real Notes owner/CSRF boundary.
    """
    def __init__(self, app, assertion, browser_origin):
        self.app = app
        self.assertion = assertion
        self.browser_origin = browser_origin

    def __call__(self, environ, start_response):
        env = environ.copy()
        for key in ("HTTP_X_NOTES_PROXY_ASSERTION", "HTTP_X_UDA_USER", "HTTP_X_FORWARDED_PREFIX",
                    "HTTP_X_FORWARDED_PROTO", "HTTP_X_FORWARDED_HOST", "HTTP_X_FORWARDED_FOR"):
            env.pop(key, None)
        path = env.get("PATH_INFO", "")
        if path == PREFIX or path.startswith(PREFIX + "/"):
            env["PATH_INFO"] = path[len(PREFIX):] or "/"
            env["HTTP_X_FORWARDED_PREFIX"] = PREFIX
            env["HTTP_X_FORWARDED_PROTO"] = "https"
            env["HTTP_X_NOTES_PROXY_ASSERTION"] = self.assertion
            env["HTTP_X_UDA_USER"] = OWNER
            if env.get("HTTP_ORIGIN") == self.browser_origin:
                env["HTTP_ORIGIN"] = PUBLIC_ORIGIN
        return self.app(env, start_response)


class SyntheticOllama(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/api/generate":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1_000_000:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if data["model"] != "fixture" or data["stream"] is not True:
                raise ValueError()
            prompt = data["prompt"]
            if "Rewrite fixture slowly" in prompt:
                chunks = [("Partial fixture text.", False, 0), (" Never approve automatically.", True, 8)]
            elif "Rewrite fixture completely" in prompt:
                chunks = [("# Proposal\n\n", False, 0), ("Keep unchanged.\n\nProposed ending.", True, 0.15)]
            else:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            for value, done, delay in chunks:
                time.sleep(delay)
                raw = (json.dumps({"response": value, "done": done}) + "\n").encode()
                self.wfile.write(f"{len(raw):x}\r\n".encode() + raw + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            self.close_connection = True


def main():
    from werkzeug.serving import make_server
    from notes_app import create_app
    from notes_app import routes, services

    root = Path(os.environ["NOTES_COMPARISON_FIXTURE"]).resolve()
    # The runner creates this empty, private, temporary directory.
    if not root.is_dir() or any(root.iterdir()):
        raise RuntimeError("Comparison fixture requires an empty temporary directory.")
    provider = ThreadingHTTPServer(("127.0.0.1", 0), SyntheticOllama)
    threading.Thread(target=provider.serve_forever, daemon=True).start()
    settings = {"ollama_url": f"http://127.0.0.1:{provider.server_port}", "model": "fixture",
                "embedding_model": "", "timeout_seconds": 20}
    services.load_ai_settings = lambda: dict(settings)
    routes.load_ai_settings = services.load_ai_settings
    assertion = secrets.token_urlsafe(32)
    app = create_app({
        "TESTING": True, "SECRET_KEY": secrets.token_bytes(32),
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{root / 'notes.db'}",
        "UPLOAD_FOLDER": str(root / "uploads"),
        "NOTES_COMPARISON_DRAFT_DIR": str(root / "comparison-drafts"),
        "NOTES_AUTH_MODE": "uda-owner", "NOTES_UDA_OWNER": OWNER,
        "NOTES_UDA_ASSERTION": assertion, "NOTES_PUBLIC_ORIGIN": PUBLIC_ORIGIN,
        "NOTES_SCRIPT_RUNNER_ENABLED": "0",
    })
    app.instance_path = str(root / "instance")
    Path(app.instance_path).mkdir(mode=0o700)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    server.app = FixtureProxy(app, assertion, f"http://127.0.0.1:{server.server_port}")
    (root / "port").write_text(str(server.server_port))
    try:
        server.serve_forever()
    finally:
        provider.shutdown()
        provider.server_close()


if __name__ == "__main__":
    main()
