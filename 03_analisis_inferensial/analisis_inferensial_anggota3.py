"""
Analisis statistik inferensial performa algoritma kompresi data (Topik 05).
Proyek UAS Statistik (PIF251314), Anggota 3 (Skenario Kelompok 3 Orang).
Program Studi Teknik Informatika, UIN Sultan Syarif Kasim Riau.

Skrip ini memvalidasi dataset bersih dari Bagian 2, menjalankan pengujian asumsi,
uji hipotesis berpasangan (Paired t-test dan Wilcoxon Signed-Rank), analisis
sensitivitas terhadap pencilan, uji omnibus Friedman beserta post-hoc
Holm-Bonferroni, evaluasi metrik efisiensi rekayasa, serta mengekspor 4 tabel CSV,
3 grafik diagnostik PNG (300 DPI), dan log eksekusi teks.
"""

from pathlib import Path
import math
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
# Backend non-interaktif mencegah galat Tkinter saat dijalankan tanpa jendela GUI.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


SCRIPT_DIR = Path(__file__).resolve().parent
ALPHA = 0.05

# Warna dipilih dengan rasio kontras >= 5,4:1 di atas putih agar memenuhi WCAG AA.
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
    raise FileNotFoundError(f"File input tidak ditemukan: {filename}")


def fmt_id(val: float, decimals: int = 2, signed: bool = False) -> str:
    if pd.isna(val):
        return "-"
    prefix = "+" if (signed and val > 0) else ""
    raw = f"{val:,.{decimals}f}"
    swapped = raw.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{prefix}{swapped}"


def fmt_p_id(pval: float) -> str:
    if pval < 1e-4:
        exp = int(math.floor(math.log10(pval)))
        mant = pval / (10 ** exp)
        return f"{fmt_id(mant, 3)} x 10^{exp}"
    return fmt_id(pval, 4)


