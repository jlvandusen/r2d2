# Build guide: R2-D2 outer foot hub-motor drive

This guide covers one droid, with a right foot and a left foot. Each foot gets a self-contained brushless hub
motor (ZLTECH 5 in) near the middle of the foot, just behind the leg, and a fixed 80 mm roller at the front. Both
are held between two printed plates that slide into a Michael Baddley MK3 outer-foot shell.

![Side and end views](img/views.png)

| | |
|---|---|
| ![Inboard side](img/iso_inboard.png) | ![Exploded](img/exploded.png) |

## Key numbers

| | |
|---|---|
| Floor to shell bottom | 15.4 mm (limit 25.4 mm) |
| Drive wheel | 131 mm, centred 11.5 mm behind the shell's middle. The axle is 65.5 mm above the floor. |
| Front roller | 80 mm, centred 100 mm ahead of the middle. It is 3.5 mm off the floor, so the drive wheel carries the load. |
| Top speed | 1.85 m/s at the rated 270 rpm. You can limit it in the driver. |
| Push per wheel | 46 N rated, 137 N peak |

## 0. Before you print

Measure the motor when it arrives and compare it with `params/foot_drive.json` → `hub`. The values that matter:

- `tyre_od` (131)
- `body_w` (64)
- `cover_d`, the side cover diameter (100, estimated)
- `shaft_flats` (9.9)
- `shaft_len` (38.75)
- `shoulder_len` (3.75)
- `nut_af` and `nut_h` for the nut supplied with the motor

