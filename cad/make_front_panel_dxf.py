"""
Generate synchronized 2D Front & Rear Panel DXF engineering drawings directly
aligned to the verified KiCad 10 PCB (`pcb/headphone_amp_v1_pcb.step`).

Open `cad/front_panel_v1.dxf` or `cad/rear_panel_v1.dxf` directly in AutoCAD 2026.
All coordinates in millimeters (mm), origin at bottom-left outer corner of panel:
  - Panel outer dimensions: 108.0 x 28.0 mm (matches Build123d enclosure cross-section)
  - PCB bottom sits at Z = 7.5 mm above enclosure bottom (2.5 mm floor + 5.0 mm standoffs)
  - PCB top sits at Z = 9.01 mm (1.51 mm FR-4)
  - X offset from panel left edge = X_pcb_from_left + 4.0 mm (2.5 mm wall + 1.5 mm PCB clearance)
"""

from pathlib import Path
import ezdxf


CAD_DIR = Path(__file__).resolve().parent

PANEL_W = 108.0
PANEL_H = 28.0
X_OFF = 4.0        # Left outer wall (2.5mm) + PCB-to-wall clearance (1.5mm)
Z_PCB_BOT = 7.5    # Floor (2.5mm) + standoff (5.0mm)
Z_PCB_TOP = 9.01   # Z_PCB_BOT + 1.51mm FR-4


def add_rounded_rect(msp, x0, y0, w, h, r, layer):
    b = 0.41421356
    pts = [
        (x0 + r, y0, 0.0),
        (x0 + w - r, y0, b),
        (x0 + w, y0 + r, 0.0),
        (x0 + w, y0 + h - r, b),
        (x0 + w - r, y0 + h, 0.0),
        (x0 + r, y0 + h, b),
        (x0, y0 + h - r, 0.0),
        (x0, y0 + r, b),
    ]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})


def make_doc():
    doc = ezdxf.new("R2018")
    doc.units = ezdxf.units.MM
    doc.layers.add("OUTLINE", color=7)
    doc.layers.add("CUTOUTS", color=1)
    doc.layers.add("SILKSCREEN", color=3)
    doc.layers.add("CENTERLINES", color=5)
    return doc


def build_front_panel(path: Path) -> None:
    doc = make_doc()
    msp = doc.modelspace()
    add_rounded_rect(msp, 0.0, 0.0, PANEL_W, PANEL_H, 2.0, "OUTLINE")

    # Verified front cutouts from real KiCad PCB STEP measurements:
    #   J3 HP OUT:  X_pcb=22 -> X=26.0, Z_axis = Z_PCB_TOP + 2.6 = 11.6 mm, Ø8.2 mm
    #   D6 PWR LED: X_pcb=38 -> X=42.0, Z_axis = Z_PCB_TOP + 10.0 = 19.0 mm, Ø3.6 mm
    #   SW1 GAIN:   X_pcb=54 -> X=58.0, Z_axis = Z_PCB_TOP + 2.1 = 11.1 mm, 8.4 x 4.4 mm slot
    #   RV1 VOLUME: X_pcb=78 -> X=82.0, Z_axis = Z_PCB_TOP + 7.0 = 16.0 mm, Ø7.6 mm
    circles = [
        ("HP OUT 32R", X_OFF + 22.0, 11.6, 4.1),
        ("PWR",        X_OFF + 38.0, 19.0, 1.8),
        ("VOLUME",     X_OFF + 78.0, 16.0, 3.8),
    ]
    for label, cx, cz, rad in circles:
        msp.add_circle((cx, cz), radius=rad, dxfattribs={"layer": "CUTOUTS"})
        msp.add_line((cx - rad - 1.5, cz), (cx + rad + 1.5, cz), dxfattribs={"layer": "CENTERLINES"})
        msp.add_line((cx, cz - rad - 1.5), (cx, cz + rad + 1.5), dxfattribs={"layer": "CENTERLINES"})
        txt = msp.add_text(label, height=2.2, dxfattribs={"layer": "SILKSCREEN"})
        txt.set_placement((cx, 4.2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # DPDT Gain Slide Switch obround slot (8.4 x 4.4 mm)
    sw_cx, sw_cz = X_OFF + 54.0, 11.1
    add_rounded_rect(msp, sw_cx - 4.2, sw_cz - 2.2, 8.4, 4.4, 1.2, "CUTOUTS")
    txt = msp.add_text("GAIN 2x/5.7x", height=2.0, dxfattribs={"layer": "SILKSCREEN"})
    txt.set_placement((sw_cx, 4.2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    title = msp.add_text("32-OHM OP-AMP HEADPHONE AMP  V1  (FRONT PANEL)", height=2.1, dxfattribs={"layer": "SILKSCREEN"})
    title.set_placement((PANEL_W / 2.0, PANEL_H - 3.2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    doc.saveas(str(path))
    print(f"FRONT_DXF={path}")


def build_rear_panel(path: Path) -> None:
    doc = make_doc()
    msp = doc.modelspace()
    add_rounded_rect(msp, 0.0, 0.0, PANEL_W, PANEL_H, 2.0, "OUTLINE")

    # Looking straight at the REAR panel from outside -> X mirrors horizontally (PANEL_W - (X_OFF + x_pcb)):
    #   J1 12V DC (X_pcb=22 from front-left -> from rear-right = 26 -> rear-left X = 108 - 26 = 82.0 mm):
    #     10.2 x 11.6 mm opening centered at Z = Z_PCB_TOP + 6.5 = 15.5 mm
    #   J2 LINE IN (X_pcb=72 from front-left -> rear-left X = 108 - 76 = 32.0 mm):
    #     Ø8.2 mm opening centered at Z = Z_PCB_TOP + 2.6 = 11.6 mm
    dc_cx, dc_cz = PANEL_W - (X_OFF + 22.0), 15.5
    add_rounded_rect(msp, dc_cx - 5.1, dc_cz - 5.8, 10.2, 11.6, 1.2, "CUTOUTS")
    t1 = msp.add_text("12V DC IN (+CENTER)", height=2.1, dxfattribs={"layer": "SILKSCREEN"})
    t1.set_placement((dc_cx, 4.5), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    in_cx, in_cz = PANEL_W - (X_OFF + 72.0), 11.6
    msp.add_circle((in_cx, in_cz), radius=4.1, dxfattribs={"layer": "CUTOUTS"})
    t2 = msp.add_text("LINE IN (3.5mm)", height=2.1, dxfattribs={"layer": "SILKSCREEN"})
    t2.set_placement((in_cx, 4.5), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    title = msp.add_text("REAR PANEL — VIEWED FROM OUTSIDE", height=2.1, dxfattribs={"layer": "SILKSCREEN"})
    title.set_placement((PANEL_W / 2.0, PANEL_H - 3.2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    doc.saveas(str(path))
    print(f"REAR_DXF={path}")


if __name__ == "__main__":
    build_front_panel(CAD_DIR / "front_panel_v1.dxf")
    build_rear_panel(CAD_DIR / "rear_panel_v1.dxf")
