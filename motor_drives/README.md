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
- `tools/extract_pirz.py` does the same for Frank Pirz's shell. It reads the 1:1 AutoCAD PDF drawings in your own
  copy of his `mc.foot.drive.and.shell.zip` (no PDF library needed) and writes the gitignored
  `params/pirz_frame.json`.

Foot coordinates are in millimetres:

- x runs forward, toward the drive wheel, and x = 0 is the middle of the shell's length.
- y runs outboard.
- z runs up, and the floor is z = 0.

## Setup

```powershell
uv venv -p 3.13 .venv
uv pip install -p .venv\Scripts\python.exe cadquery trimesh shapely networkx rtree manifold3d matplotlib
.venv\Scripts\python.exe tools\extract_baddley.py "<path to ...\DriveUnits & OuterFeet\DriveA>"
.venv\Scripts\python.exe -I tools\extract_pirz.py "<path to>\mc.foot.drive.and.shell.zip"   # Pirz shells only
```

## Build

```powershell
.venv\Scripts\python.exe cad\build.py           # full build with 3D renders
.venv\Scripts\python.exe cad\build.py --fast    # skips the 3D renders
.venv\Scripts\python.exe cad\build.py --shell pirz   # the Frank Pirz shell variant
.venv\Scripts\python.exe cad\build.py --axle arm      # axle anchor: plate (default), arm or printed
```

The build solves the layout against the shell's inside shape: the sloped end walls, the inside of the top, the leg
pins, the outboard wall, the inboard trim and the shell screws. Then it places the braces and checks every part
against every other part for overlap. It exits non-zero if any check fails.

It writes these committed outputs:

- `print/R/`, `print/L/`: STLs per part, oriented for printing.
- `step/`: the assembly and per-part STEP files.
- `cut/axle_plate.dxf` and `cut/axle_plate_template.pdf`: the aluminium plate, to have cut or to make by hand.
- `--axle arm` / `--axle printed`: only the inboard plate changes. It goes to `print/axle_<mode>/` and
  `step/axle_<mode>/`, with images in `docs/img/axle_<mode>/` (Pirz: `print/pirz/axle_<mode>/`).
- `docs/img/`: the images.

The check report and `layout.json` go to `artifacts/foot_drive/`, which is gitignored.

`--shell pirz` writes only the parts that differ from the Baddley set, to `print/pirz/R`, `print/pirz/L` and
`step/pirz/`. Its images, assembly STEP and report show Pirz's shell, so they stay in the gitignored
`artifacts/foot_drive_pirz/`. See [Fitting a Frank Pirz shell](docs/BUILD_GUIDE.md#fitting-a-frank-pirz-shell).

## Current design: ZLTECH 5 in hub motor (`layout.type = hub_motor`)

- **[Build guide](docs/BUILD_GUIDE.md):** print, assemble, wire and test.
- **[Build guide, single page](docs/build_guide.html):** everything in one illustrated HTML page: diagrams, print list, BOM with links, step-by-step assembly, wiring, bench test. Download it and open it in a browser.
- **[Bill of materials](BOM.md):** with where to buy each part.
- **[Firmware](firmware/README.md):** the ZLAC8015D driver library for the ESP32, and a bench-test sketch.
- `print/R`, `print/L`: print-ready STLs for the right and left feet.
- `print/fit_test/`: a dummy motor (`hub_dummy.stl`) and small test pieces of the axle area, so you can print and
  test-fit the cartridge in the shell before the motor arrives ([Start here](docs/BUILD_GUIDE.md#start-here-print-and-test-fit-before-the-motor-arrives)).
- **Build package:** `tools/package.py` collects the guide (HTML and DOCX), the BOM and every print, cut and STEP
  file into one zip.
- `step/`: STEP files for Fusion 360.
- **Axle anchor, three options** ([details](docs/BUILD_GUIDE.md#axle-anchor-choose-one-of-three)). Only the
  inboard plate changes:
  - A: a bought steel e-bike torque arm; inboard plate in `print/axle_arm/`.
  - B: an aluminium plate. Cut it from `cut/axle_plate.dxf`, or make it by hand with
    `cut/axle_plate_template.pdf`.
  - C: printed only, `print/axle_printed/`.

![views](docs/img/views.png)

### What fits a Baddley MK3 outer foot

These sizes keep 3 mm clearance to the shell.

| Shell bottom above floor | Largest drive wheel |
|---|---|
| 15.4 mm (Baddley default) | about 140 mm |
| 25.4 mm (the 1 in limit) | about 152 mm |

A 6.5 in hoverboard wheel (165 mm) and an M365 8.5 in wheel (216 mm) do not fit.

Four things fix the drive wheel's position. The shell's sloped end walls, the leg pins and Baddley's shell screws
leave room for the 131 mm hub only between about x = -26 and x = 0. The inboard trim decides where the axle nut and
cable can come out. The solver puts the wheel as close under the leg as those allow, and puts the roller on the side
with room.

## Parked: geared MY6812 (`alt_geared`)

A 24 V 100 W MY6812 scooter motor with a 2-stage printed herringbone train: 12:50 at m1.5, then 12:44 at m2, about
15.3:1. Baddley's own train is about 3.4:1, which is far too little for a 2700 rpm motor. Across the foot, the motor
body sticks out about 27 mm past the inboard edge. A printed worm on the bare motor shaft would overheat. The gear
generator stays in `cad/gears.py`.
