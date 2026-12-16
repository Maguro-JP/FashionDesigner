"""HTTP レベルの試験: エラー応答が JSON で返ること、/api/mesh の同一サイトガード、クエリ文字列付きパス。"""
import http.client
import json
import struct
import threading
import unittest
from http.server import ThreadingHTTPServer

import server


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def post(self, path, body, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("POST", path, body=body, headers=headers or {"Content-Type": "application/json"})
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res.status, res.getheader("Content-Type") or "", data

    def test_oversized_generate_body_is_json_413(self):
        status, ctype, data = self.post("/api/generate", b"x" * (server.MAX_BODY + 1))
        self.assertEqual(status, 413)
        self.assertIn("application/json", ctype)
        self.assertIn("error", json.loads(data))

    def test_oversized_mesh_body_is_json_413(self):
        status, ctype, data = self.post("/api/mesh", b"x" * (256 * 1024 + 1))
        self.assertEqual(status, 413)
        self.assertIn("application/json", ctype)
        self.assertIn("error", json.loads(data))

    def test_mesh_rejects_cross_site_origin(self):
        body = json.dumps({"points": [[0, 0], [10, 0], [0, 10]], "depth": 2}).encode()
        status, _, data = self.post("/api/mesh", body, {
            "Content-Type": "application/json", "Origin": "https://evil.example"})
        self.assertEqual(status, 403)
        self.assertIn("error", json.loads(data))

    def test_mesh_accepts_query_string_path(self):
        body = json.dumps({"points": [[0, 0], [10, 0], [0, 10]], "depth": 2}).encode()
        status, ctype, _ = self.post("/api/mesh?from=test", body)
        self.assertEqual(status, 200)
        self.assertIn("model/gltf-binary", ctype)

    def test_glb_rejects_geometry_collapsed_at_float32_precision(self):
        body = json.dumps({"points": [[100000000, 0], [100000004, 0],
                                      [100000004, 4], [100000000, 4]], "depth": 1})
        status, ctype, data = self.post("/api/mesh", body)
        self.assertEqual(status, 400)
        self.assertIn("application/json", ctype)
        self.assertIn("float32 precision", json.loads(data)["error"])

    def test_glb_accessor_bounds_match_stored_float32_coordinates(self):
        body = json.dumps({"points": [[0.1, 0.2], [4.6, 0.2], [4.6, 4.7], [0.1, 4.7]],
                           "depth": 1.3})
        status, ctype, data = self.post("/api/mesh", body)
        self.assertEqual(status, 200)
        self.assertIn("model/gltf-binary", ctype)
        json_length = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20:20 + json_length])
        accessor = doc["accessors"][0]
        view = doc["bufferViews"][accessor["bufferView"]]
        start = 28 + json_length + view["byteOffset"]
        axes = list(zip(*struct.iter_unpack("<3f", data[start:start + view["byteLength"]])))
        self.assertEqual(accessor["min"], [min(axis) for axis in axes])
        self.assertEqual(accessor["max"], [max(axis) for axis in axes])
        self.assertAlmostEqual(max(axes[0]) - min(axes[0]), 4.5, places=5)


if __name__ == "__main__":
    unittest.main()


class ImageDataUrlTests(unittest.TestCase):
    def test_labels_real_format_from_magic_bytes(self):
        self.assertTrue(server.image_data_url(b"\xff\xd8\xff\xe0xx", "AA").startswith("data:image/jpeg;base64,"))
        self.assertTrue(server.image_data_url(b"RIFF\x00\x00\x00\x00WEBPxx", "AA").startswith("data:image/webp;base64,"))
        self.assertTrue(server.image_data_url(b"\x89PNG\r\n\x1a\nxx", "AA").startswith("data:image/png;base64,"))
