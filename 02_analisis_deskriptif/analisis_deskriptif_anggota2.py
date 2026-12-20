"""
Bagian 2 - Data Management dan Descriptive Analyst
Topik 5: Gzip vs Zstandard vs LZ4 (waktu kompresi, dekompresi, rasio)
Input : hasil_benchmark.csv (dari Anggota 1)
Output: dataset_bersih.csv, dataset_bersih_wide.csv, tabel_deskriptif.csv,
        tabel_outlier.csv, tabel_asumsi.csv, tabel_ci95.csv, grafik_*.png
"""
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

ALGO = ["Gzip", "Zstandard", "LZ4"]
METRIK = {
    "Waktu_Kompresi_ms": "Waktu kompresi (ms)",
    "Waktu_Dekompresi_ms": "Waktu dekompresi (ms)",
    "Rasio_Kompresi": "Rasio kompresi (x)",
}
WARNA = {"Gzip": "#4C72B0", "Zstandard": "#55A868", "LZ4": "#C44E52"}

# ---------- 1. Pemeriksaan & pembersihan data ----------
import os
from pathlib import Path
_BASE_DIR = Path(__file__).resolve().parent
os.chdir(_BASE_DIR)
_RAW_CSV = _BASE_DIR / "hasil_benchmark.csv" if (_BASE_DIR / "hasil_benchmark.csv").is_file() else _BASE_DIR.parent / "01_benchmarking" / "hasil_benchmark.csv"
df = pd.read_csv(_RAW_CSV)
log = []
log.append(f"Jumlah baris awal: {len(df)}")
log.append(f"Jumlah kolom: {df.shape[1]} ({', '.join(df.columns)})")
log.append(f"Missing value total: {int(df.isnull().sum().sum())}")
log.append(f"Baris duplikat penuh: {int(df.duplicated().sum())}")
log.append(f"Duplikat pasangan (Run, Algoritma): {int(df.duplicated(['Run','Algoritma']).sum())}")
log.append(f"Data_Valid semua True: {bool(df['Data_Valid'].all())}")
log.append("n per algoritma: " + ", ".join(f"{a}={int((df.Algoritma==a).sum())}" for a in ALGO))
log.append("Ukuran asli unik (byte): " + str(df["Ukuran_Asli_byte"].unique().tolist()))
for m in ["Waktu_Kompresi_ms", "Waktu_Dekompresi_ms"]:
    log.append(f"Nilai <= 0 pada {m}: {int((df[m] <= 0).sum())}")
# konsistensi rasio = ukuran asli / ukuran kompresi
selisih = (df["Ukuran_Asli_byte"] / df["Ukuran_Kompresi_byte"] - df["Rasio_Kompresi"]).abs().max()
log.append(f"Selisih maks rasio hitung ulang vs kolom: {selisih:.2e}")

df["Algoritma"] = pd.Categorical(df["Algoritma"], ALGO, ordered=True)
df = df.sort_values(["Run", "Algoritma"]).reset_index(drop=True)

# ---------- 2. Deteksi outlier (1,5 x IQR), dipertahankan ----------
rows_out = []
flag = pd.DataFrame(index=df.index)
for m in ["Waktu_Kompresi_ms", "Waktu_Dekompresi_ms"]:
    flag[f"Outlier_{m}"] = False
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        q1, q3 = s.quantile(.25), s.quantile(.75)
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        idx = s[(s < lo) | (s > hi)].index
        flag.loc[idx, f"Outlier_{m}"] = True
        for i in idx:
            rows_out.append({"Metrik": m, "Algoritma": a, "Run": int(df.loc[i, "Run"]),
                             "Nilai": round(df.loc[i, m], 3), "Batas_bawah": round(lo, 3),
                             "Batas_atas": round(hi, 3)})
tabel_outlier = pd.DataFrame(rows_out)
tabel_outlier.to_csv("tabel_outlier.csv", index=False)

clean = pd.concat([df.drop(columns=["Data_Valid"]), flag], axis=1)
clean.to_csv("dataset_bersih.csv", index=False)

