"""Recalculate mass, plate geometry and battery options from the archived design."""
import math
from .common import DESIGN, ROOT, read_csv, read_json, require


def indexed(rows, key="id"):
    data = {row[key]: row for row in rows}
    require(len(data) == len(rows) and all(data), f"Duplicate or empty {key}")
    return data


def plate(config):
    p = config["payload_interface"]
    lw = config["lightweight"]
    w, h = p["plate_outer_mm"]
    stock = w * h - len(p["mount_holes_mm"]) * math.pi * (p["mount_hole_diameter_mm"]/2)**2
    x, y = lw["window_size_mm"]
    cutout = x*y - (4 - math.pi) * lw["window_radius_mm"]**2
    net = stock - cutout * len(lw["window_centers_mm"])
    density = lw["density_g_cm3"] / 1000
    before = stock * lw["original_thickness_mm"] * density
    after = net * lw["optimized_thickness_mm"] * density
    require(0 < after < before, "Invalid plate geometry")
    return before, after


def bill(config):
    parts = indexed(read_csv(ROOT / "sourcing/parts.csv"))
    parents = indexed(config["components"])
    children = indexed(config["payload_interface"]["bom"])
    require(not parents.keys() & children.keys() and
            parts.keys() == parents.keys() | children.keys(), "BOM coverage")
    before, after = plate(config)
    payload_g = math.fsum(row["mass_g"] for row in children.values())
    require(math.isclose(after, children["mounting_plate"]["mass_g"], abs_tol=1e-8)
            and math.isclose(payload_g, parents["payload"]["mass_each_g"], abs_tol=1e-8)
            and math.isclose(config["payload_interface"]["original_pod_mass_g"]
                             - before + after, payload_g, abs_tol=1e-8), "Pod roll-up mismatch")
    result = []
    for key, item in parts.items():
        row = parents.get(key, children.get(key))
        qty = row.get("count", 1)
        mass = row["mass_each_g"] if key in parents else row["mass_g"]
        require(type(qty) is int and qty > 0 and mass > 0 and math.isfinite(mass), key)
        result.append(dict(id=key, parent="aircraft" if key in parents else "payload",
                           part=item["part"], qty=qty, unit=item["unit"],
                           each_g=round(mass, 9), line_g=round(qty*mass, 9),
                           basis=item["basis"], role=item["role"], unresolved=item["unresolved"]))
    return result


def cruise_power(config, mass_g):
    p = config["propulsion"]
    n = config["motor_count"]["value"]
    thrust = mass_g / n
    points = p["factory_curve"]["points"]
    for a, b in zip(points, points[1:]):
        if a["thrust_gf"] <= thrust <= b["thrust_gf"]:
            ratio = (thrust - a["thrust_gf"]) / (b["thrust_gf"] - a["thrust_gf"])
            unit = a["power_W"] + ratio * (b["power_W"] - a["power_W"])
            aux = sum(part["power_W"] for part in config["auxiliary_power"])
            return n * unit * p["installation_power_factor"] * p["cruise_propulsion_factor"] + aux
    raise ValueError("Operating point outside the motor table")


