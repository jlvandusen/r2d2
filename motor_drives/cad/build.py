"""R2-D2 outer foot hub-motor cartridge: parametric build from params/foot_drive.json.

    .venv\\Scripts\\python.exe cad\\build.py              # solve, build, check, export, render, report
    .venv\\Scripts\\python.exe cad\\build.py --fast       # skip the 3D renders

Outputs
  print/R/*.stl, print/L/*.stl    print-ready parts, laid flat, right and left (mirror) feet
  step/*.step                     parts and the assembly as modelled (foot coords)
  cut/axle_plate.dxf              laser-cut aluminium axle plate (2 per droid: one per foot, symmetric)
  docs/img/*.png                  side/end views, iso and exploded renders
  artifacts/foot_drive/report.md  fit checks and part sizes (also printed)

Foot coords (mm): x forward, y outboard, z up, floor z=0, x=0 = shell length centre.
"""
import json
import math
import sys
from pathlib import Path

import cadquery as cq
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT / "params" / "foot_drive.json").read_text())
LOCAL = ROOT / "params" / "baddley_frame.json"          # optional, gitignored (local extraction)
OUT = ROOT / "artifacts" / "foot_drive"
FAST = "--fast" in sys.argv


# ================================================================ shell envelope
class Shell:
    """Inside of an outer-foot shell in foot coords, shifted for the chosen floor clearance."""

    def __init__(self, prof, floor_clear, c):
        self.s = floor_clear - 15.4          # profiles were measured with the shell bottom at 15.4
        self.x0 = prof["end_wall_x0"] + prof["end_wall_slope"] * self.s
        self.k = prof["end_wall_slope"]
        self.top = prof["top_z"] + self.s
        lp = prof["leg_pins"]
        self.pins = (lp["x0"], lp["x1"], lp["z0"] + self.s, lp["z1"] + self.s)
        self.pins_y = (lp["y0"], lp["y1"])
        self.wall = [(z + self.s, y) for z, y in prof["outboard_wall"]]
        self.inboard = prof["inboard_edge_y"]
        self.screws = [dict(s, z=s["z"] + self.s) for s in prof.get("shell_screws", [])]
        self.boss_r = prof.get("screw_boss_r", 7.0)
        self.bottom = floor_clear
        self.c = c
        self.trim = None
        if LOCAL.exists():
            hm = json.loads(LOCAL.read_text()).get("inboard_trim_heightmap")
            if hm:
                self.trim = (np.array(hm["x"]), np.array(hm["y"]), np.array(hm["z"]) + self.s)

    def half_len(self, z):
        return self.x0 - self.k * z

    def wall_y(self, z):
        zs, ys = zip(*self.wall)
        i = 0 if z <= zs[0] else (len(zs) - 2 if z >= zs[-1] else max(j for j in range(len(zs) - 1) if zs[j] <= z))
        t = (z - zs[i]) / (zs[i + 1] - zs[i])
        return ys[i] + t * (ys[i + 1] - ys[i])

    def circle_ok(self, xc, zc, r):
        c = self.c
        th = np.linspace(0, 2 * np.pi, 720)
        x = xc + (r + c) * np.cos(th)
        z = zc + (r + c) * np.sin(th)
        if (z > self.top).any() or (np.abs(x) > self.half_len(z)).any():
            return False
        x0, x1, z0, z1 = self.pins
        return not ((x > x0) & (x < x1) & (z > z0) & (z < z1)).any()

    def trim_top(self, x0, x1, y0, y1):
        """Highest point of the inboard trim inside an x/y window (None without local data)."""
        if self.trim is None:
            return None
        gx, gy, gz = self.trim
        mx = (gx >= x0) & (gx <= x1)
        my = (gy >= y0) & (gy <= y1)
        if not mx.any() or not my.any():
            return -1.0
        return float(gz[np.ix_(my, mx)].max())


