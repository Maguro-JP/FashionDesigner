"""Keep GLB length in metres only for explicitly identified mm input."""
import http.client
from http.server import ThreadingHTTPServer
import json
import struct
import threading
import unittest

import server
from mesh_core import export_glb

POINTS = [[0, 0], [500, 0], [500, 250], [0, 250]]


def read_positions(glb):
    magic, version, length, json_length, chunk_kind = struct.unpack_from("<4sIIII", glb)
    assert (magic, version, length, chunk_kind) == (b"glTF", 2, len(glb), 0x4E4F534A)
    document = json.loads(glb[20:20 + json_length])
    node = document["nodes"][0]
    assert not ({"scale", "matrix", "translation", "rotation"} & node.keys())
    mesh = document["meshes"][node["mesh"]]
    data = document["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
    view = document["bufferViews"][data["bufferView"]]
    assert data["componentType"] == 5126 and data["type"] == "VEC3"
    bin_length, bin_kind = struct.unpack_from("<II", glb, 20 + json_length)
    assert bin_kind == 0x004E4942 and bin_length >= view["byteLength"]
    start = 28 + json_length + view.get("byteOffset", 0) + data.get("byteOffset", 0)
    return [struct.unpack_from("<fff", glb, start + i * 12) for i in range(data["count"])], data


class StudioGlbUnitsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, unit=None):
        body = {"points": POINTS, "depth": 20}
        if unit is not None:
            body["input_unit"] = unit
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request("POST", "/api/mesh", json.dumps(body), {"Content-Type": "application/json"})
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_explicit_mm_exports_metre_vertices_and_bounds(self):
        status, result = self.post("mm")
        self.assertEqual(status, 200)
        positions, accessor = read_positions(result)
        self.assertEqual(len(positions), 8)
        for axis, span in enumerate((0.5, 0.25, 0.02)):
            numbers = [position[axis] for position in positions]
            self.assertAlmostEqual(max(numbers) - min(numbers), span)
            self.assertAlmostEqual(max(numbers), accessor["max"][axis])
            self.assertAlmostEqual(min(numbers), accessor["min"][axis])

    def test_unitless_preexisting_http_and_direct_writer_contract(self):
        code, legacy = self.post()
        self.assertEqual(code, 200)
        self.assertEqual(legacy, export_glb(POINTS, 20.0))
        code, in_metres = self.post("m")
        self.assertEqual(code, 200)
        self.assertEqual(in_metres, legacy)
        positions, _ = read_positions(legacy)
        self.assertEqual([max(v) - min(v) for v in zip(*positions)], [500.0, 250.0, 20.0])

    def test_rejects_unknown_and_nonstring_unit_labels(self):
        for unit in ("cm", [], True):
            with self.subTest(unit=unit):
                code, error = self.post(unit)
                self.assertEqual(code, 400)
                self.assertIn("input_unit", json.loads(error)["error"])


if __name__ == "__main__":
    unittest.main()
