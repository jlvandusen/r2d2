"""Collect everything needed to print, cut and build the foot drive into one folder and zip.

    .venv\\Scripts\\python.exe -I tools\\package.py            # -> artifacts/package/R2D2_FootDrive_<date>.zip

Run cad/build.py (all variants) and tools/make_docx.js first, so the files are current. Contents:
    00_READ_ME_FIRST.txt   what to print today and where everything is
    Build_Guide.html       single-page guide (open in a browser)
    Build_Guide.docx       the same guide and BOM as a Word document
    BOM.md, BUILD_GUIDE.md the Markdown sources
    print/                 every STL: Baddley (R, L), Pirz (pirz/R, L), axle option plates, fit_test kit
    cut/                   axle_plate.dxf (to have cut) and axle_plate_template.pdf (to make by hand)
    step/                  STEP files for Fusion 360
"""
import datetime
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATE = datetime.date.today().isoformat()
NAME = f"R2D2_FootDrive_{DATE}"
OUT = ROOT / "artifacts" / "package"

README = f"""R2-D2 OUTER FOOT HUB-MOTOR DRIVE: BUILD PACKAGE ({DATE})
==========================================================

Open Build_Guide.html in a browser (or Build_Guide.docx in Word). Everything below is explained there.

WHICH FOLDER IS YOURS
  Baddley MK3 shell:   print/R (right foot) and print/L (left foot)
  Frank Pirz shell:    print/pirz/R and print/pirz/L
  Only the inboard plate changes with the axle anchor option:
    A  steel torque arm (recommended): print/axle_arm/      (Pirz: print/pirz/axle_arm/)
    B  aluminium axle plate:           print/               (Pirz: print/pirz/)
    C  printed only:                   print/axle_printed/  (Pirz: print/pirz/axle_printed/)

PRINT TODAY, BEFORE THE MOTOR ARRIVES
  1. print/fit_test/hub_dummy.stl
       A dummy motor at the real motor's size. PLA, standing on its side cover with the shaft up, 2 walls,
       5% infill, tree supports under the tyre's lower edge only.
  2. print/fit_test/axle_coupon_<shell>_<option>_R.stl
       Just the axle area of the inboard plate (1-2 h). Check the dummy shaft slides up the slot with the
       flats snug. Later: the torque arm drops into its channel (A), or the plate holes line up (B).
  3. plate_outboard, brace_*, roller_spacer_in/out: right and left, from your shell's folder.
  4. plate_inboard for your option. For option A, measure the torque arm first: the channel is built for
     an arm 22 mm wide, 5 mm thick, 32 mm across the round end, 100 mm long (Pirz: 110 mm at most).
     To test-fit sooner, print the B or C plate; it differs only around the axle.
  Plates: PETG-CF / PA-CF (PETG ok), 5 walls, 40% gyroid, 100% infill modifier (70 mm cylinder) at the
  axle slot. Braces 4 walls 60%. Spacers 100%. 0.2 mm layers, no supports. Plates are 310-318 mm long.

TEST-FIT WITHOUT THE MOTOR
  Inserts in, braces on the inboard plate, dummy shaft up the slot (cable tie), outboard plate on (arch
  clears the tyre by about 3 mm), shell on. Check the leg-pin slots, the shell screws (Baddley) or tab bolts
  and ankle bolt (Pirz), shell bottom 15.4 mm (Baddley) / 22 mm (Pirz) off the floor, nothing rubs.
  Not checkable yet: the real cover diameter (100 mm estimated), the cable exit, the axle nut.

AXLE PLATE (option B)
  Have it cut: cut/axle_plate.dxf, 3/16 in 6061 aluminium, qty 2, deburred (SendCutSend, OSHCut, Xometry,
  Ponoko, JLCCNC, Big Blue Saw, or a local makerspace / machine shop).
  Make it: cut/axle_plate_template.pdf, print at 100 %, 3/16 x 2-1/4 in flat bar.

Source and updates: https://github.com/jlvandusen/r2d2/tree/main/motor_drives
"""


def main():
    stage = OUT / NAME
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    (stage / "00_READ_ME_FIRST.txt").write_text(README, encoding="utf-8")
    shutil.copy2(ROOT / "docs" / "build_guide.html", stage / "Build_Guide.html")
    shutil.copy2(ROOT / "docs" / "build_guide.docx", stage / "Build_Guide.docx")
    shutil.copy2(ROOT / "docs" / "BUILD_GUIDE.md", stage / "BUILD_GUIDE.md")
    shutil.copy2(ROOT / "BOM.md", stage / "BOM.md")
    for d in ("print", "cut", "step"):
        shutil.copytree(ROOT / d, stage / d)
    z = OUT / f"{NAME}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(stage.rglob("*")):
            if f.is_file():
                zf.write(f, f"{NAME}/{f.relative_to(stage).as_posix()}")
    n = sum(1 for f in stage.rglob("*") if f.is_file())
    print(f"{n} files -> {z} ({z.stat().st_size / 1e6:.1f} MB)")
    if len(sys.argv) > 1:                       # optional copy, e.g. to Downloads
        dst = Path(sys.argv[1])
        shutil.copy2(z, dst / z.name)
        print("copied to", dst / z.name)


if __name__ == "__main__":
    main()
