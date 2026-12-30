"""
Parametric 3D Desktop Enclosure for the 32-Ohm Stereo Headphone Amplifier (V1).
Built with Build123d + OpenCASCADE, mating directly to the real KiCad 10 PCB
(`pcb/headphone_amp_v1_pcb.step`).

Exports:
  - `cad/headphone_amp_enclosure_v1.step` (enclosure base + top lid + machined volume knob + feet + RK097/DC5521 stand-ins)
  - `cad/enclosure_base_v1.stl` & `cad/enclosure_lid_v1.stl` & `cad/volume_knob_v1.stl` (ready to 3D print!)
  - `cad/headphone_amp_full_assembly_v1.step` (enclosure + real KiCad 58-part PCB assembly!)
"""

from pathlib import Path
from build123d import *

# --- Named Structural Parameters (mm) ---
PCB_W = 100.0
PCB_D = 80.0
PCB_T = 1.51
PCB_CLEARANCE = 1.5

WALL_T = 2.5
FLOOR_T = 2.5
LID_T = 3.0
STANDOFF_H = 5.0          # Clears 1.70 mm bottom solder leads by 3.30 mm
INNER_W = PCB_W + 2 * PCB_CLEARANCE   # 103.0 mm
INNER_D = PCB_D + 2 * PCB_CLEARANCE   # 83.0 mm
OUTER_W = INNER_W + 2 * WALL_T        # 108.0 mm
OUTER_D = INNER_D + 2 * WALL_T        # 88.0 mm
BASE_H = 25.0             # Inner ceiling at 25.0 mm (tallest LED at 21.0 mm -> 4.0 mm headroom)
OUTER_H = BASE_H + LID_T  # 28.0 mm
CORNER_R = 4.0

Z_PCB_BOT = FLOOR_T + STANDOFF_H      # 7.50 mm
Z_PCB_TOP = Z_PCB_BOT + PCB_T         # 9.01 mm

# Connector coordinates in PCB-centered frame (Front = -Y, Rear = +Y)
HP_OUT_X, HP_OUT_Z = -28.0, 11.6
LED_X, LED_Z = -12.0, 19.0
GAIN_X, GAIN_Z = +4.0, 11.1
VOL_X, VOL_Z = +28.0, 16.0

DC_IN_X, DC_IN_Z = -28.0, 15.5
LINE_IN_X, LINE_IN_Z = +22.0, 11.6

STANDOFF_XY = [(-45.0, -35.0), (45.0, -35.0), (-45.0, 35.0), (45.0, 35.0)]
FEET_XY = [(-40.0, -30.0), (40.0, -30.0), (-40.0, 30.0), (40.0, 30.0)]

CAD_DIR = Path(r"D:\EE-Projects\opamp-audio-amp\cad")
PCB_STEP = Path(r"D:\EE-Projects\opamp-audio-amp\pcb\headphone_amp_v1_pcb.step")


