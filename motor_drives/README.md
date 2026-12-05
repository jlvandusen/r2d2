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

## Build

```powershell
.venv\Scripts\python.exe cad\build.py        # STEP + STL per part, preview_views.png, preview_iso.png, report.md
```

The build writes to `artifacts/foot_drive/`, which is gitignored. It solves the layout against the shell's inside
shape: the sloped end walls, the inside of the top, the leg pins and the outboard wall. Then it places the braces and
checks every part against every other part for overlap. It exits non-zero if any check fails.

## Current layout: hub motor (`layout.type = hub_motor`)

- **Drive:** one self-contained brushless hub-motor wheel, with a cantilever axle held by a clamp on the inboard
  plate. It sits as far forward as the shell allows.
- **Rear support:** a fixed 100 x 24 mm scooter wheel on 608 bearings and an M8 bolt. It is lifted 3.5 mm so the
  drive wheel carries the load. Outer feet only roll along their length, so nothing needs to swivel.
- **Frame:** two 7 mm plates shaped to the inside of the shell, joined by four braces with M4 heat-set inserts.

### What fits a Baddley MK3 outer foot

These sizes keep 3 mm clearance to the shell.

| Shell bottom above floor | Largest drive wheel | Rear roller behind a 128 mm hub |
|---|---|---|
| 15.4 mm (Baddley default) | about 140 mm | up to about 120 mm |
| 25.4 mm (the 1 in limit) | about 152 mm | — |

A 6.5 in hoverboard wheel (165 mm) and an M365 8.5 in wheel (216 mm) do not fit. The sloped end walls and the
leg pins (x about 0, z 143-161) are what stop them.

### Open items (VERIFY)

- **Hub motor:** the model, tyre OD, hub width, axle diameter and flats, and axle stub length. With the assumed
  30 mm stub, the inboard clamp sticks out 14 mm past the shell's inboard edge.
- **Frank Pirz shell:** its inside profile, from the DWG (converted to DXF) or calipers, to go in
  `shell_profiles.pirz`.

## Parked: geared MY6812 (`alt_geared`)

A 24 V 100 W MY6812 scooter motor with a 2-stage printed herringbone train: 12:50 at m1.5, then 12:44 at m2, about
15.3:1. Baddley's own train is about 3.4:1, which is far too little for a 2700 rpm motor. Across the foot, the motor
body sticks out about 27 mm past the inboard edge. A printed worm on the bare motor shaft would overheat.
