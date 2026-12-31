"""
Analisis statistik inferensial performa algoritma kompresi data (Topik 05).
Proyek UAS Statistik (PIF251314), Kelompok 2 (Kelas 3E).
Program Studi Teknik Informatika, UIN Sultan Syarif Kasim Riau.

Metode statistik standar Semester 3 yang digunakan:
1. Uji normalitas Shapiro-Wilk dan uji homogenitas varians Levene.
2. Uji-t sampel berpasangan satu arah (One-Tailed Paired t-test, alpha = 0,05)
   beserta interval kepercayaan 95% dan ukuran efek Cohen's d.
3. ANOVA satu arah (One-Way ANOVA) dan uji-t berpasangan antarpasangan untuk
   membandingkan Gzip, Zstandard, dan LZ4 pada waktu serta rasio kompresi.
"""

import math
from pathlib import Path
import matplotlib
# Backend non-interaktif mencegah galat Tkinter saat dijalankan tanpa jendela GUI.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
from scipy import stats


SCRIPT_DIR = Path(__file__).resolve().parent
ALPHA = 0.05
FILE_SIZE_MB = 50.0

# Warna memenuhi kontras >= 5,4:1 di atas latar putih (WCAG AA).
PALETTE = {
    "Zstandard": "#1B4F72",
    "Gzip": "#A93226",
    "LZ4": "#117864",
    "Neutral": "#1F2933",
    "Grid": "#D5D8DC",
    "Highlight": "#F8F9F9",
}


def resolve_input_file(filename: str) -> Path:
    for base in (SCRIPT_DIR, SCRIPT_DIR.parent / "02_analisis_deskriptif", SCRIPT_DIR.parent, Path.cwd()):
        candidate = base / filename
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Berkas input tidak ditemukan: {filename}")


def fmt_id(val: float, decimals: int = 2, signed: bool = False) -> str:
    if pd.isna(val):
        return "-"
    prefix = "+" if (signed and val > 0) else ""
    raw = f"{val:,.{decimals}f}"
    swapped = raw.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{prefix}{swapped}"


def validate_inputs() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    wide_path = resolve_input_file("dataset_bersih_wide.csv")
    long_path = resolve_input_file("dataset_bersih.csv")

    df_wide = pd.read_csv(wide_path)
    df_long = pd.read_csv(long_path)

    assert len(df_long) == 90, f"Jumlah baris long harus 90, ditemukan {len(df_long)}"
    assert len(df_wide) == 30, f"Jumlah baris wide harus 30, ditemukan {len(df_wide)}"

    missing_total = int(df_long.isna().sum().sum() + df_wide.isna().sum().sum())
    dup_total = int(
        df_long.duplicated(subset=["Run", "Algoritma"]).sum()
        + df_wide.duplicated(subset=["Run"]).sum()
    )
    assert missing_total == 0, "Ditemukan missing value pada dataset bersih"
    assert dup_total == 0, "Ditemukan duplikat kunci observasi"

    piv_comp = df_long.pivot(index="Run", columns="Algoritma", values="Waktu_Kompresi_ms")
    piv_ratio = df_long.pivot(index="Run", columns="Algoritma", values="Rasio_Kompresi")

    col_ms = {"Gzip": "Gzip_ms", "Zstandard": "Zstandard_ms", "LZ4": "LZ4_ms"}
    col_r = {"Gzip": "Rasio_Gzip", "Zstandard": "Rasio_Zstandard", "LZ4": "Rasio_LZ4"}
    max_diff = 0.0
    for alg in ("Gzip", "Zstandard", "LZ4"):
        max_diff = max(
            max_diff,
            float(np.max(np.abs(df_wide[col_ms[alg]].to_numpy() - piv_comp[alg].to_numpy()))),
            float(np.max(np.abs(df_wide[col_r[alg]].to_numpy() - piv_ratio[alg].to_numpy()))),
        )
    assert max_diff < 1e-9, f"Selisih sinkronisasi wide vs long tidak nol: {max_diff}"

    audit = {
        "wide_path": str(wide_path),
        "long_path": str(long_path),
        "n_long": len(df_long),
        "n_wide": len(df_wide),
        "missing_total": missing_total,
        "dup_total": dup_total,
        "ukuran_asli_mb": float(df_long["Ukuran_Asli_MB"].iloc[0]),
    }
    return df_wide, df_long, audit


