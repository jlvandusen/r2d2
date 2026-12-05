# R2-D2 outer foot motor drives

A parametric drive cartridge for the R2-D2 outer foot. It is meant to slide into Michael Baddley's MK3 foot shells
or Frank Pirz's (Media Conversions) foot shells, and it uses plain wheels and rollers instead of omni wheels.

Status: work in progress. Nothing here has been test-printed yet.

## How it works

- `params/foot_drive.json` holds every size. The CadQuery build and the Fusion 360 build both read it, so you edit
  the JSON and rebuild.
- `cad/gears.py` generates involute spur and herringbone gears from a module, a tooth count and a face width.
- `tools/extract_baddley.py` reads your own local copy of the Baddley MK3 `DriveA` STLs. It writes
  `params/baddley_frame.json` with the side-frame outline, the leg-pin and shell holes, and the wheel and omni
  positions, all in foot coordinates. That file is gitignored, because the Baddley and Pirz designs are released
  for non-commercial use and are not redistributed here.

Foot coordinates are in millimetres:

- x runs forward, toward the drive wheel, and x = 0 is the middle of the shell's length.
- y runs outboard.
- z runs up, and the floor is z = 0.

## Setup

```powershell
uv venv -p 3.13 .venv
uv pip install -p .venv\Scripts\python.exe cadquery trimesh shapely networkx rtree manifold3d matplotlib
.venv\Scripts\python.exe tools\extract_baddley.py "<path to ...\DriveUnits & OuterFeet\DriveA>"
```

## Drive options under study

| Option | Reduction | Fits a Baddley shell (171 mm tall, about 100 mm usable width) |
|---|---|---|
| MY6812 24 V 100 W scooter motor plus a 2-stage printed herringbone train (12:50 at m1.5, then 12:44 at m2, 15.3:1 overall) | printed | Yes in side view. Across the foot, the motor body sticks out about 27 mm past the shell's inboard edge (VERIFY). |
| Inline motor with a worm to the axle | worm | Narrow. A printed worm running at 2700 rpm would overheat, so it needs a bought steel worm and a bronze wheel. |
| Hub motor wheel | none | Only if the wheel is no larger than about 165 mm (6.5 in). An M365 8.5 in wheel (about 216 mm) is taller than the shell. |