# ================================================================ layout solve
def solve():
    L, H, R, F = P["layout"], P["hub"], P["roller"], P["frame"]
    sh = Shell(P["shell_profiles"][L["shell"]], L["floor_clear"], L["wall_clear"])
    r_d = H["tyre_od"] / 2
    r_clear = max(r_d, H["cover_d"] / 2) + F["wheel_clear"]       # what the outboard plate and braces must avoid

    # across-the-foot stack first (it does not depend on x)
    z_cov_top = r_d + H["cover_d"] / 2
    y_body1 = sh.wall_y(z_cov_top) - sh.c
    y_body0 = y_body1 - H["body_w"]
    y_pi = y_body0 - H["shoulder_len"] - H["washer_t"]
    AP = F["axle_plate"]
    t_ap = AP["t"] if AP["enabled"] else 0.0
    y_boss0 = y_pi - max(F["boss_t"] - t_ap, F["inboard_t"])
    y_nut1 = y_boss0 - t_ap - H["washer_t"]
    y_nut0 = y_nut1 - H["nut_h"]
    y_shaft_end = y_body0 - H["shaft_len"]
    nut_rc = H["nut_af"] / math.cos(math.radians(30)) / 2
    stubs = (("axle nut", y_nut0, y_nut1, nut_rc), ("shaft end", y_shaft_end, y_nut0, H["shaft_d"] / 2),
             ("cable riser", y_shaft_end - 21, y_shaft_end, 4.5))

    def trim_ok(x):
        if sh.trim is None:
            return True
        return all(sh.trim_top(x - hw - 2.5, x + hw + 2.5, y0, min(y1, sh.inboard)) < r_d - hw - 2
                   for _, y0, y1, hw in stubs)

    def drive_ok(x):
        if not sh.circle_ok(x, r_d, r_d) or not trim_ok(x):
            return False
        # outboard plate must keep material around each shell screw boss
        return all(math.hypot(x - s["x"], r_d - s["z"]) >= r_clear + sh.boss_r + 3 for s in sh.screws)

    xs = [x for x in np.arange(-200, 200, 0.5) if drive_ok(x)]
    if not xs:
        raise SystemExit(f"FIT FAIL: {H['tyre_od']} mm drive wheel has no position in the {L['shell']} shell "
                         "(shell walls, leg pins, shell screws and inboard trim together)")

    def roller_xs(xd, rr, side):
        zr = rr + R["lift"]
        gap = r_clear + R["gap_to_drive"] + rr - F["wheel_clear"]
        cand = []
        for x in np.arange(-200, 200, 0.5):
            if (side > 0 and x < xd + gap) or (side < 0 and x > xd - gap):
                continue
            if sh.circle_ok(x, zr, rr) and all(math.hypot(x - s["x"], zr - s["z"]) >= rr + sh.boss_r + 3 for s in sh.screws):
                cand.append(x)
        return cand

    r_r = R["od"] / 2
    z_r = r_r + R["lift"]
    leg_x = (sh.pins[0] + sh.pins[1]) / 2
    # drive wheel as close under the leg as possible, with a roller fitting on one side
    order = sorted(xs, key=lambda x: abs(x - leg_x)) if H["x"] == "auto" else [float(H["x"])]
    x_d = side = None
    for x in order:
        for sd in ((1, -1) if R.get("side", "auto") == "auto" else ((1,) if R["side"] == "front" else (-1,))):
            if roller_xs(x, r_r, sd):
                x_d, side = x, sd
                break
        if x_d is not None:
            break
    if x_d is None or not drive_ok(x_d):
        raise SystemExit(f"FIT FAIL: no drive position (allowed {min(xs)}..{max(xs)}) leaves room for a {R['od']} mm roller")
    xr = roller_xs(x_d, r_r, side)
    x_r = (min(xr) if side > 0 else max(xr)) if R["x"] == "auto" else float(R["x"])
    roller_max = None
    for od in range(int(R["od"]), 200, 2):
        if roller_xs(x_d, od / 2, side):
            roller_max = od

    y_po1 = sh.wall_y(F["plate_top_z"]) - sh.c                  # outboard plate outer face
    y_po0 = y_po1 - F["outboard_t"]
    return dict(sh=sh, x_d=x_d, z_d=r_d, r_d=r_d, r_clear=r_clear, x_r=x_r, z_r=z_r, r_r=r_r, side=side,
                drive_x=(min(xs), max(xs)), roller_max=roller_max,
                y_body0=y_body0, y_body1=y_body1, y_pi=y_pi, y_po0=y_po0, y_po1=y_po1)


# ================================================================ geometry helpers
def xz_prism(pts, y0, y1):
    return cq.Workplane("XZ", origin=(0, y1, 0)).polyline(list(pts)).close().extrude(y1 - y0)


def y_cyl(x, z, r, y0, y1):
    return cq.Workplane("XZ", origin=(x, y1, z)).circle(r).extrude(y1 - y0)


def y_hex(x, z, af, y0, y1):
    return cq.Workplane("XZ", origin=(x, y1, z)).polygon(6, af / math.cos(math.radians(30))).extrude(y1 - y0)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0).translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def flats(d, fl, x, z, y0, y1, clear=0.0):
    """Double-D shaft section along y with VERTICAL flats (across-flats measured along x), as it sits in a dropout."""
    return y_cyl(x, z, d / 2 + clear, y0, y1).intersect(box(x - fl / 2 - clear, x + fl / 2 + clear, y0, y1, z - d, z + d))


def dropout(d, fl, x, z, z_bottom, y0, y1, clear=0.15):
    """Dropout slot: shaft profile at the top (load bears on the round), open straight down to z_bottom."""
    return flats(d, fl, x, z, y0, y1, clear).union(box(x - fl / 2 - clear, x + fl / 2 + clear, y0, y1, z_bottom, z))


def plate_outline(S):
    sh, F = S["sh"], P["frame"]
    c = sh.c + 1.0
    zb, zt = F["plate_bottom_z"], min(F["plate_top_z"], sh.top - c)
    off = c / math.cos(math.atan(sh.k))
    hb, ht = sh.half_len(zb) - off, sh.half_len(zt) - off
    return [(-hb, zb), (hb, zb), (ht, zt), (-ht, zt)], zb, zt


