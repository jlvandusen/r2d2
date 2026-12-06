"""Extract interface geometry from Frank Pirz's (Media Conversions) outer-foot shell into params/pirz_frame.json.

    .venv\\Scripts\\python.exe tools\\extract_pirz.py ["<path to mc.foot.drive.and.shell.zip or its unzipped folder>"]
                                                     [--wheel-od-in 5.0]

Frank Pirz's drawings are copyright Media-Conversions LLC and released for non-commercial use only. Nothing of his is
committed to this repo: this script reads your own local copy and writes params/pirz_frame.json, which is gitignored.

What it reads (all from the zip):
  mc.scooter.motor.outer.foot.drive.1.3.pdf   .220 parts: motor plates (axle and bolt-plate heights), the shell's
                                              bottom plate (drive opening, brace slots, corner nut-trap holes) and
                                              the inside / outside vertical braces
  mc.scooter.motor.outer.foot.drive.2.3.pdf   .125 parts: outboard side frame, straight (inboard) side panel, end panels
  mc.foot.shell.apron.stp                     the printed apron (bottom band) height and wall
The PDFs are AutoCAD plots at 1:1 (72 pt = 1 in); the vector paths are read directly (no PDF library needed).

Shell-local frame used while measuring (inches): xs along the foot (0 = middle), ys across from the shell's inboard
bottom edge (+ outboard), zs up from the shell bottom (bottom-plate underside = apron top).

Foot coordinates written to the JSON (mm, same convention as params/baddley_frame.json):
  x  along the foot, 0 = shell length centre (the Pirz shell is symmetric front/back)
  y  across, + outboard, 0 = inner face of the shell's inboard (straight side) wall
  z  up, 0 = floor = bottom of Pirz's own drive wheels (see "floor" below)

Floor: Pirz's drive hangs the shell on four bolt plates (.220) that sit in the X-shaped slots of his motor plates; the
shell's bottom plate rests on them. So the shell bottom sits (bolt-plate slot height + .110 - axle height) above his
wheel axles, and his wheels' radius below that. The wheel size is not in the drawings: his build pages show Colson
Performa wheels, taken here as 5.0 in (VERIFY; pass --wheel-od-in). Our cartridge sets its own floor clearance; this
only fixes the reference height the profile is stored at (measured_floor_clear = apron bottom above that floor).
"""
import json
import math
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Polygon, box as sbox
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SRC = Path(r"C:\Users\james\OneDrive\Documents\3D Printing\Robotics\R2\Frank_Pirz_CAD\mc.foot.drive.and.shell.zip")
IN = 25.4
PT = 72.0          # PDF points per inch (1:1 plots)
T_PANEL = 0.125    # shell panel stock (sheet 2 title: ".125 thick components")
T_BOLT_PLATE = 0.220