def hodges_lehmann_exact_ci(diff: np.ndarray, alpha: float = ALPHA) -> tuple[float, float, float, float]:
    """Hitung pseudomedian Hodges-Lehmann dan CI eksak dari distribusi jumlah peringkat Wilcoxon."""
    n = len(diff)
    walsh = np.sort([0.5 * (diff[i] + diff[j]) for i in range(n) for j in range(i, n)])
    hl = float(np.median(walsh))

    # Pemrograman dinamis menghitung distribusi eksak jumlah subset {1..n} tanpa tie.
    max_rank_sum = n * (n + 1) // 2
    dp = np.zeros(max_rank_sum + 1, dtype=np.int64)
    dp[0] = 1
    for r in range(1, n + 1):
        dp[r:] += dp[:-r]

    total_outcomes = float(2 ** n)
    crit_c = max(c for c in range(max_rank_sum // 2) if dp[: c + 1].sum() / total_outcomes <= alpha / 2.0)
    coverage = 1.0 - 2.0 * (dp[: crit_c + 1].sum() / total_outcomes)
    return hl, float(walsh[crit_c]), float(walsh[max_rank_sum - 1 - crit_c]), float(coverage)


def holm_bonferroni(pvals: list[float]) -> list[float]:
    """Koreksi step-down Holm-Bonferroni dengan penjagaan monotonik pada p-value terurut."""
    m = len(pvals)
    order = np.argsort(pvals)
    adjusted = np.empty(m, dtype=float)
    running_max = 0.0
    for rank_idx, orig_idx in enumerate(order):
        scaled = min(1.0, pvals[orig_idx] * (m - rank_idx))
        running_max = max(running_max, scaled)
        adjusted[orig_idx] = running_max
    return adjusted.tolist()


def validate_inputs() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    wide_path = resolve_input_file("dataset_bersih_wide.csv")
    long_path = resolve_input_file("dataset_bersih.csv")

    df_wide = pd.read_csv(wide_path)
    df_long = pd.read_csv(long_path)

    assert len(df_long) == 90, f"Jumlah baris long harus 90, ditemukan {len(df_long)}"
    assert len(df_wide) == 30, f"Jumlah baris wide harus 30, ditemukan {len(df_wide)}"

    missing_long = int(df_long.isna().sum().sum())
    missing_wide = int(df_wide.isna().sum().sum())
    dup_long = int(df_long.duplicated(subset=["Run", "Algoritma"]).sum())
    dup_wide = int(df_wide.duplicated(subset=["Run"]).sum())

    assert missing_long == 0 and missing_wide == 0, "Ditemukan missing value pada dataset bersih"
    assert dup_long == 0 and dup_wide == 0, "Ditemukan duplikat kunci observasi"

    piv_comp = df_long.pivot(index="Run", columns="Algoritma", values="Waktu_Kompresi_ms")
    piv_decomp = df_long.pivot(index="Run", columns="Algoritma", values="Waktu_Dekompresi_ms")
    piv_ratio = df_long.pivot(index="Run", columns="Algoritma", values="Rasio_Kompresi")

    max_diff = 0.0
    for alg in ("Gzip", "Zstandard", "LZ4"):
        max_diff = max(
            max_diff,
            float(np.max(np.abs(df_wide[f"Waktu_Kompresi_ms_{alg}"].to_numpy() - piv_comp[alg].to_numpy()))),
            float(np.max(np.abs(df_wide[f"Waktu_Dekompresi_ms_{alg}"].to_numpy() - piv_decomp[alg].to_numpy()))),
            float(np.max(np.abs(df_wide[f"Rasio_Kompresi_{alg}"].to_numpy() - piv_ratio[alg].to_numpy()))),
        )
    assert max_diff == 0.0, f"Selisih sinkronisasi wide vs long tidak nol: {max_diff}"

    outlier_counts = {}
    for alg in ("Gzip", "Zstandard", "LZ4"):
        sub = df_long[df_long["Algoritma"] == alg]
        comp_runs = sub.loc[sub["Outlier_Waktu_Kompresi_ms"], "Run"].tolist()
        decomp_runs = sub.loc[sub["Outlier_Waktu_Dekompresi_ms"], "Run"].tolist()
        outlier_counts[alg] = {
            "kompresi_n": len(comp_runs),
            "kompresi_runs": comp_runs,
            "dekompresi_n": len(decomp_runs),
            "dekompresi_runs": decomp_runs,
        }

    audit = {
        "wide_path": str(wide_path),
        "long_path": str(long_path),
        "n_long": len(df_long),
        "n_wide": len(df_wide),
        "missing_total": missing_long + missing_wide,
        "dup_total": dup_long + dup_wide,
        "max_sync_diff": max_diff,
        "ukuran_asli_byte": int(df_long["Ukuran_Asli_byte"].iloc[0]),
        "outliers": outlier_counts,
    }
    return df_wide, df_long, audit


def run_paired_t_left(x_zstd: np.ndarray, x_gzip: np.ndarray) -> dict:
    diff = x_zstd - x_gzip
    n = len(diff)
    df = n - 1
    mean_d = float(np.mean(diff))
    med_d = float(np.median(diff))
    sd_d = float(np.std(diff, ddof=1))
    se_d = sd_d / math.sqrt(n)
    iqr_d = float(np.percentile(diff, 75) - np.percentile(diff, 25))

    t_res = stats.ttest_rel(x_zstd, x_gzip, alternative="less")
    t_crit = float(stats.t.ppf(ALPHA, df=df))
    ci_low, ci_high = stats.t.interval(1.0 - ALPHA, df=df, loc=mean_d, scale=se_d)
    ci_one_sided_upper = float(mean_d + stats.t.ppf(1.0 - ALPHA, df=df) * se_d)

    dz = mean_d / sd_d
    # Faktor koreksi bias sampel kecil eksak Hedges melalui fungsi log-gamma.
    j_factor = math.exp(math.lgamma(df / 2.0) - 0.5 * math.log(df / 2.0) - math.lgamma((df - 1.0) / 2.0))
    gz = dz * j_factor

    return {
        "n": n,
        "df": df,
        "diff": diff,
        "neg_count": int(np.sum(diff < 0)),
        "mean_d": mean_d,
        "median_d": med_d,
        "sd_d": sd_d,
        "se_d": se_d,
        "iqr_d": iqr_d,
        "t_stat": float(t_res.statistic),
        "t_crit": t_crit,
        "p_val": float(t_res.pvalue),
        "ci95_low": float(ci_low),
        "ci95_high": float(ci_high),
        "ci95_upper_1sided": ci_one_sided_upper,
        "cohen_dz": float(dz),
        "hedges_gz": float(gz),
        "keputusan": "Tolak H0" if t_res.pvalue < ALPHA else "Gagal Tolak H0",
    }


def run_wilcoxon_left(diff: np.ndarray) -> dict:
    n = len(diff)
    res_exact = stats.wilcoxon(diff, alternative="less", method="exact")
    res_approx = stats.wilcoxon(diff, alternative="less", method="approx")

    ranks_abs = stats.rankdata(np.abs(diff))
    r_plus = float(ranks_abs[diff > 0].sum())
    r_minus = float(ranks_abs[diff < 0].sum())
    r_rb = (r_plus - r_minus) / (r_plus + r_minus)

    mu_w = n * (n + 1) / 4.0
    sigma_w = math.sqrt(n * (n + 1) * (2 * n + 1) / 24.0)
    z_stat = (r_plus - mu_w) / sigma_w
    r_z = abs(z_stat) / math.sqrt(n)

    hl, ci_low, ci_high, cov = hodges_lehmann_exact_ci(diff, alpha=ALPHA)
    return {
        "n": n,
        "w_stat": float(res_exact.statistic),
        "r_plus": r_plus,
        "r_minus": r_minus,
        "z_stat": float(z_stat),
        "p_exact": float(res_exact.pvalue),
        "p_approx": float(res_approx.pvalue),
        "hl": hl,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "ci_coverage": cov,
        "r_rb": float(r_rb),
        "r_z": float(r_z),
        "keputusan": "Tolak H0" if res_exact.pvalue < ALPHA else "Gagal Tolak H0",
    }


def compute_all_statistics(df_wide: pd.DataFrame, df_long: pd.DataFrame) -> dict:
    g_c = df_wide["Waktu_Kompresi_ms_Gzip"].to_numpy()
    z_c = df_wide["Waktu_Kompresi_ms_Zstandard"].to_numpy()
    l_c = df_wide["Waktu_Kompresi_ms_LZ4"].to_numpy()

    g_d = df_wide["Waktu_Dekompresi_ms_Gzip"].to_numpy()
    z_d = df_wide["Waktu_Dekompresi_ms_Zstandard"].to_numpy()
    l_d = df_wide["Waktu_Dekompresi_ms_LZ4"].to_numpy()

    main_t = run_paired_t_left(z_c, g_c)
    main_w = run_wilcoxon_left(main_t["diff"])

    sw_w, sw_p = stats.shapiro(main_t["diff"])
    lev_med_3 = stats.levene(g_c, z_c, l_c, center="median")
    lev_med_2 = stats.levene(g_c, z_c, center="median")
    lev_mean_3 = stats.levene(g_c, z_c, l_c, center="mean")
    lev_mean_2 = stats.levene(g_c, z_c, center="mean")

    assumptions = {
        "shapiro_W": float(sw_w),
        "shapiro_p": float(sw_p),
        "levene_med_3_F": float(lev_med_3.statistic),
        "levene_med_3_p": float(lev_med_3.pvalue),
        "levene_med_2_F": float(lev_med_2.statistic),
        "levene_med_2_p": float(lev_med_2.pvalue),
        "levene_mean_3_F": float(lev_mean_3.statistic),
        "levene_mean_3_p": float(lev_mean_3.pvalue),
        "levene_mean_2_F": float(lev_mean_2.statistic),
        "levene_mean_2_p": float(lev_mean_2.pvalue),
    }

    mask_no_run9 = (df_wide["Run"] != 9).to_numpy()
    sens_no9 = run_paired_t_left(z_c[mask_no_run9], g_c[mask_no_run9])

    iqr_outlier_runs = (
        set(df_long.loc[(df_long["Algoritma"] == "Gzip") & df_long["Outlier_Waktu_Kompresi_ms"], "Run"])
        | set(df_long.loc[(df_long["Algoritma"] == "Zstandard") & df_long["Outlier_Waktu_Kompresi_ms"], "Run"])
    )
    mask_no_iqr = (~df_wide["Run"].isin(sorted(iqr_outlier_runs))).to_numpy()
    sens_no_iqr = run_paired_t_left(z_c[mask_no_iqr], g_c[mask_no_iqr])
    sens_no_iqr["excluded_runs"] = sorted(int(r) for r in iqr_outlier_runs)

    ln_t = run_paired_t_left(np.log(z_c), np.log(g_c))
    ln_t["geo_speedup"] = math.exp(-ln_t["mean_d"])
    ln_t["geo_ci_low"] = math.exp(-ln_t["ci95_high"])
    ln_t["geo_ci_high"] = math.exp(-ln_t["ci95_low"])

    rows_utama = [
        {
            "Spesifikasi_Uji": "One-Tailed Paired t-test (Data Penuh)",
            "Kategori": "Uji Parametrik Utama",
            "n": main_t["n"],
            "df": main_t["df"],
            "Estimasi_Selisih": round(main_t["mean_d"], 4),
            "Satuan_Estimasi": "ms (Mean d)",
            "SE_atau_IQR": round(main_t["se_d"], 4),
            "Statistik_Uji": round(main_t["t_stat"], 4),
            "Nilai_Kritis_atau_Z": round(main_t["t_crit"], 4),
            "p_value": main_t["p_val"],
            "CI95_Bawah": round(main_t["ci95_low"], 4),
            "CI95_Atas": round(main_t["ci95_high"], 4),
            "CI95_Satu_Arah_Atas": round(main_t["ci95_upper_1sided"], 4),
            "Effect_Size_Utama": round(main_t["cohen_dz"], 4),
            "Jenis_Effect_Size": "Cohen's d_z",
            "Effect_Size_Sekunder": round(main_t["hedges_gz"], 4),
            "Keputusan": main_t["keputusan"],
        },
        {
            "Spesifikasi_Uji": "One-Tailed Wilcoxon Signed-Rank (Data Penuh, Exact)",
            "Kategori": "Uji Non-Parametrik Utama",
            "n": main_w["n"],
            "df": np.nan,
            "Estimasi_Selisih": round(main_w["hl"], 4),
            "Satuan_Estimasi": "ms (Hodges-Lehmann)",
            "SE_atau_IQR": round(main_t["iqr_d"], 4),
            "Statistik_Uji": round(main_w["w_stat"], 4),
            "Nilai_Kritis_atau_Z": round(main_w["z_stat"], 4),
            "p_value": main_w["p_exact"],
            "CI95_Bawah": round(main_w["ci_low"], 4),
            "CI95_Atas": round(main_w["ci_high"], 4),
            "CI95_Satu_Arah_Atas": np.nan,
            "Effect_Size_Utama": round(main_w["r_rb"], 4),
            "Jenis_Effect_Size": "Rank-Biserial r_rb",
            "Effect_Size_Sekunder": round(main_w["r_z"], 4),
            "Keputusan": main_w["keputusan"],
        },
        {
            "Spesifikasi_Uji": "Paired t-test Tanpa Run 9 (Sensitivitas Pencilan Ekstrem)",
            "Kategori": "Uji Sensitivitas",
            "n": sens_no9["n"],
            "df": sens_no9["df"],
            "Estimasi_Selisih": round(sens_no9["mean_d"], 4),
            "Satuan_Estimasi": "ms (Mean d)",
            "SE_atau_IQR": round(sens_no9["se_d"], 4),
            "Statistik_Uji": round(sens_no9["t_stat"], 4),
            "Nilai_Kritis_atau_Z": round(sens_no9["t_crit"], 4),
            "p_value": sens_no9["p_val"],
            "CI95_Bawah": round(sens_no9["ci95_low"], 4),
            "CI95_Atas": round(sens_no9["ci95_high"], 4),
            "CI95_Satu_Arah_Atas": round(sens_no9["ci95_upper_1sided"], 4),
            "Effect_Size_Utama": round(sens_no9["cohen_dz"], 4),
            "Jenis_Effect_Size": "Cohen's d_z",
            "Effect_Size_Sekunder": round(sens_no9["hedges_gz"], 4),
            "Keputusan": sens_no9["keputusan"],
        },
        {
            "Spesifikasi_Uji": "Paired t-test Tanpa Outlier IQR Gzip/Zstd (Run 6,7,8,9,13,17)",
            "Kategori": "Uji Sensitivitas",
            "n": sens_no_iqr["n"],
            "df": sens_no_iqr["df"],
            "Estimasi_Selisih": round(sens_no_iqr["mean_d"], 4),
            "Satuan_Estimasi": "ms (Mean d)",
            "SE_atau_IQR": round(sens_no_iqr["se_d"], 4),
            "Statistik_Uji": round(sens_no_iqr["t_stat"], 4),
            "Nilai_Kritis_atau_Z": round(sens_no_iqr["t_crit"], 4),
            "p_value": sens_no_iqr["p_val"],
            "CI95_Bawah": round(sens_no_iqr["ci95_low"], 4),
            "CI95_Atas": round(sens_no_iqr["ci95_high"], 4),
            "CI95_Satu_Arah_Atas": round(sens_no_iqr["ci95_upper_1sided"], 4),
            "Effect_Size_Utama": round(sens_no_iqr["cohen_dz"], 4),
            "Jenis_Effect_Size": "Cohen's d_z",
            "Effect_Size_Sekunder": round(sens_no_iqr["hedges_gz"], 4),
            "Keputusan": sens_no_iqr["keputusan"],
        },
        {
            "Spesifikasi_Uji": "Paired t-test Skala Logaritma Natural ln(X)",
            "Kategori": "Uji Sensitivitas",
            "n": ln_t["n"],
            "df": ln_t["df"],
            "Estimasi_Selisih": round(ln_t["geo_speedup"], 4),
            "Satuan_Estimasi": "x (Geometric Speedup)",
            "SE_atau_IQR": round(ln_t["se_d"], 4),
            "Statistik_Uji": round(ln_t["t_stat"], 4),
            "Nilai_Kritis_atau_Z": round(ln_t["t_crit"], 4),
            "p_value": ln_t["p_val"],
            "CI95_Bawah": round(ln_t["geo_ci_low"], 4),
            "CI95_Atas": round(ln_t["geo_ci_high"], 4),
            "CI95_Satu_Arah_Atas": np.nan,
            "Effect_Size_Utama": round(ln_t["cohen_dz"], 4),
            "Jenis_Effect_Size": "Cohen's d_z (skala ln)",
            "Effect_Size_Sekunder": round(ln_t["hedges_gz"], 4),
            "Keputusan": ln_t["keputusan"],
        },
    ]
    df_utama = pd.DataFrame(rows_utama)

    omnibus_rows = []
    posthoc_rows = []
    for metrik_label, col_label, arrays in [
        ("Waktu_Kompresi_ms", "Waktu Kompresi (ms)", (g_c, z_c, l_c)),
        ("Waktu_Dekompresi_ms", "Waktu Dekompresi (ms)", (g_d, z_d, l_d)),
    ]:
        n_blk = len(arrays[0])
        fr = stats.friedmanchisquare(*arrays)
        kendall_w = float(fr.statistic) / (n_blk * 2.0)
        ranks_mat = np.array([stats.rankdata([arrays[0][i], arrays[1][i], arrays[2][i]]) for i in range(n_blk)])
        mean_ranks = ranks_mat.mean(axis=0)

        rank_pairs = sorted(zip(["Gzip", "Zstandard", "LZ4"], mean_ranks), key=lambda x: x[1])
        urutan_str = " < ".join(f"{nm} ({rk:.2f})" for nm, rk in rank_pairs)

        omnibus_rows.append(
            {
                "Metrik": metrik_label,
                "Label_Metrik": col_label,
                "n_Blok": n_blk,
                "k_Algoritma": 3,
                "df": 2,
                "Chi2_Friedman": round(float(fr.statistic), 4),
                "p_value": float(fr.pvalue),
                "Kendalls_W": round(kendall_w, 4),
                "Mean_Rank_Gzip": round(float(mean_ranks[0]), 4),
                "Mean_Rank_Zstandard": round(float(mean_ranks[1]), 4),
                "Mean_Rank_LZ4": round(float(mean_ranks[2]), 4),
                "Urutan_Mean_Rank": urutan_str,
                "Keputusan": "Tolak H0" if fr.pvalue < ALPHA else "Gagal Tolak H0",
            }
        )

        pair_specs = [
            ("Zstandard vs. Gzip", arrays[1] - arrays[0]),
            ("LZ4 vs. Gzip", arrays[2] - arrays[0]),
            ("LZ4 vs. Zstandard", arrays[2] - arrays[1]),
        ]
        raw_pvals = []
        temp_rows = []
        for pair_name, pdiff in pair_specs:
            w_two = stats.wilcoxon(pdiff, alternative="two-sided", method="exact")
            ranks_abs = stats.rankdata(np.abs(pdiff))
            r_plus = float(ranks_abs[pdiff > 0].sum())
            r_minus = float(ranks_abs[pdiff < 0].sum())
            r_rb = (r_plus - r_minus) / (r_plus + r_minus)
            hl, lo, hi, cov = hodges_lehmann_exact_ci(pdiff, alpha=ALPHA)
            raw_pvals.append(float(w_two.pvalue))
            temp_rows.append(
                {
                    "Metrik": metrik_label,
                    "Pasangan": pair_name,
                    "n": n_blk,
                    "Menang_Kiri_Negatif": int(np.sum(pdiff < 0)),
                    "Menang_Kanan_Positif": int(np.sum(pdiff > 0)),
                    "Hodges_Lehmann_ms": round(hl, 4),
                    "CI95_Exact_Bawah_ms": round(lo, 4),
                    "CI95_Exact_Atas_ms": round(hi, 4),
                    "Cakupan_CI_persen": round(cov * 100.0, 2),
                    "Wilcoxon_W": round(float(w_two.statistic), 4),
                    "p_raw_two_sided": float(w_two.pvalue),
                    "Rank_Biserial_r_rb": round(float(r_rb), 4),
                }
            )
        adj_pvals = holm_bonferroni(raw_pvals)
        for row_dict, p_adj in zip(temp_rows, adj_pvals):
            row_dict["p_Holm_Bonferroni"] = p_adj
            row_dict["Keputusan"] = "Signifikan (Tolak H0)" if p_adj < ALPHA else "Tidak Signifikan"
            posthoc_rows.append(row_dict)

    df_omnibus = pd.DataFrame(omnibus_rows)
    df_posthoc = pd.DataFrame(posthoc_rows)

    # Throughput memakai megabyte desimal (10^6 byte) selaras dengan konvensi ukuran 10,98 MB di Bagian 1.
    ukuran_asli = int(df_long["Ukuran_Asli_byte"].iloc[0])
    ukuran_mb = ukuran_asli / 1_000_000.0
    gzip_mean_c = float(np.mean(g_c))
    gzip_med_c = float(np.median(g_c))
    gzip_med_d = float(np.median(g_d))

    level_map = {
        "Gzip": "compresslevel=9 (default Python)",
        "Zstandard": "level=3 (default zstandard)",
        "LZ4": "level=1 (default lz4.frame)",
    }
    efisiensi_rows = []
    for alg, arr_c, arr_d in [("Gzip", g_c, g_d), ("Zstandard", z_c, z_d), ("LZ4", l_c, l_d)]:
        sub = df_long[df_long["Algoritma"] == alg]
        uk_komp = int(sub["Ukuran_Kompresi_byte"].iloc[0])
        rasio_vals = sub["Rasio_Kompresi"].to_numpy()
        rasio = float(rasio_vals[0])
        sd_rasio = float(np.std(rasio_vals, ddof=1))
        space_saving = (1.0 - uk_komp / ukuran_asli) * 100.0

        mean_c = float(np.mean(arr_c))
        med_c = float(np.median(arr_c))
        mean_d = float(np.mean(arr_d))
        med_d = float(np.median(arr_d))

        tp_mean_c = ukuran_mb / (mean_c / 1000.0)
        tp_med_c = ukuran_mb / (med_c / 1000.0)
        tp_mean_d = ukuran_mb / (mean_d / 1000.0)
        tp_med_d = ukuran_mb / (med_d / 1000.0)

        efisiensi_rows.append(
            {
                "Algoritma": alg,
                "Konfigurasi_Default": level_map[alg],
                "Ukuran_Asli_byte": ukuran_asli,
                "Ukuran_Kompresi_byte": uk_komp,
                "Ukuran_Kompresi_KB": round(uk_komp / 1000.0, 2),
                "Rasio_Kompresi_x": round(rasio, 4),
                "SD_Rasio_Kompresi": round(sd_rasio, 4),
                "Space_Saving_persen": round(space_saving, 2),
                "Mean_Kompresi_ms": round(mean_c, 3),
                "Median_Kompresi_ms": round(med_c, 3),
                "Throughput_Mean_Kompresi_MBps": round(tp_mean_c, 2),
                "Throughput_Median_Kompresi_MBps": round(tp_med_c, 2),
                "Speedup_Mean_Kompresi_vs_Gzip_x": round(gzip_mean_c / mean_c, 2),
                "Speedup_Median_Kompresi_vs_Gzip_x": round(gzip_med_c / med_c, 2),
                "Reduksi_Waktu_Mean_vs_Gzip_persen": round((1.0 - mean_c / gzip_mean_c) * 100.0, 2),
                "Reduksi_Waktu_Median_vs_Gzip_persen": round((1.0 - med_c / gzip_med_c) * 100.0, 2),
                "Mean_Dekompresi_ms": round(mean_d, 3),
                "Median_Dekompresi_ms": round(med_d, 3),
                "Throughput_Mean_Dekompresi_MBps": round(tp_mean_d, 2),
                "Throughput_Median_Dekompresi_MBps": round(tp_med_d, 2),
                "Speedup_Median_Dekompresi_vs_Gzip_x": round(gzip_med_d / med_d, 2),
                "Estimasi_Kompresi_10GB_Median_detik": round(10_000.0 / tp_med_c, 2),
                "Estimasi_Ukuran_10GB_Terkompresi_MB": round(10_000.0 / rasio, 2),
            }
        )
    df_efisiensi = pd.DataFrame(efisiensi_rows)

    return {
        "assumptions": assumptions,
        "main_t": main_t,
        "main_w": main_w,
        "sens_no9": sens_no9,
        "sens_no_iqr": sens_no_iqr,
        "ln_t": ln_t,
        "df_utama": df_utama,
        "df_omnibus": df_omnibus,
        "df_posthoc": df_posthoc,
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


def plot_gambar_1(df_wide: pd.DataFrame, res: dict, out_path: Path) -> None:
    diff = res["main_t"]["diff"]
    mean_d = res["main_t"]["mean_d"]
    med_d = res["main_t"]["median_d"]
    sw_w = res["assumptions"]["shapiro_W"]
    sw_p = res["assumptions"]["shapiro_p"]

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.7), dpi=300)
    fig.patch.set_facecolor("white")

    apply_axes_style(ax1)
    bins = np.linspace(min(diff) - 60.0, 60.0, 18)
    ax1.hist(diff, bins=bins, color=PALETTE["Zstandard"], edgecolor="white", alpha=0.86, label="Frekuensi selisih d_i")
    rng = np.random.default_rng(42)
    jitter = rng.uniform(0.25, 0.75, size=len(diff))
    ax1.scatter(diff, jitter, color=PALETTE["Neutral"], s=20, alpha=0.8, zorder=4, label="Observasi per run (n = 30)")

    ax1.axvline(0.0, color="#566573", linestyle=":", linewidth=1.4, label="Batas H0 (0 ms)")
    ax1.axvline(mean_d, color=PALETTE["Gzip"], linestyle="--", linewidth=1.6, label=f"Mean = {fmt_id(mean_d, 2)} ms")
    ax1.axvline(med_d, color=PALETTE["LZ4"], linestyle="-.", linewidth=1.6, label=f"Median = {fmt_id(med_d, 2)} ms")

    d_run9 = float(diff[df_wide["Run"].to_numpy() == 9][0])
    ax1.annotate(
        f"Run 9 (pencilan ekstrem Gzip)\nd_9 = {fmt_id(d_run9, 2)} ms",
        xy=(d_run9, 1.0),
        xytext=(d_run9 + 420.0, 9.5),
        fontsize=8.8,
        color=PALETTE["Gzip"],
        fontweight="bold",
        arrowprops={"arrowstyle": "->", "color": PALETTE["Gzip"], "lw": 1.2},
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#FDEDEC", "edgecolor": PALETTE["Gzip"], "lw": 0.8},
    )

    ax1.set_title("(a) Distribusi Selisih Berpasangan (Zstandard - Gzip)", fontsize=10.8, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax1.set_xlabel("Selisih Waktu Kompresi d_i (ms)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_ylabel("Frekuensi (Jumlah Run)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_id(x, 0)))
    ax1.legend(loc="upper left", fontsize=8.3, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    apply_axes_style(ax2)
    (osm, osr), (slope, intercept, _) = stats.probplot(diff, dist="norm")
    ax2.scatter(osm, osr, color=PALETTE["Zstandard"], edgecolor="white", s=44, zorder=4, label="Kuantil empiris d_i")
    x_line = np.array([min(osm), max(osm)])
    ax2.plot(x_line, slope * x_line + intercept, color=PALETTE["Gzip"], linestyle="--", linewidth=1.5, label="Garis referensi normal")

    idx_min = int(np.argmin(osr))
    ax2.annotate(
        f"Run 9 ({fmt_id(osr[idx_min], 1)} ms)",
        xy=(osm[idx_min], osr[idx_min]),
        xytext=(osm[idx_min] + 0.45, osr[idx_min] + 380.0),
        fontsize=8.6,
        color=PALETTE["Gzip"],
        arrowprops={"arrowstyle": "->", "color": PALETTE["Gzip"], "lw": 1.1},
    )

    box_txt = (
        f"Uji Normalitas Shapiro-Wilk (n = 30)\n"
        f"Statistik W = {fmt_id(sw_w, 4)}\n"
        f"p-value = {fmt_p_id(sw_p)}\n"
        f"Keputusan (alpha = 0,05): Tidak Normal\n"
        f"Seluruh 30/30 selisih bernilai negatif"
    )
    ax2.text(
        0.04,
        0.34,
        box_txt,
        transform=ax2.transAxes,
        fontsize=8.5,
        verticalalignment="top",
        color=PALETTE["Neutral"],
        bbox={"boxstyle": "round,pad=0.4", "facecolor": PALETTE["Highlight"], "edgecolor": PALETTE["Neutral"], "lw": 0.8},
    )

    ax2.set_title("(b) Normal Q-Q Plot Selisih Waktu Kompresi d_i", fontsize=10.8, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax2.set_xlabel("Kuantil Teoretis Normal Standar", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.set_ylabel("Kuantil Sampel d_i (ms)", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0)))
    ax2.legend(loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    fig.tight_layout(pad=1.6)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_gambar_2(df_wide: pd.DataFrame, res: dict, out_path: Path) -> None:
    runs = df_wide["Run"].to_numpy()
    g_c = df_wide["Waktu_Kompresi_ms_Gzip"].to_numpy()
    z_c = df_wide["Waktu_Kompresi_ms_Zstandard"].to_numpy()
    l_c = df_wide["Waktu_Kompresi_ms_LZ4"].to_numpy()

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.8), dpi=300)
    fig.patch.set_facecolor("white")

    apply_axes_style(ax1)
    ax1.plot(runs, g_c, marker="o", markersize=4.2, linewidth=1.5, color=PALETTE["Gzip"], label="Gzip (level 9)")
    ax1.plot(runs, z_c, marker="s", markersize=4.0, linewidth=1.5, color=PALETTE["Zstandard"], label="Zstandard (level 3)")
    ax1.plot(runs, l_c, marker="^", markersize=4.2, linewidth=1.5, color=PALETTE["LZ4"], label="LZ4 (level 1)")
    ax1.set_yscale("log")
    ax1.set_ylim(6.0, 5800.0)

    ax1.annotate(
        f"Run 9 Gzip: {fmt_id(g_c[8], 1)} ms",
        xy=(9, g_c[8]),
        xytext=(10.5, 1950.0),
        fontsize=8.4,
        color=PALETTE["Gzip"],
        fontweight="bold",
        arrowprops={"arrowstyle": "->", "color": PALETTE["Gzip"], "lw": 1.1},
    )
    ax1.annotate(
        f"Run 6 lonjakan bersama\n(LZ4: {fmt_id(l_c[5], 1)} ms)",
        xy=(6, l_c[5]),
        xytext=(9.5, 130.0),
        fontsize=8.1,
        color=PALETTE["LZ4"],
        arrowprops={"arrowstyle": "->", "color": PALETTE["LZ4"], "lw": 1.0},
    )

    ax1.set_title("(a) Profil Waktu Kompresi Berpasangan Lintas 30 Run", fontsize=10.8, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax1.set_xlabel("Nomor Pengulangan (Run 1 - 30)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_ylabel("Waktu Kompresi (ms, skala log)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_xticks([1, 5, 10, 15, 20, 25, 30])
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0) if y >= 1 else fmt_id(y, 1)))
    ax1.legend(loc="upper right", fontsize=8.4, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    apply_axes_style(ax2)
    mt = res["main_t"]
    mw = res["main_w"]
    s9 = res["sens_no9"]
    si = res["sens_no_iqr"]

    methods = [
        ("Paired t-test\nTanpa Outlier IQR (n = 24)", si["mean_d"], si["ci95_low"], si["ci95_high"], PALETTE["LZ4"]),
        ("Paired t-test\nTanpa Run 9 (n = 29)", s9["mean_d"], s9["ci95_low"], s9["ci95_high"], "#2874A6"),
        ("Wilcoxon Hodges-Lehmann\nData Penuh (n = 30, CI 95,03%)", mw["hl"], mw["ci_low"], mw["ci_high"], PALETTE["Zstandard"]),
        ("Paired t-test\nData Penuh (n = 30)", mt["mean_d"], mt["ci95_low"], mt["ci95_high"], PALETTE["Gzip"]),
    ]

    y_pos = np.arange(len(methods))
    for idx, (_, est, lo, hi, col) in enumerate(methods):
        ax2.errorbar(
            est,
            idx,
            xerr=[[est - lo], [hi - est]],
            fmt="o",
            color=col,
            ecolor=col,
            elinewidth=2.1,
            capsize=5,
            markersize=6.5,
            zorder=4,
        )
        ax2.text(
            est,
            idx + 0.21,
            f"{fmt_id(est, 2)} ms [{fmt_id(lo, 2)}; {fmt_id(hi, 2)}]",
            ha="center",
            va="bottom",
            fontsize=8.2,
            color=PALETTE["Neutral"],
            fontweight="bold",
        )

    ax2.axvline(0.0, color="#566573", linestyle="--", linewidth=1.4, label="Batas H0 (0 ms)")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([m[0] for m in methods], fontsize=8.7)
    ax2.set_xlim(-745.0, 65.0)
    ax2.set_ylim(-0.55, len(methods) - 0.30)
    ax2.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_id(x, 0)))
    ax2.set_title("(b) Estimasi Selisih (Zstandard - Gzip) & Interval Kepercayaan 95%", fontsize=10.8, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax2.set_xlabel("Selisih Waktu Kompresi (ms) [Negatif = Zstandard Lebih Cepat]", fontsize=9.5, color=PALETTE["Neutral"])
    ax2.legend(loc="lower left", fontsize=8.4, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    fig.tight_layout(pad=1.6)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_gambar_3(res: dict, out_path: Path) -> None:
    df_ef = res["df_efisiensi"].set_index("Algoritma")

    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.8), dpi=300)
    fig.patch.set_facecolor("white")

    apply_axes_style(ax1)
    frontier_x = [
        df_ef.loc["Zstandard", "Throughput_Median_Kompresi_MBps"],
        df_ef.loc["LZ4", "Throughput_Median_Kompresi_MBps"],
    ]
    frontier_y = [
        df_ef.loc["Zstandard", "Rasio_Kompresi_x"],
        df_ef.loc["LZ4", "Rasio_Kompresi_x"],
    ]
    ax1.plot(frontier_x, frontier_y, linestyle="--", linewidth=1.4, color="#566573", zorder=2, label="Batas Pareto (Zstandard - LZ4)")

    label_positions = {
        "Gzip": ((115.0, 12.5), "left", "center"),
        "Zstandard": ((565.0, 77.0), "left", "center"),
        "LZ4": ((975.0, 12.5), "right", "center"),
    }
    markers = {"Gzip": "o", "Zstandard": "s", "LZ4": "^"}

    for alg in ("Gzip", "Zstandard", "LZ4"):
        tx = float(df_ef.loc[alg, "Throughput_Median_Kompresi_MBps"])
        ry = float(df_ef.loc[alg, "Rasio_Kompresi_x"])
        kb = float(df_ef.loc[alg, "Ukuran_Kompresi_KB"])
        sv = float(df_ef.loc[alg, "Space_Saving_persen"])
        ax1.scatter(tx, ry, s=115, marker=markers[alg], color=PALETTE[alg], edgecolor="white", linewidth=1.2, zorder=5)
        (lx, ly), h_align, v_align = label_positions[alg]
        ax1.annotate(
            f"{alg}\n{fmt_id(tx, 2)} MB/s | {fmt_id(ry, 2)}x\n({fmt_id(kb, 2)} KB; hemat {fmt_id(sv, 2)}%)",
            xy=(tx, ry),
            xytext=(lx, ly),
            ha=h_align,
            va=v_align,
            fontsize=8.1,
            color=PALETTE[alg],
            fontweight="bold",
            zorder=6,
            arrowprops={"arrowstyle": "->", "color": PALETTE[alg], "lw": 1.0, "shrinkA": 4, "shrinkB": 6},
            bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": PALETTE[alg], "lw": 0.8},
        )

    ax1.annotate(
        "",
        xy=(df_ef.loc["Zstandard", "Throughput_Median_Kompresi_MBps"] - 22.0, df_ef.loc["Zstandard", "Rasio_Kompresi_x"] - 2.2),
        xytext=(df_ef.loc["Gzip", "Throughput_Median_Kompresi_MBps"] + 22.0, df_ef.loc["Gzip", "Rasio_Kompresi_x"] + 2.2),
        arrowprops={"arrowstyle": "->", "color": PALETTE["Zstandard"], "lw": 1.3, "ls": ":"},
        zorder=3,
    )
    ax1.text(
        35.0,
        71.5,
        "Dominasi Pareto Zstandard\natas Gzip (14,87x lebih cepat\n& rasio 3,95x lebih tinggi)",
        fontsize=8.1,
        color=PALETTE["Zstandard"],
        style="italic",
        zorder=6,
    )

    ax1.set_xlim(-55.0, 1240.0)
    ax1.set_ylim(0.0, 96.0)
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_id(x, 0)))
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{fmt_id(y, 0)}x"))
    ax1.set_title("(a) Trade-Off Throughput Kompresi vs. Rasio Kompresi", fontsize=10.8, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax1.set_xlabel("Throughput Kompresi Median (MB/s)", fontsize=9.8, color=PALETTE["Neutral"])
    ax1.set_ylabel("Rasio Kompresi Deterministik (Ukuran Asli / Kompresi)", fontsize=9.6, color=PALETTE["Neutral"])
    ax1.legend(loc="upper right", fontsize=8.3, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    apply_axes_style(ax2)
    algs = ["Gzip", "Zstandard", "LZ4"]
    tp_comp = [float(df_ef.loc[a, "Throughput_Median_Kompresi_MBps"]) for a in algs]
    tp_decomp = [float(df_ef.loc[a, "Throughput_Median_Dekompresi_MBps"]) for a in algs]

    x_idx = np.arange(len(algs))
    width = 0.35
    bars1 = ax2.bar(x_idx - width / 2, tp_comp, width, color=PALETTE["Zstandard"], alpha=0.92, label="Kompresi (Median)")
    bars2 = ax2.bar(x_idx + width / 2, tp_decomp, width, color=PALETTE["LZ4"], alpha=0.88, label="Dekompresi (Median)")

    for bar in list(bars1) + list(bars2):
        h = bar.get_height()
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            h + 18.0,
            fmt_id(h, 2),
            ha="center",
            va="bottom",
            fontsize=8.3,
            color=PALETTE["Neutral"],
            fontweight="bold",
        )

    ax2.set_xticks(x_idx)
    ax2.set_xticklabels(algs, fontsize=9.8, fontweight="bold")
    ax2.set_ylim(0.0, 1230.0)
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda y, _: fmt_id(y, 0)))
    ax2.set_title("(b) Perbandingan Throughput Median Kompresi vs. Dekompresi", fontsize=10.8, fontweight="bold", color=PALETTE["Neutral"], pad=10)
    ax2.set_xlabel("Algoritma Kompresi", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.set_ylabel("Throughput Median (MB/s)", fontsize=9.8, color=PALETTE["Neutral"])
    ax2.legend(loc="upper left", fontsize=8.6, frameon=True, facecolor="white", edgecolor=PALETTE["Grid"])

    fig.tight_layout(pad=1.6)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_execution_log(audit: dict, res: dict, exported_files: list[Path], log_path: Path) -> None:
    mt = res["main_t"]
    mw = res["main_w"]
    asmp = res["assumptions"]
    s9 = res["sens_no9"]
    si = res["sens_no_iqr"]
    ln_t = res["ln_t"]
    df_om = res["df_omnibus"]
    df_ph = res["df_posthoc"]
    df_ef = res["df_efisiensi"]

    lines = [
        "LOG VALIDASI DATA DAN ANALISIS STATISTIK INFERENSIAL (BAGIAN 3)",
        "Proyek UAS Statistik (PIF251314) - Topik 05: Performa Algoritma Kompresi Data",
        "Peran: Anggota 3 (Inferential Statistical Analyst - Skenario Kelompok 3 Orang)",
        "==============================================================================",
        "",
        "[1] AUDIT INTEGRITAS INPUT (KESINAMBUNGAN BAGIAN 1 & BAGIAN 2)",
        f"- File long format : {Path(audit['long_path']).name} ({audit['n_long']} baris)",
        f"- File wide format : {Path(audit['wide_path']).name} ({audit['n_wide']} baris)",
        f"- Missing value    : {audit['missing_total']}",
        f"- Duplikat kunci   : {audit['dup_total']}",
        f"- Selisih sinkronisasi wide vs long : {fmt_id(audit['max_sync_diff'], 1)}",
        f"- Ukuran asli file benchmark        : {fmt_id(audit['ukuran_asli_byte'], 0)} byte ({fmt_id(audit['ukuran_asli_byte']/1e6, 2)} MB desimal)",
        "- Deteksi outlier (aturan 1,5 x IQR, seluruhnya dipertahankan):",
    ]
    for alg in ("Gzip", "Zstandard", "LZ4"):
        inf = audit["outliers"][alg]
        lines.append(
            f"  * {alg:9s}: Kompresi = {inf['kompresi_n']} run {inf['kompresi_runs']} | "
            f"Dekompresi = {inf['dekompresi_n']} run {inf['dekompresi_runs']}"
        )

    lines.extend(
        [
            "",
            "[2] UJI ASUMSI SELISIH BERPASANGAN (d_i = Waktu_Zstandard - Waktu_Gzip)",
            f"- Dominasi arah negatif : {mt['neg_count']}/{mt['n']} run (100,0%)",
            f"- Mean selisih (d_bar)  : {fmt_id(mt['mean_d'], 4)} ms | Median_d : {fmt_id(mt['median_d'], 4)} ms",
            f"- SD selisih (s_d)      : {fmt_id(mt['sd_d'], 4)} ms | SE_d : {fmt_id(mt['se_d'], 4)} ms | IQR_d : {fmt_id(mt['iqr_d'], 4)} ms",
            f"- Shapiro-Wilk pada d_i : W = {fmt_id(asmp['shapiro_W'], 4)}, p = {asmp['shapiro_p']:.3e} -> Tidak Normal",
            f"- Levene berbasis median: 3 algoritma F = {fmt_id(asmp['levene_med_3_F'], 4)} (p = {fmt_id(asmp['levene_med_3_p'], 4)}); "
            f"Gzip vs Zstd F = {fmt_id(asmp['levene_med_2_F'], 4)} (p = {fmt_id(asmp['levene_med_2_p'], 4)})",
            f"- Levene berbasis mean  : 3 algoritma F = {fmt_id(asmp['levene_mean_3_F'], 4)} (p = {fmt_id(asmp['levene_mean_3_p'], 4)}); "
            f"Gzip vs Zstd F = {fmt_id(asmp['levene_mean_2_F'], 4)} (p = {fmt_id(asmp['levene_mean_2_p'], 4)})",
            "",
            "[3] UJI HIPOTESIS UTAMA TOPIK 05 (H0: mu_zstd >= mu_gzip vs H1: mu_zstd < mu_gzip, alpha = 0,05)",
            f"- One-Tailed Paired t-test : t({mt['df']}) = {fmt_id(mt['t_stat'], 4)}, t_kritis = {fmt_id(mt['t_crit'], 4)}, "
            f"p = {mt['p_val']:.3e} -> {mt['keputusan']}",
            f"  * 95% CI dua arah        : [{fmt_id(mt['ci95_low'], 4)}; {fmt_id(mt['ci95_high'], 4)}] ms "
            f"(batas atas 95% satu arah = {fmt_id(mt['ci95_upper_1sided'], 4)} ms)",
            f"  * Effect size            : Cohen's d_z = {fmt_id(mt['cohen_dz'], 4)}, Hedges' g_z = {fmt_id(mt['hedges_gz'], 4)} (Besar)",
            f"- One-Tailed Wilcoxon Test : W = {fmt_id(mw['w_stat'], 1)} (R+ = {mw['r_plus']:.0f}, R- = {mw['r_minus']:.0f}), "
            f"Z = {fmt_id(mw['z_stat'], 4)}, p_exact = {mw['p_exact']:.3e}, p_approx = {mw['p_approx']:.3e} -> {mw['keputusan']}",
            f"  * Hodges-Lehmann         : {fmt_id(mw['hl'], 4)} ms, Exact {fmt_id(mw['ci_coverage']*100, 2)}% CI "
            f"[{fmt_id(mw['ci_low'], 4)}; {fmt_id(mw['ci_high'], 4)}] ms",
            f"  * Effect size            : Rank-Biserial r_rb = {fmt_id(mw['r_rb'], 4)}, r = |Z|/sqrt(30) = {fmt_id(mw['r_z'], 4)} (Sangat Besar)",
            "",
            "[4] UJI SENSITIVITAS KETAHANAN TERHADAP PENCILAN (OUTLIER ROBUSTNESS)",
            f"- Tanpa Run 9 (n = {s9['n']})           : d_bar = {fmt_id(s9['mean_d'], 2)} ms, t({s9['df']}) = {fmt_id(s9['t_stat'], 4)}, "
            f"p = {s9['p_val']:.3e}, 95% CI [{fmt_id(s9['ci95_low'], 2)}; {fmt_id(s9['ci95_high'], 2)}] ms, d_z = {fmt_id(s9['cohen_dz'], 3)} -> {s9['keputusan']}",
            f"- Tanpa Outlier IQR {si['excluded_runs']} (n = {si['n']}): d_bar = {fmt_id(si['mean_d'], 2)} ms, t({si['df']}) = {fmt_id(si['t_stat'], 4)}, "
            f"p = {si['p_val']:.3e}, 95% CI [{fmt_id(si['ci95_low'], 2)}; {fmt_id(si['ci95_high'], 2)}] ms, d_z = {fmt_id(si['cohen_dz'], 3)} -> {si['keputusan']}",
            f"- Skala ln(X) (n = {ln_t['n']})           : t({ln_t['df']}) = {fmt_id(ln_t['t_stat'], 4)}, p = {ln_t['p_val']:.3e}, "
            f"Geometric Speedup = {fmt_id(ln_t['geo_speedup'], 2)}x (95% CI [{fmt_id(ln_t['geo_ci_low'], 2)}x; {fmt_id(ln_t['geo_ci_high'], 2)}x]) -> {ln_t['keputusan']}",
            "",
            "[5] ANALISIS OMNIBUS 3 ALGORITMA (FRIEDMAN + POST-HOC HOLM-BONFERRONI, TWO-SIDED)",
        ]
    )

    for _, om_row in df_om.iterrows():
        urutan_id = str(om_row["Urutan_Mean_Rank"]).replace(".", ",")
        lines.append(
            f"- {om_row['Label_Metrik']}: Chi2({om_row['df']}) = {fmt_id(om_row['Chi2_Friedman'], 4)}, "
            f"p = {om_row['p_value']:.3e}, Kendall's W = {fmt_id(om_row['Kendalls_W'], 4)} | Mean rank: {urutan_id}"
        )
        sub_ph = df_ph[df_ph["Metrik"] == om_row["Metrik"]]
        for _, ph in sub_ph.iterrows():
            lines.append(
                f"  * {ph['Pasangan']:20s} ({ph['Menang_Kiri_Negatif']}/30 negatif, {ph['Menang_Kanan_Positif']}/30 positif): "
                f"HL = {fmt_id(ph['Hodges_Lehmann_ms'], 2, signed=True)} ms "
                f"[{fmt_id(ph['CI95_Exact_Bawah_ms'], 2, signed=True)}; {fmt_id(ph['CI95_Exact_Atas_ms'], 2, signed=True)}], "
                f"W = {ph['Wilcoxon_W']:.0f}, p_Holm = {ph['p_Holm_Bonferroni']:.2e}, r_rb = {fmt_id(ph['Rank_Biserial_r_rb'], 3, signed=True)}"
            )

    lines.append("")
    lines.append("[6] EVALUASI DETERMINISTIK RASIO KOMPRESI DAN THROUGHPUT REKAYASA")
    for _, ef in df_ef.iterrows():
        lines.append(
            f"- {ef['Algoritma']:9s} ({ef['Konfigurasi_Default']}): Ukuran = {fmt_id(ef['Ukuran_Kompresi_byte'], 0)} byte "
            f"({fmt_id(ef['Ukuran_Kompresi_KB'], 2)} KB) | Rasio = {fmt_id(ef['Rasio_Kompresi_x'], 2)}x (SD = 0) | "
            f"Space Saving = {fmt_id(ef['Space_Saving_persen'], 2)}% | "
            f"Throughput Median Kompresi = {fmt_id(ef['Throughput_Median_Kompresi_MBps'], 2)} MB/s | "
            f"Throughput Median Dekompresi = {fmt_id(ef['Throughput_Median_Dekompresi_MBps'], 2)} MB/s"
        )

    lines.append("")
    lines.append("[7] DAFTAR FILE KELUARAN BAGIAN 3")
    for fp in exported_files:
        if fp.exists():
            lines.append(f"- {fp.name} ({fmt_id(fp.stat().st_size, 0)} byte)")

    content = "\n".join(lines) + "\n"
    assert "\u2014" not in content, "Karakter em dash tidak diizinkan pada teks keluaran"
    log_path.write_text(content, encoding="utf-8")


def verify_reference_invariants(res: dict) -> None:
    """Self-check numerik untuk memastikan hasil skrip konsisten terhadap kontrak data."""
    assert abs(res["main_t"]["mean_d"] - (-475.0280)) < 1e-3
    assert abs(res["main_t"]["t_stat"] - (-4.7792)) < 1e-3
    assert abs(res["main_w"]["hl"] - (-353.4330)) < 1e-3
    assert abs(res["main_w"]["ci_low"] - (-422.4078)) < 1e-3
    assert abs(res["main_w"]["ci_high"] - (-315.4088)) < 1e-3
    assert abs(res["df_omnibus"]["Chi2_Friedman"].iloc[0] - 58.0667) < 1e-3
    assert abs(res["df_omnibus"]["Chi2_Friedman"].iloc[1] - 52.4667) < 1e-3


def main() -> None:
    df_wide, df_long, audit = validate_inputs()
    res = compute_all_statistics(df_wide, df_long)
    verify_reference_invariants(res)

    csv_1 = SCRIPT_DIR / "tabel_uji_utama_dan_sensitivitas.csv"
    csv_2 = SCRIPT_DIR / "tabel_omnibus_friedman.csv"
    csv_3 = SCRIPT_DIR / "tabel_posthoc_holm.csv"
    csv_4 = SCRIPT_DIR / "tabel_efisiensi_rekayasa.csv"

    res["df_utama"].to_csv(csv_1, index=False)
    res["df_omnibus"].to_csv(csv_2, index=False)
    res["df_posthoc"].to_csv(csv_3, index=False)
    res["df_efisiensi"].to_csv(csv_4, index=False)

    png_1 = SCRIPT_DIR / "gambar_1_diagnostik_selisih_zstd_gzip.png"
    png_2 = SCRIPT_DIR / "gambar_2_perbandingan_inferensial_ci95_dan_paired.png"
    png_3 = SCRIPT_DIR / "gambar_3_tradeoff_pareto_3algoritma.png"

    plot_gambar_1(df_wide, res, png_1)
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