def lighten(part, outline, keep, y0, y1, rr=11.0, pitch=30.0, margin=12.0, cut_circles=()):
    from shapely.geometry import Point, Polygon
    region = Polygon(outline).buffer(-margin)
    for cx, cz, cr in cut_circles:
        region = region.difference(Point(cx, cz).buffer(cr + margin))
    zb = min(p[1] for p in outline)
    zt = max(p[1] for p in outline)
    holes = None
    row = 0
    for gz in np.arange(zb, zt, pitch * 0.866):
        for gx in np.arange(-220, 220, pitch):
            ox = gx + (pitch / 2 if row % 2 else 0)
            if not region.contains(Point(ox, gz).buffer(rr)):
                continue
            if any(math.hypot(ox - kx, gz - kz) < kr + rr + 4 for kx, kz, kr in keep):
                continue
            h = y_cyl(ox, gz, rr, y0 - 1, y1 + 1)
            holes = h if holes is None else holes.union(h)
        row += 1
    return part.cut(holes) if holes is not None else part


# ================================================================ build
def build():
    S = solve()
    H, R, F = P["hub"], P["roller"], P["frame"]
    sh = S["sh"]
    outline, zb, zt = plate_outline(S)
    AP = F["axle_plate"]
    boss_t = F["boss_t"] - (AP["t"] if AP["enabled"] else 0)
    boss_t = max(boss_t, F["inboard_t"])
    y_pi = S["y_pi"]
    y_pi0 = y_pi - F["inboard_t"]                 # inboard plate outer face
    y_boss0 = y_pi - boss_t                       # boss face (where the axle plate / washer sits)
    xd, zd = S["x_d"], S["z_d"]
    parts, refs, notes = {}, {}, []

    # ---- braces between the plates, outside the wheel and roller
    bt, bl = F["brace_t"], F["brace_len"]
    circles = [(xd, zd, S["r_clear"]), (S["x_r"], S["z_r"], S["r_r"] + F["wheel_clear"])]

    def brace_ok(xc, zc):
        x0, x1, z0, z1 = xc - bl / 2, xc + bl / 2, zc - bt / 2, zc + bt / 2
        if z0 < zb + 3 or z1 > zt - 3:
            return False
        off = sh.c + 8
        if abs(x0) > sh.half_len(z1) - off or abs(x1) > sh.half_len(z1) - off:
            return False
        px0, px1, pz0, pz1 = sh.pins
        if x1 > px0 - 5 and x0 < px1 + 5 and z1 > pz0 - 5 and z0 < pz1 + 5:
            return False
        for s in sh.screws:
            if x1 > s["x"] - sh.boss_r - 4 and x0 < s["x"] + sh.boss_r + 4 and z1 > s["z"] - sh.boss_r - 4 and z0 < s["z"] + sh.boss_r + 4:
                return False
        for cx, cz, r in circles:
            nx, nz = min(max(cx, x0), x1), min(max(cz, z0), z1)
            if math.hypot(cx - nx, cz - nz) < r + 3:
                return False
        return True

    top_z = zt - 4 - bt / 2
    sd = S["side"]           # +1 roller in front of the drive wheel, -1 behind
    targets = {
        "brace_top_drive": (xd, zd + S["r_clear"] + 4 + bt / 2),
        "brace_top_roller": (S["x_r"], S["z_r"] + S["r_r"] + F["wheel_clear"] + 4 + bt / 2),
        "brace_end_drive": (xd - sd * (S["r_clear"] + 4 + bl / 2), zd),
        "brace_end_roller": (S["x_r"] + sd * (S["r_r"] + F["wheel_clear"] + 4 + bl / 2), S["z_r"] + 10),
        "brace_top_mid": ((xd + S["x_r"]) / 2, top_z),
    }
    braces = {}
    for name, (bx, bz) in targets.items():
        found = None
        for dz in [0, 3, 6, 9, 12, -3, -6, 16, 20, 25, -10]:
            for dx in [0, -5, 5, -10, 10, -15, 15, -20, 20, -30, 30]:
                if brace_ok(bx + dx, bz + dz):
                    found = (bx + dx, bz + dz)
                    break
            if found:
                break
        if found:
            braces[name] = found
        else:
            notes.append(f"{name}: no room, skipped")

    ins_r = F["insert_d"] / 2
    brace_screws = []
    for name, (bx, bz) in braces.items():
        b = box(bx - bl / 2, bx + bl / 2, y_pi, S["y_po0"], bz - bt / 2, bz + bt / 2)
        for sx in (bx - bl / 4, bx + bl / 4):
            brace_screws.append((sx, bz))
            b = b.cut(y_cyl(sx, bz, ins_r, y_pi - 1, y_pi + F["insert_depth"]))
            b = b.cut(y_cyl(sx, bz, ins_r, S["y_po0"] - F["insert_depth"], S["y_po0"] + 1))
        parts[name] = b

    px0, px1, pz0, pz1 = sh.pins
    ap_holes = [(xd + dx, zd + dz) for dx, dz in AP["holes"]]

    # ---- inboard plate: carries the hub axle (dropout slot open downward), roller, pins, braces
    pin = xz_prism(outline, y_pi0, y_pi)
    pin = pin.union(y_cyl(xd, zd, F["boss_r"], y_boss0, y_pi0 + 0.01))
    # boss skirt down to the plate bottom so the slot sides stay stiff
    pin = pin.union(box(xd - F["boss_r"], xd + F["boss_r"], y_boss0, y_pi0 + 0.01, zb, zd))
    pin = pin.intersect(xz_prism(outline, y_boss0 - 1, y_pi + 1))
    slot_w = H["shaft_flats"] + 0.3
    pin = pin.cut(dropout(H["shaft_d"], H["shaft_flats"], xd, zd, zb - 1, y_boss0 - 1, y_pi + 1))
    for hx, hz in ap_holes:
        pin = pin.cut(y_cyl(hx, hz, F["m5_insert_d"] / 2, y_boss0 - 1, y_boss0 + F["m5_insert_depth"]))
    pin = pin.cut(box(px0 - 0.4, px1 + 0.4, y_boss0 - 1, y_pi + 1, pz0 - 0.4, pz1 + 0.4))
    pin = pin.cut(y_cyl(S["x_r"], S["z_r"], 4.2, y_boss0 - 1, y_pi + 1))
    for sx, sz in brace_screws:
        pin = pin.cut(y_cyl(sx, sz, 2.25, y_boss0 - 1, y_pi + 1))
    keep = [(xd, zd, F["boss_r"] + 4), (S["x_r"], S["z_r"], 14), ((px0 + px1) / 2, (pz0 + pz1) / 2, 20)]
    keep += [(sx, sz, 9) for sx, sz in brace_screws] + [(x, z, 8) for x, z in ap_holes]
    if F["lighten"]:
        pin = lighten(pin, outline, keep + [(xd, zb, F["boss_r"] + 4)], y_boss0, y_pi)
        # nothing in the slot skirt column
    parts["plate_inboard"] = pin

    # ---- outboard plate: arch around the wheel; roller bolt, pins, shell-screw bosses
    pout = xz_prism(outline, S["y_po0"], S["y_po1"])
    pout = pout.cut(y_cyl(xd, zd, S["r_clear"], S["y_po0"] - 1, S["y_po1"] + 1))
    pout = pout.cut(box(xd - S["r_clear"], xd + S["r_clear"], S["y_po0"] - 1, S["y_po1"] + 1, zb - 1, zd))
    pout = pout.cut(box(px0 - 0.4, px1 + 0.4, S["y_po0"] - 1, S["y_po1"] + 1, pz0 - 0.4, pz1 + 0.4))
    pout = pout.cut(y_cyl(S["x_r"], S["z_r"], 4.2, S["y_po0"] - 1, S["y_po1"] + 1))
    for sx, sz in brace_screws:
        pout = pout.cut(y_cyl(sx, sz, 2.25, S["y_po0"] - 1, S["y_po1"] + 1))
    for s in sh.screws:
        y_wall = sh.wall_y(s["z"]) - 0.5
        b = y_cyl(s["x"], s["z"], sh.boss_r, S["y_po1"] - 0.01, y_wall)
        b = b.cut(y_cyl(s["x"], s["z"], ins_r, y_wall - F["insert_depth"], y_wall + 1))
        pout = pout.union(b).cut(y_cyl(s["x"], s["z"], 2.25, S["y_po0"] - 1, y_wall))
    if F["lighten"]:
        keep_o = keep + [(s["x"], s["z"], sh.boss_r + 4) for s in sh.screws]
        pout = lighten(pout, outline, keep_o, S["y_po0"], S["y_po1"], cut_circles=[(xd, zd, S["r_clear"])])
    parts["plate_outboard"] = pout

    # ---- roller spacers
    ryc = (y_pi + S["y_po0"]) / 2
    ry0, ry1 = ryc - R["width"] / 2, ryc + R["width"] / 2
    parts["roller_spacer_in"] = y_cyl(S["x_r"], S["z_r"], 7, y_pi, ry0).cut(y_cyl(S["x_r"], S["z_r"], 4.2, y_pi - 1, ry0 + 1))
    parts["roller_spacer_out"] = y_cyl(S["x_r"], S["z_r"], 7, ry1, S["y_po0"]).cut(y_cyl(S["x_r"], S["z_r"], 4.2, ry1 - 1, S["y_po0"] + 1))

    # ---- aluminium axle plate (2D for DXF; 3D for the assembly)
    ap_z0 = zb - zd
    ap2d = (cq.Workplane("XY").center(0, (AP["above"] + ap_z0) / 2).rect(AP["w"], AP["above"] - ap_z0)
            .extrude(AP["t"]).edges("|Z").fillet(4))
    shaft_r = H["shaft_d"] / 2 + 0.15
    ap2d = ap2d.cut(cq.Workplane("XY").circle(shaft_r).extrude(AP["t"])
                    .intersect(cq.Workplane("XY").rect(slot_w, 2 * shaft_r + 2).extrude(AP["t"])))
    ap2d = ap2d.cut(cq.Workplane("XY").center(0, (ap_z0 - 1) / 2).rect(slot_w, -ap_z0 + 1).extrude(AP["t"]))
    for dx, dz in AP["holes"]:
        ap2d = ap2d.cut(cq.Workplane("XY").center(dx, dz).circle(2.75).extrude(AP["t"]))
    axle_plate = None
    if AP["enabled"]:
        axle_plate = ap2d.rotate((0, 0, 0), (1, 0, 0), 90).translate((xd, y_boss0, zd))   # local z -> -y

    # ---- reference parts (bought)
    yb0, yb1 = S["y_body0"], S["y_body1"]
    hub = y_cyl(xd, zd, H["cover_d"] / 2, yb0, yb1)
    hub = hub.union(y_cyl(xd, zd, S["r_d"], yb0 + H["cover_w"], yb1 - H["cover_w"]))
    y_shaft_end = yb0 - H["shaft_len"]
    hub = hub.union(y_cyl(xd, zd, H["shoulder_d"] / 2, yb0 - H["shoulder_len"], yb0))
    hub = hub.union(flats(H["shaft_d"], H["shaft_flats"], xd, zd, y_shaft_end, yb0 - H["shoulder_len"]))
    refs["hub_motor"] = hub
    y_nut1 = y_boss0 - (AP["t"] if AP["enabled"] else 0) - H["washer_t"]
    refs["axle_nut"] = y_hex(xd, zd, H["nut_af"], y_nut1 - H["nut_h"], y_nut1).cut(y_cyl(xd, zd, H["shaft_d"] / 2, y_nut1 - H["nut_h"] - 1, y_nut1 + 1))
    refs["cable_exit"] = y_cyl(xd, zd, 4.5, y_shaft_end - 12, y_shaft_end).union(
        box(xd - 4.5, xd + 4.5, y_shaft_end - 21, y_shaft_end - 12, zd - 4.5, zd + H["cable_bend_len"]))
    refs["roller_wheel"] = y_cyl(S["x_r"], S["z_r"], S["r_r"], ry0, ry1)
    refs["leg_pins"] = box(px0, px1, sh.pins_y[0], sh.pins_y[1], pz0, pz1)
    if axle_plate is not None:
        refs["axle_plate_alu"] = axle_plate

    rep = dict(S=S, braces=braces, notes=notes, outline=outline, zb=zb, zt=zt, y_pi0=y_pi0, y_boss0=y_boss0,
               y_nut0=y_nut1 - H["nut_h"], y_shaft_end=y_shaft_end, roller_y=(ry0, ry1), ap2d=ap2d, boss_t=boss_t)
    return parts, refs, rep


