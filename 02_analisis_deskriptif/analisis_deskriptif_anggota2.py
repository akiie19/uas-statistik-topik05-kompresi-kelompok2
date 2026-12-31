"""
Pengolahan data, statistik deskriptif, interval kepercayaan 95%, uji asumsi,
dan visualisasi distribusi untuk Topik 05 (Gzip vs. Zstandard vs. LZ4).
"""
import os
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

ALGO = ["Gzip", "Zstandard", "LZ4"]
METRIK = {
    "Waktu_Kompresi_ms": "Waktu kompresi (ms)",
    "Rasio_Kompresi": "Rasio kompresi (x)",
}
WARNA = {"Gzip": "#4C72B0", "Zstandard": "#55A868", "LZ4": "#C44E52"}

EXCEL_PATH = BASE_DIR.parent / "Topik05_Kompresi_Data_Mahasiswa.xlsx"
RAW_CSV = BASE_DIR.parent / "01_benchmarking" / "hasil_benchmark.csv"

if EXCEL_PATH.is_file():
    df_excel = pd.read_excel(EXCEL_PATH, sheet_name="Data_Mentah")
    long_rows = []
    for _, r in df_excel.iterrows():
        run_no = int(r["Run"])
        for alg, c_ms, c_ras in [
            ("Gzip", "Gzip_ms", "Rasio_Gzip"),
            ("Zstandard", "Zstandard_ms", "Rasio_Zstandard"),
            ("LZ4", "LZ4_ms", "Rasio_LZ4"),
        ]:
            ras = float(r[c_ras])
            long_rows.append(
                {
                    "Run": run_no,
                    "Algoritma": alg,
                    "Waktu_Kompresi_ms": float(r[c_ms]),
                    "Ukuran_Asli_MB": 50.0,
                    "Ukuran_Kompresi_MB": round(50.0 / ras, 4),
                    "Rasio_Kompresi": ras,
                    "Data_Valid": True,
                }
            )
    df = pd.DataFrame(long_rows)
else:
    df = pd.read_csv(RAW_CSV)

log = [
    f"Sumber data: {EXCEL_PATH.name if EXCEL_PATH.is_file() else RAW_CSV.name}",
    f"Jumlah baris long: {len(df)}",
    f"Jumlah kolom: {df.shape[1]} ({', '.join(df.columns)})",
    f"Missing value total: {int(df.isnull().sum().sum())}",
    f"Baris duplikat penuh: {int(df.duplicated().sum())}",
    f"Duplikat pasangan (Run, Algoritma): {int(df.duplicated(['Run', 'Algoritma']).sum())}",
    f"Data_Valid semua True: {bool(df['Data_Valid'].all())}",
    "n per algoritma: " + ", ".join(f"{a}={int((df.Algoritma == a).sum())}" for a in ALGO),
    f"Ukuran berkas uji (MB): {df['Ukuran_Asli_MB'].unique().tolist()}",
    f"Nilai <= 0 pada Waktu_Kompresi_ms: {int((df['Waktu_Kompresi_ms'] <= 0).sum())}",
    f"Nilai <= 1 pada Rasio_Kompresi: {int((df['Rasio_Kompresi'] <= 1).sum())}",
]

df["Algoritma"] = pd.Categorical(df["Algoritma"], ALGO, ordered=True)
df = df.sort_values(["Run", "Algoritma"]).reset_index(drop=True)

rows_out = []
flag = pd.DataFrame(index=df.index)
for m in METRIK:
    flag[f"Outlier_{m}"] = False
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        idx = s[(s < lo) | (s > hi)].index
        flag.loc[idx, f"Outlier_{m}"] = True
        for i in idx:
            rows_out.append(
                {
                    "Metrik": m,
                    "Algoritma": a,
                    "Run": int(df.loc[i, "Run"]),
                    "Nilai": round(float(df.loc[i, m]), 4),
                    "Batas_bawah": round(float(lo), 4),
                    "Batas_atas": round(float(hi), 4),
                }
            )

tabel_outlier = pd.DataFrame(
    rows_out, columns=["Metrik", "Algoritma", "Run", "Nilai", "Batas_bawah", "Batas_atas"]
)
tabel_outlier.to_csv("tabel_outlier.csv", index=False)

clean = pd.concat([df.drop(columns=["Data_Valid"]), flag], axis=1)
clean.to_csv("dataset_bersih.csv", index=False)

