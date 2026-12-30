# 32 Ω Desktop Headphone Amplifier — Engineering Study & Verification Checklist

Track hands-on simulation experiments, PCB design reviews, and ECAD–MCAD checks as you iterate on the amplifier.

## Module 1: Single-Supply Op-Amp Fundamentals
- [ ] **Virtual Ground Biasing (`Vref = Vcc/2`)**: Understand why single-supply `12 V` operation biases the AC audio center around `~5.65 V`, and why buffering `VREF_L` and `VREF_R` independently prevents loading collapse and L/R crosstalk.
- [ ] **Output Coupling Capacitor & Bass Roll-Off**: Calculate $f_{L,out} = \frac{1}{2\pi R_L C_{out}}$. Change `Cout` from `470 uF` to `10 uF` in `sim/01_headphone_preamp_32ohm.cir` and observe low-frequency attenuation between `20 Hz` and `200 Hz` in the Bode plot.
- [ ] **Anti-Pop Output Bleeder**: Verify why a `100 kΩ` resistor from the output side of `Cout` to `GND` keeps DC output at `0 V` when no headphones are plugged in.
- [ ] **Gain-Bandwidth Product (GBW)**: Increase `Rf` from `47 kΩ` to `470 kΩ` and confirm the -3 dB upper cutoff drops proportionally ($A_v \cdot f_{-3\text{dB}} \approx \text{GBW}$).

## Module 2: Low-Impedance Drive & Class-AB Output Buffer
- [ ] **Why Standard Op-Amps Clip Into 32 Ω at High Volume**: Compute peak current at `1.7 Vpk` into `32 Ω` (`53 mA`) vs. a typical `~30 mA` audio op-amp output current limit.
- [ ] **Direct Drive vs. Class-AB Buffer**: Run `sim/02_headphone_buffer_vs_direct.cir` and compare time-domain clipping and odd-order FFT harmonics (`THD = 18.57%` direct vs. `< 0.001%` buffered).
- [ ] **Crossover Distortion Experiment**: Temporarily short bias diodes `D1/D2` in Lab 2 to observe the classic zero-crossing deadband step of an unbiased Class-B stage.
- [ ] **Damping Factor & Output Impedance**: Check how the `1.0 Ω` isolation resistor balances capacitive-load stability against a `~32` damping factor into `32 Ω` headphones.

## Module 3: KiCad 10 Schematic & 2-Layer PCB Engineering
- [ ] **Symmetric Stereo Routing & Star-Ground Discipline**: Keep L/R signal paths compact and separated from power return currents over an unbroken bottom `B.Cu` `GND` plane.
- [ ] **Split Supply Filtering**: Compare single-rail (`4.7 Ω`) vs. split-rail (`V_PROT` + `47 Ω / 470 µF` `VCC_CLEAN`) 100 Hz ripple attenuation (`202.9 mVpp → 16.3 mVpp`).
- [ ] **Zone Fill Persistence & DRC**: Always refill copper zones and save `.kicad_pcb` before exporting Gerbers; confirm direct `kicad-cli pcb drc --schematic-parity` (without `--refill-zones`) reports `0` errors, `0` unconnected items, and `0` parity issues.

## Module 4: AutoCAD DXF + Build123d + Blender ECAD–MCAD Workflow
- [ ] **2D Panel Alignment**: Open `cad/front_panel_v1.dxf` and `cad/rear_panel_v1.dxf` in AutoCAD to verify cutout alignment against the physical PCB edge connectors.
- [ ] **3D Clearance & Thermal Headroom**: Verify the `14.0 mm` vertical budget above the PCB top face against actual sourced electrolytic capacitor heights (`≤ 12.5 mm`).
- [ ] **V1.1 / V2 Upgrades**: Add corner lid fastener screws, clean up the 49 cosmetic PCB silkscreen warnings, add a relay turn-on mute delay, and evaluate a `15 V` supply or rail-to-rail op-amp for higher headroom.
