"""Involute spur / herringbone gears for CadQuery. Gear axis = local +Z, face from z=0 to z=face."""
import math

import cadquery as cq


def pitch_r(m, z):
    return m * z / 2.0


def center_distance(m, z1, z2):
    return m * (z1 + z2) / 2.0


def _inv(a):
    return math.tan(a) - a


def profile_points(m, z, pressure_deg=20.0, backlash=0.15, flank_pts=10):
    """Closed 2D outline of an external involute gear (list of (x, y))."""
    a = math.radians(pressure_deg)
    r = pitch_r(m, z)
    rb = r * math.cos(a)
    ra = r + m
    rf = max(r - 1.25 * m, 0.5)
    # half tooth thickness angle at the pitch circle, thinned for backlash
    psi = math.pi / (2 * z) - (backlash / 2) / r
    inv_a = _inv(a)

    def flank_angle(rho):
        if rho <= rb:
            return psi + inv_a  # radial line below the base circle
        return psi + inv_a - _inv(math.acos(rb / rho))

    r0 = max(rb, rf)
    radii = [r0 + (ra - r0) * i / flank_pts for i in range(flank_pts + 1)]
    pts = []
    step = 2 * math.pi / z
    for k in range(z):
        c = k * step
        left = []  # rising flank, at angle c - flank_angle
        if rf < rb:
            left.append((rf, c - flank_angle(rb)))
        for rho in radii:
            left.append((rho, c - flank_angle(rho)))
        right = [(rho, c + c - th) for rho, th in reversed(left)]  # mirror about tooth centre
        tooth = left + right
        pts.extend((rho * math.cos(t), rho * math.sin(t)) for rho, t in tooth)
        # root arc to the next tooth
        t_end = tooth[-1][1]
        t_next = (k + 1) * step - flank_angle(rb if rf < rb else r0)
        for i in range(1, 4):
            t = t_end + (t_next - t_end) * i / 4
            pts.append((rf * math.cos(t), rf * math.sin(t)))
    return pts


def gear(m, z, face, pressure_deg=20.0, helix_deg=0.0, herringbone=False, backlash=0.15):
    pts = profile_points(m, z, pressure_deg, backlash)
    r = pitch_r(m, z)
    if herringbone and helix_deg:
        half = face / 2.0
        twist = math.degrees(half * math.tan(math.radians(helix_deg)) / r)
        lower = cq.Workplane("XY").polyline(pts).close().twistExtrude(half, twist)
        upper = (cq.Workplane("XY").workplane(offset=half).transformed(rotate=(0, 0, twist))
                 .polyline(pts).close().twistExtrude(half, -twist))
        return lower.union(upper)
    return cq.Workplane("XY").polyline(pts).close().extrude(face)


def d_bore(d, flat, depth):
    """D-shaped bore cutter (flat on +X side), axis Z from 0..depth."""
    circ = cq.Workplane("XY").circle(d / 2).extrude(depth)
    keep = cq.Workplane("XY").center(-(d - flat) / 2, 0).rect(flat, d + 2).extrude(depth)
    return circ.intersect(keep)


def hex_prism(af, depth):
    return cq.Workplane("XY").polygon(6, af / math.cos(math.radians(30))).extrude(depth)