piv_ms = df.pivot(index="Run", columns="Algoritma", values="Waktu_Kompresi_ms")
piv_r = df.pivot(index="Run", columns="Algoritma", values="Rasio_Kompresi")
wide = pd.DataFrame(
    {
        "Run": piv_ms.index.astype(int),
        "Gzip_ms": piv_ms["Gzip"].to_numpy(),
        "Zstandard_ms": piv_ms["Zstandard"].to_numpy(),
        "LZ4_ms": piv_ms["LZ4"].to_numpy(),
        "Rasio_Gzip": piv_r["Gzip"].to_numpy(),
        "Rasio_Zstandard": piv_r["Zstandard"].to_numpy(),
        "Rasio_LZ4": piv_r["LZ4"].to_numpy(),
    }
)
wide.to_csv("dataset_bersih_wide.csv", index=False)

rows_desk = []
for m in METRIK:
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        n_out = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
        rows_desk.append(
            {
                "Metrik": m,
                "Algoritma": a,
                "n": len(s),
                "Mean": s.mean(),
                "Median": s.median(),
                "SD": s.std(ddof=1),
                "Varians": s.var(ddof=1),
                "Min": s.min(),
                "Q1": q1,
                "Q3": q3,
                "IQR": iqr,
                "Max": s.max(),
                "Skewness": stats.skew(s, bias=False),
                "Outlier": n_out,
            }
        )
desk = pd.DataFrame(rows_desk)
desk.round(4).to_csv("tabel_deskriptif.csv", index=False)

rows_ci = []
for m in METRIK:
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        se = s.std(ddof=1) / np.sqrt(len(s))
        h = stats.t.ppf(0.975, len(s) - 1) * se
        rows_ci.append(
            {
                "Metrik": m,
                "Algoritma": a,
                "Mean": s.mean(),
                "CI95_bawah": s.mean() - h,
                "CI95_atas": s.mean() + h,
                "SE": se,
            }
        )
ci = pd.DataFrame(rows_ci)
ci.round(4).to_csv("tabel_ci95.csv", index=False)

rows_asumsi = []
for m, col_map in [
    ("Waktu_Kompresi_ms", {"Gzip": "Gzip_ms", "Zstandard": "Zstandard_ms", "LZ4": "LZ4_ms"}),
    ("Rasio_Kompresi", {"Gzip": "Rasio_Gzip", "Zstandard": "Rasio_Zstandard", "LZ4": "Rasio_LZ4"}),
]:
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        w_stat, p_val = stats.shapiro(s)
        rows_asumsi.append(
            {
                "Metrik": m,
                "Uji": f"Shapiro-Wilk ({a})",
                "Statistik": w_stat,
                "p_value": p_val,
                "Keputusan(a=0.05)": "Normal" if p_val >= 0.05 else "Tidak normal",
            }
        )
    diff_pair = wide[col_map["Zstandard"]] - wide[col_map["Gzip"]]
    w_stat, p_val = stats.shapiro(diff_pair)
    rows_asumsi.append(
        {
            "Metrik": m,
            "Uji": "Shapiro-Wilk (selisih Zstd - Gzip)",
            "Statistik": w_stat,
            "p_value": p_val,
            "Keputusan(a=0.05)": "Normal" if p_val >= 0.05 else "Tidak normal",
        }
    )
    grup = [df.loc[df.Algoritma == a, m] for a in ALGO]
    f_lev2, p_lev2 = stats.levene(grup[0], grup[1], center="median")
    rows_asumsi.append(
        {
            "Metrik": m,
            "Uji": "Levene (Gzip vs Zstandard)",
            "Statistik": f_lev2,
            "p_value": p_lev2,
            "Keputusan(a=0.05)": "Varians sama" if p_lev2 >= 0.05 else "Varians beda",
        }
    )
    f_lev3, p_lev3 = stats.levene(*grup, center="median")
    rows_asumsi.append(
        {
            "Metrik": m,
            "Uji": "Levene (3 algoritma)",
            "Statistik": f_lev3,
            "p_value": p_lev3,
            "Keputusan(a=0.05)": "Varians sama" if p_lev3 >= 0.05 else "Varians beda",
        }
    )

asumsi = pd.DataFrame(rows_asumsi)
asumsi.to_csv("tabel_asumsi.csv", index=False)