# format lebar (berpasangan per Run) untuk Anggota 3
wide = df.pivot(index="Run", columns="Algoritma",
                values=["Waktu_Kompresi_ms", "Waktu_Dekompresi_ms", "Rasio_Kompresi"])
wide.columns = [f"{m}_{a}" for m, a in wide.columns]
wide.reset_index().to_csv("dataset_bersih_wide.csv", index=False)

# ---------- 3. Statistik deskriptif ----------
rows = []
for m, lab in METRIK.items():
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        q1, q3 = s.quantile(.25), s.quantile(.75)
        iqr = q3 - q1
        n_out = int(((s < q1 - 1.5*iqr) | (s > q3 + 1.5*iqr)).sum())
        rows.append({"Metrik": m, "Algoritma": a, "n": len(s), "Mean": s.mean(),
                     "Median": s.median(), "SD": s.std(ddof=1), "Varians": s.var(ddof=1),
                     "Min": s.min(), "Q1": q1, "Q3": q3, "IQR": iqr, "Max": s.max(),
                     "Skewness": (stats.skew(s, bias=False) if s.std(ddof=1) > 1e-9 * abs(s.mean()) else np.nan), "Outlier": n_out})
desk = pd.DataFrame(rows)
desk.round(4).to_csv("tabel_deskriptif.csv", index=False)

# ---------- 4. CI 95% (distribusi t) ----------
rows = []
for m in ["Waktu_Kompresi_ms", "Waktu_Dekompresi_ms", "Rasio_Kompresi"]:
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        se = s.std(ddof=1) / np.sqrt(len(s))
        h = stats.t.ppf(.975, len(s) - 1) * se
        rows.append({"Metrik": m, "Algoritma": a, "Mean": s.mean(),
                     "CI95_bawah": s.mean() - h, "CI95_atas": s.mean() + h, "SE": se})
ci = pd.DataFrame(rows)
ci.round(4).to_csv("tabel_ci95.csv", index=False)

# ---------- 5. Karakteristik distribusi: normalitas & kesamaan varians ----------
rows = []
for m in ["Waktu_Kompresi_ms", "Waktu_Dekompresi_ms"]:
    for a in ALGO:
        s = df.loc[df.Algoritma == a, m]
        W, p = stats.shapiro(s)
        rows.append({"Metrik": m, "Uji": f"Shapiro-Wilk ({a})", "Statistik": W, "p_value": p,
                     "Keputusan(a=0.05)": "Normal" if p > .05 else "Tidak normal"})
    # selisih berpasangan Zstd - Gzip (relevan untuk paired t-test)
    wz = wide[f"{m}_Zstandard"] - wide[f"{m}_Gzip"]
    W, p = stats.shapiro(wz)
    rows.append({"Metrik": m, "Uji": "Shapiro-Wilk (selisih Zstd - Gzip)", "Statistik": W,
                 "p_value": p, "Keputusan(a=0.05)": "Normal" if p > .05 else "Tidak normal"})
    g = [df.loc[df.Algoritma == a, m] for a in ALGO]
    L, p = stats.levene(*g, center="median")
    rows.append({"Metrik": m, "Uji": "Levene (3 algoritma)", "Statistik": L, "p_value": p,
                 "Keputusan(a=0.05)": "Varians sama" if p > .05 else "Varians beda"})
    L, p = stats.levene(g[0], g[1], center="median")
    rows.append({"Metrik": m, "Uji": "Levene (Gzip vs Zstandard)", "Statistik": L, "p_value": p,
                 "Keputusan(a=0.05)": "Varians sama" if p > .05 else "Varians beda"})
asumsi = pd.DataFrame(rows)
asumsi.to_csv("tabel_asumsi.csv", index=False)

# ---------- 6. Visualisasi ----------
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