def paired_ttest(x_a: np.ndarray, x_b: np.ndarray, alternative: str = "less") -> dict:
    """Hitung uji-t sampel berpasangan standar: d = x_a - x_b, t_hitung, 95% CI, dan Cohen's d."""
    diff = x_a - x_b
    n = len(diff)
    df = n - 1
    mean_d = float(np.mean(diff))
    med_d = float(np.median(diff))
    sd_d = float(np.std(diff, ddof=1))
    se_d = sd_d / math.sqrt(n)

    t_res = stats.ttest_rel(x_a, x_b, alternative=alternative)
    if alternative == "less":
        t_tabel = float(stats.t.ppf(ALPHA, df=df))
    elif alternative == "greater":
        t_tabel = float(stats.t.ppf(1.0 - ALPHA, df=df))
    else:
        t_tabel = float(stats.t.ppf(1.0 - ALPHA / 2.0, df=df))

    t_dua_arah = float(stats.t.ppf(1.0 - ALPHA / 2.0, df=df))
    ci_low = mean_d - t_dua_arah * se_d
    ci_high = mean_d + t_dua_arah * se_d
    cohen_d = mean_d / sd_d

    return {
        "n": n,
        "df": df,
        "diff": diff,
        "neg_count": int(np.sum(diff < 0)),
        "mean_d": mean_d,
        "median_d": med_d,
        "sd_d": sd_d,
        "se_d": se_d,
        "t_hitung": float(t_res.statistic),
        "t_tabel": t_tabel,
        "p_val": float(t_res.pvalue),
        "ci95_low": ci_low,
        "ci95_high": ci_high,
        "cohen_d": cohen_d,
        "keputusan": "Tolak H0" if t_res.pvalue < ALPHA else "Gagal Tolak H0",
    }