# ---------------------------------------------------------------- PDF vectors
def pdf_segments(path):
    """Line segments (in inches, PDF page frame) from an AutoCAD-plotted PDF: m/l/c/h/re path operators, cm transforms."""
    import zlib
    data = Path(path).read_bytes()
    segs = []
    for m in re.finditer(rb"stream\r?\n", data):
        s = m.end()
        e = data.find(b"endstream", s)
        try:
            dec = zlib.decompress(data[s:e])
        except zlib.error:
            continue
        if b" l" not in dec:
            continue
        st, stack, ctm, cur, start = [], [], np.eye(3), None, None

        def tr(x, y):
            v = np.array([x, y, 1.0]) @ ctm
            return v[0] / PT, v[1] / PT

        for t in dec.split():
            try:
                st.append(float(t))
                continue
            except ValueError:
                pass
            op = t.decode("latin1")
            if op == "q":
                stack.append(ctm.copy())
            elif op == "Q":
                ctm = stack.pop() if stack else np.eye(3)
            elif op == "cm" and len(st) >= 6:
                a, b, c, d, ee, f = st[-6:]
                ctm = np.array([[a, b, 0], [c, d, 0], [ee, f, 1]]) @ ctm
            elif op == "m" and len(st) >= 2:
                cur = start = tr(*st[-2:])
            elif op == "l" and len(st) >= 2 and cur is not None:
                p = tr(*st[-2:])
                segs.append((cur, p))
                cur = p
            elif op == "c" and len(st) >= 6 and cur is not None:
                p0 = np.array(cur)
                p1, p2, p3 = (np.array(tr(*st[-6 + 2 * i:len(st) - 4 + 2 * i])) for i in range(3))
                prev = cur
                for u in np.linspace(0, 1, 9)[1:]:
                    q = (1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * p1 + 3 * (1 - u) * u ** 2 * p2 + u ** 3 * p3
                    segs.append((prev, tuple(q)))
                    prev = tuple(q)
                cur = prev
            elif op == "h" and cur is not None:
                segs.append((cur, start))
                cur = start
            elif op == "re" and len(st) >= 4:
                x, y, w, h = st[-4:]
                pts = [tr(x, y), tr(x + w, y), tr(x + w, y + h), tr(x, y + h)]
                segs += [(pts[i], pts[(i + 1) % 4]) for i in range(4)]
            st = []
    return segs


def sheet(path):
    """(faces, parts): every closed face, and the whole parts (faces merged), title block and border dropped."""
    lines = [LineString([tuple(np.round(a, 4)), tuple(np.round(b, 4))]) for a, b in pdf_segments(path)
             if math.dist(a, b) > 1e-4]
    faces = [p for p in polygonize(unary_union(lines))
             if 1e-3 < p.area < 300 and not (p.bounds[0] > 19.7 and p.bounds[1] > 26)]
    merged = unary_union([p.buffer(0.004) for p in faces]).buffer(-0.004)
    parts = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
    return faces, parts


def find_part(parts, w, h, tol=0.03, pick=None):
    """Whole part whose bounding box is w x h inches (either way round)."""
    hits = []
    for p in parts:
        b = p.bounds
        bw, bh = b[2] - b[0], b[3] - b[1]
        if (abs(bw - w) < tol and abs(bh - h) < tol) or (abs(bw - h) < tol and abs(bh - w) < tol):
            hits.append(p)
    if not hits:
        raise SystemExit(f"extract_pirz: no {w} x {h} in part found in the drawing (different revision?)")
    return hits if pick == "all" else hits[0]


def faces_in(faces, part):
    return [f for f in faces if part.buffer(0.01).contains(f)]


def holes_in(faces, part, dmin, dmax):
    """Round-ish holes (as faces) of diameter dmin..dmax inside a part: (cx, cy, d)."""
    out = []
    for f in faces_in(faces, part):
        b = f.bounds
        w, h = b[2] - b[0], b[3] - b[1]
        if dmin <= w <= dmax and abs(w - h) < 0.02 and f.area > 0.7 * math.pi * (w / 2) ** 2:
            out.append(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, round((w + h) / 2, 3)))
    return out


def rects_in(faces, part, a, b, tol=0.02):
    out = []
    for f in faces_in(faces, part):
        x0, y0, x1, y1 = f.bounds
        w, h = x1 - x0, y1 - y0
        if (abs(w - a) < tol and abs(h - b) < tol) or (abs(w - b) < tol and abs(h - a) < tol):
            out.append(((x0 + x1) / 2, (y0 + y1) / 2, w, h))
    return out


def span_at(poly, axis, value, other_range):
    """Material intervals of poly along the other axis on the line axis=value."""
    lo, hi = other_range
    ln = LineString([(value, lo - 1), (value, hi + 1)]) if axis == 0 else LineString([(lo - 1, value), (hi + 1, value)])
    g = poly.intersection(ln)
    segs = list(g.geoms) if hasattr(g, "geoms") else [g]
    out = []
    for s in segs:
        if s.is_empty or s.length < 1e-6:
            continue
        c = np.array(s.coords)[:, 1 - axis]
        out.append((float(c.min()), float(c.max())))
    return sorted(out)


