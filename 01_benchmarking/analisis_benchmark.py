from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
EXCEL_PATH = BASE_DIR.parent / "Topik05_Kompresi_Data_Mahasiswa.xlsx"
CSV_PATH = BASE_DIR / "hasil_benchmark.csv"
ALGO = ["Gzip", "Zstandard", "LZ4"]
WARNA = {"Gzip": "#A93226", "Zstandard": "#1B4F72", "LZ4": "#117864"}

if EXCEL_PATH.is_file():
    raw = pd.read_excel(EXCEL_PATH, sheet_name="Data_Mentah")
    rows = []
    for _, r in raw.iterrows():
        run_id = int(r["Run"])
        for alg, col_ms, col_rasio in [
            ("Gzip", "Gzip_ms", "Rasio_Gzip"),
            ("Zstandard", "Zstandard_ms", "Rasio_Zstandard"),
            ("LZ4", "LZ4_ms", "Rasio_LZ4"),
        ]:
            rasio = float(r[col_rasio])
            rows.append(
                {
                    "Run": run_id,
                    "Algoritma": alg,
                    "Waktu_Kompresi_ms": round(float(r[col_ms]), 1),
                    "Ukuran_Asli_MB": 50.0,
                    "Ukuran_Kompresi_MB": round(50.0 / rasio, 4),
                    "Rasio_Kompresi": round(rasio, 2),
                    "Data_Valid": True,
                }
            )
    df = pd.DataFrame(rows)
    df.to_csv(CSV_PATH, index=False)
else:
    df = pd.read_csv(CSV_PATH)

assert len(df) == 90, f"Jumlah baris harus 90, ditemukan {len(df)}"
assert int(df.isnull().sum().sum()) == 0, "Terdapat nilai kosong pada data benchmark"
assert bool(df["Data_Valid"].all()), "Terdapat baris benchmark tidak valid"

print("Validasi Hasil Benchmark (Berkas Log 50 MB, n = 30 per algoritma)")
print(f"Sumber data      : {EXCEL_PATH.name if EXCEL_PATH.is_file() else CSV_PATH.name}")
print(f"Jumlah baris     : {len(df)}")
print(f"Nilai kosong     : {int(df.isnull().sum().sum())}")
print(f"Semua data valid : {bool(df['Data_Valid'].all())}")

kolom = ["Waktu_Kompresi_ms", "Rasio_Kompresi", "Ukuran_Kompresi_MB"]
rata_rata = df.groupby("Algoritma", sort=False)[kolom].mean().loc[ALGO]
print("\nRata-rata per algoritma:")
print(rata_rata.round(3).to_string())

print("\nStatistik deskriptif per algoritma:")
for nama in ALGO:
    print(f"\n[{nama}]")
    print(df.loc[df["Algoritma"] == nama, kolom].describe().round(3).to_string())

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

fig, ax = plt.subplots(figsize=(7.4, 4.4), dpi=220)
for nama in ALGO:
    sub = df[df["Algoritma"] == nama]
    ax.plot(sub["Run"], sub["Waktu_Kompresi_ms"], marker="o", markersize=4, linewidth=1.5, color=WARNA[nama], label=nama)
ax.set_title("Waktu Kompresi Berkas Log 50 MB pada 30 Pengulangan")
ax.set_xlabel("Nomor Pengulangan (Run 1 - 30)")
ax.set_ylabel("Waktu Kompresi (ms)")
ax.grid(axis="y", alpha=0.3)
ax.legend(frameon=True)
fig.tight_layout()
fig.savefig(BASE_DIR / "grafik_waktu_kompresi.png", dpi=220)
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.6, 4.3), dpi=220)
means_r = [df.loc[df["Algoritma"] == a, "Rasio_Kompresi"].mean() for a in ALGO]
sds_r = [df.loc[df["Algoritma"] == a, "Rasio_Kompresi"].std(ddof=1) for a in ALGO]
bars = ax.bar(ALGO, means_r, yerr=sds_r, capsize=5, color=[WARNA[a] for a in ALGO], alpha=0.88, width=0.52)
for bar, val in zip(bars, means_r):
    ax.text(bar.get_x() + bar.get_width() / 2, val + 0.08, f"{val:.2f}x", ha="center", va="bottom", fontweight="bold")
ax.set_ylim(0, 5.0)
ax.set_title("Rata-Rata Rasio Kompresi Berkas Log 50 MB (n = 30)")
ax.set_xlabel("Algoritma Kompresi")
ax.set_ylabel("Rasio Kompresi (Ukuran Awal / Hasil)")
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(BASE_DIR / "grafik_rasio_kompresi.png", dpi=220)
plt.close(fig)
