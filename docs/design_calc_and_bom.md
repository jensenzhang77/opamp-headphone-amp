# V1 Prototype Design Calculations & BOM (32 Ω Stereo Desktop Headphone Amplifier)

> **Prototype Status Notice**: This document records first-principles hand calculations, **Ngspice 47 behavioral simulation results**, the KiCad 10 component & footprint bill of materials, and pre-fabrication checks for the **V1 open-source prototype**. Physical PCB fabrication and bench measurements have not yet been performed; all electrical figures below are analytical or simulated.

---

## 1. Architecture & Analytical / SPICE Verification

* **Channel Configuration**: Symmetric stereo (Left / Right) with a front-panel dual-gang `RK097G` `10 kΩ` logarithmic volume potentiometer and a `DPDT` fail-safe 2-position gain switch.
* **Power Input & Split Audio Rails**: Single-supply `12 V DC` (`DC5521` barrel jack) → `SS34` reverse-polarity Schottky diode → split rail distribution:
  * **`V_PROT` (stiff power rail, `~11.8 V` simulated)**: Buffered by `C1 = 470 µF`, dedicated to the Class-AB collector current pulses so heavy low-impedance headphone loads do not modulate the small-signal op-amp supply.
  * **`VCC_CLEAN` (quiet small-signal rail, `~11.3 V` simulated)**: Filtered via `R1 = 47 Ω` + `C2 = 470 µF` ($f_c = \frac{1}{2\pi \times 47 \times 470\,\mu\text{F}} \approx 7.2\text{ Hz}$). In Ngspice simulation, a `200 mVpp` 100 Hz adapter ripple is attenuated to **`16.3 mVpp` (-21.8 dB)** on `VCC_CLEAN`.
* **Dual Independent Buffered Virtual Grounds (`U2A / U2B`, `NE5532DR`)**:
  * A single low-noise divider (`R3 = 10 kΩ`, `R4 = 10 kΩ`, bypassed by `C3 = 100 µF`, $f_c = 0.32\text{ Hz}$) drives `U2A` → `VREF_L` and `U2B` → `VREF_R` (both simulated at `5.652 V`).
  * **Benefits**: Consolidates the BOM to one op-amp part number (`2× NE5532DR`), leaves zero floating op-amp sections, and isolates L/R reference currents to minimize virtual-ground crosstalk.
* **Fail-Safe Gain Switching (`SW1`, DPDT)**:
  * `Rf_base = 47 kΩ` (paralleled with `15 pF` phase-lead compensation) remains permanently connected across the feedback loop; `SW1` switches `Rf_shunt = 12 kΩ` in parallel:
    * **High Gain (switch open)**: $A_v = 1 + 47/10 = 5.70\times$; including the `1.0 Ω` output isolation divider ($32/33$) gives **`14.85 dB`** analytical (Ngspice simulated: **`14.85 dB`**).
    * **Low Gain (switch closed)**: $R_f = 47\text{k} \parallel 12\text{k} = 9.56\text{ k}\Omega \implies A_v = 1.956\times$; including $32/33$ gives **`5.56 dB`** analytical (Ngspice simulated: **`5.56 dB`**).
  * Because `Rf_base` never disconnects during break-before-make switching transitions, the op-amp never jumps open-loop.
* **Class-AB Complementary Output Buffer (Inside Global Feedback)**:
  * Each channel uses `SS8050` (NPN) + `SS8550` (PNP) emitter followers, `2× 1N4148W` bias diodes, and `2× 2.2 Ω` emitter ballast resistors wrapped inside `U1`'s global negative feedback loop.
  * Simulated quiescent current $I_Q = 10.1\text{ mA}$/ch; simulated THD into `32 Ω` at `29.8 mW RMS` is **`0.005%`** (behavioral model; verify on real hardware).
* **Output Coupling & Thermal Budget**:
  * Output coupling capacitor `Cout = 470 µF / 25 V` into `32 Ω` gives simulated lower -3 dB cutoff **`10.0 Hz`** (`< 20 Hz` audio floor).
  * `100 kΩ` output bleeder resistor keeps the outer side of `Cout` referenced to `GND` at idle, while `1.0 Ω` series output resistor stabilizes capacitive headphone cables (damping factor `≈ 32` into `32 Ω`).
  * Thermal dissipation: at `29.8 mW @ 32 Ω` continuous sine wave in simulation, per-transistor dissipation is **`81.9 mW`** (`Q1`) / **`74.7 mW`** (`Q2`), with theoretical worst-case clipping dissipation $P_{max} = V_{rail}^2 / (\pi^2 R_L) \approx 114\text{ mW}$ — well within a standard `300 mW` `SOT-23` package rating.