If anything differs, edit the JSON and rebuild (see [Changing the design](#changing-the-design)). The build
re-solves the layout, re-checks every clearance, and rewrites `print/`, `step/`, `cut/` and these images.

## 1. Order the parts

See [BOM.md](../BOM.md). Send `cut/axle_plate.dxf` to a laser-cutting service in 3/16 in 6061 aluminium,
quantity 2. The same plate works on both feet.

## 2. Print the parts

| Part | Per foot | Orientation (as exported) | Settings |
|---|---|---|---|
| `plate_inboard_R/L` | 1 | Flat | PETG-CF or PA-CF (PETG is fine). 5 walls, 40% gyroid. Add a **100% infill modifier** (a 70 mm cylinder) around the axle slot. |
| `plate_outboard_R/L` | 1 | Flat, bosses up | 4 walls, 40% gyroid |
| `brace_*` (4) | 1 each | Lying on the 24 × 57 face | 4 walls, 60% infill |
| `roller_spacer_in/out` | 1 each | Standing up | 100% |

- Use `print/R/` for the right foot and `print/L/` for the left (mirror) foot.
- Layer height 0.2 mm. No supports are needed.
- The plates are 310 mm long. They fit the Ender-5 Max (400 mm), but not the AD5X or Creator 5.

## 3. Heat-set inserts

| Where | Insert | Qty per foot |
|---|---|---|
| Brace ends: both ends of each brace, 2 per end | M4 | 16 |
| Shell screw bosses on the outboard plate, outer face | M4 | 2 |
| Axle-plate holes on the inboard plate, inboard face | M5 | 4 |

Press each insert square with a soldering iron at about 220–240 °C for PETG, so it ends flush.

## 4. Assemble

All directions are for the right foot. The left foot is the mirror image.

1. **Front roller.** Check that the two 608 bearings are seated in the roller. Slide the M8 × 90 bolt, with a
   washer, through the inboard plate, then `roller_spacer_in`, the roller, and `roller_spacer_out`. Leave the end
   loose for now.
2. **Braces to the inboard plate.** Screw the four braces to the inboard plate with M4 × 16 screws from the
   inboard face. The braces stand up toward the outboard side.
3. **Hub motor.**
   - Turn the motor so the **axle flats are vertical**.
   - Feed the cable and connectors past the plate, then **slide the axle up the open slot** in the inboard plate
     until the round of the shaft sits in the top of the slot. The shaft shoulder sits against the plate's wheel
     side with a washer between.
   - On the inboard face, fit the aluminium axle plate over the shaft (slot downward) and screw it to the plate
     with 4 M5 × 12 screws and blue threadlocker.
   - Add the M14 washer and nut, with threadlocker. Torque firmly; the flats stop the axle from turning.
4. **Outboard plate.** Lower the outboard plate over the wheel; its arch clears the hub. Line it up on the braces
   and the roller bolt, then fit 8 M4 × 12 screws into the brace inserts. Fit the M8 washer and nyloc nut on the
   roller bolt and tighten until the roller spins freely with no side play.
5. **Cable.** The cable leaves the end of the axle on the inboard side. Bend it **upward** within 20 mm and run it
   up beside the leg. The inboard trim of the shell sits below the axle line here, which is why the drive wheel is
   at this exact position.
6. **Fit into the shell.** Line the leg-pin slots up with the leg, slide the shell over the cartridge, and fit the
   two M4 × 12 screws through the shell's outboard wall into the bosses at about 119 mm up.

![Outboard side](img/iso_outboard.png)

## 5. Wiring

```mermaid
flowchart LR
  BAT["24 V battery<br/>(8S LiFePO4 / 7S Li-ion, BMS)"] --> FUSE["30 A fuse"] --> SW["Main switch / e-stop"] --> DRV["ZLTECH ZLAC8015D<br/>dual servo driver"]
  DRV -- "phase U V W + encoder<br/>(left channel)" --> ML["Left foot hub motor"]
  DRV -- "phase U V W + encoder<br/>(right channel)" --> MR["Right foot hub motor"]
  CTRL["Droid controller (ESP32)"] -- "UART -> TTL/RS485 module<br/>A/B twisted pair" --> DRV
  PC["PC setup tool"] -. "USB/RS485 adapter<br/>(first-time setup)" .-> DRV
```

- Keep the battery-to-driver leads short, in 14 AWG, with XT60 connectors. The fuse goes as close to the battery as
  you can put it.
- The motor leads are 600 mm long, which is not enough to reach the body. Extend them with 16 AWG for the phases and
  the signal cable. Ask ZLTECH for the connector types and pinout before you cut anything.
- Set up the driver first with ZLTECH's PC tool over USB/RS485: node address, speed mode, accel/decel ramps, current
  limit. Then run the [bench-test sketch](../firmware/README.md#bench-test) from an ESP32. It checks the encoder and
  pole settings, wheel direction and the watchdog stop.
- **Control:** the droid controller sends left and right wheel speeds to the driver over RS485 Modbus. If you use the
  SHADOW controller (`jlvandusen/SHADOW-R2-ESP32-Conversion`), the [`ZlacDrive` library](../firmware/README.md)
  replaces the Sabertooth calls. The README there explains the UART change it needs.

## 6. Bench test

1. With the droid on blocks, run the [bench-test sketch](../firmware/README.md#bench-test). Check each wheel spins
   forward at low speed, then run each one up to full speed. Pull the RS485 lead while a wheel is spinning: it must
   stop within about 0.3 s.
2. Lower the droid. With the motors off, push it by hand: it should roll freely on the drive wheels and rollers.
3. Drive slowly on a hard floor. Each outer foot should rest on its drive wheel, with the roller only touching when
   the droid tips forward.

## Changing the design

Everything comes from `params/foot_drive.json`. Edit it, then run:

```powershell
cd motor_drives
uv venv -p 3.13 .venv
uv pip install -p .venv\Scripts\python.exe cadquery trimesh shapely networkx rtree manifold3d matplotlib
.venv\Scripts\python.exe cad\build.py
```

The build prints a check list and stops with an error if anything fails. It covers shell walls, shell top, leg
pins, the outboard wall, the inboard trim, the shell screw bosses, axle thread engagement, the 1 in floor limit and
part-to-part interference.

| Setting | Effect |
|---|---|
| `layout.floor_clear` | Shell bottom above the floor, up to 25.4. More clearance gives more room inside. |
| `hub.*` | The motor. Any single-shaft hub motor with flats works. |
| `hub.x` | `auto` places the wheel as close under the leg as the shell allows. A number forces a position. |
| `roller.od`, `roller.lift`, `roller.side` | Roller size, lift, and `auto`/`front`/`rear`. |
| `frame.*` | Plate and brace thicknesses, insert sizes, lightening holes. `frame.axle_plate.enabled = false` drops the aluminium plate and prints a 14 mm boss instead. |

To check against Baddley's own shell geometry (the inboard trim), run `tools/extract_baddley.py` against your own
copy of his `DriveA` files first. It writes the local, gitignored `params/baddley_frame.json`. Without that file the
trim check is skipped.

STEP files in `step/` open in Fusion 360. `foot_drive_R_assembly.step` is the whole right foot in foot
coordinates.

## Still to verify

- **Motor:** cover diameter, shoulder diameter, and whether the nut comes with it. Check against the motor in hand.
- **Shell screw holes:** the two holes in Baddley's `AShell1` measure 4–5 mm. Confirm M4 suits them.
- **Frank Pirz shells:** not supported yet. They need the shell's inside profile, either from his DWG converted to
  DXF or measured, entered as `shell_profiles.pirz`.
- **Not yet printed or test-fitted.**
