"""Deterministic millimetre drawings for B01 and the competition plate reference."""
import itertools
import math
import struct

from .common import ROOT, DESIGN, csv_bytes, read_json, require

FOLDER = ROOT / "hardware"
SPEC = FOLDER / "bench-r1.json"
SEGMENTS = 48


def layout(spec):
    w, h, thick = spec["base"]
    require(spec["units"] == "mm" and all(0 < n < math.inf for n in (w, h, thick)), "Invalid stock")
    groups = {g["id"]: g for g in spec["groups"]}
    require(len(spec["groups"]) == 3 and groups.keys() == {"pi", "camera", "feet"}, "Mount groups")
    pattern = {"pi": (58, 23), "camera": (12.5, 21)}
    bores = []
    boxes = []
    for key, item in groups.items():
        x, y = item["center"]
        dx, dy = item["pitch"]
        diameter = item["clearance"]
        require(diameter > 0 and dx > diameter and dy > diameter, "Invalid pitch or diameter")
        if key in pattern:
            require((dx, dy) == pattern[key], "Board pitch differs from drawing")
            a, b, c, d = spec[key + "_outline_from_center"]
            require(0 < x+a < x+c < w and 0 < y+b < y+d < h, "Board overhang")
            boxes.append((x+a, y+b, x+c, y+d))
        for i, (sx, sy) in enumerate(itertools.product((-1, 1), repeat=2), 1):
            u, v = x + sx*dx/2, y + sy*dy/2
            require(min(u, w-u, v, h-v) - diameter/2 >= 3, "Edge margin below 3 mm")
            require(all(math.dist((u, v), (p["x_mm"], p["y_mm"])) -
                        (p["diameter_mm"]+diameter)/2 >= 3 for p in bores), "Nearby or duplicate holes")
            bores.append(dict(id=f"{key}-{i}", x_mm=u, y_mm=v,
                              diameter_mm=diameter, fixing=item["fastener"]))
    boxes.sort()
    require(boxes[0][2] < boxes[1][0], "Overlap between board envelopes")
    return bores, round(boxes[1][0] - boxes[0][2], 3)


def assembly_data(cfg):
    pod = cfg["payload_interface"]
    light = cfg["lightweight"]
    gap = pod["rail_channel_gap_mm"]
    t0, t1 = light["original_thickness_mm"], light["optimized_thickness_mm"]
    return dict(original_gap_mm=round(gap - t0, 3), revised_gap_mm=round(gap - t1, 3),
                additional_mm=round(t0 - t1, 3),
                stated_adjustment_mm=pod["clamp_adjustment_mm"])


def drawing(w, h, holes, windows=()):
    """ASCII DXF. Millimetres, XY origin at lower left. Only cutting geometry."""
    content = []

    def write(*fields):
        content.extend(f"{v:g}" if isinstance(v, float) else str(v) for v in fields)

    def line(a, b, c, d):
        write(0, "LINE", 8, "0", 10, a, 20, b, 11, c, 21, d)

    write(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 0, "ENDSEC",
          0, "SECTION", 2, "ENTITIES")
    line(0, 0, w, 0)
    line(w, 0, w, h)
    line(w, h, 0, h)
    line(0, h, 0, 0)
    for x, y, diameter in holes:
        write(0, "CIRCLE", 8, "0", 10, x, 20, y, 40, diameter/2)
    for x, y, a, b, radius in windows:
        l, r, low, high = x-a/2, x+a/2, y-b/2, y+b/2
        require(0 < l < r < w and 0 < low < high < h and 0 < 2*radius < min(a, b), "Window bounds")
        line(l+radius, low, r-radius, low)
        line(r, low+radius, r, high-radius)
        line(r-radius, high, l+radius, high)
        line(l, high-radius, l, low+radius)
        for u, v, start in [(r-radius, high-radius, 0), (l+radius, high-radius, 90),
                            (l+radius, low+radius, 180), (r-radius, low+radius, 270)]:
            write(0, "ARC", 8, "0", 10, u, 20, v, 40, radius, 50, start, 51, start+90)
    write(0, "ENDSEC", 0, "EOF")
    return ("\r\n".join(content) + "\r\n").encode("ascii")


