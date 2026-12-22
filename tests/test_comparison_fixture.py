import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from scripts.comparison_fixture import FixtureProxy, OWNER, PUBLIC_ORIGIN, SyntheticOllama


class ComparisonFixtureTests(unittest.TestCase):
    def test_proxy_prefix_and_sanitized_identity(self):
        origin = "http://127.0.0.1:12345"
        proxy = FixtureProxy(lambda env, start: env, "test-assertion", origin)
        env = {
            "PATH_INFO": "/apps/notes/api/v3/identity",
            "HTTP_ORIGIN": origin,
            "HTTP_X_UDA_USER": "spoofed@example.test",
            "HTTP_X_NOTES_PROXY_ASSERTION": "spoofed",
            "HTTP_X_FORWARDED_HOST": "spoofed.example.test",
            "HTTP_X_FORWARDED_FOR": "1.2.3.4",
        }
        mounted = proxy(env, None)
        self.assertEqual(mounted["PATH_INFO"], "/api/v3/identity")
        self.assertEqual(mounted["HTTP_X_FORWARDED_PREFIX"], "/apps/notes")
        self.assertEqual(mounted["HTTP_X_FORWARDED_PROTO"], "https")
        self.assertEqual(mounted["HTTP_X_UDA_USER"], OWNER)
        self.assertEqual(mounted["HTTP_X_NOTES_PROXY_ASSERTION"], "test-assertion")
        self.assertEqual(mounted["HTTP_ORIGIN"], PUBLIC_ORIGIN)
        self.assertNotIn("HTTP_X_FORWARDED_HOST", mounted)
        self.assertNotIn("HTTP_X_FORWARDED_FOR", mounted)
        wrong = proxy({**env, "HTTP_ORIGIN": origin + ".invalid"}, None)
        self.assertEqual(wrong["HTTP_ORIGIN"], origin + ".invalid")
        for path in ("/api/v3/identity", "/apps/notes-other/api"):
            direct = proxy({**env, "PATH_INFO": path}, None)
            self.assertEqual(direct["PATH_INFO"], path)
            self.assertNotIn("HTTP_X_UDA_USER", direct)
            self.assertNotIn("HTTP_X_NOTES_PROXY_ASSERTION", direct)

    def test_synthetic_provider_real_chunked_http(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SyntheticOllama)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/api/generate"
        def request(model):
            return Request(url, data=json.dumps({"model": model, "stream": True, "prompt": "Rewrite fixture completely"}).encode(), headers={"Content-Type": "application/json"})
        try:
            with urlopen(request("fixture"), timeout=5) as response:
                self.assertEqual(response.headers["Transfer-Encoding"], "chunked")
                self.assertEqual(json.loads(response.readline()), {"response": "# Proposal\n\n", "done": False})
                self.assertEqual(json.loads(response.readline()), {"response": "Keep unchanged.\n\nProposed ending.", "done": True})
                self.assertEqual(response.read(), b"")
            with self.assertRaises(HTTPError) as rejected:
                urlopen(request("not-fixture"), timeout=5)
            self.assertEqual(rejected.exception.code, 400)
            rejected.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