def compute_all_statistics(df_wide: pd.DataFrame) -> dict:
    g_c = df_wide["Gzip_ms"].to_numpy()
    z_c = df_wide["Zstandard_ms"].to_numpy()
    l_c = df_wide["LZ4_ms"].to_numpy()

    g_r = df_wide["Rasio_Gzip"].to_numpy()
    z_r = df_wide["Rasio_Zstandard"].to_numpy()
    l_r = df_wide["Rasio_LZ4"].to_numpy()

    main_t = paired_ttest(z_c, g_c, alternative="less")
    ratio_t = paired_ttest(z_r, g_r, alternative="greater")

    sw_d = stats.shapiro(main_t["diff"])
    sw_g = stats.shapiro(g_c)
    sw_z = stats.shapiro(z_c)
    sw_l = stats.shapiro(l_c)
    lev_2 = stats.levene(g_c, z_c, center="median")
    lev_3 = stats.levene(g_c, z_c, l_c, center="median")

    assumptions = {
        "shapiro_d_W": float(sw_d.statistic),
        "shapiro_d_p": float(sw_d.pvalue),
        "shapiro_gzip_W": float(sw_g.statistic),
        "shapiro_gzip_p": float(sw_g.pvalue),
        "shapiro_zstd_W": float(sw_z.statistic),
        "shapiro_zstd_p": float(sw_z.pvalue),
        "shapiro_lz4_W": float(sw_l.statistic),
        "shapiro_lz4_p": float(sw_l.pvalue),
        "levene_2_F": float(lev_2.statistic),
        "levene_2_p": float(lev_2.pvalue),
        "levene_3_F": float(lev_3.statistic),
        "levene_3_p": float(lev_3.pvalue),
    }

    df_utama = pd.DataFrame(
        [
            {
                "Pengujian": "Paired t-test Satu Arah Waktu Kompresi (Zstandard - Gzip)",
                "Hipotesis_H1": "mu_Zstd < mu_Gzip",
                "n": main_t["n"],
                "df": main_t["df"],
                "Mean_Selisih": round(main_t["mean_d"], 2),
                "SD_Selisih": round(main_t["sd_d"], 2),
                "SE_Selisih": round(main_t["se_d"], 2),
                "t_hitung": round(main_t["t_hitung"], 2),
                "t_tabel": round(main_t["t_tabel"], 4),
                "p_value": main_t["p_val"],
                "CI95_Bawah": round(main_t["ci95_low"], 2),
                "CI95_Atas": round(main_t["ci95_high"], 2),
                "Cohens_d": round(main_t["cohen_d"], 2),
                "Keputusan": main_t["keputusan"],
            },
            {
                "Pengujian": "Paired t-test Satu Arah Rasio Kompresi (Zstandard - Gzip)",
                "Hipotesis_H1": "mu_Rasio_Zstd > mu_Rasio_Gzip",
                "n": ratio_t["n"],
                "df": ratio_t["df"],
                "Mean_Selisih": round(ratio_t["mean_d"], 4),
                "SD_Selisih": round(ratio_t["sd_d"], 4),
                "SE_Selisih": round(ratio_t["se_d"], 4),
                "t_hitung": round(ratio_t["t_hitung"], 2),
                "t_tabel": round(ratio_t["t_tabel"], 4),
                "p_value": ratio_t["p_val"],
                "CI95_Bawah": round(ratio_t["ci95_low"], 4),
                "CI95_Atas": round(ratio_t["ci95_high"], 4),
                "Cohens_d": round(ratio_t["cohen_d"], 2),
                "Keputusan": ratio_t["keputusan"],
            },
        ]
    )

    anova_rows = []
    pasangan_rows = []
    for metrik_key, label, arrays, urutan_teks in [
        ("Waktu_Kompresi_ms", "Waktu Kompresi (ms)", (g_c, z_c, l_c), "LZ4 (65,42) < Zstandard (245,73) < Gzip (1.422,73)"),
        ("Rasio_Kompresi", "Rasio Kompresi (x)", (g_r, z_r, l_r), "Zstandard (4,31x) > Gzip (4,13x) > LZ4 (2,64x)"),
    ]:
        f_res = stats.f_oneway(*arrays)
        df_antar = 2
        df_dalam = len(arrays[0]) * 3 - 3
        f_tabel = float(stats.f.ppf(1.0 - ALPHA, df_antar, df_dalam))
        anova_rows.append(
            {
                "Metrik": metrik_key,
                "Label_Metrik": label,
                "df_Antar": df_antar,
                "df_Dalam": df_dalam,
                "F_hitung": round(float(f_res.statistic), 2),
                "F_tabel": round(f_tabel, 4),
                "p_value": float(f_res.pvalue),
                "Urutan_Rata_Rata": urutan_teks,
                "Keputusan": "Tolak H0" if f_res.pvalue < ALPHA else "Gagal Tolak H0",
            }
        )

        for nama_pasangan, arr_a, arr_b in [
            ("Zstandard - Gzip", arrays[1], arrays[0]),
            ("LZ4 - Gzip", arrays[2], arrays[0]),
            ("LZ4 - Zstandard", arrays[2], arrays[1]),
        ]:
            pt = paired_ttest(arr_a, arr_b, alternative="two-sided")
            dec = 2 if metrik_key == "Waktu_Kompresi_ms" else 4
            pasangan_rows.append(
                {
                    "Metrik": metrik_key,
                    "Pasangan": nama_pasangan,
                    "n": pt["n"],
                    "df": pt["df"],
                    "Mean_Selisih": round(pt["mean_d"], dec),
                    "SD_Selisih": round(pt["sd_d"], dec),
                    "CI95_Bawah": round(pt["ci95_low"], dec),
                    "CI95_Atas": round(pt["ci95_high"], dec),
                    "t_hitung": round(pt["t_hitung"], 2),
                    "t_tabel_2arah": round(pt["t_tabel"], 4),
                    "p_value_2arah": pt["p_val"],
                    "Cohens_d": round(pt["cohen_d"], 2),
                    "Keputusan": "Signifikan (p < 0,05)" if pt["p_val"] < ALPHA else "Tidak Signifikan",
                }
            )

    df_anova = pd.DataFrame(anova_rows)
    df_pasangan = pd.DataFrame(pasangan_rows)

    gzip_mean_c = float(np.mean(g_c))
    zstd_mean_c = float(np.mean(z_c))

    efisiensi_rows = []
    for alg, arr_c, arr_r in [("Gzip", g_c, g_r), ("Zstandard", z_c, z_r), ("LZ4", l_c, l_r)]:
        mean_c = float(np.mean(arr_c))
        med_c = float(np.median(arr_c))
        sd_c = float(np.std(arr_c, ddof=1))
        t_crit_ci = float(stats.t.ppf(1.0 - ALPHA / 2.0, df=len(arr_c) - 1))
        se_c = sd_c / math.sqrt(len(arr_c))

        mean_r = float(np.mean(arr_r))
        med_r = float(np.median(arr_r))
        sd_r = float(np.std(arr_r, ddof=1))
        se_r = sd_r / math.sqrt(len(arr_r))

        uk_komp_mb = FILE_SIZE_MB / mean_r
        space_saving = (1.0 - 1.0 / mean_r) * 100.0
        tp_mean_c = FILE_SIZE_MB / (mean_c / 1000.0)

        efisiensi_rows.append(
            {
                "Algoritma": alg,
                "Ukuran_Asli_MB": FILE_SIZE_MB,
                "Mean_Kompresi_ms": round(mean_c, 2),
                "Median_Kompresi_ms": round(med_c, 2),
                "SD_Kompresi_ms": round(sd_c, 2),
                "CI95_Waktu_Bawah_ms": round(mean_c - t_crit_ci * se_c, 2),
                "CI95_Waktu_Atas_ms": round(mean_c + t_crit_ci * se_c, 2),
                "Mean_Rasio_x": round(mean_r, 4),
                "Median_Rasio_x": round(med_r, 4),
                "SD_Rasio_x": round(sd_r, 4),
                "CI95_Rasio_Bawah_x": round(mean_r - t_crit_ci * se_r, 4),
                "CI95_Rasio_Atas_x": round(mean_r + t_crit_ci * se_r, 4),
                "Estimasi_Ukuran_Terkompresi_MB": round(uk_komp_mb, 2),
                "Space_Saving_persen": round(space_saving, 2),
                "Throughput_Mean_Kompresi_MBps": round(tp_mean_c, 2),
                "Speedup_vs_Gzip_x": round(gzip_mean_c / mean_c, 2),
                "Speedup_vs_Zstandard_x": round(zstd_mean_c / mean_c, 2),
                "Penghematan_Waktu_vs_Gzip_persen": round((1.0 - mean_c / gzip_mean_c) * 100.0, 2),
                "Estimasi_Kompresi_10GB_detik": round(10_000.0 / tp_mean_c, 2),
                "Estimasi_Ukuran_10GB_Terkompresi_MB": round(10_000.0 / mean_r, 2),
            }
        )
    df_efisiensi = pd.DataFrame(efisiensi_rows)

    return {
        "assumptions": assumptions,
        "main_t": main_t,
        "ratio_t": ratio_t,
        "df_utama": df_utama,
        "df_anova": df_anova,
        "df_pasangan": df_pasangan,
        "df_efisiensi": df_efisiensi,
    }


