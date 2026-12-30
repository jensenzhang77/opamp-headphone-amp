"""
Verify the complete V1 Stereo 32-Ohm Desktop Headphone Amplifier in Ngspice 47:
  - Both gain settings simultaneously (Left = High Gain 5.7x, Right = Low Gain 1.96x)
  - Real DC operating point, quiescent Class-AB current, and transistor thermal dissipation
  - AC Bode magnitude + phase for both gain modes
  - Transient THD%, peak headphone power, and 100 Hz power-supply ripple attenuation
Saves `docs/images/v1_full_stereo_verification.png`.
"""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analyze_amp import find_ngspice, run_deck, compute_thd_and_fft, ROOT, SIM_DIR, IMG_DIR


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    ng = find_ngspice()
    plots, _ = run_deck(ng, SIM_DIR / "03_v1_full_stereo_amp.cir")

    op = next(p for p in plots if "operating" in p["plotname"].lower())
    ac = next(p for p in plots if "ac" in p["plotname"].lower())
    tr = next(p for p in plots if "transient" in p["plotname"].lower())

    # DC operating point & quiescent Class-AB check
    vcc_dc = float(np.real(op["signals"]["v(vcc)"][0]))
    vref_l_dc = float(np.real(op["signals"]["v(vref_l)"][0]))
    vref_r_dc = float(np.real(op["signals"]["v(vref_r)"][0]))
    iq_l_ma = float(np.real(op["signals"]["v(emp_l)"][0] - op["signals"]["v(buf_l)"][0]) / 2.2 * 1e3)
    iq_r_ma = float(np.real(op["signals"]["v(emp_r)"][0] - op["signals"]["v(buf_r)"][0]) / 2.2 * 1e3)
    i_supply_dc_ma = float(-np.real(op["signals"]["i(v_dc)"][0]) * 1e3)

    # AC Bode for High Gain (Left) and Low Gain (Right)
    freq = np.real(ac["signals"]["frequency"])
    mag_hi = 20.0 * np.log10(np.maximum(np.abs(ac["signals"]["v(vout_l)"]), 1e-15))
    mag_lo = 20.0 * np.log10(np.maximum(np.abs(ac["signals"]["v(vout_r)"]), 1e-15))

    g_hi_1k = float(np.interp(1000.0, freq, mag_hi))
    g_lo_1k = float(np.interp(1000.0, freq, mag_lo))
    below_hi = np.where((freq < 1000.0) & (mag_hi <= g_hi_1k - 3.0))[0]
    above_hi = np.where((freq > 1000.0) & (mag_hi <= g_hi_1k - 3.0))[0]
    fl_hi = float(freq[below_hi[-1]])
    fh_hi = float(freq[above_hi[0]])

    # Transient steady-state waveforms & thermal dissipation
    t = np.real(tr["signals"]["time"])
    vout_l = np.real(tr["signals"]["v(vout_l)"])
    vout_r = np.real(tr["signals"]["v(vout_r)"])
    vcc_tr = np.real(tr["signals"]["v(vcc)"])
    vin_dc_tr = np.real(tr["signals"]["v(vin_dc)"])

    # Transistor instantaneous power for Q1_L & Q2_L (worst-case active channel, collector on v_prot)
    ic_q1_l = np.maximum(0.0, (np.real(tr["signals"]["v(emp_l)"]) - np.real(tr["signals"]["v(buf_l)"])) / 2.2)
    vce_q1_l = np.real(tr["signals"]["v(v_prot)"]) - np.real(tr["signals"]["v(emp_l)"])
    p_q1_l_mw = float(np.mean(vce_q1_l * ic_q1_l) * 1e3)

    ic_q2_l = np.maximum(0.0, (np.real(tr["signals"]["v(buf_l)"]) - np.real(tr["signals"]["v(emn_l)"])) / 2.2)
    vce_q2_l = np.real(tr["signals"]["v(emn_l)"])
    p_q2_l_mw = float(np.mean(vce_q2_l * ic_q2_l) * 1e3)

    _, _, thd_l = compute_thd_and_fft(t, vout_l, f0=1000.0)
    _, _, thd_r = compute_thd_and_fft(t, vout_r, f0=1000.0)

    vrms_l = float(np.sqrt(np.mean((vout_l - np.mean(vout_l)) ** 2)))
    vrms_r = float(np.sqrt(np.mean((vout_r - np.mean(vout_r)) ** 2)))
    p_hp_l_mw = (vrms_l ** 2 / 32.0) * 1e3
    p_hp_r_mw = (vrms_r ** 2 / 32.0) * 1e3

    # Plot 3-panel engineering verification summary
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6), dpi=160)
    fig.suptitle("V1 Stereo 32-Ohm Desktop Headphone Amp — Complete Circuit Verification (Ngspice 47)", fontsize=12.5, fontweight="bold")

    ax = axes[0]
    ax.semilogx(freq, mag_hi, color="#1f6feb", lw=2.0, label=f"High Gain (SW Open): {g_hi_1k:.2f} dB")
    ax.semilogx(freq, mag_lo, color="#2ea043", lw=2.0, label=f"Low Gain (SW Closed): {g_lo_1k:.2f} dB")
    ax.axvspan(20, 20000, color="#6e7781", alpha=0.10, label="Audible Band (20 Hz - 20 kHz)")
    ax.set_xlim(1, 5e6)
    ax.set_ylim(-10, 20)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Gain (dB)")
    ax.set_title(f"Dual-Gain Bode (fL={fl_hi:.1f} Hz, fH={fh_hi/1e3:.0f} kHz)")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(loc="lower left", fontsize=8.0)

    ax = axes[1]
    win = (t >= 0.020) & (t <= 0.024)
    ax.plot(t[win] * 1e3, vout_l[win], color="#1f6feb", lw=2.0, label=f"L High Gain: {p_hp_l_mw:.1f} mW, THD={thd_l:.3f}%")
    ax.plot(t[win] * 1e3, vout_r[win], color="#2ea043", lw=2.0, label=f"R Low Gain: {p_hp_r_mw:.1f} mW, THD={thd_r:.3f}%")
    ax.set_ylim(-1.85, 2.35)
    ax.set_xlabel("Time (ms)")
    ax.set_ylabel("32-Ohm Headphone Output (V)")
    ax.set_title(f"Stereo 1 kHz Output (Vref={vref_l_dc:.2f} V, Iq={iq_l_ma:.1f} mA)")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", fontsize=8.0)

    ax = axes[2]
    ax.plot(t * 1e3, (vin_dc_tr - np.mean(vin_dc_tr)) * 1e3, color="#d73a49", ls="--", lw=1.4, label=f"12V Adapter Ripple ({np.ptp(vin_dc_tr)*1e3:.0f} mVpp)")
    ax.plot(t * 1e3, (vcc_tr - np.mean(vcc_tr)) * 1e3, color="#8250df", lw=2.0, label=f"Filtered Vcc Rail ({np.ptp(vcc_tr)*1e3:.1f} mVpp)")
    ax.set_ylim(-130, 165)
    ax.set_xlabel("Time (ms)")
    ax.set_ylabel("AC Ripple (mV)")
    ax.set_title(f"Supply Filtering & Thermal (Q1={p_q1_l_mw:.0f} mW, Q2={p_q2_l_mw:.0f} mW)")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", fontsize=8.0)

    plt.tight_layout()
    out_png = IMG_DIR / "v1_full_stereo_verification.png"
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)

    summary = {
        "vcc_dc_v": round(vcc_dc, 3),
        "vref_l_dc_v": round(vref_l_dc, 3),
        "vref_r_dc_v": round(vref_r_dc, 3),
        "iq_l_ma": round(iq_l_ma, 2),
        "iq_r_ma": round(iq_r_ma, 2),
        "i_supply_dc_ma": round(i_supply_dc_ma, 2),
        "gain_hi_1k_db": round(g_hi_1k, 2),
        "gain_lo_1k_db": round(g_lo_1k, 2),
        "fl_hi_hz": round(fl_hi, 2),
        "fh_hi_khz": round(fh_hi / 1e3, 1),
        "p_hp_l_mw": round(p_hp_l_mw, 2),
        "p_hp_r_mw": round(p_hp_r_mw, 2),
        "thd_l_pct": round(thd_l, 4),
        "thd_r_pct": round(thd_r, 4),
        "p_q1_l_mw": round(p_q1_l_mw, 1),
        "p_q2_l_mw": round(p_q2_l_mw, 1),
        "vcc_ripple_mvpp": round(float(np.ptp(vcc_tr) * 1e3), 2),
        "png": str(out_png),
    }
    print("V1_SUMMARY:", summary)


if __name__ == "__main__":
    main()