---

## 2. Pre-Fabrication & Procurement Checklist

1. **`NE5532` Supply Voltage Margin (TI Datasheet Check)**: TI recommends a minimum supply of `±5 V` (`10 V` single-supply equivalent) for the `NE5532`. At `12 V` nominal input, `VCC_CLEAN ≈ 11.3 V` leaves `1.3 V` margin above the lower spec limit. Use a regulated **`12–15 V DC`** adapter for bench testing (if running `15 V`, verify `≥ 25 V` cap ratings, `R2` LED current, and `Q1–Q4` temperature rise), or consider a lower-voltage rail-to-rail audio op-amp.
2. **Power-On / Power-Off Transients**: Charging the `470 µF` single-supply output coupling capacitors causes a turn-on transient despite the `100 kΩ` bleeder. Power on the amplifier before plugging in headphones during initial bring-up (relay mute delay recommended for V2).
3. **`RV1` Dual Potentiometer Pinout**: Verify the pin ordering of your purchased `RK097G` potentiometer with a multimeter against KiCad footprint `Potentiometer_Alps_RK097_Dual_Horizontal` before soldering.
4. **Electrolytic Capacitor Height Limit**: Clearance from the PCB top surface (`Z = 9.01 mm`) to the enclosure lid inner alignment lip (`Z = 23.00 mm`) is `14.0 mm`. Source `470 µF / 25 V` (or `16 V` for `12 V` supply) radial electrolytics with body height **`≤ 12.5 mm`** (e.g., `Ø8 × 11.5 mm` or `Ø8 × 12 mm`).
5. **PCB Verification Summary**: The `B.Cu` `GND` zone has been refilled and saved to `pcb/headphone_amp_v1.kicad_pcb`. Direct `kicad-cli pcb drc --schematic-parity` (without `--refill-zones`) reports `0` errors, `0` unconnected items, `0` parity issues, and `52` non-electrical warnings (`49` silkscreen overlap/clearance + `3` footprint library diff notices on `J2`, `J3`, `RV1` from moving internal `Edge.Cuts` guides to `Eco1.User` and aligning BOM flags). Inspect `pcb/headphone_amp_v1_gerbers_jlc.zip` in a Gerber viewer and optionally tidy silkscreen before physical fabrication.

---

## 3. Bill of Materials (BOM — Mixed SMD / THT)

