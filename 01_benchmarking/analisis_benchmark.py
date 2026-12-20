
import pandas as pd

# Membaca hasil benchmark
df = pd.read_csv("hasil_benchmark.csv")

print("===== VALIDASI HASIL BENCHMARK =====")
print("Jumlah baris:", len(df))
print("Jumlah data kosong:", df.isnull().sum().sum())
print("Semua data valid:", df["Data_Valid"].all())

# Menghitung statistik setiap algoritma
kolom = [
    "Waktu_Kompresi_ms",
    "Waktu_Dekompresi_ms",
    "Rasio_Kompresi"
]

print("\n===== RATA-RATA HASIL BENCHMARK =====")
rata_rata = df.groupby("Algoritma")[kolom].mean()
print(rata_rata.round(3))

print("\n===== STATISTIK DESKRIPTIF =====")
for nama in df["Algoritma"].unique():
    print(f"\n{nama}")
    print(df[df["Algoritma"] == nama][kolom].describe().round(3))
