
import gzip
import zstandard as zstd
import lz4.frame
import time
import pandas as pd

# Membaca dataset
with open("dataset_benchmark.txt", "rb") as file:
    data = file.read()

ukuran_asli = len(data)

# Menyiapkan algoritma kompresi
algoritma = {
    "Gzip": {
        "compress": gzip.compress,
        "decompress": gzip.decompress
    },
    "Zstandard": {
        "compress": zstd.ZstdCompressor().compress,
        "decompress": zstd.ZstdDecompressor().decompress
    },
    "LZ4": {
        "compress": lz4.frame.compress,
        "decompress": lz4.frame.decompress
    }
}

hasil = []

# Melakukan warm-up
for nama, fungsi in algoritma.items():
    compressed = fungsi["compress"](data)
    fungsi["decompress"](compressed)

print("Memulai eksperimen benchmark...")
print("Jumlah pengulangan: 30")

# Pengujian sebanyak 30 kali
for run in range(1, 31):
    for nama, fungsi in algoritma.items():

        # Mengukur waktu kompresi
        mulai = time.perf_counter()
        compressed = fungsi["compress"](data)
        selesai = time.perf_counter()

        waktu_kompresi = (selesai - mulai) * 1000

        # Mengukur waktu dekompresi
        mulai = time.perf_counter()
        decompressed = fungsi["decompress"](compressed)
        selesai = time.perf_counter()

        waktu_dekompresi = (selesai - mulai) * 1000

        # Memastikan data hasil dekompresi sama
        valid = decompressed == data

        # Menghitung rasio kompresi
        ukuran_kompresi = len(compressed)
        rasio = ukuran_asli / ukuran_kompresi

        hasil.append({
            "Run": run,
            "Algoritma": nama,
            "Waktu_Kompresi_ms": waktu_kompresi,
            "Waktu_Dekompresi_ms": waktu_dekompresi,
            "Ukuran_Asli_byte": ukuran_asli,
            "Ukuran_Kompresi_byte": ukuran_kompresi,
            "Rasio_Kompresi": rasio,
            "Data_Valid": valid
        })

    print(f"Pengujian ke-{run} selesai")

# Menyimpan hasil ke CSV
df = pd.DataFrame(hasil)
df.to_csv("hasil_benchmark.csv", index=False)

print("\nEksperimen selesai!")
print("Jumlah seluruh pengukuran:", len(df))
print("Semua data berhasil dikembalikan:", df["Data_Valid"].all())
print("Hasil disimpan ke hasil_benchmark.csv")
