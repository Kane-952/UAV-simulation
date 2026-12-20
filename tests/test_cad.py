import collections
import math
import struct
import unittest

from qualification.cad import build, layout, SPEC, SEGMENTS, assembly_data
from qualification.common import read_json, DESIGN


def dxf_records(data):
    lines = data.decode("ascii").splitlines()
    item = None
    records = []
    for tag, value in zip(lines[::2], lines[1::2], strict=True):
        if tag == "0":
            item = None
            if value in {"LINE", "ARC", "CIRCLE"}:
                item = {"kind": value}
                records.append(item)
        elif item is not None:
            item[int(tag)] = float(value)
    return records


class MechanicalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = build()

    def test_center_pattern(self):
        bores, gap = layout(read_json(SPEC))
        self.assertEqual(len(bores), 12)
        self.assertAlmostEqual(gap, 49.888)
        for name, pitch in [("feet", (164, 52)), ("pi", (58, 23)), ("camera", (12.5, 21))]:
            points = [p for p in bores if p["id"].startswith(name)]
            self.assertEqual(len(points), 4)
            for key, dimension in zip(["x_mm", "y_mm"], pitch, strict=True):
                lo, hi = sorted({row[key] for row in points})
                self.assertEqual(hi - lo, dimension)

    def test_incompatible_camera_orientation(self):
        cfg = read_json(SPEC)
        cfg["groups"][2]["pitch"].reverse()
        with self.assertRaisesRegex(ValueError, "pitch"):
            layout(cfg)

    def test_overhang(self):
        cfg = read_json(SPEC)
        cfg["groups"][1]["center"][0] = 25
        with self.assertRaisesRegex(ValueError, "overhang"):
            layout(cfg)

    def test_dxf_matches_table_and_outline(self):
        records = dxf_records(self.outputs["B01-R1.dxf"])
        xy = {(row[10], row[20], row[40]*2) for row in records if row["kind"] == "CIRCLE"}
        self.assertEqual(xy, {(p["x_mm"], p["y_mm"], p["diameter_mm"]) for p in layout(read_json(SPEC))[0]})
        edges = {(r[10], r[20]) for r in records if r["kind"] == "LINE"}
        self.assertEqual(edges, {(0, 0), (176, 0), (176, 64), (0, 64)})

    def test_stl_closed_oriented_and_volume(self):
        data = self.outputs["B01-R1.stl"]
        n, = struct.unpack_from("<I", data, 80)
        self.assertEqual(len(data), 84 + 50*n)
        edges = collections.Counter()
        volume = 0
        vertices = set()
        for record in struct.iter_unpack("<12fH", data[84:]):
            normal = record[:3]
            a, b, c = record[3:6], record[6:9], record[9:12]
            vertices.update((a, b, c))
            edges.update([(a, b), (b, c), (c, a)])
            u, v = [j-i for i, j in zip(a, b)], [j-i for i, j in zip(a, c)]
            norm = [u[i]*v[j]-u[j]*v[i] for i, j in [(1, 2), (2, 0), (0, 1)]]
            self.assertGreater(sum(x*y for x, y in zip(normal, norm)), 0)
            volume += sum(x*y for x, y in zip(a, norm))/6
        self.assertTrue(all(n == 1 and edges[(b, a)] == 1 for (a, b), n in edges.items()))
        # Euler characteristic of a closed plate with 12 through holes.
        self.assertEqual(len(vertices)-len(edges)//2+n, 2-2*12)
        self.assertEqual([min(v) for v in zip(*vertices)], [0, 0, 0])
        self.assertEqual([max(v) for v in zip(*vertices)], [176, 64, 3])
        circle_ratio = SEGMENTS * math.sin(math.tau/SEGMENTS) / 2
        radii_sq = sum((diameter/2)**2 * 4 for diameter in (2.9, 2.4, 3.4))
        expected = 3 * (176*64 - circle_ratio*radii_sq)
        self.assertAlmostEqual(volume, expected, delta=0.002)
        self.assertLess(abs(volume-3*(176*64-math.pi*radii_sq)), 1)
        for hole in layout(read_json(SPEC))[0]:
            circle = [p for p in vertices if p[2] == 0 and math.isclose(
                math.dist(p[:2], (hole["x_mm"], hole["y_mm"])), hole["diameter_mm"]/2, abs_tol=1e-5)]
            self.assertEqual(len(circle), SEGMENTS)

    def test_competition_contours(self):
        rows = dxf_records(self.outputs["pod-reference.dxf"])
        self.assertEqual(collections.Counter(r["kind"] for r in rows), {"LINE": 12, "CIRCLE": 4, "ARC": 8})
        self.assertEqual({(r[10], r[20], r[40]) for r in rows if r["kind"] == "CIRCLE"},
                         {(10, 10, 1.6), (70, 10, 1.6), (10, 50, 1.6), (70, 50, 1.6)})
        ends = collections.Counter()
        for row in rows:
            if row["kind"] == "LINE":
                ends.update([(row[10], row[20]), (row[11], row[21])])
            if row["kind"] == "ARC":
                self.assertEqual(row[40], 3)
                for t in (row[50], row[51]):
                    ends[(round(row[10]+3*math.cos(math.radians(t)), 5),
                          round(row[20]+3*math.sin(math.radians(t)), 5))] += 1
        self.assertTrue(all(count == 2 for count in ends.values()))

    def test_clearance_datum(self):
        data = assembly_data(read_json(DESIGN))
        self.assertEqual(data["revised_gap_mm"], 1.6)
        self.assertEqual(data["original_gap_mm"], 0.6)
        self.assertEqual(data["additional_mm"], data["stated_adjustment_mm"])