assert abs(desk.loc[(desk.Metrik == "Waktu_Kompresi_ms") & (desk.Algoritma == "Gzip"), "Mean"].iloc[0] - 1422.73) < 1e-2
assert abs(desk.loc[(desk.Metrik == "Waktu_Kompresi_ms") & (desk.Algoritma == "Zstandard"), "Mean"].iloc[0] - 245.73) < 1e-2
assert abs(desk.loc[(desk.Metrik == "Waktu_Kompresi_ms") & (desk.Algoritma == "LZ4"), "Mean"].iloc[0] - 65.4167) < 1e-2

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.4), dpi=220)
for ax, m, judul, log_y in [
    (ax1, "Waktu_Kompresi_ms", "(a) Sebaran Waktu Kompresi (ms, skala log)", True),
    (ax2, "Rasio_Kompresi", "(b) Sebaran Rasio Kompresi (x)", False),
]:
    data_list = [df.loc[df.Algoritma == a, m] for a in ALGO]
    bp = ax.boxplot(
        data_list,
        patch_artist=True,
        widths=0.48,
        showmeans=True,
        meanprops={"marker": "D", "markerfacecolor": "white", "markeredgecolor": "black", "markersize": 5.5},
        flierprops={"marker": "o", "markersize": 4.5, "markerfacecolor": "none"},
    )
    ax.set_xticks(range(1, len(ALGO) + 1))
    ax.set_xticklabels(ALGO)
    for patch, a in zip(bp["boxes"], ALGO):
        patch.set_facecolor(WARNA[a])
        patch.set_alpha(0.65)
    rng = np.random.default_rng(7)
    for idx_pos, d_arr in enumerate(data_list, 1):
        ax.scatter(rng.normal(idx_pos, 0.045, len(d_arr)), d_arr, s=11, color="black", alpha=0.4, zorder=3)
    if log_y:
        ax.set_yscale("log")
    ax.set_title(judul, fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Algoritma kompresi")
    ax.set_ylabel(METRIK[m])
    ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig("grafik_boxplot_kompresi.png", dpi=220)
plt.close(fig)

fig, axs = plt.subplots(1, 3, figsize=(11.2, 3.8), dpi=220)
for ax, a in zip(axs, ALGO):
    s = df.loc[df.Algoritma == a, "Waktu_Kompresi_ms"]
    ax.hist(s, bins=8, color=WARNA[a], alpha=0.78, edgecolor="white")
    ax.axvline(s.mean(), color="black", ls="--", lw=1.1, label=f"mean {s.mean():.2f}")
    ax.axvline(s.median(), color="black", ls=":", lw=1.1, label=f"median {s.median():.2f}")
    ax.set_title(f"{a} (skew = {stats.skew(s, bias=False):.3f})", fontsize=10, fontweight="bold")
    ax.set_xlabel("Waktu kompresi (ms)")
    ax.set_ylabel("Frekuensi")
    ax.legend(fontsize=8)
fig.suptitle("Distribusi Waktu Kompresi Berkas Log 50 MB per Algoritma (n = 30)", fontsize=11, fontweight="bold")
fig.tight_layout()
fig.savefig("grafik_histogram_kompresi.png", dpi=220)
plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(9.4, 4.2), dpi=220)
for ax, (m, lab) in zip(axs, METRIK.items()):
    sub = ci[ci.Metrik == m].set_index("Algoritma").loc[ALGO]
    yerr = [sub.Mean - sub.CI95_bawah, sub.CI95_atas - sub.Mean]
    ax.bar(ALGO, sub.Mean, yerr=yerr, capsize=6, color=[WARNA[a] for a in ALGO], alpha=0.8, width=0.52)
    fmt = ".2f"
    for i, a in enumerate(ALGO):
        offset = (sub.CI95_atas[a] - sub.Mean[a]) * 1.15 + sub.Mean[a] * 0.02
        ax.text(i, sub.Mean[a] + offset, f"{sub.Mean[a]:{fmt}}", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.set_ylim(0, sub.Mean.max() * 1.16)
    ax.set_ylabel(lab)
    ax.set_xlabel("Algoritma kompresi")
    ax.grid(axis="y", alpha=0.3)
    ax.set_title(f"{lab}: Mean dan 95% CI", fontsize=10.5, fontweight="bold")
fig.tight_layout()
fig.savefig("grafik_mean_ci95.png", dpi=220)
plt.close(fig)

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
print("\n".join(log))
print("\n[STATISTIK DESKRIPTIF]\n", desk.round(4).to_string(index=False))
print("\n[INTERVAL KEPERCAYAAN 95%]\n", ci.round(4).to_string(index=False))
print("\n[UJI ASUMSI]\n", asumsi.round(6).to_string(index=False))
print("\n[DETEKSI OUTLIER 1,5 x IQR]\n", tabel_outlier.to_string(index=False) if len(tabel_outlier) else "Tidak ada outlier waktu kompresi.")
Path("log_pembersihan.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