# ================================================================ checks
def check(parts, refs, rep):
    S, H, R, F = rep["S"], P["hub"], P["roller"], P["frame"]
    sh = S["sh"]
    lines, ok = [], True

    def item(cond, text):
        nonlocal ok
        ok &= bool(cond)
        lines.append(("PASS " if cond else "FAIL ") + text)

    AP = F["axle_plate"]
    thread = H["shaft_len"] - H["shoulder_len"]
    used = H["washer_t"] + rep["boss_t"] + (AP["t"] if AP["enabled"] else 0) + H["washer_t"] + H["nut_h"]
    item(thread - used >= 2 * 1.5, f"axle thread {thread:.2f} mm: stack uses {used:.2f}, {thread - used:.2f} spare (need >= 3)")
    zc = S["z_d"] + H["cover_d"] / 2
    item(S["y_body1"] <= sh.wall_y(zc) - sh.c + 1e-6, f"hub outboard face y={S['y_body1']:.1f} vs wall {sh.wall_y(zc):.1f} at cover top z={zc:.1f}")
    zt = 2 * S["r_d"]
    y_tyre1 = S["y_body1"] - H["cover_w"]
    item(y_tyre1 <= sh.wall_y(zt) - sh.c + 1e-6, f"tyre outboard edge y={y_tyre1:.1f} vs wall {sh.wall_y(zt):.1f} at tyre top")
    item(rep["y_pi0"] >= sh.inboard - 0.01, f"inboard plate face y={rep['y_pi0']:.1f} inside shell inboard edge {sh.inboard}")
    if sh.trim is None:
        lines.append("SKIP inboard trim check (no local params/baddley_frame.json)")
    else:
        rc = H["nut_af"] / math.cos(math.radians(30)) / 2
        xd, zd = S["x_d"], S["z_d"]
        for what, y0, y1, half_w, low in (
                ("axle nut", rep["y_nut0"], rep["y_nut0"] + H["nut_h"], rc, zd - rc),
                ("shaft end", rep["y_shaft_end"], rep["y_nut0"], H["shaft_d"] / 2, zd - H["shaft_d"] / 2),
                ("cable riser", rep["y_shaft_end"] - 21, rep["y_shaft_end"], 4.5, zd - 4.5)):
            top = sh.trim_top(xd - half_w - 2.5, xd + half_w + 2.5, y0, min(y1, sh.inboard))
            item(top < low - 2, f"{what} (y {y0:.1f}..{y1:.1f}, lowest z {low:.1f}) above inboard trim top {top:.1f}")
    for z in (F["plate_bottom_z"], 60, 100, rep["zt"]):
        item(S["y_po1"] <= sh.wall_y(z) - sh.c + 1e-6, f"outboard plate y={S['y_po1']:.1f} vs wall {sh.wall_y(z):.1f} at z={z}")
    item(sh.bottom <= 25.4, f"shell floor clearance {sh.bottom} mm (limit 25.4)")
    item(2 * S["r_d"] <= sh.top - sh.c, f"wheel top z={2 * S['r_d']:.1f} under shell inside top {sh.top:.1f}")
    for s in sh.screws:
        d = math.hypot(S["x_d"] - s["x"], S["z_d"] - s["z"])
        item(d >= S["r_clear"] + sh.boss_r, f"shell screw boss ({s['x']}, {s['z']}) {d - S['r_clear'] - sh.boss_r:.1f} mm clear of wheel")
    allp = {**parts, **refs}
    names = list(allp)
    clashes = 0
    allowed = {frozenset(p) for p in [("leg_pins", "plate_inboard"),
                                      ("leg_pins", "plate_outboard"), ("axle_nut", "hub_motor"),
                                      ("cable_exit", "hub_motor")]}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in allowed:
                continue
            ba, bb = allp[a].val().BoundingBox(), allp[b].val().BoundingBox()
            if (ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin
                    or ba.zmax < bb.zmin or bb.zmax < ba.zmin):
                continue
            v = allp[a].intersect(allp[b]).val().Volume()
            if v > 1.0:
                clashes += 1
                item(False, f"interference {a} x {b}: {v:.0f} mm3")
    item(clashes == 0, f"part-to-part interference: {clashes} clashes across {len(names)} parts")
    v = H["rated_rpm"] * math.pi * H["tyre_od"] / 60000
    lines.append(f"INFO drive x allowed {S['drive_x'][0]:.1f}..{S['drive_x'][1]:.1f}; roller up to {S['roller_max']} mm fits")
    lines.append(f"INFO speed at rated rpm {v:.2f} m/s; push per wheel {H['rated_torque_Nm'] / (H['tyre_od'] / 2000):.0f} N rated, "
                 f"{H['peak_torque_Nm'] / (H['tyre_od'] / 2000):.0f} N peak")
    return ok, lines