def boxplot(m, lab, fname, log_y=False):
    fig, ax = plt.subplots(figsize=(7, 4.6))
    data = [df.loc[df.Algoritma == a, m] for a in ALGO]
    bp = ax.boxplot(data, patch_artist=True, widths=.5, showmeans=True,
                    meanprops=dict(marker="D", markerfacecolor="white", markeredgecolor="black", markersize=6),
                    flierprops=dict(marker="o", markersize=5, markerfacecolor="none"))
    ax.set_xticks(range(1, len(ALGO) + 1)); ax.set_xticklabels(ALGO)
    for patch, a in zip(bp["boxes"], ALGO):
        patch.set_facecolor(WARNA[a]); patch.set_alpha(.6)
    for i, d in enumerate(data, 1):
        ax.scatter(np.random.default_rng(1).normal(i, .05, len(d)), d, s=10, color="black", alpha=.35, zorder=3)
    if log_y: ax.set_yscale("log")
    ax.set_ylabel(lab + (" - skala log" if log_y else ""))
    ax.set_xlabel("Algoritma kompresi")
    ax.set_title(f"Sebaran {lab.lower()} per algoritma (n = 30)\nberlian = rata-rata")
    ax.grid(axis="y", alpha=.3)
    fig.tight_layout(); fig.savefig(fname, dpi=200); plt.close(fig)

boxplot("Waktu_Kompresi_ms", "Waktu kompresi (ms)", "grafik_boxplot_kompresi.png", log_y=True)
boxplot("Waktu_Dekompresi_ms", "Waktu dekompresi (ms)", "grafik_boxplot_dekompresi.png", log_y=True)

def hist(m, lab, fname):
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.8))
    for ax, a in zip(axs, ALGO):
        s = df.loc[df.Algoritma == a, m]
        ax.hist(s, bins=12, color=WARNA[a], alpha=.75, edgecolor="white")
        ax.axvline(s.mean(), color="black", ls="--", lw=1, label=f"mean {s.mean():.1f}")
        ax.axvline(s.median(), color="black", ls=":", lw=1, label=f"median {s.median():.1f}")
        ax.set_title(f"{a} (skew = {stats.skew(s, bias=False):.2f})")
        ax.set_xlabel(lab); ax.set_ylabel("Frekuensi"); ax.legend(fontsize=8)
    fig.suptitle(f"Histogram {lab.lower()}"); fig.tight_layout()
    fig.savefig(fname, dpi=200); plt.close(fig)

hist("Waktu_Kompresi_ms", "Waktu kompresi (ms)", "grafik_histogram_kompresi.png")
hist("Waktu_Dekompresi_ms", "Waktu dekompresi (ms)", "grafik_histogram_dekompresi.png")

def err(metrics, fname):
    fig, axs = plt.subplots(1, len(metrics), figsize=(4.6 * len(metrics), 4.3))
    axs = np.atleast_1d(axs)
    for ax, (m, lab) in zip(axs, metrics):
        sub = ci[ci.Metrik == m].set_index("Algoritma").loc[ALGO]
        yerr = [sub.Mean - sub.CI95_bawah, sub.CI95_atas - sub.Mean]
        ax.bar(ALGO, sub.Mean, yerr=yerr, capsize=6, color=[WARNA[a] for a in ALGO], alpha=.75)
        for i, a in enumerate(ALGO):
            ax.text(i, sub.Mean[a] + (sub.CI95_atas[a] - sub.Mean[a]) * 1.05,
                    f"{sub.Mean[a]:.1f}", ha="center", va="bottom", fontsize=9)
        ax.set_ylabel(lab); ax.set_xlabel("Algoritma kompresi"); ax.grid(axis="y", alpha=.3)
        ax.set_title(f"{lab}\nrata-rata dan CI 95%")
    fig.tight_layout(); fig.savefig(fname, dpi=200); plt.close(fig)

err([("Waktu_Kompresi_ms", "Waktu kompresi (ms)"), ("Waktu_Dekompresi_ms", "Waktu dekompresi (ms)"),
     ("Rasio_Kompresi", "Rasio kompresi (x)")], "grafik_mean_ci95.png")

# ---------- 7. Cetak ringkasan ----------
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
print("\n".join(log))
print("\n== DESKRIPTIF ==\n", desk.round(3).to_string(index=False))
print("\n== CI95 ==\n", ci.round(3).to_string(index=False))
print("\n== ASUMSI ==\n", asumsi.round(5).to_string(index=False))
print("\n== OUTLIER ==\n", tabel_outlier.to_string(index=False))
open("log_pembersihan.txt", "w").write("\n".join(log))
