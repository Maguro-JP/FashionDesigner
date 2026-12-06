"""Offline tests for the FashionDesigner mesh exporter."""
import json
import struct
import unittest

from mesh_core import GeometryError, export_glb, export_obj, extruded_mesh, triangulate


class MeshCoreTests(unittest.TestCase):
    def test_concave_outline_triangulates_without_area_loss(self):
        points, triangles = triangulate([(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)])
        tri_area = sum(
            abs((points[b][0] - points[a][0]) * (points[c][1] - points[a][1])
                - (points[b][1] - points[a][1]) * (points[c][0] - points[a][0])) / 2
            for a, b, c in triangles
        )
        self.assertEqual(len(triangles), 4)
        self.assertAlmostEqual(tri_area, 7.0)

    def test_extrusion_is_closed_triangle_mesh(self):
        vertices, faces = extruded_mesh([(0, 0), (2, 0), (2, 2), (0, 2)], 3)
        self.assertEqual(len(vertices), 8)
        self.assertEqual(len(faces), 12)
        edge_counts = {}
        for face in faces:
            for a, b in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
                edge = tuple(sorted((a, b)))
                edge_counts[edge] = edge_counts.get(edge, 0) + 1
        self.assertTrue(all(count == 2 for count in edge_counts.values()))
        volume = sum(
            (
                vertices[a][0] * (vertices[b][1] * vertices[c][2] - vertices[b][2] * vertices[c][1])
                + vertices[a][1] * (vertices[b][2] * vertices[c][0] - vertices[b][0] * vertices[c][2])
                + vertices[a][2] * (vertices[b][0] * vertices[c][1] - vertices[b][1] * vertices[c][0])
            ) / 6
            for a, b, c in faces
        )
        self.assertAlmostEqual(volume, 12.0)

    def test_obj_has_vertices_and_only_triangles(self):
        obj = export_obj([(0, 0), (2, 0), (2, 2), (0, 2)], 3)
        self.assertEqual(sum(line.startswith("v ") for line in obj.splitlines()), 8)
        self.assertEqual(sum(line.startswith("f ") for line in obj.splitlines()), 12)
        self.assertTrue(all(len(line.split()) == 4 for line in obj.splitlines() if line.startswith("f ")))

    def test_glb_header_and_embedded_gltf(self):
        glb = export_glb([(0, 0), (2, 0), (2, 2), (0, 2)], 3)
        magic, version, length = struct.unpack_from("<III", glb)
        self.assertEqual((magic, version, length), (0x46546C67, 2, len(glb)))
        json_length, chunk_type = struct.unpack_from("<II", glb, 12)
        self.assertEqual(chunk_type, 0x4E4F534A)
        document = json.loads(glb[20:20 + json_length])
        self.assertEqual(document["asset"]["version"], "2.0")
        self.assertEqual(document["meshes"][0]["primitives"][0]["mode"], 4)
        self.assertEqual(document["accessors"][0]["count"], 8)
        self.assertEqual(document["accessors"][1]["count"], 36)
        binary_length, binary_type = struct.unpack_from("<II", glb, 20 + json_length)
        self.assertEqual(binary_type, 0x004E4942)
        self.assertEqual(binary_length, len(glb) - (28 + json_length))

    def test_invalid_self_intersecting_outline_is_rejected(self):
        with self.assertRaises(GeometryError):
            triangulate([(0, 0), (2, 2), (0, 2), (2, 0)])

    def test_depth_must_be_positive(self):
        with self.assertRaises(GeometryError):
            extruded_mesh([(0, 0), (1, 0), (0, 1)], 0)

    def test_huge_coordinates_raise_geometry_error_not_overflow(self):
        # 1e308 は float32 に詰められず、以前は OverflowError が漏れた
        with self.assertRaises(GeometryError):
            export_glb([(0, 0), (1e308, 0), (0, 1e308)], 5)
        with self.assertRaises(GeometryError):
            export_obj([(0, 0), (1e308, 0), (0, 1e308)], 5)

    def test_huge_depth_raises_geometry_error_not_overflow(self):
        with self.assertRaises(GeometryError):
            export_glb([(0, 0), (2, 0), (2, 2), (0, 2)], 1e308)

    def test_tiny_outline_is_accepted(self):
        # 一辺 1e-5 の正方形（面積 1e-10）は絶対値 1e-8 のゼロ判定で弾かれていた
        vertices, faces = extruded_mesh(
            [(0, 0), (1e-5, 0), (1e-5, 1e-5), (0, 1e-5)], 1e-5)
        self.assertEqual(len(vertices), 8)
        self.assertEqual(len(faces), 12)

    def test_degenerate_outline_is_still_rejected(self):
        with self.assertRaises(GeometryError):
            extruded_mesh([(0, 0), (1, 0), (2, 0)], 1)


if __name__ == "__main__":
    unittest.main()


class InvalidPointTypeTests(unittest.TestCase):
    """不正な点の型は GeometryError に統一される（docs/mesh-core.md の入力契約）。"""

    def test_string_coordinate_raises_geometry_error(self):
        with self.assertRaises(GeometryError):
            export_obj([("a", 0), (1, 0), (0, 1)], 1)

    def test_dict_point_raises_geometry_error(self):
        with self.assertRaises(GeometryError):
            export_obj([{"x": 0, "y": 0}, (1, 0), (0, 1)], 1)

    def test_scalar_point_raises_geometry_error(self):
        with self.assertRaises(GeometryError):
            export_obj([0, (1, 0), (0, 1)], 1)

    def test_bool_coordinate_raises_geometry_error(self):
        with self.assertRaises(GeometryError):
            export_obj([(True, 0), (1, 0), (0, 1)], 1)