# ================================================================ export
PRINTED = ["plate_inboard", "plate_outboard", "brace_top_drive", "brace_top_roller", "brace_end_drive", "brace_end_roller",
           "brace_top_mid", "roller_spacer_in", "roller_spacer_out"]


def export(parts, refs, rep):
    import trimesh
    for d in ("step", "print/R", "print/L", "cut", "docs/img"):
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name="foot_drive_R")
    cols = {"plate": (0.86, 0.86, 0.9), "brace": (0.55, 0.6, 0.72), "spacer": (0.55, 0.6, 0.72), "hub": (0.18, 0.18, 0.2),
            "roller": (0.2, 0.35, 0.8), "leg": (0.95, 0.55, 0.1), "nut": (0.7, 0.7, 0.72), "cable": (0.1, 0.1, 0.1),
            "alu": (0.75, 0.78, 0.8)}
    for name, wp in {**parts, **refs}.items():
        col = next((c for k, c in cols.items() if k in name), (0.7, 0.7, 0.7))
        asm.add(wp, name=name, color=cq.Color(*col))
    asm.export(str(ROOT / "step" / "foot_drive_R_assembly.step"))
    for name, wp in parts.items():
        cq.exporters.export(wp, str(ROOT / "step" / f"{name}.step"))
        tmp = OUT / f"{name}.stl"
        cq.exporters.export(wp, str(tmp), tolerance=0.02, angularTolerance=0.1)
        m = trimesh.load(tmp)
        for side in ("R", "L"):
            mm = m.copy()
            if side == "L":
                mm.apply_transform(np.diag([1, -1, 1, 1]))      # left foot = mirror across the foot's y
            # print orientation. Plates and spacers: the across-foot axis (y) becomes Z, bosses facing up
            # (outboard side up on R; the mirrored L part is turned the other way). Braces: lie on the 24 x 57 face.
            if "plate" in name or "spacer" in name:
                up = 1 if side == "R" else -1
                if name == "plate_inboard":
                    up = -up            # its boss / axle-plate face is the -y (inboard) face
                mm.apply_transform(trimesh.transformations.rotation_matrix(up * math.pi / 2, [1, 0, 0]))
            else:
                ax = int(np.argmin(mm.extents))
                if ax == 0:
                    mm.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
                elif ax == 1:
                    mm.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
            mm.apply_translation(-mm.bounds[0])
            mm.export(ROOT / "print" / side / f"{name}_{side}.stl")
        tmp.unlink()
    cq.exporters.exportDXF(rep["ap2d"].faces("<Z"), str(ROOT / "cut" / "axle_plate.dxf"))