def make_enclosure_base() -> Solid:
    with BuildPart() as bp:
        # Outer body with rounded vertical corners
        with BuildSketch(Plane.XY):
            RectangleRounded(OUTER_W, OUTER_D, CORNER_R)
        extrude(amount=BASE_H)

        # Hollow inner cavity leaving FLOOR_T bottom and WALL_T side walls
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            RectangleRounded(INNER_W, INNER_D, max(1.0, CORNER_R - WALL_T))
        extrude(amount=BASE_H - FLOOR_T + 1.0, mode=Mode.SUBTRACT)

        # 4x Integrated M3 PCB Mounting Standoffs (floor Z=2.5 to PCB bottom Z=7.5)
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations(*STANDOFF_XY):
                Circle(3.5)
        extrude(amount=STANDOFF_H)

        # M3 blind/through fastener bores inside standoffs (Ø3.2 mm clearance)
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.5)):
            with Locations(*STANDOFF_XY):
                Circle(1.6)
        extrude(amount=STANDOFF_H + 0.5, mode=Mode.SUBTRACT)

        # --- FRONT PANEL CUTOUTS (at Y = -OUTER_D/2 = -44.0, normal z_dir = -Y outward) ---
        front_plane = Plane(origin=(0.0, -OUTER_D / 2.0, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(front_plane):
            with Locations((HP_OUT_X, HP_OUT_Z)):
                Circle(4.2)  # Ø8.4 mm 3.5mm headphone plug clearance
            with Locations((LED_X, LED_Z)):
                Circle(1.9)  # Ø3.8 mm 3mm LED lens aperture
            with Locations((GAIN_X, GAIN_Z)):
                SlotOverall(8.4, 4.4)  # DPDT Gain slide switch cutout
            with Locations((VOL_X, VOL_Z)):
                Circle(3.9)  # Ø7.8 mm RK097 pot bushing clearance
        extrude(amount=-(WALL_T + 2.0), mode=Mode.SUBTRACT)

        # --- REAR PANEL CUTOUTS (at Y = +OUTER_D/2 = +44.0, z_dir = -Y inward) ---
        rear_plane = Plane(origin=(0.0, OUTER_D / 2.0, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(rear_plane):
            with Locations((DC_IN_X, DC_IN_Z)):
                RectangleRounded(10.4, 11.8, 1.2)  # DC5521 barrel jack opening
            with Locations((LINE_IN_X, LINE_IN_Z)):
                Circle(4.2)  # Ø8.4 mm 3.5mm line-in jack clearance
        extrude(amount=(WALL_T + 2.0), mode=Mode.SUBTRACT)

        # --- SIDE COOLING VENTS ABOVE CLASS-AB OUTPUT STAGES ---
        vent_ys = [-20.0, -10.0, 0.0, 10.0, 20.0]
        for side_sign in (-1.0, 1.0):
            side_plane = Plane(origin=(side_sign * OUTER_W / 2.0, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
            with BuildSketch(side_plane):
                with Locations(*[(vy, 18.0) for vy in vent_ys]):
                    SlotOverall(7.0, 2.4)
            extrude(amount=-side_sign * (WALL_T + 2.0), mode=Mode.SUBTRACT)

        # Crisp 0.8 mm bottom external chamfer
        bottom_edges = bp.edges().filter_by_position(Axis.Z, -0.1, 0.1)
        chamfer(bottom_edges, length=0.8)

    base = bp.part
    base.label = "enclosure_base"
    return base


def make_enclosure_lid() -> Solid:
    with BuildPart() as bp:
        # Outer flush top plate sitting at Z = [BASE_H, OUTER_H]
        with BuildSketch(Plane.XY.offset(BASE_H)):
            RectangleRounded(OUTER_W, OUTER_D, CORNER_R)
        extrude(amount=LID_T)

        # Stepped inner alignment flange engaging base cavity (0.25 mm clearance)
        lip_w = INNER_W - 0.5
        lip_d = INNER_D - 0.5
        lip_t = 1.8
        lip_h = 2.0
        with BuildSketch(Plane.XY.offset(BASE_H)):
            RectangleRounded(lip_w, lip_d, max(0.8, CORNER_R - WALL_T - 0.25))
            RectangleRounded(lip_w - 2 * lip_t, lip_d - 2 * lip_t, max(0.5, CORNER_R - WALL_T - 2.0), mode=Mode.SUBTRACT)
        extrude(amount=-lip_h)

        # Subtle top ventilation louver slots over Left & Right Class-AB stages
        with BuildSketch(Plane.XY.offset(OUTER_H)):
            for lx in (-34.0, 34.0):
                with Locations(*[(lx, ly) for ly in (-16.0, -8.0, 0.0, 8.0, 16.0)]):
                    SlotOverall(14.0, 2.2)
        extrude(amount=-(LID_T + 1.0), mode=Mode.SUBTRACT)

        # Crisp 0.9 mm top outer perimeter chamfer
        top_outer = bp.edges().filter_by_position(Axis.Z, OUTER_H - 0.1, OUTER_H + 0.1).sort_by(SortBy.LENGTH)[-8:]
        # Use bounding-box outer edges strictly (skip vent slot edges)
        outer_top_edges = [
            e for e in bp.edges().filter_by_position(Axis.Z, OUTER_H - 0.1, OUTER_H + 0.1)
            if abs(e.bounding_box().min.X) > 45.0 or abs(e.bounding_box().max.X) > 45.0
            or abs(e.bounding_box().min.Y) > 35.0 or abs(e.bounding_box().max.Y) > 35.0
        ]
        chamfer(outer_top_edges, length=0.9)

    lid = bp.part
    lid.label = "enclosure_lid"
    return lid


def make_volume_knob() -> Solid:
    """Machined Ø20 mm aluminum audio volume knob seated cleanly in front of panel."""
    knob_r = 10.0
    knob_len = 14.0
    y_back = -(OUTER_D / 2.0) - 1.5  # Y = -45.5 mm (1.5 mm crisp reveal gap in front of panel)
    with BuildPart() as bp:
        knob_plane = Plane(origin=(0.0, y_back, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(knob_plane):
            with Locations((VOL_X, VOL_Z)):
                Circle(knob_r)
        extrude(amount=knob_len)  # Y = -45.5 to -59.5 mm

        # Rear shaft bore (Ø6.0 mm exact slip-fit contact onto Ø6.0 mm pot shaft)
        with BuildSketch(knob_plane):
            with Locations((VOL_X, VOL_Z)):
                Circle(3.0)
        extrude(amount=10.0, mode=Mode.SUBTRACT)

        # Front face bevel chamfer (1.2 mm)
        front_y = y_back - knob_len
        front_edges = bp.edges().filter_by_position(Axis.Y, front_y - 0.1, front_y + 0.1)
        chamfer(front_edges, length=1.2)

        # Subtle machined pointer groove on top of knob (12 o'clock marker)
        with BuildSketch(Plane.XY.offset(VOL_Z + knob_r - 0.6)):
            with Locations((VOL_X, front_y + 4.5)):
                Rectangle(1.2, 5.5)
        extrude(amount=1.5, mode=Mode.SUBTRACT)

    knob = bp.part
    knob.label = "volume_knob"
    return knob


def make_pot_shaft_and_body() -> Solid:
    """Alps RK097G body + shaft seated on PCB top (since KiCad 10 lacked RK097 .step)."""
    with BuildPart() as bp:
        # Pot body seated on PCB top (Z=9.01..20.01), X=+28, Y=-36.0..-25.0
        with Locations((VOL_X, -30.5, Z_PCB_TOP + 5.5)):
            Box(9.5, 11.0, 11.0)
        # Threaded bushing + shaft extending forward (-Y) through front panel into knob bore
        shaft_plane = Plane(origin=(0.0, -36.0, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(shaft_plane):
            with Locations((VOL_X, VOL_Z)):
                Circle(3.0)
        extrude(amount=19.0)  # Y = -36.0 to -55.0 (seated cleanly inside knob bore!)
    pot = bp.part
    pot.label = "pot_rk097"
    return pot


def make_dc_jack_body() -> Solid:
    """DC5521 barrel jack body seated on PCB top at rear-left (since KiCad 10 lacked PJ-102AH .step)."""
    with BuildPart() as bp:
        with Locations((DC_IN_X, 32.5, Z_PCB_TOP + 5.5)):
            Box(9.0, 14.0, 11.0)
        # Rear barrel bore entering from Y=+39.5 inward (-Y)
        rear_p = Plane(origin=(0.0, 39.5, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(rear_p):
            with Locations((DC_IN_X, DC_IN_Z)):
                Circle(2.75)
        extrude(amount=9.0, mode=Mode.SUBTRACT)
    dc = bp.part
    dc.label = "dc5521_jack"
    return dc


def make_rubber_feet() -> list[Solid]:
    feet = []
    for idx, (fx, fy) in enumerate(FEET_XY, start=1):
        with BuildPart() as bp:
            with BuildSketch(Plane.XY):
                with Locations((fx, fy)):
                    Circle(5.0)
            extrude(amount=-2.0)
        f = bp.part
        f.label = f"rubber_foot_{idx}"
        feet.append(f)
    return feet


base = make_enclosure_base()
lid = make_enclosure_lid()
knob = make_volume_knob()
pot = make_pot_shaft_and_body()
dc_jack = make_dc_jack_body()
feet = make_rubber_feet()

# Save individual 3D-printable STL parts cleanly
CAD_DIR.mkdir(parents=True, exist_ok=True)
export_stl(base, str(CAD_DIR / "enclosure_base_v1.stl"))
export_stl(lid, str(CAD_DIR / "enclosure_lid_v1.stl"))
export_stl(knob, str(CAD_DIR / "volume_knob_v1.stl"))

# Save clean multi-part assembly STEP (enclosure + PCB) for CAD Viewport & Blender!
enclosure_parts = [base, lid, knob, pot, dc_jack] + feet
enclosure_compound = Compound(children=enclosure_parts, label="headphone_amp_enclosure_v1")
export_step(enclosure_compound, str(CAD_DIR / "headphone_amp_enclosure_v1.step"))

if PCB_STEP.exists():
    pcb_raw = import_step(str(PCB_STEP))
    pcb_placed = pcb_raw.move(Location((-150.0, 140.0, Z_PCB_BOT)))
    pcb_placed.label = "pcb_v1"
    export_stl(pcb_placed, str(CAD_DIR / "pcb_v1.stl"))
    full_asm = Compound(children=enclosure_parts + [pcb_placed], label="headphone_amp_full_assembly_v1")
    export_step(full_asm, str(CAD_DIR / "headphone_amp_full_assembly_v1.step"))

# Export pot & dc_jack & feet STLs for crisp multi-material Blender studio rendering
export_stl(pot, str(CAD_DIR / "pot_rk097_v1.stl"))
export_stl(dc_jack, str(CAD_DIR / "dc5521_jack_v1.stl"))
export_stl(Compound(children=feet), str(CAD_DIR / "rubber_feet_v1.stl"))

# Audit enclosure + PCB substrate together (base, lid, knob, pot, dc_jack, feet, pcb_board)
with BuildPart() as pcb_plate_bp:
    with BuildSketch(Plane.XY.offset(Z_PCB_BOT)):
        RectangleRounded(PCB_W, PCB_D, 2.0)
        with Locations(*STANDOFF_XY):
            Circle(1.6, mode=Mode.SUBTRACT)
    extrude(amount=PCB_T)
pcb_plate = pcb_plate_bp.part
pcb_plate.label = "pcb_substrate"

result = Compound(children=[base, lid, pcb_plate, pot, dc_jack, knob] + feet, label="headphone_amp_enclosure_audit")
