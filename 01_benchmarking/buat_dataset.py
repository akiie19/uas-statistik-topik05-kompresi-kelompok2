
# Membuat dataset untuk eksperimen benchmarking

ukuran_baris = 100_000

with open("dataset_benchmark.txt", "w", encoding="utf-8") as file:
    for i in range(ukuran_baris):
        file.write(
            f"ID={i+1}, "
            f"Nama=Mahasiswa_{i+1}, "
            f"Status=Aktif, "
            f"Jurusan=Teknik_Informatika, "
            f"Keterangan=Data pengujian kompresi\n"
        )

print("Dataset berhasil dibuat!")
