"""Optional: python -m hardware.print_template with ReportLab installed."""
import csv
import io
import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
INK, SOFT, TEAL = "#17324A", "#496375", "#03695F"


def render():
    spec = json.loads((HERE / "bench-r1.json").read_text(encoding="utf-8"))
    cfg = json.loads((HERE.parent / "configs/design_config.yaml").read_text(encoding="utf-8-sig"))
    pod, light = cfg["payload_interface"], cfg["lightweight"]
    data = io.StringIO((HERE / "B01-R1-holes.csv").read_text(encoding="utf-8"))
    stream = io.BytesIO()
    pdf = Canvas(stream, pagesize=A4, invariant=True, pageCompression=1)
    pdf.setAuthor("UAV Engineering")
    pdf.setTitle("RGB bench | B01-R1 paper fit check")
    pdf.scale(mm, mm)
    pdf.setLineWidth(.20)

    def label(x, y, value, size=3, color=INK, bold=False, mid=False):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.setFillColor(HexColor(color))
        (pdf.drawCentredString if mid else pdf.drawString)(x, y, value)

    def cross(x, y, d):
        pdf.setStrokeColor(HexColor(INK))
        pdf.setLineWidth(.19)
        pdf.circle(x, y, d/2)
        pdf.setLineWidth(.10)
        pdf.line(x-d*.78, y, x+d*.78, y)
        pdf.line(x, y-d*.78, x, y+d*.78)

    def rule(x, y, length, upright=False):
        pdf.setStrokeColor(HexColor(INK))
        pdf.setLineWidth(.20)
        pdf.saveState()
        pdf.translate(x, y)
        if upright:
            pdf.rotate(90)
        pdf.line(0, 0, length, 0)
        for delta in range(0, length+1, 5):
            pdf.line(delta, -1, delta, 2 if delta % 10 == 0 else .7)
        pdf.restoreState()

    label(17, 277, "RGB inspection bench", 6.8, bold=True)
    label(159, 278, "B01-R1   /   FIT CHECK", 3, TEAL, True)
    label(17, 268, "A4     /     Print at 100% or Actual size     /     All dimensions in mm     /     Component side up", 3.25, SOFT)
    rule(17, 257, 100)
    label(122, 256, "100 mm    Check both scales first.", 3.3, bold=True)

    label(17, 242, "A    DESKTOP CARRIER", 4, TEAL, True)
    label(111, 242, "176 x 64 x 3    /    12 through holes", 3.25, SOFT)
    x, y = 17, 171
    w, h, z = spec["base"]
    pdf.setStrokeColor(HexColor(INK))
    pdf.rect(x, y, w, h)
    for item in spec["groups"]:
        key = item["id"]
        if key == "feet":
            continue
        cx, cy = item["center"]
        a, b, c, d = spec[key + "_outline_from_center"]
        pdf.setStrokeColor(HexColor(TEAL))
        pdf.setDash(1.6, 1.1)
        pdf.rect(x+cx+a, y+cy+b, c-a, d-b)
        pdf.setDash()
    for bore in csv.DictReader(data):
        cross(x+float(bore["x_mm"]), y+float(bore["y_mm"]), float(bore["diameter_mm"]))
    label(62, 204, "Pi Zero 2 W", 3.3, bold=True, mid=True)
    label(62, 198, "CSI on right", 2.7, SOFT, mid=True)
    label(120, 204, "CSI cable", 3, TEAL, True, True)
    label(120, 198, "allow slack", 2.65, SOFT, mid=True)
    label(156.5, 204, "CAM 3", 2.7, bold=True, mid=True)
    label(156.5, 199, "RGB", 2.5, SOFT, mid=True)
    label(157, 221, "Ribbon on left", 2.65, SOFT, mid=True)
    label(17, 165, "Origin (0, 0)", 2.6, SOFT)
    label(80, 165, "Solid line   Plate edge", 2.7, INK)
    label(133, 165, "Dashed line   Board outline", 2.7, TEAL)
    for left, title, value in [(17, "Zero 2 W", "58 x 23    /    4 x D2.9"),
                               (80, "Standard Camera Module 3", "12.5 x 21    /    4 x D2.4"),
                               (144, "Feet", "164 x 52    /    4 x D3.4")]:
        label(left, 155, title, 3.1, bold=True)
        label(left, 149, value, 3.05, SOFT)
    label(17, 135, "B    POD PLATE REFERENCE", 4, TEAL, True)
    label(111, 135, "80 x 60 x 2    /    Competition design", 3.25, SOFT)
    x, y = 17, 67
    pw, ph = pod["plate_outer_mm"]
    pdf.setStrokeColor(HexColor(INK))
    pdf.setLineWidth(.20)
    pdf.rect(x, y, pw, ph)
    for u, v in pod["mount_holes_mm"]:
        cross(x+pw/2+u, y+ph/2+v, pod["mount_hole_diameter_mm"])
    dx, dy = light["window_size_mm"]
    pdf.setLineWidth(.20)
    for u, v in light["window_centers_mm"]:
        pdf.roundRect(x+(pw-dx)/2+u, y+(ph-dy)/2+v, dx, dy, light["window_radius_mm"])
    rule(105, 72, 50, True)
    label(110, 120, "50 mm", 3.1, bold=True)
    label(110, 111, "Project holes    60 x 40    /    4 x D3.2", 3.1)
    label(110, 104, "Two windows    18 x 26    /    R3", 3.1)
    label(110, 93, "Rail gap with revised plate", 3.2, TEAL, True)
    label(110, 86, "3.6 mm slot - 2.0 mm plate = 1.6 mm", 3.1)
    label(110, 79, "Check the clamp datum before a fit trial.", 3.1)
    label(110, 72, "Use A for the two electronic boards.", 3.1)

    label(17, 55, "PAPER CHECK    /    BEFORE FABRICATION", 3.4, TEAL, True)
    for index, note in enumerate([
            "Measure the 100 mm and 50 mm scales from the first tick to the last. Disable Fit to page.",
            "On an unpowered assembly, align all four centres per board. Check latch, card and plug access.",
            "Check the actual fastener stack and rear cable route. Record any mismatch before choosing spacers."]):
        label(17, 47-6*index, f"{index+1}.    {note}", 3.05)
    pdf.setStrokeColor(HexColor("#8FA4B1"))
    pdf.line(17, 27, 193, 27)
    label(17, 20, "B01-R1     /     Bench assembly     /     Reference geometry in B is separate from A.", 2.9, SOFT)
    label(181, 20, "1 / 1", 2.9, SOFT)
    pdf.showPage()
    pdf.save()
    return stream.getvalue()


if __name__ == "__main__":
    (HERE / "B01-R1-fit.pdf").write_bytes(render())
