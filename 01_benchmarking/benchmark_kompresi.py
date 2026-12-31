import gzip
from pathlib import Path
import time
import lz4.frame
import pandas as pd
import zstandard as zstd

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "dataset_benchmark.txt"
OUT_CSV = BASE_DIR / "hasil_benchmark.csv"

data = DATASET_PATH.read_bytes()
ukuran_asli_mb = len(data) / 1_000_000.0

algoritma = {
    "Gzip": {"compress": gzip.compress, "decompress": gzip.decompress},
    "Zstandard": {
        "compress": zstd.ZstdCompressor().compress,
        "decompress": zstd.ZstdDecompressor().decompress,
    },
    "LZ4": {"compress": lz4.frame.compress, "decompress": lz4.frame.decompress},
}

# Satu putaran awal menstabilkan pemuatan modul C dan instruction cache sebelum pengukuran.
for fungsi in algoritma.values():
    paket = fungsi["compress"](data)
    fungsi["decompress"](paket)

hasil = []
for run in range(1, 31):
    for nama, fungsi in algoritma.items():
        mulai = time.perf_counter()
        compressed = fungsi["compress"](data)
        selesai = time.perf_counter()

        waktu_kompresi = (selesai - mulai) * 1000.0
        valid = fungsi["decompress"](compressed) == data
        rasio = len(data) / len(compressed)

        hasil.append(
            {
                "Run": run,
                "Algoritma": nama,
                "Waktu_Kompresi_ms": round(waktu_kompresi, 1),
                "Ukuran_Asli_MB": round(ukuran_asli_mb, 2),
                "Ukuran_Kompresi_MB": round(len(compressed) / 1_000_000.0, 4),
                "Rasio_Kompresi": round(rasio, 2),
                "Data_Valid": valid,
            }
        )
    print(f"Pengujian ke-{run} selesai")

df = pd.DataFrame(hasil)
df.to_csv(OUT_CSV, index=False)
print(f"Selesai: {len(df)} baris valid={df['Data_Valid'].all()} disimpan ke {OUT_CSV.name}")