# ================================================================ render
def views_png(rep):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon as MPoly, Rectangle

    S, H, F = rep["S"], P["hub"], P["frame"]
    sh = S["sh"]
    fig, axs = plt.subplots(1, 2, figsize=(16, 6.8), gridspec_kw={"width_ratios": [2.3, 1]})
    ax = axs[0]
    zz = np.linspace(sh.bottom, sh.top, 50)
    ax.plot(sh.half_len(zz), zz, "k-", lw=2)
    ax.plot(-sh.half_len(zz), zz, "k-", lw=2, label="shell inside (Baddley MK3)")
    ax.plot([-sh.half_len(sh.top), sh.half_len(sh.top)], [sh.top] * 2, "k-", lw=2)
    ax.plot([-sh.half_len(sh.bottom), sh.half_len(sh.bottom)], [sh.bottom] * 2, "k--", lw=1)
    ax.axhline(0, color="saddlebrown", lw=2)
    ax.add_patch(MPoly(rep["outline"], closed=True, fc=(0.86, 0.86, 0.92), ec="gray", label="inboard plate"))
    ax.add_patch(Circle((S["x_d"], S["z_d"]), S["r_d"], fc=(0.18, 0.18, 0.2, 0.85), label=f"ZLTECH 5\" hub {H['tyre_od']:.0f}"))
    ax.add_patch(Circle((S["x_d"], S["z_d"]), S["r_clear"], fill=False, ec="gray", ls=":", label="outboard plate arch"))
    ax.add_patch(Circle((S["x_r"], S["z_r"]), S["r_r"], fc=(0.2, 0.35, 0.8, 0.85), label=f"roller {P['roller']['od']:.0f}"))
    px0, px1, pz0, pz1 = sh.pins
    ax.add_patch(Rectangle((px0, pz0), px1 - px0, pz1 - pz0, fc="orange", label="leg pins"))
    for s in sh.screws:
        ax.add_patch(Circle((s["x"], s["z"]), sh.boss_r, fc="green", label="shell screw boss" if s is sh.screws[0] else None))
    for name, (bx, bz) in rep["braces"].items():
        ax.add_patch(Rectangle((bx - F["brace_len"] / 2, bz - F["brace_t"] / 2), F["brace_len"], F["brace_t"], fc=(0.55, 0.6, 0.72)))
    ax.set_aspect("equal")
    ax.set_xlim(-190, 190)
    ax.set_ylim(-8, 185)
    ax.set_title(f"Side view, from inboard (front = right). Floor clearance {sh.bottom} mm")
    ax.legend(loc="upper left", fontsize=7.5, ncol=2)
    ax.grid(alpha=0.3)

    ax = axs[1]
    zs = np.linspace(sh.bottom, sh.top, 40)
    ax.plot([sh.wall_y(z) for z in zs], zs, "k-", lw=2, label="outboard wall")
    ax.axvline(sh.inboard, color="k", ls=":", label="shell inboard edge")
    ax.axhline(0, color="saddlebrown", lw=2)
    ax.add_patch(Rectangle((rep["y_pi0"], rep["zb"]), F["inboard_t"], rep["zt"] - rep["zb"], fc=(0.86, 0.86, 0.92), ec="gray"))
    ax.add_patch(Rectangle((rep["y_boss0"], rep["zb"]), rep["y_pi0"] - rep["y_boss0"], S["z_d"] + F["boss_r"] - rep["zb"], fc=(0.75, 0.75, 0.85), ec="gray"))
    ax.add_patch(Rectangle((S["y_po0"], S["z_d"] + S["r_clear"]), S["y_po1"] - S["y_po0"], rep["zt"] - S["z_d"] - S["r_clear"], fc=(0.86, 0.86, 0.92), ec="gray"))
    yb0 = S["y_body0"]
    ax.add_patch(Rectangle((yb0, S["z_d"] - H["cover_d"] / 2), H["body_w"], H["cover_d"], fc=(0.3, 0.3, 0.32)))
    ax.add_patch(Rectangle((yb0 + H["cover_w"], 0), H["tyre_w"], H["tyre_od"], fc=(0.12, 0.12, 0.14)))
    ax.add_patch(Rectangle((rep["y_shaft_end"], S["z_d"] - H["shaft_flats"] / 2), yb0 - rep["y_shaft_end"], H["shaft_flats"], fc="silver"))
    ax.add_patch(Rectangle((rep["y_nut0"], S["z_d"] - H["nut_af"] / 2), H["nut_h"], H["nut_af"], fc="gray"))
    ax.set_aspect("equal")
    ax.set_xlim(-50, 125)
    ax.set_ylim(-8, 185)
    ax.set_title("End view at the drive axle (outboard ->)")
    ax.legend(loc="upper left", fontsize=7.5)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    out = ROOT / "docs" / "img" / "views.png"
    fig.savefig(out, dpi=110)
    plt.close(fig)


