"""
Real Ngspice Batch Runner & Plotter for the 32-Ohm Desktop Headphone Amplifier.

Runs genuine `ngspice_con -b` on the SPICE decks in `sim/`, parses the exact
binary `.raw` output files, computes real metrics (gain, -3 dB bandwidth,
peak current, FFT harmonic distortion THD%), and saves publication-quality
figures to `docs/images/` for the GitHub README.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
SIM_DIR = ROOT / "sim"
IMG_DIR = ROOT / "docs" / "images"


def find_ngspice() -> str:
    candidates = [
        shutil.which("ngspice_con"),
        shutil.which("ngspice"),
        r"D:\Tools\ngspice\Spice64\bin\ngspice_con.exe",
        r"D:\Tools\ngspice\bin\ngspice_con.exe",
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return str(c)
    raise FileNotFoundError(
        "ngspice_con.exe not found. Install Ngspice to D:\\Tools\\ngspice and add Spice64\\bin to PATH."
    )


def parse_ngspice_raw(raw_path: Path) -> list[dict]:
    """Parse one or more ASCII ('Values:') or Binary ('Binary:') plot blocks from an Ngspice .raw file."""
    data = raw_path.read_bytes()
    pos = 0
    plots: list[dict] = []

    while pos < len(data):
        m_bin = data.find(b"Binary:\n", pos)
        m_bin_crlf = data.find(b"Binary:\r\n", pos)
        if m_bin_crlf != -1 and (m_bin == -1 or m_bin_crlf < m_bin):
            m_bin = m_bin_crlf
            bin_sep = 9
        else:
            bin_sep = 8

        m_val = data.find(b"Values:\n", pos)
        m_val_crlf = data.find(b"Values:\r\n", pos)
        if m_val_crlf != -1 and (m_val == -1 or m_val_crlf < m_val):
            m_val = m_val_crlf
            val_sep = 9
        else:
            val_sep = 8

        candidates = [(m, kind, sep) for m, kind, sep in [(m_bin, "bin", bin_sep), (m_val, "ascii", val_sep)] if m != -1]
        if not candidates:
            break
        marker, mode, sep_len = min(candidates, key=lambda x: x[0])

        header_text = data[pos:marker].decode("ascii", errors="replace")
        pos = marker + sep_len

        plotname = ""
        is_complex = False
        n_vars = 0
        n_points = 0
        var_names: list[str] = []
        in_vars = False

        for line in header_text.splitlines():
            s = line.strip()
            if s.startswith("Plotname:"):
                plotname = s.split(":", 1)[1].strip()
                in_vars = False
            elif s.startswith("Flags:"):
                is_complex = "complex" in s.lower()
                in_vars = False
            elif s.startswith("No. Variables:"):
                n_vars = int(s.split(":", 1)[1].strip())
                in_vars = False
            elif s.startswith("No. Points:"):
                n_points = int(s.split(":", 1)[1].strip())
                in_vars = False
            elif s.startswith("Variables:"):
                in_vars = True
            elif in_vars and s:
                parts = s.split()
                if len(parts) >= 2 and parts[0].isdigit():
                    var_names.append(parts[1].lower())

        if mode == "bin":
            dtype = np.complex128 if is_complex else np.float64
            item_bytes = 16 if is_complex else 8
            block_bytes = n_points * n_vars * item_bytes
            arr = np.frombuffer(data, dtype=dtype, count=n_points * n_vars, offset=pos).reshape((n_points, n_vars))
            pos += block_bytes
        else:
            next_title = data.find(b"Title:", pos)
            end_pos = next_title if next_title != -1 else len(data)
            val_text = data[pos:end_pos].decode("ascii", errors="replace")
            pos = end_pos

            arr = np.zeros((n_points, n_vars), dtype=np.complex128 if is_complex else np.float64)
            pt_idx = -1
            var_idx = 0
            for raw_line in val_text.splitlines():
                s = raw_line.strip()
                if not s:
                    continue
                parts = s.split()
                if var_idx == 0 and len(parts) >= 2 and parts[0].isdigit():
                    pt_idx = int(parts[0])
                    val_str = parts[1]
                else:
                    val_str = parts[0]
                if 0 <= pt_idx < n_points and var_idx < n_vars:
                    if is_complex and "," in val_str:
                        re_s, im_s = val_str.split(",", 1)
                        arr[pt_idx, var_idx] = complex(float(re_s), float(im_s))
                    else:
                        arr[pt_idx, var_idx] = float(val_str.split(",")[0])
                    var_idx += 1
                    if var_idx == n_vars:
                        var_idx = 0

        signals = {name: arr[:, idx] for idx, name in enumerate(var_names)}
        plots.append({"plotname": plotname, "complex": is_complex, "signals": signals})

    return plots


def run_deck(ngspice_exe: str, cir_path: Path) -> tuple[list[dict], str]:
    raw_path = cir_path.with_suffix(".raw")
    log_path = cir_path.with_suffix(".log")
    cmd = [ngspice_exe, "-b", "-r", str(raw_path), "-o", str(log_path), str(cir_path)]
    res = subprocess.run(cmd, cwd=str(cir_path.parent), capture_output=True, text=True, check=False)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    if res.returncode != 0 or not raw_path.exists():
        raise RuntimeError(f"Ngspice failed ({res.returncode}) on {cir_path.name}:\n{log_text}\n{res.stderr}")
    return parse_ngspice_raw(raw_path), log_text


def compute_thd_and_fft(t: np.ndarray, y: np.ndarray, f0: float = 1000.0):
    """Uniformly resample steady-state integer cycles and compute FFT + THD."""
    t_start = t[0]
    t_span = t[-1] - t_start
    n_cycles = max(1, int(np.floor(t_span * f0)))
    t_end = t_start + n_cycles / f0
    n_samples = 4096
    t_uni = np.linspace(t_start, t_end, n_samples, endpoint=False)
    y_uni = np.interp(t_uni, t, y)
    y_uni = y_uni - np.mean(y_uni)

    dt = (t_end - t_start) / n_samples
    freqs = np.fft.rfftfreq(n_samples, d=dt)
    spec = np.abs(np.fft.rfft(y_uni)) * (2.0 / n_samples)

    fund_idx = int(np.argmin(np.abs(freqs - f0)))
    v1 = spec[fund_idx]
    harm_sq = 0.0
    for k in range(2, 11):
        h_idx = int(np.argmin(np.abs(freqs - k * f0)))
        harm_sq += spec[h_idx] ** 2
    thd_pct = (np.sqrt(harm_sq) / v1 * 100.0) if v1 > 1e-12 else float("nan")
    return freqs, spec, thd_pct


def plot_lab1(plots: list[dict]) -> dict:
    ac = next(p for p in plots if "ac" in p["plotname"].lower())
    tr = next(p for p in plots if "transient" in p["plotname"].lower())

    freq = np.real(ac["signals"]["frequency"])
    vout_ac = ac["signals"]["v(vout)"]
    mag_db = 20.0 * np.log10(np.maximum(np.abs(vout_ac), 1e-15))
    phase_deg = np.angle(vout_ac, deg=True)

    gain_1k = float(np.interp(1000.0, freq, mag_db))
    gain_20 = float(np.interp(20.0, freq, mag_db))
    gain_20k = float(np.interp(20000.0, freq, mag_db))

    below_mid = np.where((freq < 1000.0) & (mag_db <= gain_1k - 3.0))[0]
    above_mid = np.where((freq > 1000.0) & (mag_db <= gain_1k - 3.0))[0]
    f_low_3db = float(freq[below_mid[-1]]) if len(below_mid) else float("nan")
    f_high_3db = float(freq[above_mid[0]]) if len(above_mid) else float("nan")

    t_ms = np.real(tr["signals"]["time"]) * 1e3
    vin = np.real(tr["signals"]["v(in_sig)"])
    vout = np.real(tr["signals"]["v(vout)"])
    vref = np.real(tr["signals"]["v(vref)"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8), dpi=160)
    fig.suptitle("Lab 1: Single-Supply 12V 32-Ohm Headphone Amp (Ngspice Real Simulation)", fontsize=12.5, fontweight="bold")

    ax1.semilogx(freq, mag_db, color="#1f6feb", lw=2.0, label="Gain |Vout/Vin| (dB)")
    ax1.axvspan(20, 20000, color="#2ea043", alpha=0.10, label="Audible Band (20 Hz - 20 kHz)")
    ax1.axhline(gain_1k - 3.0, color="#d73a49", ls="--", lw=1.1, label=f"-3 dB line ({gain_1k - 3.0:.2f} dB)")
    ax1.set_xlim(1, 1e7)
    ax1.set_ylim(gain_1k - 25, gain_1k + 5)
    ax1.set_xlabel("Frequency (Hz)")
    ax1.set_ylabel("Gain (dB)")
    ax1.set_title(f"AC Bode Response (1 kHz: {gain_1k:.2f} dB, fL={f_low_3db:.1f} Hz, fH={f_high_3db/1e6:.2f} MHz)")
    ax1.grid(True, which="both", alpha=0.3)
    ax1.legend(loc="lower left", fontsize=8.5)

    ax2.plot(t_ms, vin * 1e3, color="#6e7781", ls="--", lw=1.5, label=f"Vin (mV) — Vpp={np.ptp(vin)*1e3:.0f} mV")
    ax2.plot(t_ms, vout * 1e3, color="#1f6feb", lw=2.0, label=f"Vout @ 32 Ohm (mV) — Vpp={np.ptp(vout)*1e3:.0f} mV")
    ax2.set_ylim(-850, 1020)
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel("Voltage (mV)")
    ax2.set_title(f"1 kHz Sine Response (Vref DC = {np.mean(vref):.3f} V, I_pk = {np.max(np.abs(vout))/32*1e3:.1f} mA)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper right", fontsize=8.5)

    plt.tight_layout()
    out_png = IMG_DIR / "lab1_32ohm_preamp_bode_and_tran.png"
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)

    return {
        "gain_1k_db": gain_1k,
        "gain_20hz_db": gain_20,
        "gain_20k_db": gain_20k,
        "f_low_3db_hz": f_low_3db,
        "f_high_3db_hz": f_high_3db,
        "vref_dc_v": float(np.mean(vref)),
        "vout_pp_v": float(np.ptp(vout)),
        "ihp_peak_ma": float(np.max(np.abs(vout)) / 32.0 * 1e3),
        "png": str(out_png),
    }


def plot_lab2(plots: list[dict]) -> dict:
    tr = next(p for p in plots if "transient" in p["plotname"].lower())
    t = np.real(tr["signals"]["time"])
    v_dir = np.real(tr["signals"]["v(vout_direct)"])
    v_buf = np.real(tr["signals"]["v(vout_buf)"])

    f_dir, s_dir, thd_dir = compute_thd_and_fft(t, v_dir, f0=1000.0)
    f_buf, s_buf, thd_buf = compute_thd_and_fft(t, v_buf, f0=1000.0)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8), dpi=160)
    fig.suptitle("Lab 2: High-Volume 32-Ohm Drive — Direct Op-Amp vs. Class-AB Buffer (Ngspice)", fontsize=12.5, fontweight="bold")

    ax1.plot(t * 1e3, v_dir, color="#d73a49", lw=2.0, label=f"Direct Op-Amp (Vpp={np.ptp(v_dir):.2f} V, THD={thd_dir:.2f}%)")
    ax1.plot(t * 1e3, v_buf, color="#1f6feb", lw=2.0, label=f"Op-Amp + Class-AB Buffer (Vpp={np.ptp(v_buf):.2f} V, THD={thd_buf:.3f}%)")
    ax1.set_ylim(-2.05, 2.55)
    ax1.set_xlabel("Time (ms)")
    ax1.set_ylabel("Output Voltage across 32 Ohm (V)")
    ax1.set_title("Time-Domain Clipping vs. Clean Drive (Vin = 300 mVpk @ 1 kHz)")
    ax1.grid(True, alpha=0.3)
    ax1.legend(loc="upper right", fontsize=8.5)

    mask = f_dir <= 10500.0
    s_dir_db = 20.0 * np.log10(np.maximum(s_dir[mask], 1e-7))
    s_buf_db = 20.0 * np.log10(np.maximum(s_buf[mask], 1e-7))
    ax2.plot(f_dir[mask] / 1e3, s_dir_db, color="#d73a49", lw=1.6, alpha=0.9, label=f"Direct Op-Amp (THD={thd_dir:.2f}%)")
    ax2.plot(f_buf[mask] / 1e3, s_buf_db, color="#1f6feb", lw=1.6, alpha=0.9, label=f"Class-AB Buffer (THD={thd_buf:.3f}%)")
    ax2.set_xlim(0, 10.5)
    ax2.set_ylim(-100, 10)
    ax2.set_xlabel("Frequency (kHz)")
    ax2.set_ylabel("Magnitude (dBV)")
    ax2.set_title("Harmonic Spectrum (1 kHz Fundamental + Odd Harmonics)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper right", fontsize=8.5)

    plt.tight_layout()
    out_png = IMG_DIR / "lab2_direct_vs_class_ab_32ohm.png"
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)

    return {
        "vout_direct_pp_v": float(np.ptp(v_dir)),
        "vout_buf_pp_v": float(np.ptp(v_buf)),
        "ihp_direct_pk_ma": float(np.max(np.abs(v_dir)) / 32.0 * 1e3),
        "ihp_buf_pk_ma": float(np.max(np.abs(v_buf)) / 32.0 * 1e3),
        "thd_direct_pct": float(thd_dir),
        "thd_buf_pct": float(thd_buf),
        "png": str(out_png),
    }


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    ngspice_exe = find_ngspice()
    print(f"Using Ngspice: {ngspice_exe}")

    plots1, _ = run_deck(ngspice_exe, SIM_DIR / "01_headphone_preamp_32ohm.cir")
    m1 = plot_lab1(plots1)
    print("LAB1_METRICS:", m1)

    plots2, _ = run_deck(ngspice_exe, SIM_DIR / "02_headphone_buffer_vs_direct.cir")
    m2 = plot_lab2(plots2)
    print("LAB2_METRICS:", m2)


if __name__ == "__main__":
    main()
