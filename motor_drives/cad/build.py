"""R2-D2 outer foot hub-motor cartridge: parametric build from params/foot_drive.json.

    .venv\\Scripts\\python.exe cad\\build.py                  # solve, build, check, export, render, report
    .venv\\Scripts\\python.exe cad\\build.py --fast           # skip the 3D renders
    .venv\\Scripts\\python.exe cad\\build.py --shell pirz     # Frank Pirz shell variant (needs params/pirz_frame.json)
    .venv\\Scripts\\python.exe cad\\build.py --axle arm       # axle anchor: plate (default) | arm | printed

Axle anchor (what stops the motor shaft turning; frame.axle_plate.mode in the params, or --axle):
  plate    laser-cut (or hand-made) 3/16 in aluminium plate under the axle nut, 4 M5 screws (the default build)
  arm      a bought steel e-bike torque arm (14 mm axle, 10 mm flats) lying in a channel in the inboard plate,
           held by the axle nut and two M5 screws with fender washers (frame.torque_arm: measure yours)
  printed  no metal part: a 14 mm printed boss takes the torque in its slot (the weakest option)

Outputs (Baddley MK3 shell, the default)
  print/R/*.stl, print/L/*.stl    print-ready parts, laid flat, right and left (mirror) feet
  step/*.step                     parts and the assembly as modelled (foot coords)
  cut/axle_plate.dxf              laser-cut aluminium axle plate (2 per droid: one per foot, symmetric)
  docs/img/*.png                  side/end views, iso and exploded renders
  artifacts/foot_drive/report.md  fit checks and part sizes (also printed)
Outputs (--axle arm / --axle printed): only the parts that change (the inboard plate) go to
  print/axle_<mode>/R|L and step/axle_<mode>/ (Pirz: print/pirz/axle_<mode>/...); images to docs/img/axle_<mode>/
Outputs (--shell pirz)
  print/pirz/R, print/pirz/L, step/pirz/   the parts that differ for the Pirz shell (our geometry only)
  artifacts/foot_drive_pirz/      report, views and fit renders: they show Pirz's shell, so they stay gitignored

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
SHELL = sys.argv[sys.argv.index("--shell") + 1] if "--shell" in sys.argv else P["layout"]["shell"]
OPT = P.get("shell_options", {}).get(SHELL, {})          # shell-specific sizes of OUR parts (committed)
P["frame"].update(OPT.get("frame", {}))
LOCAL = ROOT / "params" / f"{SHELL}_frame.json"          # local extraction from the shell maker's files, gitignored
_AP = P["frame"]["axle_plate"]
AXLE = sys.argv[sys.argv.index("--axle") + 1] if "--axle" in sys.argv else _AP.get("mode", "plate" if _AP.get("enabled", True) else "printed")
if AXLE not in ("plate", "arm", "printed"):
    raise SystemExit(f"--axle {AXLE}: use plate, arm or printed")
_AP["enabled"] = AXLE == "plate"                        # the rest of the build reads 'enabled' for the aluminium plate
SHOWS_SHELL = SHELL != "baddley"                        # Pirz renders show his shell: they stay gitignored
_parts = ([SHELL] if SHELL != "baddley" else []) + ([f"axle_{AXLE}"] if AXLE != "plate" else [])
VARIANT = "/".join(_parts)
OUT = ROOT / "artifacts" / ("foot_drive" + "".join(f"_{x}" for x in _parts))
PRINT_DIR = ROOT / "print" / VARIANT if VARIANT else ROOT / "print"
STEP_DIR = ROOT / "step" / VARIANT if VARIANT else ROOT / "step"
IMG_DIR = OUT / "img" if SHOWS_SHELL else ROOT / "docs" / "img" / (f"axle_{AXLE}" if AXLE != "plate" else "")
FAST = "--fast" in sys.argv


def shell_profile():
    prof = P["shell_profiles"].get(SHELL, {})
    if "end_wall_x0" in prof:
        return prof
    if LOCAL.exists():
        data = json.loads(LOCAL.read_text())
        if "profile" in data:
            return data["profile"]
    raise SystemExit(f"No {SHELL} shell profile: run tools/extract_{SHELL}.py on your own copy of the shell files first "
                     f"(it writes params/{SHELL}_frame.json, which stays out of git).")


# ================================================================ shell envelope
class Shell:
    """Inside of an outer-foot shell in foot coords, shifted for the chosen floor clearance."""

    def __init__(self, prof, floor_clear, c):
        # profiles are stored at the floor clearance they were measured at (Baddley: shell bottom 15.4 above floor)
        self.s = s = floor_clear - prof.get("measured_floor_clear", 15.4)
        self.x0 = prof["end_wall_x0"] + prof["end_wall_slope"] * s
        self.k = prof["end_wall_slope"]
        self.top = prof["top_z"] + s
        lp = prof["leg_pins"]
        self.pins = (lp["x0"], lp["x1"], lp["z0"] + s, lp["z1"] + s)
        self.pins_y = (lp["y0"], lp["y1"])
        self.wall = [(z + s, y) for z, y in prof["outboard_wall"]]
        self.inboard = prof["inboard_edge_y"]
        self.screws = [dict(sc, z=sc["z"] + s) for sc in prof.get("shell_screws", [])]
        self.boss_r = prof.get("screw_boss_r", 7.0)
        self.bottom = floor_clear
        self.c = c
        self.trim = None
        if LOCAL.exists():
            hm = json.loads(LOCAL.read_text()).get("inboard_trim_heightmap")
            if hm:
                self.trim = (np.array(hm["x"]), np.array(hm["y"]), np.array(hm["z"]) + s)
        # optional shell features (Pirz): z-shifted copies, foot coords
        zs = lambda d, *keys: dict(d, **{k: d[k] + s for k in keys if d.get(k) is not None})  # noqa: E731
        self.apron = zs(prof["apron"], "z0", "z1") if "apron" in prof else None
        self.window = zs(prof["inboard_window"], "z0", "z1") if "inboard_window" in prof else None
        self.bolt = zs(prof["ankle_bolt"], "z") if "ankle_bolt" in prof else None
        self.bplate = zs(prof["bottom_plate"], "z0", "z1") if "bottom_plate" in prof else None
        self.bolts = [zs(b, "z") for b in prof.get("bottom_bolts", [])]
        self.traps = [zs(t, "z0", "z1") for t in prof.get("nut_traps", [])]
        self.braces = [dict(b, yz=[(y, z + s) for y, z in b["yz"]]) for b in prof.get("vertical_braces", [])]
        self.t_panel = prof.get("panel_t", 3.0)

    def half_len(self, z):
        v = self.x0 - self.k * np.asarray(z, dtype=float)
        if self.apron is not None:                  # below the shell bottom the apron's inner wall is vertical
            v = np.where(np.asarray(z) < self.apron["z1"], np.minimum(v, self.apron["half_len"]), v)
        return float(v) if np.ndim(v) == 0 else v

    def brace_clear(self, x, half_w, y0, y1, clear=1.0):
        """True when an x-band [x-half_w, x+half_w] spanning y0..y1 misses every vertical brace of the shell."""
        for b in self.braces:
            crosses = (y0 < b["y_inner"]) if b["side"] == "inboard" else (y1 > b["y_inner"])
            if crosses and abs(x - b["x"]) < half_w + b["t"] / 2 + clear:
                return False
        return True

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
    sh = Shell(shell_profile(), OPT.get("floor_clear", L["floor_clear"]), L["wall_clear"])
    r_d = H["tyre_od"] / 2
    r_clear = max(r_d, H["cover_d"] / 2) + F["wheel_clear"]       # what the outboard plate and braces must avoid
    dy = OPT.get("y_shift", 0.0)                                   # shell-specific nudge of the whole cartridge across

    # across-the-foot stack first (it does not depend on x)
    z_cov_top = r_d + H["cover_d"] / 2
    y_body1 = sh.wall_y(z_cov_top) - sh.c + dy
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
        if sh.window is not None:           # Pirz: axle nut, shaft end and cable leave through the inboard wall's window
            w = sh.window
            return (all(x - hw - 2.5 >= w["x0"] and x + hw + 2.5 <= w["x1"] for _, _, _, hw in stubs)
                    and r_d + H["cable_bend_len"] + 4.5 <= w["z1"] - 2)
        if sh.trim is None:
            return True
        return all(sh.trim_top(x - hw - 2.5, x + hw + 2.5, y0, min(y1, sh.inboard)) < r_d - hw - 2
                   for _, y0, y1, hw in stubs)

    def drive_ok(x):
        if not sh.circle_ok(x, r_d, r_d) or not trim_ok(x):
            return False
        # shell vertical braces (Pirz): the hub covers and the axle boss / plate must pass beside them
        if not (sh.brace_clear(x, H["cover_d"] / 2, y_body0, y_body1)
                and sh.brace_clear(x, max(F["boss_r"], AP["w"] / 2), y_shaft_end - 21, y_pi)):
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

    zt_plate = min(F["plate_top_z"], sh.top - sh.c - 1)
    y_po1 = sh.wall_y(zt_plate) - sh.c + dy                     # outboard plate outer face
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

    def y_overlap(a0, a1, b0, b1):
        return a1 > b0 and a0 < b1

    # ---- shell-specific mounting (Pirz): ankle bolt through both plates, bolt tabs under the shell's bottom plate,
    # tracks for the shell's vertical braces, corner notches around its nut traps. All sizes are ours (OPT).
    PZ = OPT.get("pirz_mount", {})
    tabs = {"in": [], "out": []}
    for b in sh.bolts:
        side = "in" if b["y"] < (y_pi0 + S["y_po1"]) / 2 else "out"
        tz1 = b["z"] - PZ.get("tab_gap", 0.3)
        tabs[side].append(dict(x=b["x"], y=b["y"], z0=tz1 - PZ.get("tab_t", 6.0), z1=tz1, d=b["d"]))
    tab_r = PZ.get("tab_r", 9.0)
    notches = []
    for t in sh.traps:
        sgn = 1 if t["x"] > 0 else -1
        xa = t["x"] - sgn * (t["a"] / 2 + PZ.get("notch_margin", 2.0))
        notches.append(dict(x0=min(xa, sgn * 400), x1=max(xa, sgn * 400), y0=t["y"] - t["a"] / 2 - 1,
                            y1=t["y"] + t["a"] / 2 + 1, z0=sh.bplate["z0"] - 0.5 if sh.bplate else t["z0"] - 6,
                            z1=1000.0))      # the trap comes down from above when the shell goes on: clear it all the way up
    tracks = []
    tc = PZ.get("track_clear", 0.6)
    for b in sh.braces:
        tracks.append(dict(x0=b["x"] - b["t"] / 2 - tc, x1=b["x"] + b["t"] / 2 + tc, side=b["side"],
                           y=b["y_inner"] + (tc if b["side"] == "inboard" else -tc)))
    ank = PZ.get("ankle", {})

    def pirz_plate(part, y0, y1, side):
        """Add the Pirz mounting features to one plate (y0..y1 = its faces)."""
        notes_ = []
        for t in tabs[side]:
            ya, yb = (min(t["y"] - tab_r, y0), y0 + 0.01) if side == "in" else (y1 - 0.01, max(t["y"] + tab_r, y1))
            tb = box(t["x"] - tab_r, t["x"] + tab_r, ya, yb, t["z0"], t["z1"])
            tb = tb.cut(cq.Workplane("XY", origin=(t["x"], t["y"], t["z0"] - 1)).circle(PZ.get("bolt_clear_d", 6.8) / 2)
                        .extrude(t["z1"] - t["z0"] + 2))
            part = part.union(tb.intersect(xz_prism(outline, ya - 1, yb + 1)))
        for n in notches:
            if y_overlap(y0, y1, n["y0"], n["y1"]):
                part = part.cut(box(n["x0"], n["x1"], y0 - 30, y1 + 30, n["z0"], n["z1"]))
        for tr in tracks:
            if tr["side"] == "inboard" and side == "in" and tr["y"] > y0:
                part = part.cut(box(tr["x0"], tr["x1"], y0 - 30, tr["y"], zb - 1, zt + 1))
                notes_.append(f"inboard plate: {tr['y'] - y0:.1f} mm deep track for the shell brace at x={(tr['x0'] + tr['x1']) / 2:.1f}")
            if tr["side"] == "outboard" and side == "out" and tr["y"] < y1:
                part = part.cut(box(tr["x0"], tr["x1"], tr["y"], y1 + 30, zb - 1, zt + 1))
                notes_.append(f"outboard plate: {y1 - tr['y']:.1f} mm deep track for the shell brace at x={(tr['x0'] + tr['x1']) / 2:.1f}")
        if sh.bolt is not None:
            bx, bz = sh.bolt["x"], sh.bolt["z"]
            part = part.cut(y_cyl(bx, bz, ank.get("shoulder_hole_d", 9.9) / 2, y0 - 30, y1 + 30))
            if side == "out" and ank.get("nut_w"):
                # square-nut pocket in the OUTER face: the nut clamps against the pocket floor, and the plate keeps
                # one flat face (its tabs stand on the outer face, so nothing may stick out of the inner one)
                w = ank["nut_w"]
                part = part.cut(box(bx - w / 2, bx + w / 2, y1 - ank.get("nut_t", 7.0), y1 + 1, bz - w / 2, bz + w / 2))
        return part, notes_

    def pirz_keep():
        k = [(t["x"], (t["z0"] + t["z1"]) / 2, tab_r + 6) for s_ in tabs.values() for t in s_]
        if sh.bolt is not None:
            k.append((sh.bolt["x"], sh.bolt["z"], ank.get("boss_r", 13.0) + 5))
        cut = [tr for tr in tracks if (tr["side"] == "inboard" and tr["y"] > y_pi0)
               or (tr["side"] == "outboard" and tr["y"] < S["y_po1"])]          # only where a track is really cut
        k += [((tr["x0"] + tr["x1"]) / 2, z, 8) for tr in cut for z in np.arange(zb, zt, 15)]
        return k

    def cut_pins(part, y0, y1):
        # leg pins / ankle keep-out: cut only where the plate actually crosses them (Pirz's ankle sits between the plates)
        if y_overlap(y0, y1, *sh.pins_y):
            part = part.cut(box(px0 - 0.4, px1 + 0.4, y0 - 1, y1 + 1, pz0 - 0.4, pz1 + 0.4))
        return part

    # ---- inboard plate: carries the hub axle (dropout slot open downward), roller, pins, braces
    pin = xz_prism(outline, y_pi0, y_pi)
    pin = pin.union(y_cyl(xd, zd, F["boss_r"], y_boss0, y_pi0 + 0.01))
    # boss skirt down to the plate bottom so the slot sides stay stiff
    pin = pin.union(box(xd - F["boss_r"], xd + F["boss_r"], y_boss0, y_pi0 + 0.01, zb, zd))
    TA = F.get("torque_arm", {})
    arm_half = 0.0
    ang = TA.get("angle_by_shell", {}).get(SHELL, TA.get("angle", 0.0))    # degrees from vertical, + toward +x
    sa, ca = math.sin(math.radians(ang)), math.cos(math.radians(ang))

    def arm_rot(wp):
        return wp.rotate((xd, 0, zd), (xd, 1, zd), ang) if ang else wp

    def arm_xz(dx, r):
        return xd + dx * ca + r * sa, zd - dx * sa + r * ca
    if AXLE == "arm":
        # raised band from the boss up to the plate top: the arm lies in a channel in it, pointing up
        arm_half = TA["w"] / 2 + TA["keeper_dx"] + F["m5_insert_d"] / 2 + 3.0
        band_sol = arm_rot(box(xd - arm_half, xd + arm_half, y_boss0, y_pi0 + 0.01, zd, zd + TA["len"] + 6))
        pin = pin.union(band_sol)
    pin = pin.intersect(xz_prism(outline, y_boss0 - 1, y_pi + 1))
    slot_w = H["shaft_flats"] + 0.3
    pin = pin.cut(dropout(H["shaft_d"], H["shaft_flats"], xd, zd, zb - 1, y_boss0 - 1, y_pi + 1))
    if AXLE == "plate":
        for hx, hz in ap_holes:
            pin = pin.cut(y_cyl(hx, hz, F["m5_insert_d"] / 2, y_boss0 - 1, y_boss0 + F["m5_insert_depth"]))
    keepers = []
    if AXLE == "arm":
        c_ = TA["clear"]
        y_floor = y_boss0 + TA["t"]
        pocket = y_cyl(xd, zd, TA["head_r"] + c_, y_boss0 - 1, y_floor)
        pocket = pocket.union(arm_rot(box(xd - TA["w"] / 2 - c_, xd + TA["w"] / 2 + c_, y_boss0 - 1, y_floor, zd, zd + TA["len"] + 2)))
        pin = pin.cut(pocket)
        for sgn in (-1, 1):
            kx, kz = arm_xz(sgn * (TA["w"] / 2 + TA["keeper_dx"]), TA["keeper_r"])
            keepers.append((kx, kz))
            pin = pin.cut(y_cyl(kx, kz, F["m5_insert_d"] / 2, y_boss0 - 1, y_boss0 + F["m5_insert_depth"]))
    pin = cut_pins(pin, y_boss0, y_pi)
    pin = pin.cut(y_cyl(S["x_r"], S["z_r"], 4.2, y_boss0 - 1, y_pi + 1))
    for sx, sz in brace_screws:
        pin = pin.cut(y_cyl(sx, sz, 2.25, y_boss0 - 1, y_pi + 1))
    keep = [(xd, zd, F["boss_r"] + 4), (S["x_r"], S["z_r"], 14), ((px0 + px1) / 2, (pz0 + pz1) / 2, 20)]
    keep += [(sx, sz, 9) for sx, sz in brace_screws] + pirz_keep()
    keep_arm = [(x, z, 8) for x, z in ap_holes] if AXLE == "plate" else []      # inboard plate only
    if AXLE == "arm":
        keep_arm += [(*arm_xz(0, r), arm_half + 2) for r in np.arange(0, TA["len"] + 8, 8)]
    if F["lighten"]:
        pin = lighten(pin, outline, keep + keep_arm + [(xd, zb, F["boss_r"] + 4)], y_boss0, y_pi)
        # nothing in the slot skirt column
    pin, nn = pirz_plate(pin, y_pi0, y_pi, "in")
    if AXLE == "arm":
        # the shell's inboard braces (Pirz) come closer than the arm band's face: track them through the band too
        for tr in tracks:
            if tr["side"] == "inboard" and tr["y"] > y_boss0:
                tb = box(tr["x0"], tr["x1"], y_boss0 - 1, min(tr["y"], y_pi0), zb - 1, zt + 1).intersect(band_sol)
                try:
                    if tb.val().Volume() > 0.01:
                        pin = pin.cut(tb)
                        nn.append(f"inboard plate: arm band tracked for the shell brace at x={(tr['x0'] + tr['x1']) / 2:.1f}")
                except Exception:
                    pass
    notes += nn
    parts["plate_inboard"] = pin

    # ---- outboard plate: arch around the wheel; roller bolt, pins, shell-screw bosses
    pout = xz_prism(outline, S["y_po0"], S["y_po1"])
    pout = pout.cut(y_cyl(xd, zd, S["r_clear"], S["y_po0"] - 1, S["y_po1"] + 1))
    pout = pout.cut(box(xd - S["r_clear"], xd + S["r_clear"], S["y_po0"] - 1, S["y_po1"] + 1, zb - 1, zd))
    pout = cut_pins(pout, S["y_po0"], S["y_po1"])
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
    pout, nn = pirz_plate(pout, S["y_po0"], S["y_po1"], "out")
    notes += nn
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
    if AXLE == "arm":
        ya, yb = y_boss0, y_boss0 + TA["t"]
        arm = y_cyl(xd, zd, TA["head_r"], ya, yb).union(arm_rot(box(xd - TA["w"] / 2, xd + TA["w"] / 2, ya, yb, zd, zd + TA["len"])))
        arm = arm.cut(flats(H["shaft_d"], H["shaft_flats"], xd, zd, ya - 1, yb + 1, clear=0.15))
        refs["torque_arm"] = arm
    if sh.bolt is not None:
        y_w = sh.window["y"] if sh.window else sh.inboard
        refs["ankle_bolt"] = y_cyl(sh.bolt["x"], sh.bolt["z"], sh.bolt["d"] / 2, y_w - 12, S["y_po1"] + 2)
    for side, ts in tabs.items():
        for i, t in enumerate(ts):
            refs[f"shell_bolt_{side}{i}"] = (cq.Workplane("XY", origin=(t["x"], t["y"], t["z0"] - 4)).circle(t["d"] / 2)
                                             .extrude(t["z1"] - t["z0"] + 4 + 20))

    # ---- the shell's own inner parts (Pirz): for the interference check and the fit renders only, never exported
    shell_refs = {}
    for i, b in enumerate(sh.braces):
        zz = [z for _, z in b["yz"]]
        pts = [(b["y_inner"], min(zz))] + [tuple(p) for p in b["yz"]] + [(b["y_inner"], max(zz))]
        pts = [p for j, p in enumerate(pts) if j == 0 or math.dist(p, pts[j - 1]) > 0.05]
        shell_refs[f"shell_brace_{b['side']}_{i}"] = (cq.Workplane("YZ", origin=(b["x"] - b["t"] / 2, 0, 0))
                                                      .polyline(pts).close().extrude(b["t"]))
    for i, t in enumerate(sh.traps):
        a = t["a"]
        shell_refs[f"shell_nut_trap_{i}"] = box(t["x"] - a / 2, t["x"] + a / 2, t["y"] - a / 2, t["y"] + a / 2, t["z0"], t["z1"])

    rep = dict(S=S, braces=braces, notes=notes, outline=outline, zb=zb, zt=zt, y_pi0=y_pi0, y_boss0=y_boss0,
               y_nut0=y_nut1 - H["nut_h"], y_shaft_end=y_shaft_end, roller_y=(ry0, ry1), ap2d=ap2d, boss_t=boss_t,
               shell_refs=shell_refs, tabs=tabs, keepers=keepers, arm_half=arm_half, arm_angle=ang, brace_screws=brace_screws,
               arm_end=arm_xz(0, TA.get("len", 0)))
    return parts, refs, rep


# ================================================================ checks
def footprint_y(shapes, z0, x_step=2.0):
    """y extent per x station of everything above z0 (what a bottom plate coming down from above must clear)."""
    import trimesh
    rows = {}
    big = box(-500, 500, -500, 500, z0, 1000)
    for wp in shapes:
        bb = wp.val().BoundingBox()
        if bb.zmax <= z0:
            continue
        clip = wp.intersect(big)
        try:
            vs, tris = clip.val().tessellate(0.3, 0.3)
        except Exception:
            continue
        v = np.array([(p.x, p.y, p.z) for p in vs])
        if not len(v):
            continue
        m = trimesh.Trimesh(v, np.array(tris))
        # sample the triangle edges densely so long faces still mark every x station they span
        pts = m.sample(20000) if m.area > 0 else v
        pts = np.vstack([pts, v])
        for xi, yv in zip(np.round(pts[:, 0] / x_step).astype(int), pts[:, 1]):
            lo, hi = rows.get(xi, (1e9, -1e9))
            rows[xi] = (min(lo, yv), max(hi, yv))
    return {k * x_step: v for k, v in sorted(rows.items())}


def pirz_checks(parts, refs, rep, item):
    """Fit checks that only apply to shells with a bottom plate, window, ankle bolt and vertical braces (Pirz)."""
    S = rep["S"]
    sh = S["sh"]
    H, F = P["hub"], P["frame"]
    info = []
    if sh.window is not None:
        w = sh.window
        rc = H["nut_af"] / math.cos(math.radians(30)) / 2
        xd, zd = S["x_d"], S["z_d"]
        lo = xd - max(rc, F["boss_r"]) - w["x0"]
        hi = w["x1"] - (xd + max(rc, F["boss_r"]))
        item(min(lo, hi) >= 2.0, f"axle nut / boss / cable at x={xd:.1f} inside the inboard window x {w['x0']:.1f}..{w['x1']:.1f}: "
                                 f"{min(lo, hi):.1f} mm to its ends")
        ztop = zd + H["cable_bend_len"] + 4.5
        item(ztop <= w["z1"] - 2, f"cable riser top z={ztop:.1f} under the window top z={w['z1']:.1f}")
        item(zd - rc >= w["z0"], f"axle nut bottom z={zd - rc:.1f} above the window bottom (shell bottom) z={w['z0']:.1f}")
    if sh.bolt is not None:
        bz, br = sh.bolt["z"], P.get("shell_options", {}).get(SHELL, {}).get("pirz_mount", {}).get("ankle", {}).get("shoulder_hole_d", 9.9) / 2
        above = rep["zt"] - (bz + br)
        item(above >= 5.0, f"ankle bolt hole (z={bz:.1f}) has {above:.1f} mm of plate above it (plate top {rep['zt']:.1f})")
        hl = sh.half_len(bz) - (sh.c + 1)
        item(abs(sh.bolt["x"]) + br + 5 <= hl, f"ankle bolt hole inside the plate outline at x={sh.bolt['x']:.1f}")
    for side, ts in rep.get("tabs", {}).items():
        pl = parts["plate_inboard" if side == "in" else "plate_outboard"]
        for t in ts:
            probe = box(t["x"] - 3, t["x"] + 3, t["y"] - 8, t["y"] + 8, t["z0"] + 1, t["z1"] - 1)
            v = pl.intersect(probe).val().Volume()
            item(v > 100, f"shell bolt tab ({t['x']:.1f}, {t['y']:.1f}) under the bottom plate at z={t['z1']:.1f}: "
                          f"{'present' if v > 100 else 'MISSING'}")
            item(t["z0"] - 5 > 0, f"bolt head under tab ({t['x']:.1f}) at z~{t['z0'] - 5:.1f} above the floor")
    if sh.apron is not None:
        a = sh.apron
        below = [wp for n, wp in parts.items()]
        worst = -1e9
        for wp in below:
            clip = wp.intersect(box(-500, 500, -500, 500, -10, a["z1"] - 0.01))
            try:
                bb = clip.val().BoundingBox()
            except Exception:
                continue
            if bb.xlen <= 0:
                continue
            worst = max(worst, max(abs(bb.xmin), abs(bb.xmax)) - a["half_len"], a["y0"] - bb.ymin, bb.ymax - a["y1"])
        item(worst <= -1.0, f"parts below the shell bottom stay inside the apron (worst {worst:.1f} mm from its inner wall)")
    if sh.bplate is not None:
        bp = sh.bplate
        shapes = [wp for n, wp in {**parts, **refs}.items() if n not in ("leg_pins", "ankle_bolt") and not n.startswith("shell_bolt")]
        fp = footprint_y(shapes, bp["z0"])
        o0, o1 = bp["opening_y"]
        need_in = {x: v[0] for x, v in fp.items() if v[0] < o0 + 1.0}
        need_out = {x: v[1] for x, v in fp.items() if v[1] > o1 - 1.0}

        def ranges(d):
            xs = sorted(d)
            out, cur = [], None
            for x in xs:
                if cur and x - cur[1] <= 2.5:
                    cur[1] = x
                    cur[2] = min(cur[2], d[x]) if d is need_in else max(cur[2], d[x])
                else:
                    if cur:
                        out.append(cur)
                    cur = [x, x, d[x]]
            if cur:
                out.append(cur)
            return out

        cut_in = ranges(need_in)
        cut_out = ranges(need_out)
        rep["bottom_plate_cut"] = dict(opening=[o0, o1], inboard=cut_in, outboard=cut_out, footprint=fp)
        for x0, x1, y in cut_in:
            info.append(f"INFO bottom plate: widen the drive opening INBOARD to y={y - 1.5:.1f} (was {o0:.1f}, "
                        f"{o0 - y + 1.5:.1f} mm) for x {x0 - 2:.0f}..{x1 + 2:.0f}")
        for x0, x1, y in cut_out:
            info.append(f"INFO bottom plate: widen the drive opening OUTBOARD to y={y + 1.5:.1f} (was {o1:.1f}, "
                        f"{y + 1.5 - o1:.1f} mm) for x {x0 - 2:.0f}..{x1 + 2:.0f}")
        # what is left of the plate where it is trimmed, and the nut traps must still sit on plate material
        for x0, x1, y in cut_in:
            item(y - 1.5 - bp["y0"] >= 15, f"bottom plate keeps {y - 1.5 - bp['y0']:.1f} mm of rim inboard at x {x0:.0f}..{x1:.0f}")
        for x0, x1, y in cut_out:
            item(bp["y1"] - (y + 1.5) >= 15, f"bottom plate keeps {bp['y1'] - (y + 1.5):.1f} mm of rim outboard at x {x0:.0f}..{x1:.0f}")
        for t in sh.traps:
            a = t["a"]
            hit = [x for x, (lo, hi) in fp.items() if abs(x - t["x"]) <= a / 2 + 1 and lo - 1 < t["y"] + a / 2 and hi + 1 > t["y"] - a / 2]
            item(not hit, f"nut trap ({t['x']:.1f}, {t['y']:.1f}) clear of the cartridge footprint when the shell goes on")
    for b in sh.braces:
        plate_face = rep["y_pi0"] if b["side"] == "inboard" else S["y_po1"]
        gap = plate_face - b["y_inner"] if b["side"] == "inboard" else b["y_inner"] - plate_face
        info.append(f"INFO {b['side']} shell brace at x={b['x']:.1f}: inner edge y={b['y_inner']:.1f}, "
                    f"{'gap' if gap >= 0 else 'track'} {abs(gap):.1f} mm to the {b['side']} plate face")
    return info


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
    px0, px1, pz0, pz1 = sh.pins
    if sh.window is not None:
        item(2 * S["r_d"] + sh.c <= pz0 or abs(S["x_d"]) - S["r_d"] >= px1,
             f"wheel top z={2 * S['r_d']:.1f} {pz0 - 2 * S['r_d']:.1f} mm under the ankle channel floor z={pz0:.1f}")
    for s in sh.screws:
        d = math.hypot(S["x_d"] - s["x"], S["z_d"] - s["z"])
        item(d >= S["r_clear"] + sh.boss_r, f"shell screw boss ({s['x']}, {s['z']}) {d - S['r_clear'] - sh.boss_r:.1f} mm clear of wheel")
    if AXLE == "arm":
        TA = F["torque_arm"]
        floor = rep["boss_t"] - TA["t"]
        item(floor >= 5.0, f"torque arm pocket {TA['t']} mm deep leaves {floor:.1f} mm of plate under the arm (need >= 5)")
        from shapely.geometry import Point, Polygon
        inner = Polygon(rep["outline"]).buffer(-1.0)
        for kx, kz in rep["keepers"]:
            item(inner.contains(Point(kx, kz).buffer(F["m5_insert_d"] / 2 + 3)),
                 f"arm keeper insert ({kx:.1f}, {kz:.1f}) has >= 3 mm of plate around it")
        # nothing standing proud of the inboard face may sit under the arm: brace screw heads, the roller bolt head,
        # the leg pins, the ankle bolt
        from shapely import affinity
        from shapely.geometry import box as sbox
        xd_, zd_ = S["x_d"], S["z_d"]
        band = sbox(xd_ - TA["w"] / 2 - 1, zd_, xd_ + TA["w"] / 2 + 1, zd_ + TA["len"])
        band = affinity.rotate(band, -rep["arm_angle"], origin=(xd_, zd_))
        px0, px1, pz0, pz1 = sh.pins
        obst = [(f"brace screw head ({x:.1f}, {z:.1f})", Point(x, z).buffer(4.5)) for x, z in rep["brace_screws"]]
        obst.append(("roller bolt head", Point(S["x_r"], S["z_r"]).buffer(8.0)))
        if sh.pins_y[0] < rep["y_boss0"] + TA["t"] and sh.pins_y[1] > rep["y_boss0"]:      # pins cross the arm's layer
            obst.append(("leg pins", sbox(px0 - 1, pz0 - 1, px1 + 1, pz1 + 1)))
        for b in sh.braces:                       # the shell's own inboard braces reach into the arm's layer (Pirz)
            if b["side"] == "inboard" and b["y_inner"] > rep["y_boss0"]:
                obst.append((f"shell brace x={b['x']:.1f}", sbox(b["x"] - b["t"] / 2 - 1, -100, b["x"] + b["t"] / 2 + 1, 400)))
        if sh.bolt is not None:
            obst.append(("ankle bolt", Point(sh.bolt["x"], sh.bolt["z"]).buffer(sh.bolt["d"] / 2 + 6.0)))
        hits = [n for n, o in obst if band.intersects(o) or any(Point(k).buffer(10.5).intersects(o) for k in rep["keepers"])]
        item(not hits, f"torque arm ({TA['len']:.0f} mm at {rep['arm_angle']:.0f} deg) and its keeper washers clear of "
                       f"screw heads, roller bolt and pins{': HITS ' + ', '.join(hits) if hits else ''}")
        ex, ez = rep["arm_end"]
        item(inner.contains(Point(ex, ez)), f"arm end ({ex:.1f}, {ez:.1f}) inside the plate outline")
        zk = rep["keepers"][0][1]
        item(TA["len"] >= TA["keeper_r"] + 8, f"arm {TA['len']} mm long reaches past the keeper washers at {TA['keeper_r']} mm")
        lines.append(f"INFO torque arm: channel {TA['w'] + 2 * TA['clear']:.1f} wide x {TA['t']} deep, {abs(rep['arm_angle']):.0f} deg {'from vertical toward ' + ('+x' if rep['arm_angle'] > 0 else '-x') if rep['arm_angle'] else 'vertical'}; "
                     f"head pocket R{TA['head_r'] + TA['clear']:.1f}; keepers M5 at {', '.join(f'({k[0]:.1f}, {k[1]:.1f})' for k in rep['keepers'])}; "
                     f"arm load at the keeper {P['hub']['peak_torque_Nm'] / (TA['keeper_r'] / 1000):.0f} N at peak torque")
    if AXLE == "printed":
        lines.append(f"INFO printed axle anchor: {rep['boss_t']:.0f} mm boss takes the shaft flats; no metal plate")
    lines += pirz_checks(parts, refs, rep, item)
    allp = {**parts, **refs}
    names = list(allp)
    clashes = 0
    allowed = {frozenset(p) for p in [("leg_pins", "plate_inboard"),
                                      ("leg_pins", "plate_outboard"), ("axle_nut", "hub_motor"),
                                      ("cable_exit", "hub_motor"), ("ankle_bolt", "plate_inboard"),
                                      ("ankle_bolt", "plate_outboard"), ("ankle_bolt", "leg_pins"),
                                      ("torque_arm", "hub_motor")]}
    allowed |= {frozenset((n, p)) for n in refs if n.startswith("shell_bolt_") for p in ("plate_inboard", "plate_outboard")}
    shell_refs = rep.get("shell_refs", {})
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    pairs += [(a, b) for a in shell_refs for b in names if not b.startswith("shell_bolt_") and b != "leg_pins"]
    allp = {**allp, **shell_refs}
    for a, b in pairs:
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
    for d in (STEP_DIR, PRINT_DIR / "R", PRINT_DIR / "L", ROOT / "cut", IMG_DIR, OUT):
        d.mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name="foot_drive_R")
    cols = {"plate": (0.86, 0.86, 0.9), "brace": (0.55, 0.6, 0.72), "spacer": (0.55, 0.6, 0.72), "hub": (0.18, 0.18, 0.2),
            "roller": (0.2, 0.35, 0.8), "leg": (0.95, 0.55, 0.1), "nut": (0.7, 0.7, 0.72), "cable": (0.1, 0.1, 0.1),
            "alu": (0.75, 0.78, 0.8)}
    for name, wp in {**parts, **refs}.items():
        col = next((c for k, c in cols.items() if k in name), (0.7, 0.7, 0.7))
        asm.add(wp, name=name, color=cq.Color(*col))
    # a shell variant's assembly carries the shell's keep-outs (its geometry): keep it out of git
    asm.export(str((OUT if SHOWS_SHELL else STEP_DIR) / "foot_drive_R_assembly.step"))
    rep["same_as_base"], rep["differs"] = [], []
    for name, wp in parts.items():
        tmp = OUT / f"{name}.stl"
        cq.exporters.export(wp, str(tmp), tolerance=0.02, angularTolerance=0.1)
        m = trimesh.load(tmp)
        if VARIANT:
            # a part identical to the base (Baddley) build is not duplicated: the same print fits both shells
            # compare with the shell's own build first (Pirz), then with the Baddley build
            base = ROOT / "print" / SHELL / "R" / f"{name}_R.stl"
            if SHELL == "baddley" or AXLE == "plate" or not base.exists():
                base = ROOT / "print" / "R" / f"{name}_R.stl"
            same = False
            if base.exists():
                mb = trimesh.load(base)
                same = (abs(mb.volume - m.volume) < 0.002 * m.volume
                        and np.allclose(sorted(mb.extents), sorted(m.extents), atol=0.2))
            rep["same_as_base" if same else "differs"].append(name)
        if not VARIANT or name in rep["differs"]:
            cq.exporters.export(wp, str(STEP_DIR / f"{name}.step"))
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
            if not VARIANT or name in rep["differs"]:
                mm.export(PRINT_DIR / side / f"{name}_{side}.stl")
            else:
                mm.export(OUT / f"{name}_{side}.stl")            # same as the base part: compared, not committed
        tmp.unlink()
    fit_test(parts, refs, rep)
    if AXLE == "plate":
        cut_dir = OUT if VARIANT else ROOT / "cut"
        cq.exporters.exportDXF(rep["ap2d"].faces("<Z"), str(cut_dir / "axle_plate.dxf"))
        drill_template(rep, cut_dir / "axle_plate_template.pdf")


def fit_test(parts, refs, rep):
    """Test-fit kit, printable before the motor arrives (print/fit_test/):
    hub_dummy.stl          the motor's outside shape with its shaft and flats (shaft up): fits the slot, the plates,
                           the shell and the torque arm exactly where the real motor goes
    axle_coupon_<v>_R.stl  just the axle area of this build's inboard plate: a 1-2 h print to check the slot, the
                           torque arm channel or the axle plate holes before printing the whole plate"""
    import trimesh
    d = ROOT / "print" / "fit_test"
    d.mkdir(parents=True, exist_ok=True)
    S, F, H = rep["S"], P["frame"], P["hub"]
    xd, zd = S["x_d"], S["z_d"]

    def to_bed(wp, path, up_y):
        tmp = OUT / "_fit_tmp.stl"
        cq.exporters.export(wp, str(tmp), tolerance=0.02, angularTolerance=0.1)
        m = trimesh.load(tmp)
        m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2 * up_y, [1, 0, 0]))
        m.apply_translation(-m.bounds[0])
        m.export(path)
        tmp.unlink()

    if not VARIANT:
        to_bed(refs["hub_motor"], d / "hub_dummy.stl", -1)        # -y (shaft) becomes +z: stands on its outboard cover
    tag = (SHELL + "_" + AXLE)
    win = box(xd - 45, xd + 45, -500, 500, rep["zb"] - 1, zd + 42)
    if AXLE == "arm":
        TA = F["torque_arm"]
        win = win.union(box(xd - rep["arm_half"] - 1, xd + rep["arm_half"] + 1, -500, 500, zd, zd + TA["keeper_r"] + 16)
                        .rotate((xd, 0, zd), (xd, 1, zd), rep["arm_angle"]))
    to_bed(parts["plate_inboard"].intersect(win), d / f"axle_coupon_{tag}_R.stl", -1)   # face up, as the plate prints


def drill_template(rep, out):
    """1:1 printable template for making the axle plate by hand from flat bar (US letter, print at 100 %)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
    H, F = P["hub"], P["frame"]
    AP = F["axle_plate"]
    zb_rel = rep["zb"] - rep["S"]["z_d"]                  # plate bottom below the axle centre (negative)
    w, top = AP["w"], AP["above"]
    slot_w = H["shaft_flats"] + 0.3
    pw, ph = 215.9, 279.4
    fig = plt.figure(figsize=(pw / 25.4, ph / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, pw)
    ax.set_ylim(0, ph)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(15, 262, "R2-D2 foot drive: axle plate drilling template (2 per droid, both the same)", fontsize=12, weight="bold")
    ax.text(15, 255, "Print at 100 % / 'Actual size' (no 'fit to page'). Check the 50 mm bar with a ruler before you drill.",
            fontsize=8.5)
    ax.add_patch(Rectangle((15, 244), 50, 3, fc="k"))
    ax.text(68, 244.5, "50 mm", fontsize=8)
    ax.add_patch(Rectangle((100, 244), 25.4 * 2, 3, fc="none", ec="k"))
    ax.text(153, 244.5, "2 in", fontsize=8)
    for i, cx in enumerate((60, 150)):
        cz = 150                                          # axle centre on the page
        ax.add_patch(FancyBboxPatch((cx - w / 2 + 4, cz + zb_rel + 4), w - 8, top - zb_rel - 8,
                                    boxstyle="round,pad=4", fc="none", ec="k", lw=0.8))
        ax.add_patch(Rectangle((cx - slot_w / 2, cz + zb_rel), slot_w, -zb_rel, fc="0.85", ec="k", lw=0.6))
        ax.add_patch(Circle((cx, cz), H["shaft_d"] / 2 + 0.15, fc="0.85", ec="k", lw=0.6))
        for dx, dz in AP["holes"]:
            ax.add_patch(Circle((cx + dx, cz + dz), 2.75, fc="none", ec="k", lw=0.6))
            ax.plot([cx + dx - 4, cx + dx + 4], [cz + dz] * 2, "k-", lw=0.3)
            ax.plot([cx + dx] * 2, [cz + dz - 4, cz + dz + 4], "k-", lw=0.3)
        ax.plot([cx - 9, cx + 9], [cz, cz], "k-", lw=0.3)
        ax.plot([cx, cx], [cz - 9, cz + 9], "k-", lw=0.3)
        ax.text(cx, cz + top + 3, f"plate {i + 1}: {w:.0f} x {top - zb_rel:.1f} mm", ha="center", fontsize=8)
    steps = [
        f"Stock: {AP['t']} mm (3/16 in) 6061 aluminium flat bar, 2-1/4 in (57 mm) wide or wider; or 1/8 in (3.2 mm) mild steel.",
        f"1. Cut two pieces {top - zb_rel:.1f} mm long. Glue a template on each (glue stick or spray mount).",
        "2. Centre-punch the crosses. Drill the four M5 holes 5.5 mm (7/32 in), and the axle centre 6 mm first, then 14 mm",
        "   (9/16 in), or a step drill. Clamp the plate; a drill press is best.",
        f"3. Saw the slot: two straight hacksaw cuts from the bottom edge to the axle hole, {slot_w:.1f} mm apart (the grey strip).",
        "   File the sides flat and parallel until the shaft's flats slide in snug (10 mm across the flats).",
        "4. Round the corners (4 mm), deburr every edge, and check the plate on the motor shaft before fitting.",
    ]
    for j, t in enumerate(steps):
        ax.text(15, 70 - j * 7, t, fontsize=8.2)
    fig.savefig(out)
    plt.close(fig)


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
    ax.plot(-sh.half_len(zz), zz, "k-", lw=2, label="shell inside (" + {"baddley": "Baddley MK3", "pirz": "Pirz"}.get(SHELL, SHELL) + ")")
    if sh.bplate is not None:
        bp = sh.bplate
        ax.add_patch(Rectangle((bp["x0"], bp["z0"]), bp["x1"] - bp["x0"], bp["z1"] - bp["z0"], fc="none", ec="k", hatch="///", lw=0.8, label="shell bottom plate"))
        for b in sh.braces[:2]:
            zz_ = [z for _, z in b["yz"]]
            ax.add_patch(Rectangle((b["x"] - b["t"] / 2, min(zz_)), b["t"], max(zz_) - min(zz_), fc="purple", alpha=0.5,
                                   label="shell vertical braces" if b is sh.braces[0] else None))
        for b in sh.braces[2:]:
            zz_ = [z for _, z in b["yz"]]
            ax.add_patch(Rectangle((b["x"] - b["t"] / 2, min(zz_)), b["t"], max(zz_) - min(zz_), fc="purple", alpha=0.5))
        a = sh.apron
        ax.plot([-a["half_len"], -a["half_len"], a["half_len"], a["half_len"]], [a["z1"], a["z0"], a["z0"], a["z1"]], "k:", lw=1, label="apron inside")
        w = sh.window
        ax.add_patch(Rectangle((w["x0"], w["z0"]), w["x1"] - w["x0"], w["z1"] - w["z0"], fc="none", ec="teal", ls="--", label="inboard wall window"))
    if sh.bolt is not None:
        ax.add_patch(Circle((sh.bolt["x"], sh.bolt["z"]), sh.bolt["d"] / 2, fc="red", label="ankle bolt"))
    for side, ts in rep.get("tabs", {}).items():
        for t in ts:
            ax.add_patch(Rectangle((t["x"] - 9, t["z0"]), 18, t["z1"] - t["z0"], fc="darkgreen", label="bolt tab" if t is rep["tabs"]["in"][0] else None))
    ax.plot([-sh.half_len(sh.top), sh.half_len(sh.top)], [sh.top] * 2, "k-", lw=2)
    ax.plot([-sh.half_len(sh.bottom), sh.half_len(sh.bottom)], [sh.bottom] * 2, "k--", lw=1)
    ax.axhline(0, color="saddlebrown", lw=2)
    ax.add_patch(MPoly(rep["outline"], closed=True, fc=(0.86, 0.86, 0.92), ec="gray", label="inboard plate"))
    ax.add_patch(Circle((S["x_d"], S["z_d"]), S["r_d"], fc=(0.18, 0.18, 0.2, 0.85), label=f"ZLTECH 5\" hub {H['tyre_od']:.0f}"))
    ax.add_patch(Circle((S["x_d"], S["z_d"]), S["r_clear"], fill=False, ec="gray", ls=":", label="outboard plate arch"))
    ax.add_patch(Circle((S["x_r"], S["z_r"]), S["r_r"], fc=(0.2, 0.35, 0.8, 0.85), label=f"roller {P['roller']['od']:.0f}"))
    px0, px1, pz0, pz1 = sh.pins
    ax.add_patch(Rectangle((px0, pz0), px1 - px0, pz1 - pz0, fc="orange", label="leg pins"))
    if AXLE == "arm":
        TA = F["torque_arm"]
        th = math.radians(rep["arm_angle"])
        ux, uz = math.sin(th), math.cos(th)                    # along the arm
        vx, vz = uz, -ux                                       # across it
        hw = TA["w"] / 2
        xd_, zd_ = S["x_d"], S["z_d"]
        pts = [(xd_ + s_ * hw * vx + r * ux, zd_ + s_ * hw * vz + r * uz) for s_, r in ((-1, 0), (1, 0), (1, TA["len"]), (-1, TA["len"]))]
        ax.add_patch(MPoly(pts, closed=True, fc=(0.45, 0.47, 0.5, 0.85), ec="k", label="torque arm (bought)"))
        ax.add_patch(Circle((xd_, zd_), TA["head_r"], fc=(0.45, 0.47, 0.5, 0.85), ec="k"))
        for i, (kx, kz) in enumerate(rep["keepers"]):
            ax.add_patch(Circle((kx, kz), 10, fc="none", ec="crimson", lw=1.5, label="M5 + 20 mm fender washer" if i == 0 else None))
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
    if sh.bplate is not None:
        bp = sh.bplate
        ax.add_patch(Rectangle((bp["y0"], bp["z0"]), bp["opening_y"][0] - bp["y0"], bp["z1"] - bp["z0"], fc="none", ec="k", hatch="///"))
        ax.add_patch(Rectangle((bp["opening_y"][1], bp["z0"]), bp["y1"] - bp["opening_y"][1], bp["z1"] - bp["z0"], fc="none", ec="k", hatch="///"))
        for b in sh.braces:
            ax.add_patch(MPoly([(b["y_inner"], b["yz"][0][1])] + [tuple(p) for p in b["yz"]] + [(b["y_inner"], b["yz"][-1][1])],
                               closed=True, fc="purple", alpha=0.25))
        ax.plot([sh.window["y"]] * 2, [sh.window["z1"], sh.top], "k-", lw=2)
        lp = sh.pins_y
        ax.add_patch(Rectangle((lp[0], sh.pins[2]), lp[1] - lp[0], sh.pins[3] - sh.pins[2], fc="orange", alpha=0.6, label="ankle channel"))
        if sh.bolt is not None:
            ax.plot([sh.window["y"] - 10, S["y_po1"] + 2], [sh.bolt["z"]] * 2, "r-", lw=3, label="ankle bolt")
        ax.set_xlim(-70, 140)
    ax.set_title("End view at the drive axle (outboard ->)")
    ax.legend(loc="upper left", fontsize=7.5)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    out = IMG_DIR / "views.png"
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
            "alu": (0.72, 0.75, 0.8), "arm": (0.45, 0.47, 0.5)}
    explode = {"plate_inboard": -70, "axle_plate_alu": -115, "torque_arm": -115, "axle_nut": -150, "cable_exit": -150, "plate_outboard": 95,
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
    img = IMG_DIR
    tag = (f" ({SHELL} variant)" if SHOWS_SHELL else "") + {"arm": ", torque arm", "printed": ", printed axle boss"}.get(AXLE, "")
    vtk_render(items, img / "iso_inboard.png", cam=(-420, -620, 380), focal=(0, 40, 80), title="Right foot cartridge, inboard side" + tag)
    vtk_render(items, img / "iso_outboard.png", cam=(420, 760, 360), focal=(0, 40, 80), title="Right foot cartridge, outboard side" + tag)
    vtk_render(items_x, img / "exploded.png", cam=(-560, -700, 420), focal=(0, 20, 80), title="Exploded (right foot)" + tag)
    if not SHOWS_SHELL:
        return
    # fit renders: the cartridge inside the shell (shell shown see-through, and cut open at the drive axle)
    shell = shell_render_solids(rep)
    s_items, s_cut = [], []
    xcut = rep["S"]["x_d"]
    for name, wp in shell.items():
        col = (0.55, 0.2, 0.6) if "brace" in name else ((0.9, 0.75, 0.2) if "trap" in name else (0.95, 0.95, 0.97))
        op = 0.85 if ("brace" in name or "trap" in name) else 0.28
        f = tmpdir / f"{name}.stl"
        cq.exporters.export(wp, str(f), tolerance=0.3, angularTolerance=0.3)
        s_items.append((f, col, op))
        fc = tmpdir / f"{name}_cut.stl"
        try:
            cut = wp.intersect(box(xcut, 500, -500, 500, -100, 500))
            if cut.val().Volume() > 1:
                cq.exporters.export(cut, str(fc), tolerance=0.3, angularTolerance=0.3)
                s_cut.append((fc, col, 1.0 if op > 0.5 else 0.9))
        except Exception:
            pass
    vtk_render(items + s_items, img / "fit_iso_outboard.png", cam=(520, 820, 520), focal=(0, 40, 90),
               title="Cartridge in the Pirz shell (shell see-through)")
    vtk_render(items + s_items, img / "fit_iso_inboard.png", cam=(-520, -760, 300), focal=(0, 40, 90),
               title="Cartridge in the Pirz shell, inboard side (window)")
    vtk_render(items + s_cut, img / "fit_section.png", cam=(-900, 40, 120), focal=(0, 40, 90),
               title=f"Section at the drive axle x={xcut:.0f}, looking forward")
    vtk_render(items + s_items, img / "fit_side.png", cam=(0, -1100, 100), focal=(0, 40, 90),
               title="Side view from inboard (shell see-through)")


def shell_render_solids(rep):
    """A simplified Pirz shell built from the local profile, for the fit renders only (never exported to git)."""
    S = rep["S"]
    sh = S["sh"]
    T = sh.t_panel
    z0 = sh.apron["z1"]
    top = sh.top
    yi = sh.inboard
    sec_in = [(yi, z0), (sh.wall_y(z0), z0), (sh.wall_y(top), top), (yi, top)]
    ko = (sh.wall_y(z0) - sh.wall_y(top)) / (top - z0)
    to = T * math.sqrt(1 + ko * ko)
    sec_out = [(yi - T, z0), (sh.wall_y(z0) + to, z0), (sh.wall_y(top + T) + to, top + T), (yi - T, top + T)]
    te = T * math.sqrt(1 + sh.k * sh.k)
    end_in = [(-sh.half_len(z0), z0), (sh.half_len(z0), z0), (sh.half_len(top), top), (-sh.half_len(top), top)]
    end_out = [(-sh.half_len(z0) - te, z0), (sh.half_len(z0) + te, z0), (sh.half_len(top + T) + te, top + T),
               (-sh.half_len(top + T) - te, top + T)]

    def vol(sec, end):
        a = cq.Workplane("YZ", origin=(-400, 0, 0)).polyline(sec).close().extrude(800)
        return a.intersect(xz_prism(end, -400, 400))

    shell = vol(sec_out, end_out).cut(vol(sec_in, end_in))
    y0, y1 = sh.pins_y
    shell = shell.cut(box(-400, 400, y0, y1, top - 1, top + T + 1))                       # ankle channel
    w = sh.window
    shell = shell.cut(box(w["x0"], w["x1"], yi - T - 1, yi + 1, z0 - 1, w["z1"]))         # inboard window
    if sh.bolt is not None:
        shell = shell.cut(y_cyl(sh.bolt["x"], sh.bolt["z"], sh.bolt.get("hole_in", 19.05) / 2, yi - T - 1, yi + 1))
    a = sh.apron
    apron = box(-a["half_len"] - a["wall"], a["half_len"] + a["wall"], a["y0"] - a["wall"], a["y1"] + a["wall"], a["z0"], a["z1"])
    apron = apron.cut(box(-a["half_len"], a["half_len"], a["y0"], a["y1"], a["z0"] - 1, a["z1"] + 1))
    bp = sh.bplate
    plate = box(bp["x0"], bp["x1"], bp["y0"], bp["y1"], bp["z0"], bp["z1"])
    plate = plate.cut(box(bp["x0"] + 4.8, bp["x1"] - 4.8, bp["opening_y"][0], bp["opening_y"][1], bp["z0"] - 1, bp["z1"] + 1))
    cut = rep.get("bottom_plate_cut", {})
    for xa, xb, yv in cut.get("inboard", []):
        plate = plate.cut(box(xa - 2, xb + 2, yv - 1.5, bp["opening_y"][0] + 1, bp["z0"] - 1, bp["z1"] + 1))
    for xa, xb, yv in cut.get("outboard", []):
        plate = plate.cut(box(xa - 2, xb + 2, bp["opening_y"][1] - 1, yv + 1.5, bp["z0"] - 1, bp["z1"] + 1))
    out = {"shell_panels": shell, "shell_apron": apron, "shell_bottom_plate": plate}
    out.update(rep.get("shell_refs", {}))
    return out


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
          f"Hub {P['hub']['model']}; shell {SHELL}; axle anchor {AXLE}; floor clearance {S['sh'].bottom} mm.", "",
          *([f"- Parts that differ from the {(SHELL + ' (plate)') if AXLE != 'plate' and SHELL != 'baddley' else 'Baddley'} build (written to print/{VARIANT}/, step/{VARIANT}/): "
             f"{', '.join(rep.get('differs', [])) or 'none'}",
             f"- Parts identical to the {(SHELL + ' (plate)') if AXLE != 'plate' and SHELL != 'baddley' else 'Baddley'} build (print those): {', '.join(rep.get('same_as_base', [])) or 'none'}"]
            if VARIANT else []),
          f"- Drive axle x={S['x_d']:.1f} z={S['z_d']:.1f}; roller axle x={S['x_r']:.1f} z={S['z_r']:.1f}",
          f"- Inboard plate y {rep['y_pi0']:.1f}..{S['y_pi']:.1f} (boss to {rep['y_boss0']:.1f}); outboard plate y "
          f"{S['y_po0']:.1f}..{S['y_po1']:.1f}; hub body y {S['y_body0']:.1f}..{S['y_body1']:.1f}",
          f"- Braces: {', '.join(rep['braces'])}", *[f"- NOTE {n}" for n in rep["notes"]], "", "## Checks", "",
          *[f"- {x}" for x in lines], "", "## Printed parts (per foot)", "",
          "| Part | Size (mm) | Volume |", "|---|---|---|",
          *[f"| {n} | {d[0]:.0f} x {d[1]:.0f} x {d[2]:.0f} | {v:.0f} cm3 |" for n, d, v in rows]]
    (OUT / "report.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "layout.json").write_text(json.dumps(
        {k: (v if not isinstance(v, (np.floating,)) else float(v)) for k, v in S.items() if k != "sh"}, default=float, indent=1))
    print("\n".join(md))
    print("\nRESULT:", "ALL CHECKS PASS" if ok else "CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