def vtk_render(items, out, cam, focal, up=(0, 0, 1), size=(1400, 1000), title=None):
    import vtk
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    ren.SetBackground2(0.86, 0.9, 0.96)
    ren.GradientBackgroundOn()
    for path, color, opacity in items:
        r = vtk.vtkSTLReader()
        r.SetFileName(str(path))
        n = vtk.vtkPolyDataNormals()
        n.SetInputConnection(r.GetOutputPort())
        n.SetFeatureAngle(35)
        m = vtk.vtkPolyDataMapper()
        m.SetInputConnection(n.GetOutputPort())
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*color)
        a.GetProperty().SetOpacity(opacity)
        a.GetProperty().SetSpecular(0.25)
        ren.AddActor(a)
    if title:
        t = vtk.vtkTextActor()
        t.SetInput(title)
        t.GetTextProperty().SetFontSize(22)
        t.GetTextProperty().SetColor(0.15, 0.15, 0.2)
        t.SetDisplayPosition(20, size[1] - 40)
        ren.AddActor2D(t)
    c = ren.GetActiveCamera()
    c.SetPosition(*cam)
    c.SetFocalPoint(*focal)
    c.SetViewUp(*up)
    ren.ResetCamera()
    c.Zoom(1.25)
    w = vtk.vtkRenderWindow()
    w.SetOffScreenRendering(1)
    w.AddRenderer(ren)
    w.SetSize(*size)
    w.Render()
    f = vtk.vtkWindowToImageFilter()
    f.SetInput(w)
    f.Update()
    p = vtk.vtkPNGWriter()
    p.SetFileName(str(out))
    p.SetInputConnection(f.GetOutputPort())
    p.Write()


