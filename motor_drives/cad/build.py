"""R2-D2 outer foot hub-motor cartridge: parametric build from params/foot_drive.json.

    .venv\\Scripts\\python.exe cad\\build.py            # build, export, render, report
    .venv\\Scripts\\python.exe cad\\build.py --no-3d    # skip the slower 3D render

Outputs go to artifacts/foot_drive/ (gitignored): step/, stl/, preview_*.png, report.md.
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
OUT = ROOT / "artifacts" / "foot_drive"


# ---------------------------------------------------------------- shell envelope
class Shell:
    """Inside of an outer-foot shell in foot coords, shifted for the chosen floor clearance."""

    def __init__(self, prof, floor_clear, c):
        self.s = floor_clear - 15.4          # profiles were measured with the shell bottom at 15.4
        self.x0 = prof["end_wall_x0"] + prof["end_wall_slope"] * self.s
        self.k = prof["end_wall_slope"]
        self.top = prof["top_z"] + self.s
        lp = prof["leg_pins"]
        self.pins = (lp["x0"], lp["x1"], lp["z0"] + self.s, lp["z1"] + self.s)
        self.wall = [(z + self.s, y) for z, y in prof["outboard_wall"]]
        self.inboard = prof["inboard_edge_y"]
        self.bottom = floor_clear
        self.c = c

    def half_len(self, z):            # |x| of the inner end wall at height z
        return self.x0 - self.k * z

    def wall_y(self, z):              # outboard wall y at height z (linear inter/extrapolation)
        zs, ys = zip(*self.wall)
        if z <= zs[0]:
            i = 0
        elif z >= zs[-1]:
            i = len(zs) - 2
        else:
            i = max(j for j in range(len(zs) - 1) if zs[j] <= z)
        t = (z - zs[i]) / (zs[i + 1] - zs[i])
        return ys[i] + t * (ys[i + 1] - ys[i])

    def circle_ok(self, xc, zc, r, extra=0.0):
        c = self.c + extra
        th = np.linspace(0, 2 * np.pi, 720)
        x = xc + (r + c) * np.cos(th)
        z = zc + (r + c) * np.sin(th)
        if (z > self.top).any() or (np.abs(x) > self.half_len(z)).any():
            return False
        x0, x1, z0, z1 = self.pins
        return not ((x > x0) & (x < x1) & (z > z0) & (z < z1)).any()


# ---------------------------------------------------------------- layout solve
def solve():
    L, H, R, F = P["layout"], P["hub"], P["roller"], P["frame"]
    sh = Shell(P["shell_profiles"][L["shell"]], L["floor_clear"], L["wall_clear"])
    r_d = H["tyre_od"] / 2
    xs = [x for x in np.arange(-200, 200, 0.5) if sh.circle_ok(x, r_d, r_d)]
    if not xs:
        raise SystemExit(f"FIT FAIL: a {H['tyre_od']} mm drive wheel does not fit the {L['shell']} shell "
                         f"at floor clearance {L['floor_clear']} (max size: see report of a smaller run)")
    x_d = max(xs) if H["x"] == "auto" else float(H["x"])
    if x_d not in xs and not sh.circle_ok(x_d, r_d, r_d):
        raise SystemExit(f"FIT FAIL: drive wheel at x={x_d} hits the shell; allowed x {min(xs)}..{max(xs)}")
    r_r = R["od"] / 2
    z_r = r_r + R["lift"]
    lim = x_d - r_d - R["gap_to_drive"] - r_r
    xr = [x for x in np.arange(-200, 200, 0.5) if x <= lim and sh.circle_ok(x, z_r, r_r)]
    if not xr:
        raise SystemExit("FIT FAIL: no room for the rear roller behind the drive wheel")
    x_r = max(xr) if R["x"] == "auto" else float(R["x"])

    t = F["plate_t"]
    y_in0 = F["inner_y0"]
    y_in1 = y_in0 + t
    y_out1 = (sh.wall_y(F["plate_top_z"]) - sh.c) if F["outer_y1"] == "auto" else float(F["outer_y1"])
    y_out0 = y_out1 - t
    gap = y_out0 - y_in1
    hub_yc = (y_in1 + y_out0) / 2
    return dict(sh=sh, x_d=x_d, z_d=r_d, r_d=r_d, x_r=x_r, z_r=z_r, r_r=r_r, drive_x_range=(min(xs), max(xs)),
                y_in0=y_in0, y_in1=y_in1, y_out0=y_out0, y_out1=y_out1, gap=gap, hub_yc=hub_yc)


# ---------------------------------------------------------------- geometry helpers
def xz_solid(pts, y0, y1):
    """Prism from a closed (x, z) polygon, extruded across y0..y1."""
    wp = cq.Workplane("XZ", origin=(0, y1, 0))       # XZ plane normal is -Y
    return wp.polyline([(x, z) for x, z in pts]).close().extrude(y1 - y0)


def y_cyl(x, z, r, y0, y1):
    return cq.Workplane("XZ", origin=(x, y1, z)).circle(r).extrude(y1 - y0)


def y_box(x0, x1, z0, z1, y0, y1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0).translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def flats_profile(d, flats, x, z, y0, y1, clear=0.15):
    circ = y_cyl(x, z, d / 2 + clear, y0, y1)
    band = y_box(x - d, x + d, z - flats / 2 - clear, z + flats / 2 + clear, y0, y1)
    return circ.intersect(band)


def plate_outline(L):
    """Plate profile = shell inside (trapezoid) minus wall clearance, between plate_bottom_z and plate_top_z."""
    sh, F = L["sh"], P["frame"]
    c = sh.c + 1.0
    zb, zt = F["plate_bottom_z"], min(F["plate_top_z"], sh.top - c)
    hb, ht = sh.half_len(zb) - c / math.cos(math.atan(sh.k)), sh.half_len(zt) - c / math.cos(math.atan(sh.k))
    return [(-hb, zb), (hb, zb), (ht, zt), (-ht, zt)], (zb, zt)


# ---------------------------------------------------------------- build
def build():
    L = solve()
    H, R, F = P["hub"], P["roller"], P["frame"]
    sh = L["sh"]
    outline, (zb, zt) = plate_outline(L)
    parts, refs, notes = {}, {}, []

    # braces: blocks spanning the plate gap, placed where they clear both wheels by >= wheel clearance
    bt = F["brace_t"]
    brace_len = 24.0

    def brace_ok(xc, zc):
        x0, x1, z0, z1 = xc - brace_len / 2, xc + brace_len / 2, zc - bt / 2, zc + bt / 2
        if z0 < zb + 2 or z1 > zt - 2 or abs(x0) > sh.half_len(z0) - sh.c - 6 or abs(x1) > sh.half_len(z1) - sh.c - 6:
            return False
        px0, px1, pz0, pz1 = sh.pins
        if x1 > px0 - 4 and x0 < px1 + 4 and z1 > pz0 - 4 and z0 < pz1 + 4:
            return False
        for (cx, cz, r) in ((L["x_d"], L["z_d"], L["r_d"]), (L["x_r"], L["z_r"], L["r_r"])):
            nx, nz = min(max(cx, x0), x1), min(max(cz, z0), z1)
            if math.hypot(cx - nx, cz - nz) < r + 4:
                return False
        return True

    targets = {
        "brace_front_top": (L["x_d"], L["z_d"] + L["r_d"] + 4 + bt / 2),
        "brace_rear_top": (L["x_r"], L["z_r"] + L["r_r"] + 4 + bt / 2),
        "brace_mid_low": ((L["x_d"] - L["r_d"] + L["x_r"] + L["r_r"]) / 2, zb + 2 + bt / 2),
        "brace_rear_end": (L["x_r"] - L["r_r"] - 4 - brace_len / 2, L["z_r"]),
        "brace_top_mid": (L["sh"].pins[0] - 4 - brace_len / 2 - 2, zt - 2 - bt / 2),
    }
    braces = {}
    for name, (bx, bz) in targets.items():
        found = None
        for dz in [0, 2, 4, 6, 8, 10, -2, -4, 12, 16, 20]:
            for dx in [0, -4, 4, -8, 8, -12, 12, -16, 16]:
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
        b = y_box(bx - brace_len / 2, bx + brace_len / 2, bz - bt / 2, bz + bt / 2, L["y_in1"], L["y_out0"])
        for sx in (bx - brace_len / 4, bx + brace_len / 4):
            brace_screws.append((sx, bz))
            for y0, y1 in ((L["y_in1"], L["y_in1"] + F["insert_depth"]), (L["y_out0"] - F["insert_depth"], L["y_out0"])):
                b = b.cut(y_cyl(sx, bz, ins_r, y0, y1))
        parts[name] = b

    # plates
    def plate(y0, y1, inboard):
        p = xz_solid(outline, y0, y1)
        # leg-pin pass-through (Baddley pins, VERIFY on Pirz)
        px0, px1, pz0, pz1 = sh.pins
        p = p.cut(y_box(px0 - 0.4, px1 + 0.4, pz0 - 0.4, pz1 + 0.4, y0 - 1, y1 + 1))
        # roller bolt
        p = p.cut(y_cyl(L["x_r"], L["z_r"], 4.2, y0 - 1, y1 + 1))
        # brace screws
        for sx, sz in brace_screws:
            p = p.cut(y_cyl(sx, sz, 2.25, y0 - 1, y1 + 1))
        # hub axle
        if inboard or H["axle_sides"] == 2:
            p = p.cut(flats_profile(H["axle_d"], H["axle_flats"], L["x_d"], L["z_d"], y0 - 1, y1 + 1))
            for dx in (-1, 1):
                for dz in (-1, 1):
                    p = p.cut(y_cyl(L["x_d"] + dx * (H["axle_d"] / 2 + 9), L["z_d"] + dz * 9,
                                    H["clamp_screw_clear"] / 2, y0 - 1, y1 + 1))
        else:
            p = p.cut(y_cyl(L["x_d"], L["z_d"], H["axle_d"] / 2 + 6, y0 - 1, y1 + 1))   # cable / nut clearance
        if F["lighten"]:
            keep = [(L["x_d"], L["z_d"], H["axle_d"] / 2 + 22), (L["x_r"], L["z_r"], 14),
                    ((sh.pins[0] + sh.pins[1]) / 2, (sh.pins[2] + sh.pins[3]) / 2, 22)]
            keep += [(sx, sz, 9) for sx, sz in brace_screws]
            rr, pitch = 11.0, 30.0
            from shapely.geometry import Point, Polygon
            inner = Polygon(outline).buffer(-12)
            for gx in np.arange(-200, 200, pitch):
                for gz in np.arange(zb, zt, pitch * 0.866):
                    ox = gx + (pitch / 2 if int(round((gz - zb) / (pitch * 0.866))) % 2 else 0)
                    if not inner.contains(Point(ox, gz).buffer(rr)):
                        continue
                    if any(math.hypot(ox - kx, gz - kz) < kr + rr + 4 for kx, kz, kr in keep):
                        continue
                    p = p.cut(y_cyl(ox, gz, rr, y0 - 1, y1 + 1))
        return p

    parts["plate_inboard"] = plate(L["y_in0"], L["y_in1"], True)
    parts["plate_outboard"] = plate(L["y_out0"], L["y_out1"], False)

    # hub axle clamp (inboard face), flats pocket + cable notch, 4x clamp screws
    hub_face_y = L["hub_yc"] - H["hub_width"] / 2
    axle_end_y = hub_face_y - H["axle_len"]
    clamp_y0 = min(axle_end_y, L["y_in0"] - 6.0)
    cw = H["axle_d"] + 2 * 9 + 2 * 7
    clamp = y_box(L["x_d"] - cw / 2, L["x_d"] + cw / 2, L["z_d"] - 16, L["z_d"] + 16, clamp_y0, L["y_in0"])
    clamp = clamp.cut(flats_profile(H["axle_d"], H["axle_flats"], L["x_d"], L["z_d"], clamp_y0 - 1, L["y_in0"] + 1))
    clamp = clamp.cut(y_box(L["x_d"] - H["cable_notch"] / 2, L["x_d"] + H["cable_notch"] / 2, L["z_d"] - 16 - 1,
                            L["z_d"], clamp_y0 - 1, clamp_y0 + 4))
    for dx in (-1, 1):
        for dz in (-1, 1):
            clamp = clamp.cut(y_cyl(L["x_d"] + dx * (H["axle_d"] / 2 + 9), L["z_d"] + dz * 9,
                                    H["clamp_screw_clear"] / 2, clamp_y0 - 1, L["y_in0"] + 1))
    parts["hub_axle_clamp"] = clamp

    # roller spacers (M8 bolt), centred roller
    ry0, ry1 = L["hub_yc"] - R["width"] / 2, L["hub_yc"] + R["width"] / 2
    parts["roller_spacer_in"] = y_cyl(L["x_r"], L["z_r"], 7, L["y_in1"], ry0).cut(y_cyl(L["x_r"], L["z_r"], 4.2, L["y_in1"] - 1, ry0 + 1))
    parts["roller_spacer_out"] = y_cyl(L["x_r"], L["z_r"], 7, ry1, L["y_out0"]).cut(y_cyl(L["x_r"], L["z_r"], 4.2, ry1 - 1, L["y_out0"] + 1))

    # reference (bought) parts
    hy0, hy1 = L["hub_yc"] - H["hub_width"] / 2, L["hub_yc"] + H["hub_width"] / 2
    refs["hub_motor"] = y_cyl(L["x_d"], L["z_d"], L["r_d"], hy0, hy1).union(
        flats_profile(H["axle_d"], H["axle_flats"], L["x_d"], L["z_d"], axle_end_y, hy0, clear=0))
    refs["roller_wheel"] = y_cyl(L["x_r"], L["z_r"], L["r_r"], ry0, ry1)
    px0, px1, pz0, pz1 = sh.pins
    lp = P["shell_profiles"][P["layout"]["shell"]]["leg_pins"]
    refs["leg_pins"] = y_box(px0, px1, pz0, pz1, lp["y0"], lp["y1"])

    rep = dict(L=L, braces=braces, notes=notes, outline=outline, zb=zb, zt=zt, clamp_y0=clamp_y0,
               axle_end_y=axle_end_y, hub=(hy0, hy1), roller=(ry0, ry1))
    return parts, refs, rep


# ---------------------------------------------------------------- checks, export, render
def check(parts, refs, rep):
    L, H, R = rep["L"], P["hub"], P["roller"]
    sh = L["sh"]
    lines, ok = [], True

    def item(cond, text):
        nonlocal ok
        ok &= bool(cond)
        lines.append(("PASS " if cond else "FAIL ") + text)

    wheel_c = P["frame"]["wheel_side_clear"]
    item(L["gap"] >= H["hub_width"] + 2 * wheel_c,
         f"hub width {H['hub_width']} in plate gap {L['gap']:.1f} (needs {wheel_c} each side)")
    item(L["gap"] >= R["width"] + 2, f"roller width {R['width']} in plate gap {L['gap']:.1f}")
    over = sh.inboard - rep["clamp_y0"]
    item(over <= 0, f"inboard clamp/axle end at y={rep['clamp_y0']:.1f}, shell inboard edge y={sh.inboard} "
                    f"({'inside' if over <= 0 else f'sticks out {over:.1f} mm'})")
    for z in (P["frame"]["plate_bottom_z"], 60, 100, rep["zt"]):
        item(L["y_out1"] <= sh.wall_y(z) - sh.c + 1e-6, f"outboard plate y={L['y_out1']:.1f} vs wall {sh.wall_y(z):.1f} at z={z}")
    item(sh.bottom <= 25.4, f"shell floor clearance {sh.bottom} mm (limit 25.4)")
    top = L["z_d"] + L["r_d"]
    item(top <= sh.top - sh.c, f"drive wheel top z={top:.1f} under shell inside top {sh.top:.1f}")
    # solid interference between printed parts and reference parts (bounding-box prefilter)
    allp = {**parts, **refs}
    names = list(allp)
    allowed = {frozenset(p) for p in [("hub_motor", "hub_axle_clamp"), ("hub_motor", "plate_inboard"),
                                      ("leg_pins", "plate_inboard"), ("leg_pins", "plate_outboard")]}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in allowed:
                continue
            ba, bb = allp[a].val().BoundingBox(), allp[b].val().BoundingBox()
            if ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin or ba.zmax < bb.zmin or bb.zmax < ba.zmin:
                continue
            v = allp[a].intersect(allp[b]).val().Volume()
            if v > 1.0:
                item(False, f"interference {a} x {b}: {v:.0f} mm3")
    lines.append(f"drive wheel allowed x range {L['drive_x_range'][0]:.1f}..{L['drive_x_range'][1]:.1f}")
    return ok, lines


def export(parts, refs):
    (OUT / "step").mkdir(parents=True, exist_ok=True)
    (OUT / "stl").mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name="foot_drive")
    colors = {"plate": (0.85, 0.85, 0.88), "brace": (0.55, 0.6, 0.7), "hub": (0.15, 0.15, 0.15),
              "roller": (0.2, 0.35, 0.8), "leg": (0.9, 0.5, 0.1), "clamp": (0.8, 0.2, 0.2)}
    for name, wp in {**parts, **refs}.items():
        col = next((c for k, c in colors.items() if k in name), (0.7, 0.7, 0.7))
        asm.add(wp, name=name, color=cq.Color(*col))
        if name in parts:
            cq.exporters.export(wp, str(OUT / "step" / f"{name}.step"))
            cq.exporters.export(wp, str(OUT / "stl" / f"{name}.stl"), tolerance=0.05, angularTolerance=0.1)
    asm.save(str(OUT / "step" / "foot_drive_assembly.step"))


def render(parts, refs, rep, do3d=True):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon as MPoly, Rectangle

    L, H = rep["L"], P["hub"]
    sh = L["sh"]
    fig, axs = plt.subplots(1, 2, figsize=(16, 6.5), gridspec_kw={"width_ratios": [2.2, 1]})
    ax = axs[0]
    zz = np.linspace(sh.bottom, sh.top, 50)
    ax.plot(sh.half_len(zz), zz, "k-", lw=2)
    ax.plot(-sh.half_len(zz), zz, "k-", lw=2, label="shell inside (Baddley)")
    ax.plot([-sh.half_len(sh.top), sh.half_len(sh.top)], [sh.top, sh.top], "k-", lw=2)
    ax.plot([-sh.half_len(sh.bottom), sh.half_len(sh.bottom)], [sh.bottom, sh.bottom], "k--", lw=1)
    ax.axhline(0, color="saddlebrown", lw=2)
    ax.add_patch(MPoly(rep["outline"], closed=True, fc=(0.85, 0.85, 0.9), ec="gray", label="side plates"))
    ax.add_patch(Circle((L["x_d"], L["z_d"]), L["r_d"], fc=(0.2, 0.2, 0.2, 0.8), label=f"hub motor {H['tyre_od']:.0f}"))
    ax.add_patch(Circle((L["x_d"], L["z_d"]), H["axle_d"] / 2, fc="silver"))
    ax.add_patch(Circle((L["x_r"], L["z_r"]), L["r_r"], fc=(0.2, 0.35, 0.8, 0.8), label=f"roller {P['roller']['od']:.0f}"))
    px0, px1, pz0, pz1 = sh.pins
    ax.add_patch(Rectangle((px0, pz0), px1 - px0, pz1 - pz0, fc="orange", label="leg pins"))
    for name, (bx, bz) in rep["braces"].items():
        ax.add_patch(Rectangle((bx - 12, bz - P["frame"]["brace_t"] / 2), 24, P["frame"]["brace_t"], fc=(0.55, 0.6, 0.7)))
    ax.set_aspect("equal")
    ax.set_xlim(-190, 190)
    ax.set_ylim(-8, 185)
    ax.set_title(f"Side view (from inboard). Drive x={L['x_d']:.1f}, roller x={L['x_r']:.1f}, floor clearance {sh.bottom}")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.3)

    ax = axs[1]   # end view (y-z) at the drive axle
    zs = np.linspace(sh.bottom, sh.top, 40)
    ax.plot([sh.wall_y(z) for z in zs], zs, "k-", lw=2, label="outboard wall")
    ax.axvline(sh.inboard, color="k", ls=":", label="shell inboard edge")
    ax.axhline(0, color="saddlebrown", lw=2)
    ax.add_patch(Rectangle((L["y_in0"], rep["zb"]), L["y_in1"] - L["y_in0"], rep["zt"] - rep["zb"], fc=(0.85, 0.85, 0.9), ec="gray"))
    ax.add_patch(Rectangle((L["y_out0"], rep["zb"]), L["y_out1"] - L["y_out0"], rep["zt"] - rep["zb"], fc=(0.85, 0.85, 0.9), ec="gray"))
    hy0, hy1 = rep["hub"]
    ax.add_patch(Rectangle((hy0, 0), hy1 - hy0, H["tyre_od"], fc=(0.2, 0.2, 0.2, 0.8)))
    ax.add_patch(Rectangle((rep["axle_end_y"], L["z_d"] - H["axle_flats"] / 2), hy0 - rep["axle_end_y"], H["axle_flats"], fc="silver"))
    ax.add_patch(Rectangle((rep["clamp_y0"], L["z_d"] - 16), L["y_in0"] - rep["clamp_y0"], 32, fc=(0.8, 0.2, 0.2)))
    ax.set_aspect("equal")
    ax.set_xlim(-30, 120)
    ax.set_ylim(-8, 185)
    ax.set_title("End view at drive axle (y outboard ->)")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "preview_views.png", dpi=110)
    plt.close(fig)

    if not do3d:
        return
    import trimesh
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(11, 8))
    ax = fig.add_subplot(111, projection="3d")
    cols = {"plate": "#d8d8e6", "brace": "#8c99b3", "hub": "#333333", "roller": "#3a5ccc", "leg": "#f0a040", "clamp": "#cc3333"}
    for name, wp in {**parts, **refs}.items():
        f = OUT / "tmp_render.stl"
        cq.exporters.export(wp, str(f), tolerance=0.5, angularTolerance=0.5)
        m = trimesh.load(f)
        col = next((c for k, c in cols.items() if k in name), "#aaaaaa")
        pc = Poly3DCollection(m.vertices[m.faces], facecolor=col, edgecolor="none", alpha=0.95)
        shade = np.clip(0.55 + 0.45 * m.face_normals @ np.array([0.4, -0.6, 0.7]), 0.3, 1.0)
        base = np.array(matplotlib.colors.to_rgb(col))
        pc.set_facecolor(np.clip(base[None, :] * shade[:, None], 0, 1))
        ax.add_collection3d(pc)
    (OUT / "tmp_render.stl").unlink(missing_ok=True)
    ax.set_xlim(-170, 170)
    ax.set_ylim(-120, 220)
    ax.set_zlim(-40, 260)
    ax.set_box_aspect((1, 1, 0.9))
    ax.view_init(elev=22, azim=-60)
    ax.set_axis_off()
    ax.set_title("Hub-motor foot cartridge (iso, inboard side)")
    fig.tight_layout()
    fig.savefig(OUT / "preview_iso.png", dpi=110)
    plt.close(fig)


def bom(parts, rep):
    L, H, R = rep["L"], P["hub"], P["roller"]
    rows = []
    for name, wp in parts.items():
        bb = wp.val().BoundingBox()
        rows.append(f"| {name} | printed | {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} | {wp.val().Volume() / 1000:.0f} cm3 |")
    bolt = L["y_out1"] - L["y_in0"] + 12
    rows += [f"| hub motor | bought | {H['model']}, tyre {H['tyre_od']} | 1 |",
             f"| roller wheel | bought | {R['od']} x {R['width']} with 2x 608 | 1 |",
             f"| M8 bolt + nyloc | bought | >= {bolt:.0f} mm long | 1 |",
             f"| {H['clamp_screw']} cap screw + nyloc | bought | >= {7 + (L['y_in0'] - rep['clamp_y0']) + 8:.0f} mm | 4 |",
             f"| {P['frame']['brace_screw']} screw + heat-set insert | bought | 12 mm | {4 * len(rep['braces'])} |"]
    return rows


def main():
    parts, refs, rep = build()
    ok, lines = check(parts, refs, rep)
    export(parts, refs)
    render(parts, refs, rep, do3d="--no-3d" not in sys.argv)
    L = rep["L"]
    md = ["# Foot drive build report", "",
          f"Layout {P['layout']['type']}, shell {P['layout']['shell']}, floor clearance {L['sh'].bottom} mm.", "",
          f"- Drive wheel centre x={L['x_d']:.1f} z={L['z_d']:.1f}; roller centre x={L['x_r']:.1f} z={L['z_r']:.1f}",
          f"- Plates: inboard y {L['y_in0']:.1f}..{L['y_in1']:.1f}, outboard y {L['y_out0']:.1f}..{L['y_out1']:.1f}, gap {L['gap']:.1f}",
          f"- Braces: {', '.join(rep['braces'])}", *[f"- NOTE {n}" for n in rep["notes"]], "", "## Checks", "",
          *[f"- {l}" for l in lines], "", "## Parts", "", "| Part | Source | Size (mm) | Qty / volume |", "|---|---|---|---|",
          *bom(parts, rep)]
    (OUT / "report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print("\nRESULT:", "ALL CHECKS PASS" if ok else "CHECKS FAILED", "->", OUT)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
