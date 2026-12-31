from pathlib import Path

TARGET_BYTES = 50_000_000
out_path = Path(__file__).resolve().parent / "dataset_benchmark.txt"

with out_path.open("w", encoding="utf-8", newline="\n") as file:
    written = 0
    idx = 1
    while written < TARGET_BYTES:
        line = (
            f"2026-12-28T12:00:{idx % 60:02d}Z INFO [req-{idx:07d}] "
            f"layanan=arsip-log mahasiswa=Mahasiswa_{idx % 2500 + 1} "
            f"jurusan=Teknik_Informatika status=200 durasi_ms={(idx * 7) % 180 + 5}\n"
        )
        encoded_len = len(line.encode("utf-8"))
        if written + encoded_len > TARGET_BYTES:
            sisa = TARGET_BYTES - written
            if sisa > 1:
                file.write("X" * (sisa - 1) + "\n")
                written += sisa
            break
        file.write(line)
        written += encoded_len
        idx += 1

print(f"Berkas uji dibuat: {out_path.name} ({out_path.stat().st_size:,} byte)")