# ---------------------------------------------------------------- measurement
def measure(s1, s2, apron_h, apron_wall):
    f1, p1 = s1
    f2, p2 = s2
    m = {}

    # ---- straight (inboard) side panel: vertical, so its sloped ends give the true end-wall slope
    sp = find_part(p2, 3.127, 11.453)
    x0, y0, x1, y1 = sp.bounds                    # page x = height (top at x0), page y = along the foot
    top = span_at(sp, 0, x0 + 0.01, (y0, y1))
    bot = span_at(sp, 0, x1 - 0.01, (y0, y1))
    top_len = top[-1][1] - top[0][0]
    bot_len = bot[-1][1] - bot[0][0]
    h_in = x1 - x0
    k = (bot_len - top_len) / 2 / h_in
    m["end_wall_slope"] = k
    # window (motor cut-out at the bottom middle) and the ankle hole
    gap = (bot[0][1], bot[1][0]) if len(bot) > 1 else None
    cut_top = None
    if gap:
        yc = (gap[0] + gap[1]) / 2
        mat = span_at(sp, 1, yc, (x0, x1))
        cut_top = max(b for a, b in mat) if mat else None       # material runs from the top down to the cut-out
    m["inboard_panel"] = dict(h=h_in, top_len=top_len, bot_len=bot_len,
                              window_len=gap[1] - gap[0] if gap else 0.0,
                              window_h=(x1 - cut_top) if cut_top else 0.0)
    ank = sorted(holes_in(f2, sp, 0.6, 0.9), key=lambda c: abs(c[1] - (y0 + y1) / 2))
    m["ankle_hole"] = dict(d=ank[0][2], below_top=ank[0][0] - x0, off_centre=ank[0][1] - (y0 + y1) / 2) if ank else None

    # ---- end panel: cross-section of the shell (in its sloped plane)
    ep = find_part(p2, 6.035, 7.100)
    ex0, ey0, ex1, ey1 = ep.bounds
    wt = span_at(ep, 0, ex0 + 0.01, (ey0, ey1))
    wb = span_at(ep, 0, ex1 - 0.01, (ey0, ey1))
    top_edge = (wt[0][0], wt[-1][1])
    bot_edge = (wb[0][0], wb[-1][1])
    # top is at the small page x if the panel narrows there
    if (top_edge[1] - top_edge[0]) > (bot_edge[1] - bot_edge[0]):
        raise SystemExit("extract_pirz: end panel orientation not as expected")
    # inboard side = the side whose edge is straight down to the cove (the other side slopes all the way)
    mid = span_at(ep, 0, (ex0 + ex1) / 2, (ey0, ey1))
    lo_straight = abs(mid[0][0] - top_edge[0]) < 0.02
    sgn = 1 if lo_straight else -1                 # +1: inboard at small page y
    yb_in = bot_edge[0] if lo_straight else bot_edge[1]

    def ys(v):                                      # page y -> shell ys (from the inboard bottom edge)
        return sgn * (v - yb_in)

    slant = ex1 - ex0
    cos_e = 1 / math.sqrt(1 + k * k)
    H = slant * cos_e                               # vertical height of the shell (outer)
    m["H"] = H
    m["bottom_w"] = bot_edge[1] - bot_edge[0]
    ys_top = sorted([ys(top_edge[0]), ys(top_edge[1])])
    m["inboard_face_outer"] = ys_top[0]
    m["outboard_top_outer"] = ys_top[1]
    m["outboard_bot_outer"] = m["bottom_w"]
    # the ankle channel: slot in the top edge of the end panel
    if len(wt) > 1:
        sl = sorted([ys(wt[0][1]), ys(wt[1][0])])
        yc = (wt[0][1] + wt[1][0]) / 2
        mat = span_at(ep, 1, yc, (ex0, ex1))
        depth_pl = min(a for a, b in mat) - ex0
        m["channel"] = dict(y0=sl[0], y1=sl[1], depth=depth_pl * cos_e)
    # straight inboard edge length (down to where the cove starts)
    y_in_page = top_edge[0] if lo_straight else top_edge[1]
    hh = ex0
    for xv in np.arange(ex0 + 0.02, ex1, 0.01):
        sp_ = span_at(ep, 0, xv, (ey0, ey1))
        edge = sp_[0][0] if lo_straight else sp_[-1][1]
        if abs(edge - y_in_page) > 0.02:
            break
        hh = xv
    m["inboard_straight_h"] = (hh - ex0) * cos_e

    # ---- outboard side frame (sloped): cross-check of the height and the end-wall slope
    of = find_part(p2, 5.192, 14.000)
    ox0, oy0, ox1, oy1 = of.bounds
    o_top = span_at(of, 0, ox0 + 0.01, (oy0, oy1))
    o_bot = span_at(of, 0, ox1 - 0.01, (oy0, oy1))
    o_top_len = o_top[-1][1] - o_top[0][0]
    o_bot_len = o_bot[-1][1] - o_bot[0][0]
    m["shell_len_bottom"] = o_bot_len
    m["shell_len_top"] = o_top_len
    m["check_H_from_outboard"] = (o_bot_len - o_top_len) / 2 / k
    m["outboard_slant"] = ox1 - ox0

    # ---- bottom plate (sheet 1): drive opening, brace slots, nut-trap holes
    bp = find_part(p1, 6.897, 13.380)
    bx0, by0, bx1, by1 = bp.bounds                 # page x = across, page y = along
    # the 1 in "profile" strip marks the inboard edge (it sits under the inboard cove)
    strip = [f for f in faces_in(f1, bp) if abs((f.bounds[2] - f.bounds[0]) - 0.997) < 0.02
             and abs((f.bounds[3] - f.bounds[1]) - (by1 - by0)) < 0.05]
    in_small = bool(strip) and abs(strip[0].bounds[0] - bx0) < 0.02
    sg = 1 if in_small else -1
    bp_in = bx0 if in_small else bx1

    def bys(v):
        return sg * (v - bp_in)

    yc_bp = (by0 + by1) / 2
    opening = max((f for f in faces_in(f1, bp) if (f.bounds[3] - f.bounds[1]) > 10 and (f.bounds[2] - f.bounds[0]) > 2),
                  key=lambda f: f.area)
    widths = []
    for yv in np.linspace(by0 + 0.5, by1 - 0.5, 200):
        sp_ = span_at(opening, 1, yv, (bx0, bx1))
        if sp_:
            widths.append(tuple(sorted((bys(sp_[0][0]), bys(sp_[-1][1])))))
    vals, cnt = np.unique(np.round(widths, 3), axis=0, return_counts=True)
    op = vals[np.argmax(cnt)]
    m["bottom_plate"] = dict(w=bx1 - bx0, l=by1 - by0, opening=[float(op[0]), float(op[1])])
    nut = holes_in(f1, bp, 0.24, 0.28)
    m["nut_trap_holes"] = [(round(c[1] - yc_bp, 4), round(bys(c[0]), 4), c[2]) for c in nut]
    slots = rects_in(f1, bp, 0.523, 0.220)
    m["brace_slots"] = [(round(c[1] - yc_bp, 4), round(bys(c[0]), 4)) for c in slots]

    # ---- motor plate (inside): axle and bolt-plate heights above the plate's bottom edge
    mps = find_part(p1, 5.687, 13.000, pick="all")
    mp = max(mps, key=lambda p: max((f.area for f in faces_in(f1, p) if f.area < 20), default=0))   # has the motor hole
    mx0, my0, mx1, my1 = mp.bounds
    wt_ = span_at(mp, 0, mx0 + 0.01, (my0, my1))
    wb_ = span_at(mp, 0, mx1 - 0.01, (my0, my1))
    bottom_at_max = (wb_[-1][1] - wb_[0][0]) > (wt_[-1][1] - wt_[0][0])

    def above_bottom(px):
        return (mx1 - px) if bottom_at_max else (px - mx0)

    axles = holes_in(f1, mp, 0.49, 0.52)
    axles = sorted(axles, key=lambda c: c[1])
    ax = [axles[0], axles[-1]]
    xslots = rects_in(f1, mp, 0.345, 0.425, tol=0.015)
    m["drive"] = dict(axle_h=above_bottom(ax[0][0]), axle_dx=abs(ax[1][1] - ax[0][1]) / 2,
                      xslot_h=above_bottom(xslots[0][0]) if xslots else None,
                      plate_h=mx1 - mx0, ankle_hole_h=None)
    tophole = holes_in(f1, mp, 0.7, 0.8)
    if tophole:
        m["drive"]["ankle_hole_below_top"] = (mx1 - mx0) - above_bottom(tophole[0][0])
    # top-cross slots near the top: they bound the ankle opening along the foot
    tslots = rects_in(f1, mp, 0.220, 1.125, tol=0.02)
    if tslots:
        m["drive"]["top_cross_dx"] = float(np.mean([abs(c[1] - (my0 + my1) / 2) for c in tslots]))

    # ---- vertical braces (profiles: base at the bottom plate top, inner edge straight)
    def brace(w, h, name):
        p = find_part(p1, w, h)
        x0_, y0_, x1_, y1_ = p.bounds
        # page y = height; the straight full-height edge is the inner edge (rides in the drive's track)
        cand = []
        for xv in (x0_ + 0.005, x1_ - 0.005):
            sp_ = span_at(p, 0, xv, (y0_, y1_))
            cand.append((sum(b - a for a, b in sp_), xv))
        inner_x = max(cand)[1]
        inner_at_max = inner_x > (x0_ + x1_) / 2
        # tab: the narrow part below the base line
        rows = []
        for yv in np.linspace(y0_ + 0.01, y1_ - 0.01, 120):
            sp_ = span_at(p, 1, yv, (x0_, x1_))
            if sp_:
                a, b = sp_[0][0], sp_[-1][1]
                d_in = (x1_ - a) if inner_at_max else (b - x0_)      # depth from the inner edge
                d_tip = (x1_ - b) if inner_at_max else (a - x0_)
                rows.append((yv - y0_, d_tip, d_in))
        rows = np.array(rows)
        tab_c = None
        sp_ = span_at(p, 1, y0_ + 0.05, (x0_, x1_))
        if sp_:
            a, b = sp_[0][0], sp_[-1][1]
            tab_c = ((x1_ - (a + b) / 2) if inner_at_max else ((a + b) / 2 - x0_))
        base = float(rows[(rows[:, 2] - rows[:, 1]) > 0.6][:, 0].min())     # first row wider than the 0.4 in tab
        prof = [(round(float(r[2]), 4), round(float(r[0] - base), 4)) for r in rows if r[0] >= base - 1e-6]
        return dict(name=name, tab_from_inner=tab_c, height=float(rows[-1][0] - base), depth_profile=prof,
                    tab_h=base)

    m["brace_in"] = brace(1.745, 4.813, "inside")
    m["brace_out"] = brace(1.587, 4.813, "outside")
    m["apron_h"] = apron_h / IN
    m["apron_wall"] = apron_wall / IN
    return m