| RefDes | Qty | Value / Part | KiCad 10 Footprint | Function |
| :--- | :---: | :--- | :--- | :--- |
| `U1, U2` | 2 | `NE5532DR` (Dual Audio Op-Amp) | `Package_SO:SOIC-8_3.9x4.9mm_P1.27mm` | `U1`: L/R amp; `U2`: independent `VREF_L`/`VREF_R` buffers |
| `Q1, Q3` | 2 | `SS8050` (NPN, 1.5 A, 25 V) | `Package_TO_SOT_SMD:SOT-23` | L/R Class-AB upper push-pull transistors |
| `Q2, Q4` | 2 | `SS8550` (PNP, 1.5 A, 25 V) | `Package_TO_SOT_SMD:SOT-23` | L/R Class-AB lower push-pull transistors |
| `D1` | 1 | `SS34` (Schottky, 40 V, 3 A) | `Diode_SMD:D_SMA` | 12 V reverse-polarity protection |
| `D2, D3, D4, D5` | 4 | `1N4148W` (Switching Diode) | `Diode_SMD:D_SOD-123` | L/R Class-AB `Vbe` bias network |
| `D6` | 1 | 3 mm Green Horizontal LED | `LED_THT:LED_D3.0mm_Horizontal_O1.27mm_Z10.0mm` | Front-panel power indicator |
| `J1` | 1 | `DC5521` Horizontal Barrel Jack | `Connector_BarrelJack:BarrelJack_CUI_PJ-102AH_Horizontal` | Rear 12 V DC power input |
| `J2, J3` | 2 | 3.5 mm Stereo Horizontal TRS Jack | `Connector_Audio:Jack_3.5mm_CUI_SJ1-3523N_Horizontal` | `J2`: rear line input; `J3`: front 32 Ω headphone output |
| `RV1` | 1 | `RK097G` Dual 10 kΩ Log Pot | `Potentiometer_THT:Potentiometer_Alps_RK097_Dual_Horizontal` | Front-panel stereo volume control (verify pinout) |
| `SW1` | 1 | `JS202011AQN` Right-Angle DPDT | `Button_Switch_THT:SW_CK_JS202011AQN_DPDT_Angled` | Front-panel synchronized L/R gain switch |
| `C1, C2, C15, C16` | 4 | `470 µF / 25 V` Radial (`H ≤ 12.5 mm`) | `Capacitor_THT:CP_Radial_D8.0mm_P3.50mm` | `C1/C2`: dual-stage rail bulk; `C15/C16`: L/R output coupling |
| `C3` | 1 | `100 µF / 16 V` Radial Electrolytic | `Capacitor_THT:CP_Radial_D6.3mm_P2.50mm` | Virtual-ground divider low-pass bypass (`0.32 Hz`) |
| `C8, C9` | 2 | `10 µF / 16 V` Radial Electrolytic | `Capacitor_THT:CP_Radial_D6.3mm_P2.50mm` | L/R input AC coupling |
| `C11, C12` | 2 | `22 µF / 16 V` Radial Electrolytic | `Capacitor_THT:CP_Radial_D6.3mm_P2.50mm` | L/R feedback DC blocking (unity DC gain) |
| `C4, C5, C6` | 3 | `100 nF / 50 V` X7R Ceramic | `Capacitor_SMD:C_0805_2012Metric` | Local high-frequency rail decoupling (`V_PROT`, `U1`, `U2`) |
| `C7, C10` | 2 | `220 pF / 50 V` C0G/NP0 Ceramic | `Capacitor_SMD:C_0805_2012Metric` | L/R input RF/EMI filter (`723 kHz`) |
| `C13, C14` | 2 | `15 pF / 50 V` C0G/NP0 Ceramic | `Capacitor_SMD:C_0805_2012Metric` | L/R feedback phase-lead stability compensation |
| `R1` | 1 | `47 Ω` 1% (0.25 W) | `Resistor_SMD:R_0805_2012Metric` | `V_PROT → VCC_CLEAN` RC supply filter resistor |
| `R2` | 1 | `1.8 kΩ` 1% | `Resistor_SMD:R_0805_2012Metric` | Power LED current limiter (`~5.5 mA`) |
| `R3, R4, R11, R12` | 4 | `10 kΩ` 1% | `Resistor_SMD:R_0805_2012Metric` | `R3/R4`: virtual ground divider; `R11/R12`: L/R `Rg` |
| `R5, R6, R23, R24` | 4 | `100 kΩ` 1% | `Resistor_SMD:R_0805_2012Metric` | `R5/R6`: input bias to `Vref`; `R23/R24`: anti-pop bleeders |
| `R7, R8, R15–R18` | 6 | `1.0 kΩ` 1% | `Resistor_SMD:R_0805_2012Metric` | `R7/R8`: input RF series; `R15–R18`: Class-AB diode bias |
| `R9, R10` | 2 | `47 kΩ` 1% | `Resistor_SMD:R_0805_2012Metric` | L/R permanent feedback resistor `Rf_base` |
| `R13, R14` | 2 | `12 kΩ` 1% | `Resistor_SMD:R_0805_2012Metric` | L/R switchable low-gain shunt `Rf_shunt` |
| `R19, R20, R21, R22` | 4 | `2.2 Ω` 1% | `Resistor_SMD:R_0805_2012Metric` | Class-AB emitter ballast / thermal stability resistors |
| `R25, R26` | 2 | `1.0 Ω` 1% | `Resistor_SMD:R_0805_2012Metric` | Capacitive headphone cable isolation resistors |
| `H1, H2, H3, H4` | 4 | M3 Mounting Hole (Ø3.2 mm, DNP) | `MountingHole:MountingHole_3.2mm_M3_DIN965_Pad` | Corner chassis standoffs (tied to `GND`) |