def screen(config, battery, fixed_g, *, usable=None, power_factor=1.0, extra_g=0):
    """Evaluate design gates only. Evidence of availability is handled separately."""
    p = config["propulsion"]
    curve = p["factory_curve"]
    if usable is None:
        usable = config["battery"]["usable_energy_fraction"]
    require(battery["voltage_V"] == curve["test_voltage_V"], "Voltage outside motor table")
    require(0 < usable <= 1 and power_factor > 0 and math.isfinite(power_factor)
            and math.isfinite(extra_g) and battery["mass_g"] + extra_g > 0 and fixed_g > 0
            and 0 < battery["capacity_Ah"] < math.inf, "Invalid design input")
    total = fixed_g + battery["mass_g"] + extra_g
    ceiling = config["target_total_mass"]["value"]
    design_mass = max(total, ceiling)
    design_power = cruise_power(config, design_mass) * power_factor
    energy = battery["voltage_V"] * battery["capacity_Ah"] * usable
    minutes = 60 * energy / design_power
    twr = (curve["points"][-1]["thrust_gf"] * config["motor_count"]["value"]
           * (1 - p["thrust_derating_fraction"]) / design_mass)
    failures = []
    if total > ceiling:
        failures.append("mass")
    if minutes < config["target_endurance"]["value"]:
        failures.append("endurance")
    if twr < config["target_thrust_ratio"]["value"]:
        failures.append("thrust")
    return dict(sku=battery["id"], connector=battery["connector"], capacity_Ah=battery["capacity_Ah"],
                pack_g=battery["mass_g"] + extra_g, total_g=round(total, 6),
                headroom_g=round(ceiling - total, 6), sizing_g=round(design_mass, 6),
                usable_Wh=round(energy, 6), sizing_W=round(design_power, 6),
                budget_min=round(60 * energy / (cruise_power(config, total)*power_factor), 6),
                sizing_min=round(minutes, 6), thrust_ratio=round(twr, 6),
                result="FAIL" if failures else "PASS", failed_gates=" + ".join(failures))


def review():
    cfg = read_json(DESIGN)
    bom = bill(cfg)
    candidates = indexed(cfg["battery_candidates"])
    archived = indexed(read_csv(ROOT / "evidence/battery_tradeoff.csv"), "candidate")
    require(archived.keys() == candidates.keys(), "Battery coverage")
    fixed = math.fsum(row["line_g"] for row in bom if row["parent"] == "aircraft"
                      and row["id"] != "battery")
    options = [screen(cfg, choice, fixed) for choice in candidates.values()]
    for row in options:
        reference = archived[row["sku"]]
        for current, old in (("total_g", "aircraft_mass_g"), ("headroom_g", "mass_margin_g"),
                             ("sizing_min", "design_mass_cruise_endurance_min"),
                             ("budget_min", "cruise_endurance_min"),
                             ("thrust_ratio", "twr_at_matching_mass")):
            require(abs(row[current] - float(reference[old])) < 1e-6, f"{row['sku']} {current}")
        require((row["result"] == "PASS") == all(reference[k] == "True" for k in
                ("mass_pass", "endurance_pass", "twr_pass")), "Archived verdict mismatch")
    selected, = [key for key, row in archived.items() if row["selected"] == "True"]
    pack = candidates[selected]
    require(pack["mass_g"] == indexed(cfg["components"])["battery"]["mass_each_g"]
            and selected in cfg["battery"]["product"] and selected in indexed(bom)["battery"]["part"],
            "Selected battery does not match the BOM")
    before, after = plate(cfg)
    variants = [("nominal", {}), ("pack +20 g", {"extra_g": 20}), ("pack +40 g", {"extra_g": 40}),
                ("60% usable", {"usable": 0.6}), ("power +20%", {"power_factor": 1.2}),
                ("60% usable and power +20%", {"usable": 0.6, "power_factor": 1.2})]
    stress = [dict(case=name, **screen(cfg, pack, fixed, **changes)) for name, changes in variants]
    require(stress[0]["result"] == "PASS", "Baseline fails a design target")
    ceiling = cfg["target_total_mass"]["value"]
    required = (cfg["target_endurance"]["value"] * cruise_power(cfg, ceiling)
                / (60 * pack["voltage_V"] * cfg["battery"]["usable_energy_fraction"]))
    summary = dict(selected=selected, nonbattery_g=round(fixed, 6),
                   max_installed_pack_g=round(ceiling-fixed, 6), min_capacity_Ah=round(required, 6),
                   original_plate_g=round(before, 6), revised_plate_g=round(after, 6),
                   saved_g=round(before-after, 6), reduction_pct=round(100*(1-after/before), 4))
    return bom, options, stress, summary