def competition_plate(cfg):
    p, lw = cfg["payload_interface"], cfg["lightweight"]
    w, h = p["plate_outer_mm"]
    holes = [(w/2+x, h/2+y, p["mount_hole_diameter_mm"]) for x, y in p["mount_holes_mm"]]
    windows = [(w/2+x, h/2+y, *lw["window_size_mm"], lw["window_radius_mm"])
               for x, y in lw["window_centers_mm"]]
    return drawing(w, h, holes, windows)


def cross(a, b, c):
    x, y, z = (b[i]-a[i] for i in range(3))
    u, v, w = (c[i]-a[i] for i in range(3))
    return (y*w-z*v, z*u-x*w, x*v-y*u)


def triangles(size, bores):
    """One cell per bore, with two planar skins and outward-oriented walls."""
    w, h, z = size
    xs = [0, 11, 45, 99, 143, w-11, w]
    ys = [0, 12, 32, h-12, h]
    require(sorted(set(xs)) == xs and sorted(set(ys)) == ys, "B01 stock too small")
    faces = []
    remaining = bores.copy()

    def wall(a, b):
        p, q, r, s = (*a, 0), (*b, 0), (*b, z), (*a, z)
        faces.extend([(p, q, r), (p, r, s)])

    def skin(a, b, c):
        require(cross((*a, z), (*b, z), (*c, z))[2] > 0, "Degenerate or inverted face")
        faces.extend([((*a, z), (*b, z), (*c, z)), ((*c, 0), (*b, 0), (*a, 0))])

    for l, r in itertools.pairwise(xs):
        for low, high in itertools.pairwise(ys):
            corners = [(l, low), (r, low), (r, high), (l, high)]
            outer = [low == 0, r == w, high == h, l == 0]
            pairs = list(itertools.pairwise(corners + corners[:1]))
            for on_edge, ends in zip(outer, pairs, strict=True):
                if on_edge:
                    wall(*ends)
            here = [p for p in remaining if l < p["x_mm"] < r and low < p["y_mm"] < high]
            if not here:
                skin(corners[0], corners[1], corners[2])
                skin(corners[2], corners[3], corners[0])
                continue
            bore, = here
            remaining.remove(bore)
            x, y, radius = bore["x_mm"], bore["y_mm"], bore["diameter_mm"]/2
            require(radius < min(x-l, r-x, y-low, high-y), "Bore outside triangulation cell")
            # Ring starts at the bottom, then goes right, up and left.
            ring = [(round(x + radius*math.sin(i*math.tau/SEGMENTS), 6),
                     round(y - radius*math.cos(i*math.tau/SEGMENTS), 6)) for i in range(SEGMENTS)]
            quadrant = SEGMENTS//4
            for k, (a, b) in enumerate(pairs):
                skin(a, b, ring[k*quadrant])
                for i in range(k*quadrant, (k+1)*quadrant):
                    p, q = ring[i], ring[(i+1) % SEGMENTS]
                    skin(b, q, p)
                    wall(q, p)
    require(not remaining, "Bore not assigned to a cell")
    return faces


def stl(faces):
    out = bytearray(b"B01-R1 / mm / RGB desktop carrier".ljust(80))
    out.extend(struct.pack("<I", len(faces)))
    for a, b, c in faces:
        normal = cross(a, b, c)
        length = math.hypot(*normal)
        unit = [round(t/length, 6) or 0.0 for t in normal]
        out.extend(struct.pack("<12fH", *unit, *a, *b, *c, 0))
    return bytes(out)


def build():
    spec = read_json(SPEC)
    cfg = read_json(DESIGN)
    bores, gap = layout(spec)
    require(gap == 49.888, "Unexpected connector-side spacing")
    require(assembly_data(cfg) == {"original_gap_mm": .6, "revised_gap_mm": 1.6,
                                  "additional_mm": 1, "stated_adjustment_mm": 1}, "Rail review changed")
    holes = [(row["x_mm"], row["y_mm"], row["diameter_mm"]) for row in bores]
    return {"B01-R1-holes.csv": csv_bytes(bores), "B01-R1.dxf": drawing(*spec["base"][:2], holes),
            "B01-R1.stl": stl(triangles(spec["base"], bores)), "pod-reference.dxf": competition_plate(cfg)}


def sync(outputs, refresh):
    for name, blob in outputs.items():
        path = FOLDER / name
        if refresh:
            path.write_bytes(blob)
        require(path.is_file() and path.read_bytes() == blob, "CAD drift: " + name)
