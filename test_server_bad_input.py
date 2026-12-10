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
                    "POST", path, b"{}",
                    {"Content-Length": "abc", "Content-Type": "application/json"})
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

    def test_generate_rejects_cross_site_origin(self):
        # 任意の Web ページからの POST で課金され得る画像 API を叩かせない
        body = json.dumps({"prompt": "dress"}).encode()
        status, payload = self.request(
            "POST", "/api/generate", body,
            {"Content-Type": "application/json",
             "Origin": "https://evil.example"})
        self.assertEqual(status, 403)
        self.assertIn("error", json.loads(payload))

    def test_generate_rejects_non_json_content_type(self):
        # ブラウザの単純リクエスト（フォーム送信等）は application/json を名乗れない
        body = json.dumps({"prompt": "dress"}).encode()
        status, payload = self.request(
            "POST", "/api/generate", body,
            {"Content-Type": "text/plain"})
        self.assertEqual(status, 403)
        self.assertIn("error", json.loads(payload))

    def test_generate_same_site_json_passes_the_guard(self):
        # 自サイトのページからの正規の呼び出しはガードを通り、
        # 次の検証（エンドポイント未設定なら 400）に進む
        import os
        from unittest.mock import patch
        body = json.dumps({"prompt": "dress"}).encode()
        with patch.dict(os.environ, {}, clear=True):
            status, payload = self.request(
                "POST", "/api/generate", body,
                {"Content-Type": "application/json",
                 "Origin": "http://127.0.0.1:8765"})
        self.assertEqual(status, 400)
        self.assertIn("FD_IMAGE_API_URL", payload.decode())

    def test_mesh_huge_coordinates_are_400_not_dropped(self):
        body = json.dumps(
            {"points": [[0, 0], [1e308, 0], [0, 1e308]], "depth": 5}).encode()
        status, payload = self.request(
            "POST", "/api/mesh", body, {"Content-Type": "application/json"})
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