def apron_dims(path):
    """Apron height and its widest wall (at the bottom), mm, from the printed apron STEP (CadQuery reads it in mm)."""
    import cadquery as cq
    import trimesh
    s = cq.importers.importStep(str(path))
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "apron.stl"
        cq.exporters.export(s, str(f), tolerance=0.05)
        mesh = trimesh.load(f)
    b = mesh.bounds
    h = float(b[1][2] - b[0][2])
    cx = (b[0][0] + b[1][0]) / 2
    sec = mesh.section(plane_origin=[cx, 0, 0], plane_normal=[1, 0, 0])
    pts = np.vstack(sec.discrete)
    lo = pts[pts[:, 1] < (b[0][1] + b[1][1]) / 2]
    wall = float(lo[:, 1].max() - b[0][1])
    return h, wall, [float(v) for v in (b[1] - b[0])]


# ---------------------------------------------------------------- foot coordinates
def build_profile(m, wheel_od_in):
    k = m["end_wall_slope"]
    H = m["H"]
    T = T_PANEL
    D = m["drive"]
    zb_in = wheel_od_in / 2 + (D["xslot_h"] + T_BOLT_PLATE / 2 - D["axle_h"])      # shell bottom above floor
    Zb = zb_in * IN

    def Z(zs):
        return round(Zb + zs * IN, 2)

    y_wall_in = m["inboard_face_outer"] + T                                           # inner face of inboard wall

    def Y(ys):
        return round((ys - y_wall_in) * IN, 2)

    # end walls: outer at |xs| = L/2 - k zs; inner face offset by T/cos
    x_out0 = m["shell_len_bottom"] / 2
    x_in0 = x_out0 - T * math.sqrt(1 + k * k)
    end_wall_x0 = x_in0 * IN + k * Zb                                                  # |x| = x0 - k z (foot z)
    top_in = H - T
    # outboard wall (sloped): outer from bottom_w at zs=0 to outboard_top_outer at zs=H
    ko = (m["outboard_bot_outer"] - m["outboard_top_outer"]) / H
    off = T * math.sqrt(1 + ko * ko)
    wall = [[Z(zs), Y(m["outboard_bot_outer"] - off - ko * zs)] for zs in np.linspace(0, top_in, 7)]
    ch = m["channel"]
    tcx = D.get("top_cross_dx", 2.06) - T_BOLT_PLATE / 2
    leg = dict(x0=round(-tcx * IN, 2), x1=round(tcx * IN, 2), z0=Z(H - ch["depth"]), z1=Z(H),
               y0=Y(ch["y0"]), y1=Y(ch["y1"]))
    ah = m["ankle_hole"]
    ip = m["inboard_panel"]
    win_z1 = H - ip["h"] + ip["window_h"]
    BP = m["bottom_plate"]
    bp_t = T_BOLT_PLATE
    nut_z0 = bp_t
    braces = []
    for bx, bys in m["brace_slots"]:
        inboard = bys < BP["w"] / 2
        B = m["brace_in"] if inboard else m["brace_out"]
        y_inner = bys + B["tab_from_inner"] if inboard else bys - B["tab_from_inner"]
        prof = [[Y(y_inner - d if inboard else y_inner + d), Z(bp_t + h)] for d, h in B["depth_profile"]]
        braces.append(dict(side="inboard" if inboard else "outboard", x=round(bx * IN, 2), t=round(bp_t * IN, 2),
                           y_inner=Y(y_inner), yz=prof))
    apron_h = m["apron_h"]
    apron = dict(z0=Z(-apron_h), z1=Z(0), wall=round(m["apron_wall"] * IN, 2),
                 half_len=round((x_out0 - m["apron_wall"]) * IN, 2),
                 y0=Y(m["apron_wall"]), y1=Y(m["bottom_w"] - m["apron_wall"]))
    prof = {
        "_": "Pirz outer-foot shell inside, foot coords (mm), measured with Pirz's own drive (floor = his wheel bottom). "
             "Generated by tools/extract_pirz.py; do not commit.",
        "measured_floor_clear": round(Zb - apron_h * IN, 2),
        "_measured_floor_clear": "apron bottom (lowest point of the shell) above the floor with Pirz's own drive",
        "end_wall_x0": round(end_wall_x0, 2),
        "end_wall_slope": round(k, 4),
        "top_z": Z(top_in),
        "leg_pins": leg,
        "_leg_pins": "the ankle channel in the shell top (keep-out for the leg's ankle): x span between Pirz's top "
                     "cross pieces, z from the end-panel slot bottom (VERIFY: Pirz files that slot down to his drive) to the top",
        "outboard_wall": wall,
        "inboard_edge_y": 0.0,
        "shell_screws": [],
        "screw_boss_r": 7.0,
        "ankle_bolt": dict(x=round((ah["off_centre"] if ah else 0.0) * IN, 2), z=Z(H - ah["below_top"]) if ah else None,
                           d=9.525, hole_in=round(ah["d"] * IN, 2) if ah else 19.05,
                           _="3/8 in shoulder bolt (Pirz's ankle pivot) through the 0.75 in hole in the inboard wall; "
                             "the cartridge takes its thread in a square nut (size in foot_drive.json, VERIFY your leg's bolt)"),
        "inboard_window": dict(x0=round(-ip["window_len"] / 2 * IN, 2), x1=round(ip["window_len"] / 2 * IN, 2),
                               z0=Z(0), z1=Z(win_z1), y=Y(m["inboard_face_outer"]),
                               _="open bottom-middle of the inboard wall (Pirz's motor passes here into the battery box)"),
        "bottom_plate": dict(z0=Z(0), z1=Z(bp_t), x0=round(-BP["l"] / 2 * IN, 2), x1=round(BP["l"] / 2 * IN, 2),
                             y0=Y(0.0), y1=Y(BP["w"]), opening_y=[Y(BP["opening"][0]), Y(BP["opening"][1])],
                             _="Pirz's brace bottom plate (styrene .220); its drive opening is sized for his drive"),
        "bottom_bolts": [dict(x=round(x * IN, 2), y=Y(y), z=Z(0), d=6.35) for x, y, _ in m["nut_trap_holes"]],
        "_bottom_bolts": "1/4-20 holes at the bottom-plate corners; Pirz's nut traps sit on top of them",
        "nut_traps": [dict(x=round(x * IN, 2), y=Y(y), z0=Z(nut_z0), z1=Z(nut_z0) + 9.14, a=18.42)
                      for x, y, _ in m["nut_trap_holes"]],
        "vertical_braces": braces,
        "apron": apron,
        "panel_t": round(T * IN, 2),
    }
    return prof, Zb