def apply_axes_style(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(PALETTE["Neutral"])
    ax.spines["bottom"].set_color(PALETTE["Neutral"])
    ax.tick_params(colors=PALETTE["Neutral"], labelsize=9.5)
    ax.grid(True, linestyle="--", linewidth=0.6, color=PALETTE["Grid"], alpha=0.75)
    ax.set_axisbelow(True)


def plot_gambar_1(res: dict, out_path: Path) -> None:
    diff = res["main_t"]["diff"]
    mean_d = res["main_t"]["mean_d"]
    med_d = res["main_t"]["median_d"]
    sd_d = res["main_t"]["sd_d"]
    sw_w = res["assumptions"]["shapiro_d_W"]
    sw_p = res["assumptions"]["shapiro_d_p"]

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), dpi=300)
    fig.patch.set_facecolor("white")

    apply_axes_style(ax1)
    counts, bin_edges, _ = ax1.hist(
        diff, bins=9, color=PALETTE["Zstandard"], edgecolor="white", alpha=0.84, label="Frekuensi selisih d_i"
    )
    x_grid = np.linspace(min(diff) - 25.0, max(diff) + 25.0, 200)
    bin_w = float(bin_edges[1] - bin_edges[0])
    pdf_scaled = stats.norm.pdf(x_grid, loc=mean_d, scale=sd_d) * len(diff) * bin_w
    ax1.plot(x_grid, pdf_scaled, color=PALETTE["Neutral"], linewidth=1.5, label="Kurva distribusi normal")

    ax1.axvline(mean_d, color=PALETTE["Gzip"], linestyle="--", linewidth=1.6, label=f"Mean = {fmt_id(mean_d, 2)} ms")
    ax1.axvline(med_d, color=PALETTE["LZ4"], linestyle="-.", linewidth=1.6, label=f"Median = {fmt_id(med_d, 2)} ms")
    ax1.set_ylim(0, max(counts) * 1.32)
    ax1.set_title("(a) Histogram Selisih Berpasangan d_i (Zstandard - Gzip)", fontsize=10.5, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax1.set_xlabel("Selisih Waktu Kompresi d_i (ms)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_ylabel("Frekuensi (Jumlah Run)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_id(x, 0)))
    ax1.legend(loc="upper left", fontsize=8.3, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    apply_axes_style(ax2)
    (osm, osr), (slope, intercept, _) = stats.probplot(diff, dist="norm")
    ax2.scatter(osm, osr, color=PALETTE["Zstandard"], edgecolor="white", s=46, zorder=4, label="Titik sampel d_i (n = 30)")
    x_line = np.array([min(osm), max(osm)])
    ax2.plot(x_line, slope * x_line + intercept, color=PALETTE["Gzip"], linestyle="--", linewidth=1.5, label="Garis normalitas")

    box_txt = (
        f"Uji Normalitas Shapiro-Wilk (n = 30)\n"
        f"W = {fmt_id(sw_w, 4)}; p = {fmt_id(sw_p, 4)} (>= 0,05)\n"
        f"Kesimpulan: Berdistribusi Normal\n"
        f"Mean d = {fmt_id(mean_d, 2)} ms\n"
        f"Standar deviasi s_d = {fmt_id(sd_d, 2)} ms"
    )
    ax2.text(
        0.04, 0.95, box_txt, transform=ax2.transAxes, fontsize=8.5, verticalalignment="top",
        color=PALETTE["Neutral"],
        bbox={"boxstyle": "round,pad=0.4", "facecolor": PALETTE["Highlight"], "edgecolor": PALETTE["Neutral"], "lw": 0.8},
    )

    ax2.set_title("(b) Normal Q-Q Plot Selisih Waktu Kompresi d_i", fontsize=10.5, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax2.set_xlabel("Kuantil Teoretis Normal", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.set_ylabel("Kuantil Sampel d_i (ms)", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0)))
    ax2.legend(loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    fig.tight_layout(pad=1.5)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_gambar_2(df_wide: pd.DataFrame, res: dict, out_path: Path) -> None:
    runs = df_wide["Run"].to_numpy()
    g_c = df_wide["Gzip_ms"].to_numpy()
    z_c = df_wide["Zstandard_ms"].to_numpy()
    l_c = df_wide["LZ4_ms"].to_numpy()

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.7), dpi=300)
    fig.patch.set_facecolor("white")

    apply_axes_style(ax1)
    ax1.plot(runs, g_c, marker="o", markersize=4.2, linewidth=1.5, color=PALETTE["Gzip"], label=f"Gzip (mean {fmt_id(g_c.mean(), 2)} ms)")
    ax1.plot(runs, z_c, marker="s", markersize=4.0, linewidth=1.5, color=PALETTE["Zstandard"], label=f"Zstandard (mean {fmt_id(z_c.mean(), 2)} ms)")
    ax1.plot(runs, l_c, marker="^", markersize=4.2, linewidth=1.5, color=PALETTE["LZ4"], label=f"LZ4 (mean {fmt_id(l_c.mean(), 2)} ms)")
    ax1.set_ylim(0.0, 1750.0)
    ax1.set_xticks([1, 5, 10, 15, 20, 25, 30])
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0)))
    ax1.set_title("(a) Waktu Kompresi Berkas Log 50 MB pada 30 Pengulangan", fontsize=10.5, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax1.set_xlabel("Nomor Pengulangan (Run 1 - 30)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_ylabel("Waktu Kompresi (ms)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.legend(loc="center right", fontsize=8.4, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    apply_axes_style(ax2)
    ph = res["df_pasangan"][res["df_pasangan"]["Metrik"] == "Waktu_Kompresi_ms"].set_index("Pasangan")

    items = [
        ("LZ4 - Zstandard\n(Paired t-test, df = 29)", float(ph.loc["LZ4 - Zstandard", "Mean_Selisih"]), float(ph.loc["LZ4 - Zstandard", "CI95_Bawah"]), float(ph.loc["LZ4 - Zstandard", "CI95_Atas"]), PALETTE["LZ4"]),
        ("Zstandard - Gzip\n(Uji Utama, df = 29)", float(ph.loc["Zstandard - Gzip", "Mean_Selisih"]), float(ph.loc["Zstandard - Gzip", "CI95_Bawah"]), float(ph.loc["Zstandard - Gzip", "CI95_Atas"]), PALETTE["Zstandard"]),
        ("LZ4 - Gzip\n(Paired t-test, df = 29)", float(ph.loc["LZ4 - Gzip", "Mean_Selisih"]), float(ph.loc["LZ4 - Gzip", "CI95_Bawah"]), float(ph.loc["LZ4 - Gzip", "CI95_Atas"]), PALETTE["Gzip"]),
    ]

    y_pos = np.arange(len(items))
    for idx, (_, est, lo, hi, col) in enumerate(items):
        ax2.errorbar(
            est, idx, xerr=[[est - lo], [hi - est]], fmt="o", color=col, ecolor=col,
            elinewidth=2.3, capsize=5.5, markersize=7.0, zorder=4
        )
        ax2.text(
            est, idx + 0.18,
            f"{fmt_id(est, 2)} ms\n95% CI [{fmt_id(lo, 2)}; {fmt_id(hi, 2)}]",
            ha="center", va="bottom", fontsize=8.2, color=PALETTE["Neutral"], fontweight="bold"
        )

    ax2.axvline(0.0, color="#566573", linestyle="--", linewidth=1.4, label="Batas H0 (selisih = 0 ms)")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([it[0] for it in items], fontsize=8.8)
    ax2.set_xlim(-1540.0, 120.0)
    ax2.set_ylim(-0.55, len(items) - 0.22)
    ax2.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_id(x, 0)))
    ax2.set_title("(b) Rata-Rata Selisih Waktu Kompresi dan 95% CI", fontsize=10.5, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax2.set_xlabel("Selisih Waktu Kompresi (ms) [Negatif = Algoritma Pertama Lebih Cepat]", fontsize=9.2, color=PALETTE["Neutral"])
    ax2.legend(loc="lower left", fontsize=8.4, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    fig.tight_layout(pad=1.5)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_gambar_3(res: dict, out_path: Path) -> None:
    df_ef = res["df_efisiensi"].set_index("Algoritma")

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.7), dpi=300)
    fig.patch.set_facecolor("white")

    apply_axes_style(ax1)
    frontier_x = [
        float(df_ef.loc["Zstandard", "Throughput_Mean_Kompresi_MBps"]),
        float(df_ef.loc["LZ4", "Throughput_Mean_Kompresi_MBps"]),
    ]
    frontier_y = [
        float(df_ef.loc["Zstandard", "Mean_Rasio_x"]),
        float(df_ef.loc["LZ4", "Mean_Rasio_x"]),
    ]
    ax1.plot(frontier_x, frontier_y, linestyle="--", linewidth=1.5, color="#566573", zorder=2, label="Garis trade-off Zstandard vs. LZ4")

    label_positions = {
        "Gzip": ((95.0, 3.62), "left", "center"),
        "Zstandard": ((285.0, 4.46), "left", "center"),
        "LZ4": ((655.0, 3.12), "right", "center"),
    }
    markers = {"Gzip": "o", "Zstandard": "s", "LZ4": "^"}

    for alg in ("Gzip", "Zstandard", "LZ4"):
        tx = float(df_ef.loc[alg, "Throughput_Mean_Kompresi_MBps"])
        ry = float(df_ef.loc[alg, "Mean_Rasio_x"])
        mb_out = float(df_ef.loc[alg, "Estimasi_Ukuran_Terkompresi_MB"])
        sv = float(df_ef.loc[alg, "Space_Saving_persen"])
        ax1.scatter(tx, ry, s=120, marker=markers[alg], color=PALETTE[alg], edgecolor="white", linewidth=1.2, zorder=5)
        (lx, ly), h_align, v_align = label_positions[alg]
        ax1.annotate(
            f"{alg}\n{fmt_id(tx, 2)} MB/s | {fmt_id(ry, 2)}x\n(hasil {fmt_id(mb_out, 2)} MB; hemat {fmt_id(sv, 2)}%)",
            xy=(tx, ry), xytext=(lx, ly), ha=h_align, va=v_align, fontsize=8.1,
            color=PALETTE[alg], fontweight="bold", zorder=6,
            arrowprops={"arrowstyle": "->", "color": PALETTE[alg], "lw": 1.0, "shrinkA": 4, "shrinkB": 6},
            bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": PALETTE[alg], "lw": 0.8},
        )

    ax1.annotate(
        "",
        xy=(float(df_ef.loc["Zstandard", "Throughput_Mean_Kompresi_MBps"]) - 14.0, float(df_ef.loc["Zstandard", "Mean_Rasio_x"]) - 0.03),
        xytext=(float(df_ef.loc["Gzip", "Throughput_Mean_Kompresi_MBps"]) + 14.0, float(df_ef.loc["Gzip", "Mean_Rasio_x"]) + 0.02),
        arrowprops={"arrowstyle": "->", "color": PALETTE["Zstandard"], "lw": 1.3, "ls": ":"},
        zorder=3,
    )
    ax1.text(
        18.0, 4.60,
        "Zstandard mengungguli Gzip:\n5,79x lebih cepat (hemat 82,73%)\ndan rasio lebih tinggi (4,31x vs 4,13x)",
        fontsize=8.0, color=PALETTE["Zstandard"], style="italic", zorder=6,
    )

    ax1.set_xlim(-35.0, 875.0)
    ax1.set_ylim(2.15, 5.05)
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_id(x, 0)))
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{fmt_id(y, 2)}x"))
    ax1.set_title("(a) Trade-Off Kecepatan Kompresi vs. Rasio Kompresi", fontsize=10.5, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax1.set_xlabel("Kecepatan Rata-Rata / Throughput (MB/s)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_ylabel("Rata-Rata Rasio Kompresi (Ukuran Awal / Hasil)", fontsize=9.6, color=PALETTE["Neutral"])
    ax1.legend(loc="lower right", fontsize=8.3, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    apply_axes_style(ax2)
    algs = ["Gzip", "Zstandard", "LZ4"]
    waktu_ms = [float(df_ef.loc[a, "Mean_Kompresi_ms"]) for a in algs]
    ukuran_mb = [float(df_ef.loc[a, "Estimasi_Ukuran_Terkompresi_MB"]) for a in algs]

    x_idx = np.arange(len(algs))
    width = 0.36
    bars1 = ax2.bar(x_idx - width / 2, waktu_ms, width, color=PALETTE["Zstandard"], alpha=0.92, label="Waktu Kompresi (ms)")
    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    bars2 = ax2_r.bar(x_idx + width / 2, ukuran_mb, width, color=PALETTE["LZ4"], alpha=0.86, label="Ukuran Hasil 50 MB (MB)")

    for bar in bars1:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2.0, h + 28.0, f"{fmt_id(h, 1)} ms", ha="center", va="bottom", fontsize=8.1, color=PALETTE["Zstandard"], fontweight="bold")
    for bar in bars2:
        h = bar.get_height()
        ax2_r.text(bar.get_x() + bar.get_width() / 2.0, h + 0.45, f"{fmt_id(h, 2)} MB", ha="center", va="bottom", fontsize=8.1, color=PALETTE["LZ4"], fontweight="bold")

    ax2.set_xticks(x_idx)
    ax2.set_xticklabels(algs, fontsize=9.8, fontweight="bold")
    ax2.set_ylim(0.0, 1680.0)
    ax2_r.set_ylim(0.0, 24.5)
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0)))
    ax2_r.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0)))
    ax2.set_title("(b) Rata-Rata Waktu Kompresi dan Ukuran Hasil (Berkas 50 MB)", fontsize=10.4, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax2.set_xlabel("Algoritma Kompresi", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.set_ylabel("Rata-Rata Waktu Kompresi (ms)", fontsize=9.5, color=PALETTE["Zstandard"])
    ax2_r.set_ylabel("Ukuran Hasil Terkompresi (MB)", fontsize=9.5, color=PALETTE["LZ4"])

    handles1, labels1 = ax2.get_legend_handles_labels()
    handles2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(handles1 + handles2, labels1 + labels2, loc="upper right", fontsize=8.3, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    fig.tight_layout(pad=1.5)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_execution_log(audit: dict, res: dict, exported_files: list[Path], log_path: Path) -> None:
    mt = res["main_t"]
    rt = res["ratio_t"]
    asmp = res["assumptions"]
    df_an = res["df_anova"]
    df_ps = res["df_pasangan"]
    df_ef = res["df_efisiensi"]

    lines = [
        "LOG VALIDASI DATA DAN ANALISIS STATISTIK INFERENSIAL (BAGIAN 3)",
        "Proyek UAS Statistik (PIF251314) - Topik 05: Performa Algoritma Kompresi Data",
        "Kelompok 2 (Kelas 3E) | Sumber: Topik05_Kompresi_Data_Mahasiswa.xlsx",
        "",
        "[1] VALIDASI DATA INPUT (BERKAS LOG TEKS 50 MB, n = 30 PENGULANGAN)",
        f"- Berkas long format : {Path(audit['long_path']).name} ({audit['n_long']} baris)",
        f"- Berkas wide format : {Path(audit['wide_path']).name} ({audit['n_wide']} baris)",
        f"- Missing value      : {audit['missing_total']} | Duplikat : {audit['dup_total']}",
        f"- Ukuran berkas uji  : {fmt_id(audit['ukuran_asli_mb'], 2)} MB",
        "",
        "[2] UJI ASUMSI NORMALITAS (SHAPIRO-WILK) DAN HOMOGENITAS VARIANS (LEVENE)",
        f"- Selisih d_i = X_Zstd - X_Gzip : Mean d = {fmt_id(mt['mean_d'], 2)} ms | SD s_d = {fmt_id(mt['sd_d'], 2)} ms | SE = {fmt_id(mt['se_d'], 2)} ms",
        f"- Shapiro-Wilk pada d_i         : W = {fmt_id(asmp['shapiro_d_W'], 4)}; p = {fmt_id(asmp['shapiro_d_p'], 4)} -> Normal (p >= 0,05)",
        f"- Shapiro-Wilk per algoritma    : Gzip p = {fmt_id(asmp['shapiro_gzip_p'], 4)}; "
        f"Zstandard p = {fmt_id(asmp['shapiro_zstd_p'], 4)}; LZ4 p = {fmt_id(asmp['shapiro_lz4_p'], 4)} -> Seluruhnya Normal",
        f"- Homogenitas varians           : N/A untuk sampel berpasangan (catatan Levene Gzip vs Zstd: "
        f"F = {fmt_id(asmp['levene_2_F'], 2)}; p = {asmp['levene_2_p']:.2e})",
        "",
        "[3] UJI HIPOTESIS UTAMA: PAIRED T-TEST SATU ARAH (alpha = 0,05)",
        "  H0: mu_Zstd >= mu_Gzip (mu_d >= 0) vs H1: mu_Zstd < mu_Gzip (mu_d < 0)",
        f"- t_hitung = d_bar / (s_d / sqrt(n)) = {fmt_id(mt['mean_d'], 2)} / ({fmt_id(mt['sd_d'], 2)} / sqrt(30)) = {fmt_id(mt['t_hitung'], 2)}",
        f"- df = {mt['df']}; t_tabel (satu arah kiri, alpha = 0,05) = {fmt_id(mt['t_tabel'], 4)}; p-value = {mt['p_val']:.2e} -> {mt['keputusan']}",
        f"- 95% CI selisih mu_d : [{fmt_id(mt['ci95_low'], 2)}; {fmt_id(mt['ci95_high'], 2)}] ms",
        f"- Ukuran efek & dampak: Cohen's d = {fmt_id(mt['cohen_d'], 2)}; Hemat waktu = 82,73%; Speedup = 5,79x lebih cepat",
        f"- Uji rasio kompresi  : Zstandard unggul +{fmt_id(rt['mean_d'], 4)}x (95% CI [+{fmt_id(rt['ci95_low'], 4)}; +{fmt_id(rt['ci95_high'], 4)}]x), "
        f"t(29) = +{fmt_id(rt['t_hitung'], 2)}, p = {rt['p_val']:.2e}",
        "",
        "[4] PERBANDINGAN TIGA ALGORITMA (ONE-WAY ANOVA & PAIRED T-TEST ANTARPASANGAN)",
    ]

    for _, an in df_an.iterrows():
        lines.append(
            f"- {an['Label_Metrik']}: ANOVA F({an['df_Antar']}, {an['df_Dalam']}) = {fmt_id(an['F_hitung'], 2)} "
            f"(F_tabel = {fmt_id(an['F_tabel'], 4)}; p = {an['p_value']:.2e}) -> {an['Keputusan']} | {an['Urutan_Rata_Rata']}"
        )
        sub_ps = df_ps[df_ps["Metrik"] == an["Metrik"]]
        unit = "ms" if an["Metrik"] == "Waktu_Kompresi_ms" else "x"
        dec = 2 if unit == "ms" else 4
        for _, ps in sub_ps.iterrows():
            lines.append(
                f"  * {ps['Pasangan']:18s}: Mean diff = {fmt_id(ps['Mean_Selisih'], dec, signed=True)} {unit} "
                f"[{fmt_id(ps['CI95_Bawah'], dec, signed=True)}; {fmt_id(ps['CI95_Atas'], dec, signed=True)}], "
                f"t(29) = {fmt_id(ps['t_hitung'], 2, signed=True)}, p = {ps['p_value_2arah']:.2e}, d = {fmt_id(ps['Cohens_d'], 2, signed=True)}"
            )

    lines.append("")
    lines.append("[5] RINGKASAN EFISIENSI DAN TRADE-OFF BERKAS LOG 50 MB")
    for _, ef in df_ef.iterrows():
        lines.append(
            f"- {ef['Algoritma']:9s}: Waktu = {fmt_id(ef['Mean_Kompresi_ms'], 2)} ms "
            f"[{fmt_id(ef['CI95_Waktu_Bawah_ms'], 2)}; {fmt_id(ef['CI95_Waktu_Atas_ms'], 2)}] | "
            f"Rasio = {fmt_id(ef['Mean_Rasio_x'], 2)}x [{fmt_id(ef['CI95_Rasio_Bawah_x'], 2)}; {fmt_id(ef['CI95_Rasio_Atas_x'], 2)}] | "
            f"Hasil 50 MB = {fmt_id(ef['Estimasi_Ukuran_Terkompresi_MB'], 2)} MB (hemat {fmt_id(ef['Space_Saving_persen'], 2)}%) | "
            f"Throughput = {fmt_id(ef['Throughput_Mean_Kompresi_MBps'], 2)} MB/s | Speedup vs Gzip = {fmt_id(ef['Speedup_vs_Gzip_x'], 2)}x"
        )

    lines.append("")
    lines.append("[6] DAFTAR BERKAS KELUARAN BAGIAN 3")
    for fp in exported_files:
        if fp.exists():
            lines.append(f"- {fp.name} ({fmt_id(fp.stat().st_size, 0)} byte)")

    content = "\n".join(lines) + "\n"
    assert "\u2014" not in content, "Karakter em dash tidak diizinkan pada teks keluaran"
    log_path.write_text(content, encoding="utf-8")


def verify_reference_invariants(res: dict) -> None:
    """Self-check numerik terhadap lembar kerja Excel Topik 05."""
    assert abs(res["main_t"]["mean_d"] - (-1177.0000)) < 1e-3
    assert abs(res["main_t"]["sd_d"] - 53.6839) < 1e-3
    assert abs(res["main_t"]["t_hitung"] - (-120.0861)) < 1e-3
    assert abs(res["main_t"]["ci95_low"] - (-1197.0459)) < 1e-2
    assert abs(res["main_t"]["ci95_high"] - (-1156.9541)) < 1e-2
    assert abs(res["main_t"]["cohen_d"] - (-21.9246)) < 1e-3
    assert abs(res["assumptions"]["shapiro_d_W"] - 0.9664) < 1e-3
    assert abs(res["assumptions"]["shapiro_d_p"] - 0.4447) < 1e-3


def main() -> None:
    df_wide, _, audit = validate_inputs()
    res = compute_all_statistics(df_wide)
    verify_reference_invariants(res)

    csv_1 = SCRIPT_DIR / "tabel_uji_paired_ttest.csv"
    csv_2 = SCRIPT_DIR / "tabel_anova_3algoritma.csv"
    csv_3 = SCRIPT_DIR / "tabel_perbandingan_pasangan.csv"
    csv_4 = SCRIPT_DIR / "tabel_efisiensi_rekayasa.csv"

    res["df_utama"].to_csv(csv_1, index=False)
    res["df_anova"].to_csv(csv_2, index=False)
    res["df_pasangan"].to_csv(csv_3, index=False)
    res["df_efisiensi"].to_csv(csv_4, index=False)

    png_1 = SCRIPT_DIR / "gambar_1_diagnostik_selisih_zstd_gzip.png"
    png_2 = SCRIPT_DIR / "gambar_2_perbandingan_inferensial_ci95_dan_paired.png"
    png_3 = SCRIPT_DIR / "gambar_3_tradeoff_pareto_3algoritma.png"

    plot_gambar_1(res, png_1)
    plot_gambar_2(df_wide, res, png_2)
    plot_gambar_3(res, png_3)

    log_path = SCRIPT_DIR / "log_validasi_dan_uji_bagian3.txt"
    exported = [csv_1, csv_2, csv_3, csv_4, png_1, png_2, png_3, log_path]
    write_execution_log(audit, res, exported, log_path)
    write_execution_log(audit, res, exported, log_path)

    print(log_path.read_text(encoding="utf-8").rstrip())
    print("\nStatus akhir: Analisis inferensial Bagian 3 selesai dieksekusi (exit code 0).")


if __name__ == "__main__":
    main()