def renders(parts, refs, rep):
    cols = {"plate": (0.86, 0.86, 0.9), "brace": (0.5, 0.58, 0.75), "spacer": (0.5, 0.58, 0.75), "hub": (0.2, 0.2, 0.22),
            "roller": (0.2, 0.35, 0.85), "leg": (0.95, 0.55, 0.1), "nut": (0.7, 0.7, 0.72), "cable": (0.08, 0.08, 0.08),
            "alu": (0.72, 0.75, 0.8)}
    explode = {"plate_inboard": -70, "axle_plate_alu": -115, "axle_nut": -150, "cable_exit": -150, "plate_outboard": 95,
               "roller_wheel": 30, "roller_spacer_in": 0, "roller_spacer_out": 60, "hub_motor": 20, "leg_pins": 0}
    tmpdir = OUT / "render"
    tmpdir.mkdir(parents=True, exist_ok=True)
    items, items_x = [], []
    for name, wp in {**parts, **refs}.items():
        col = next((c for k, c in cols.items() if k in name), (0.7, 0.7, 0.7))
        f = tmpdir / f"{name}.stl"
        cq.exporters.export(wp, str(f), tolerance=0.2, angularTolerance=0.2)
        items.append((f, col, 1.0))
        dy = explode.get(name, 25 if name.startswith("brace") else 0)
        fx = tmpdir / f"{name}_x.stl"
        cq.exporters.export(wp.translate((0, dy, 0)), str(fx), tolerance=0.2, angularTolerance=0.2)
        items_x.append((fx, col, 1.0))
    img = ROOT / "docs" / "img"
    vtk_render(items, img / "iso_inboard.png", cam=(-420, -620, 380), focal=(0, 40, 80), title="Right foot cartridge, inboard side")
    vtk_render(items, img / "iso_outboard.png", cam=(420, 760, 360), focal=(0, 40, 80), title="Right foot cartridge, outboard side")
    vtk_render(items_x, img / "exploded.png", cam=(-560, -700, 420), focal=(0, 20, 80), title="Exploded (right foot)")


# ================================================================ BOM / report
def part_table(parts):
    rows = []
    for name in PRINTED:
        if name not in parts:
            continue
        bb = parts[name].val().BoundingBox()
        dims = sorted([bb.xlen, bb.ylen, bb.zlen], reverse=True)
        rows.append((name, dims, parts[name].val().Volume() / 1000))
    return rows


def main():
    parts, refs, rep = build()
    ok, lines = check(parts, refs, rep)
    export(parts, refs, rep)
    views_png(rep)
    if not FAST:
        renders(parts, refs, rep)
    S = rep["S"]
    rows = part_table(parts)
    md = ["# Foot drive build report", "",
          f"Hub {P['hub']['model']}; shell {P['layout']['shell']}; floor clearance {S['sh'].bottom} mm.", "",
          f"- Drive axle x={S['x_d']:.1f} z={S['z_d']:.1f}; roller axle x={S['x_r']:.1f} z={S['z_r']:.1f}",
          f"- Inboard plate y {rep['y_pi0']:.1f}..{S['y_pi']:.1f} (boss to {rep['y_boss0']:.1f}); outboard plate y "
          f"{S['y_po0']:.1f}..{S['y_po1']:.1f}; hub body y {S['y_body0']:.1f}..{S['y_body1']:.1f}",
          f"- Braces: {', '.join(rep['braces'])}", *[f"- NOTE {n}" for n in rep["notes"]], "", "## Checks", "",
          *[f"- {x}" for x in lines], "", "## Printed parts (per foot)", "",
          "| Part | Size (mm) | Volume |", "|---|---|---|",
          *[f"| {n} | {d[0]:.0f} x {d[1]:.0f} x {d[2]:.0f} | {v:.0f} cm3 |" for n, d, v in rows]]
    (OUT / "report.md").write_text("\n".join(md), encoding="utf-8")
    (ROOT / "artifacts" / "foot_drive" / "layout.json").write_text(json.dumps(
        {k: (v if not isinstance(v, (np.floating,)) else float(v)) for k, v in S.items() if k != "sh"}, default=float, indent=1))
    print("\n".join(md))
    print("\nRESULT:", "ALL CHECKS PASS" if ok else "CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