def main(argv):
    src = DEFAULT_SRC
    wheel = 5.0
    args = list(argv)
    if "--wheel-od-in" in args:
        i = args.index("--wheel-od-in")
        wheel = float(args[i + 1])
        del args[i:i + 2]
    if args:
        src = Path(args[0])
    with tempfile.TemporaryDirectory() as td:
        if src.is_file() and src.suffix.lower() == ".zip":
            with zipfile.ZipFile(src) as z:
                for n in z.namelist():
                    if n.lower().endswith((".pdf", ".stp")) and ".." not in n:
                        z.extract(n, td)
            base = Path(td)
        else:
            base = src

        def one(pat):
            hits = sorted(base.rglob(pat))
            if not hits:
                raise SystemExit(f"extract_pirz: {pat} not found under {src}")
            return hits[0]

        s1 = sheet(one("mc.scooter.motor.outer.foot.drive.1.3.pdf"))
        s2 = sheet(one("mc.scooter.motor.outer.foot.drive.2.3.pdf"))
        ah, aw, adims = apron_dims(one("mc.foot.shell.apron.stp"))
        m = measure(s1, s2, ah, aw)
    prof, Zb = build_profile(m, wheel)
    data = {
        "source": str(src),
        "note": "Generated by tools/extract_pirz.py from Frank Pirz's (Media Conversions) outer foot drive & shell "
                "drawings. Copyright Media-Conversions LLC, non-commercial use only: never commit this file.",
        "wheel_od_in_assumed": wheel,
        "shell_bottom_above_floor_measured": round(Zb, 2),
        "apron_step_mm": [round(v, 2) for v in adims],
        "measured_in": {k: v for k, v in m.items() if k not in ("brace_in", "brace_out")},
        "profile": prof,
    }
    out = ROOT / "params" / "pirz_frame.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, indent=1, default=float))
    print("wrote", out)
    summary = {k: prof[k] for k in ("measured_floor_clear", "end_wall_x0", "end_wall_slope", "top_z", "leg_pins",
                                    "ankle_bolt", "inboard_window", "bottom_plate")}
    print(json.dumps(summary, indent=1, default=float))
    H = m["H"]
    print(f"shell outer: {m['shell_len_bottom']:.3f} in long at the bottom, {m['shell_len_top']:.3f} at the top, "
          f"{m['bottom_w']:.3f} in wide at the bottom, {H:.3f} in tall (outboard frame says "
          f"{m['check_H_from_outboard']:.3f}); end walls {math.degrees(math.atan(m['end_wall_slope'])):.1f} deg from vertical")


if __name__ == "__main__":
    main(sys.argv[1:])
