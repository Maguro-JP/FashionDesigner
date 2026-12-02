"""不正な入力でもサーバが応答なしに接続を切らないことと、
静的配信が必要なファイルだけに限られることの試験。

Content-Length が数値でない場合と JSON 本文がオブジェクトでない場合は
例外が漏れるのではなく 400 が返らなければならない。ソースファイルや
.git は静的配信の対象外（404）。
"""
import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

import server


class BadInputAndStaticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            return resp.status, resp.read()
        finally:
            conn.close()

    def test_non_numeric_content_length_is_400(self):
        for path in ("/api/generate", "/api/mesh"):
            with self.subTest(path=path):
                status, payload = self.request(
                    "POST", path, b"{}", {"Content-Length": "abc"})
                self.assertEqual(status, 400)
                self.assertIn("error", json.loads(payload))

    def test_non_object_json_is_400(self):
        for path in ("/api/generate", "/api/mesh"):
            with self.subTest(path=path):
                status, payload = self.request(
                    "POST", path, b"[1, 2, 3]",
                    {"Content-Type": "application/json"})
                self.assertEqual(status, 400)
                self.assertIn("error", json.loads(payload))

    def test_good_mesh_request_still_works(self):
        body = json.dumps(
            {"points": [[0, 0], [10, 0], [10, 10], [0, 10]], "depth": 5}).encode()
        status, _ = self.request(
            "POST", "/api/mesh", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)

    def test_ui_files_are_served(self):
        for path in ("/", "/index.html", "/generate.html", "/studio.html",
                     "/3d-core.html", "/image-to-pattern.html",
                     "/docs/mesh-core.md"):
            with self.subTest(path=path):
                status, _ = self.request("GET", path)
                self.assertEqual(status, 200)

    def test_source_and_dotfiles_are_not_served(self):
        for path in ("/server.py", "/mesh_core.py", "/test_server.py",
                     "/.git/config", "/atelier_extension/extension.json",
                     "/README.md"):
            with self.subTest(path=path):
                status, _ = self.request("GET", path)
                self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
