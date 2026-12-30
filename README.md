# 32 Ω Desktop Headphone Amplifier (V1 Open-Source Hardware Prototype)

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Status](https://img.shields.io/badge/Status-V1%20Prototype%20(Simulated%2C%20Pending%20Hardware%20Bring--up)-orange.svg)
![KiCad](https://img.shields.io/badge/EDA-KiCad%2010-314CB0.svg)
![SPICE](https://img.shields.io/badge/SPICE-Ngspice%2047-2EA043.svg)
![DRC](https://img.shields.io/badge/PCB%20DRC-0%20Errors%20%7C%200%20Unconnected-brightgreen.svg)

An open-source **V1 hardware prototype** of a single-supply 32 Ω stereo desktop headphone amplifier (**SPICE-simulated and EDA/CAD-verified; physical PCB fabrication and bench bring-up pending**). Starting from first-principles analog calculations, this project covers the complete open-source hardware workflow: **Ngspice 47 circuit simulation → KiCad 10 schematic & 2-layer PCB → Gerber fabrication files → Build123d parametric 3D enclosure (OpenCASCADE interference-checked) → AutoCAD 2D panel DXFs → Blender Cycles renders**.

All design sources use open formats (`.cir`, `.kicad_sch`, `.kicad_pcb`, `.dxf`, `.py`, `.step`, `.stl`).

![Hero Render](docs/images/blender_hero_v1.png)

---

## Design Specifications & Verification Summary (V1 Prototype)

> **Note**: All electrical performance figures below are **Ngspice 47 behavioral simulation results**, not bench oscilloscope/audio-analyzer measurements. PCB and mechanical audits are static software checks.

| Category | V1 Prototype Specification & Software Verification |
| :--- | :--- |
| **Circuit Architecture** | Dual `NE5532DR` stereo topology (`U1A/U1B` L/R gain stages + `U2A/U2B` independent buffered virtual grounds `VREF_L/VREF_R`) + discrete `SS8050/SS8550` Class-AB complementary emitter-follower buffer inside global negative feedback |
| **Power & Rail Filtering** | Single-supply `12 V DC` (`DC5521` barrel jack + `SS34` reverse-polarity Schottky) → split rails: stiff `V_PROT` (`~11.8 V` simulated for Class-AB collectors) + `VCC_CLEAN` (`47 Ω + 470 µF` RC filter, `fc = 7.2 Hz`, attenuating a 100 Hz `200 mVpp` adapter ripple to **`16.3 mVpp`, -21.8 dB** in simulation) |
| **Gain & Bandwidth (Sim)** | Fail-safe `DPDT` shunt gain switch: **High Gain `14.85 dB` (`5.53×`) / Low Gain `5.56 dB` (`1.90×`)** across 32 Ω; -3 dB bandwidth **`10.0 Hz – 199.5 kHz`** |
| **Distortion & Power (Sim)** | **`29.8 mW RMS @ 32 Ω`** with simulated **THD = `0.005%`** (vs. `18.57%` current-limited clipping for direct op-amp drive under the same load); Class-AB quiescent current `10.1 mA`/ch; simulated SOT-23 transistor dissipation `< 82 mW` (theoretical worst-case clipping max `114 mW` vs. `300 mW` package rating) |
| **PCB Audit (KiCad 10)** | `100.0 × 80.0 mm` 2-layer FR-4 (`1.6 mm`), mixed SMD/THT (`0805`, `SOIC-8`, `SOT-23`, THT connectors/electrolytics), persisted unbroken `B.Cu` `GND` plane; direct `kicad-cli pcb drc --schematic-parity` (without `--refill-zones`): **`0` DRC errors, `0` unconnected items, `0` schematic parity issues**, `52` non-electrical warnings (`49` silkscreen overlap/clearance + `3` footprint library diff notices) |
| **Enclosure Audit (OCCT)** | `108 × 88 × 28 mm` two-piece desktop enclosure (`2.5 mm` walls, 4× M3 PCB standoffs, top/side cooling louvers, Ø20 mm machined knob); OpenCASCADE 10-solid audit: **`0.000 mm³` interference, 100% mechanically connected** |

---

## Engineering Highlights

### 1. Ngspice 47 Circuit Simulation

Full V1 stereo split-rail verification — dual-gain Bode response, 1 kHz stereo waveforms into 32 Ω, and 100 Hz adapter ripple attenuation ([sim/03_v1_full_stereo_amp.cir](sim/03_v1_full_stereo_amp.cir)):

![V1 Full Stereo Verification](docs/images/v1_full_stereo_verification.png)

> Comparison study: driving 32 Ω headphones at high volume (`1.71 Vpk` / `53.4 mA` demand) with a direct current-limited op-amp (`32 mA` limit → hard clipping, simulated THD `18.57%`) vs. adding a Class-AB complementary buffer inside the feedback loop (simulated THD `< 0.001%`), see [sim/02_headphone_buffer_vs_direct.cir](sim/02_headphone_buffer_vs_direct.cir):

![Lab 2 Direct vs Class-AB](docs/images/lab2_direct_vs_class_ab_32ohm.png)

---

### 2. KiCad 10 2-Layer PCB & Raytraced 3D Views

* Detailed design calculations, BOM, and pre-fabrication notes: [docs/design_calc_and_bom.md](docs/design_calc_and_bom.md)
* Schematic PDF: [pcb/headphone_amp_v1_schematic.pdf](pcb/headphone_amp_v1_schematic.pdf)
* V1 prototype Gerber & Excellon drill package: [pcb/headphone_amp_v1_gerbers_jlc.zip](pcb/headphone_amp_v1_gerbers_jlc.zip) (exported from the zone-filled PCB with persisted `B.Cu` ground plane; inspect in a Gerber viewer before fabrication)

![KiCad 3D PCB Isometric](docs/images/pcb_3d_iso.png)
![KiCad 3D PCB Top](docs/images/pcb_3d_top.png)

---

### 3. ECAD–MCAD Enclosure (Build123d + AutoCAD DXF + Blender Cycles)

* 2D front & rear panel drawings (AutoCAD compatible): [cad/front_panel_v1.dxf](cad/front_panel_v1.dxf), [cad/rear_panel_v1.dxf](cad/rear_panel_v1.dxf)
* 3D-printable STL meshes: [cad/enclosure_base_v1.stl](cad/enclosure_base_v1.stl), [cad/enclosure_lid_v1.stl](cad/enclosure_lid_v1.stl), [cad/volume_knob_v1.stl](cad/volume_knob_v1.stl)
* Full 67-part electromechanical assembly STEP: [cad/headphone_amp_full_assembly_v1.step](cad/headphone_amp_full_assembly_v1.step)

![Exploded Assembly View](docs/images/blender_exploded_v1.png)

---

## Pre-Fabrication & Hardware Bring-Up Checklist

This repository captures a **simulated V1 prototype pending physical bring-up**. Before ordering boards or powering up real hardware, verify the following:

1. **`NE5532` Supply Voltage Margin**: Per the TI `NE5532` datasheet, the recommended minimum supply is `±5 V` (`10 V` single-supply equivalent). With a `12 V` input through `D1` (`SS34`) and `R1` (`47 Ω`), `VCC_CLEAN` settles around `11.3 V`, leaving only `1.3 V` margin above minimum. Use a regulated **`12–15 V DC`** supply for bring-up (if using `15 V`, verify `≥ 25 V` electrolytic voltage ratings, `R2` LED current, and `Q1–Q4` dissipation), or substitute a lower-voltage rail-to-rail audio op-amp.
2. **Power-On / Power-Off Transients**: Although `100 kΩ` anti-pop bleeders are placed across the outputs, charging the `470 µF` single-supply output coupling capacitors still produces a turn-on thump. Power the amplifier on and let it settle before plugging in headphones (a V2 revision can add a relay mute delay).
3. **Component Pinout & Physical Height Checks**:
   * Verify the pinout of your sourced dual-gang `RK097G` potentiometer with a multimeter against KiCad footprint `Potentiometer_Alps_RK097_Dual_Horizontal`.
   * Ensure the sourced `470 µF / 25 V` radial electrolytic capacitors (`C1, C2, C15, C16`) have body height **`≤ 12.5 mm`** (the enclosure lid inner flange sits `14.0 mm` above the PCB top face).
4. **PCB Silkscreen & Enclosure Fastening**:
   * Inspect `pcb/headphone_amp_v1_gerbers_jlc.zip` in a Gerber viewer before ordering, and optionally clean up the 49 cosmetic silkscreen overlap/clearance warnings in KiCad.
   * The V1 top lid uses a stepped `2.0 mm` alignment flange without dedicated lid-to-base screws; adding corner screw bosses is planned for V1.1/V2.
5. **SPICE Macromodel Scope**: `NE5532_SECT` is a behavioral single-pole current-limited macromodel and does not capture TI's transistor-level input offset, voltage/current noise spectral density, thermal drift, or board parasitics. Actual THD and noise floor must be verified on physical hardware.

---

## Repository Structure

```text
opamp-audio-amp/
├── .gitignore
├── LICENSE                                 # MIT License
├── README.md
├── requirements.txt                        # Python dependencies for SPICE plots & DXF export
├── docs/
│   ├── design_calc_and_bom.md              # Analytical derivations, BOM & pre-fab notes
│   ├── learning_checklist.md               # Analog electronics & PCB study lab checklist
│   └── images/                             # SPICE plots, KiCad 3D renders, Blender studio renders
├── sim/
│   ├── 01_headphone_preamp_32ohm.cir       # Lab 1: Single-supply 12V op-amp preamp into 32 Ohm
│   ├── 02_headphone_buffer_vs_direct.cir   # Lab 2: Direct op-amp vs. Class-AB buffer comparison
│   ├── 03_v1_full_stereo_amp.cir           # Full V1 stereo schematic SPICE deck
│   ├── analyze_amp.py                      # Batch Ngspice runner & plotter for Labs 1 & 2
│   └── verify_v1.py                        # Full V1 gain/BW/THD/ripple/thermal verification script
├── pcb/
│   ├── headphone_amp_v1.kicad_pro          # KiCad 10 project file (2-layer design rules)
│   ├── headphone_amp_v1.kicad_sch          # 0-electrical-error schematic
│   ├── headphone_amp_v1.kicad_pcb          # Zone-filled 2-layer PCB (0 DRC errors, 0 unconnected)
│   ├── headphone_amp_v1_schematic.pdf      # Exported schematic PDF
│   ├── headphone_amp_v1_pcb.step           # 58-part populated 3D PCB STEP
│   ├── headphone_amp_v1_gerbers_jlc.zip    # V1 prototype Gerber & Excellon drill archive
│   ├── gerbers/                            # Individual 11 Gerber & drill files
│   ├── build_schematic.py                  # Reference schematic generator (local Windows paths)
│   └── build_pcb.py                        # Reference 45-deg PCB router script (local Windows paths)
└── cad/
    ├── build_enclosure.py                  # Reference Build123d enclosure script (local paths)
    ├── make_front_panel_dxf.py             # Portable front/rear panel DXF generator
    ├── front_panel_v1.dxf / rear_panel_v1.dxf
    ├── enclosure_base_v1.stl / enclosure_lid_v1.stl / volume_knob_v1.stl
    ├── rubber_feet_v1.stl
    ├── headphone_amp_enclosure_v1.step     # Enclosure-only 3D STEP
    └── headphone_amp_full_assembly_v1.step # Full 67-part electromechanical assembly STEP
```

## Reproduction Guide

* **Prerequisites**: `Ngspice 47` (`ngspice_con` on `PATH`), `KiCad 10`, and `Python 3.10+` with packages from [requirements.txt](requirements.txt).
* **Re-run SPICE simulations and regenerate panel DXFs (portable relative paths)**:

```powershell
pip install -r requirements.txt
python sim/analyze_amp.py
python sim/verify_v1.py
python cad/make_front_panel_dxf.py
```

* **Open EDA / CAD files**: Open `pcb/headphone_amp_v1.kicad_pro` in KiCad 10; open `cad/front_panel_v1.dxf` and `cad/rear_panel_v1.dxf` in AutoCAD or any DXF viewer.
* *(Note: `pcb/build_schematic.py`, `pcb/build_pcb.py`, and `cad/build_enclosure.py` are reference generator scripts containing local `D:\` path constants from the author's machine. Update those path constants before re-running on another host, and remember to refill copper zones and save in KiCad before re-exporting Gerbers.)*

## License

Released under the [MIT License](LICENSE).
