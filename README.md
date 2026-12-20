# Analisis Performa Algoritma Kompresi Data: Gzip vs. Zstandard vs. LZ4

**Proyek Akhir Semester (UAS) Mata Kuliah Statistik (PIF251314)**  
**Kelompok 2 (Kelas 3E) | Topik 05**  
Dosen Pengampu: Siska Kurnia Gusti, S.T., M.Sc.  
Program Studi Teknik Informatika, Fakultas Sains dan Teknologi, Universitas Islam Negeri Sultan Syarif Kasim Riau  
Semester 3, Tahun Akademik 2026/2027

**Laporan Akhir (PDF):** [`LAPORAN UAS STATISTIK KELOMPOK 2.pdf`](./LAPORAN%20UAS%20STATISTIK%20KELOMPOK%202.pdf)

---

## 1. Identitas Tim dan Pembagian Peran (Kelompok 2)

Proyek ini dikerjakan dalam skenario standar kelompok beranggotakan tiga orang sesuai Panduan Proyek UAS Statistik (PIF251314):

| Bagian | Nama Lengkap | NIM | Peran Anggota | Kontribusi dan Luaran Utama |
| :---: | :--- | :---: | :--- | :--- |
| **Bagian 1** | **Harshanda Milani Amaliyah** | `12550122162` | System dan Benchmarking Engineer | Merancang generator korpus uji, protokol *warm-up* dan pengukuran berulang `n = 30`, validasi integritas dekompresi, pencatatan spesifikasi perangkat, serta ekspor dataset mentah pada [`01_benchmarking/`](./01_benchmarking/). |
| **Bagian 2** | **Adya Meka Putri** | `12550122098` | Data Management dan Descriptive Analyst | Melakukan audit kualitas data, penandaan *outlier* `1,5 x IQR`, transformasi format *long* dan *wide*, perhitungan statistik deskriptif & CI 95%, uji asumsi Shapiro-Wilk & Levene, serta visualisasi distribusi pada [`02_analisis_deskriptif/`](./02_analisis_deskriptif/). |
| **Bagian 3** | **Abdul Malik Hakim** | `12550112081` | Inferential Statistical Analyst | Merumuskan hipotesis matematis dan naratif, menjalankan *One-Tailed Paired t-test*, *Wilcoxon Signed-Rank* eksak, CI Hodges-Lehmann, uji sensitivitas pencilan, uji omnibus Friedman + *post-hoc* Holm-Bonferroni, serta analisis teknis & Pareto pada [`03_analisis_inferensial/`](./03_analisis_inferensial/). |

---

## 2. Ringkasan Eksekutif

Eksperimen ini mengevaluasi waktu kompresi, waktu dekompresi, dan rasio kompresi tiga algoritma *lossless* di Python (**Gzip**, **Zstandard**, dan **LZ4**) pada berkas teks terstruktur berukuran eksak **10.977.790 byte (10,98 MB desimal, 100.000 baris)** dengan **n = 30 pengulangan berpasangan** (*total* 90 pengukuran valid).

Berdasarkan pengujian hipotesis satu arah kiri pada taraf signifikansi $\alpha = 0{,}05$, hipotesis nol ditolak secara konsisten baik melalui **Paired t-test** ($t(29) = -4{,}7792$, $p = 2{,}342 \times 10^{-5}$, $\text{Cohen's } d_z = -0{,}8726$) maupun **Wilcoxon Signed-Rank Test** ($W = 0{,}0$, $p_{\text{exact}} = 9{,}313 \times 10^{-10}$, pseudomedian Hodges-Lehmann $-353{,}43\text{ ms}$, $r_{rb} = -1{,}0000$). **Zstandard mendominasi Gzip secara Pareto** dengan memangkas waktu kompresi sebesar **93,27%** pada median (*speedup* **14,87x**), mempercepat dekompresi **2,58x**, dan menghasilkan ukuran berkas **3,95x lebih ringkas** (`139,94 KB` berbanding `553,40 KB`).

| Algoritma (Konfigurasi Default Python) | Mean Kompresi (ms) | Median Kompresi (ms) | Throughput Median Kompresi | Median Dekompresi (ms) | Throughput Median Dekompresi | Ukuran Hasil (Byte / KB) | Rasio Kompresi (Space Saving) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Gzip** (`compresslevel=9`) | `506,139` | `344,864` | `31,83 MB/s` | `46,355` | `236,82 MB/s` | `553.397 B` (`553,40 KB`) | `19,84x` (`94,96%`) |
| **Zstandard** (`level=3`) | `31,111` | `23,194` | `473,30 MB/s` | `17,974` | `610,76 MB/s` | `139.944 B` (`139,94 KB`) | `78,44x` (`98,73%`) |
| **LZ4** (`lz4.frame level=1`) | `15,288` | `10,082` | `1.088,87 MB/s` | `23,434` | `468,46 MB/s` | `1.038.172 B` (`1.038,17 KB`) | `10,57x` (`90,54%`) |

---

## 3. Metodologi Eksperimen dan Desain Benchmarking (Bagian 1)

### 3.1 Spesifikasi Lingkungan Uji

| Komponen | Spesifikasi Teknis |
| :--- | :--- |
| **Perangkat Keras** | Laptop ASUS VivoBook E410MA |
| **Prosesor (CPU)** | Intel Celeron N4020 @ 1,10 GHz (2 Core / 2 Logical Processor) |
| **Memori (RAM)** | 4 GB |
| **Sistem Operasi** | Windows 11 Home Single Language 64-bit |
| **Lingkungan Eksekusi** | Python 3.13.7 (`gzip` stdlib, `zstandard`, `lz4.frame`, `time.perf_counter`) |
| **Objek Data Uji** | `dataset_benchmark.txt`: 100.000 baris teks terstruktur, `10.977.790 byte` (`10,98 MB` desimal) |

### 3.2 Protokol Pengukuran dan Pengendalian Gangguan Sistem
1. **Pembacaan In-Memory:** Berkas `dataset_benchmark.txt` dibaca sekali ke memori utama dalam mode biner (`bytes`) agar waktu eksekusi murni mencerminkan kinerja kompresi/dekompresi CPU dan memori.
2. **Fase Pemanasan (*Warm-Up*):** Setiap algoritma menjalankan 1 siklus kompresi dan dekompresi tanpa dicatat waktunya untuk menstabilkan pemuatan modul Python serta *cache* instruksi.
3. **Pengukuran Berulang Berpasangan:** Dilakukan `n = 30` iterasi berurutan (`Run 1` sampai `Run 30`) pada objek byte yang identik dengan pencatat waktu resolusi tinggi `time.perf_counter() * 1000` (milidetik).
4. **Verifikasi Integritas Lossless:** Setiap iterasi memeriksa kesamaan `decompressed == data`. Seluruh 90 baris pada [`01_benchmarking/hasil_benchmark.csv`](./01_benchmarking/hasil_benchmark.csv) tercatat `Data_Valid = True` (0 *missing value*, 0 duplikat).

---

## 4. Eksplorasi Data, Penanganan Outlier, dan Uji Asumsi (Bagian 2)

### 4.1 Statistik Deskriptif dan Keputusan Mempertahankan Outlier
Deteksi pencilan menggunakan aturan pagar `1,5 x IQR` menemukan beberapa lonjakan waktu sesaat:
- **Waktu Kompresi:** Gzip memiliki `4` *outlier* (`Run 6, 8, 9, 17`, maksimum `3.324,415 ms` pada Run 9), Zstandard `2` *outlier* (`Run 7, 13`, maksimum `107,719 ms`), dan LZ4 `3` *outlier* (`Run 6, 8, 14`, maksimum `121,393 ms`).
- **Waktu Dekompresi:** Gzip `4` *outlier* (`Run 7, 9, 13, 16`), Zstandard `1` *outlier* (`Run 6`), dan LZ4 `3` *outlier* (`Run 4, 6, 14`).

**Seluruh outlier dipertahankan di dalam dataset bersih** ([`dataset_bersih.csv`](./02_analisis_deskriptif/dataset_bersih.csv) dan [`dataset_bersih_wide.csv`](./02_analisis_deskriptif/dataset_bersih_wide.csv)) karena hasil dekompresinya 100% valid hingga tingkat byte. Kemunculan lonjakan pada nomor *run* yang sama lintas algoritma (seperti `Run 6` dan `Run 8`) membuktikan bahwa nilai ekstrem berasal dari fluktuasi penjadwalan proses sistem operasi riil, bukan kesalahan instrumen.

![Boxplot Waktu Kompresi](./02_analisis_deskriptif/grafik_boxplot_kompresi.png)

### 4.2 Pemeriksaan Asumsi Normalitas dan Homogenitas Varians
Pada desain sampel berpasangan, asumsi parametrik *Paired t-test* diuji pada vektor selisih per putaran $d_i = X_{\text{zstd}, i} - X_{\text{gzip}, i}$:
- **Karakteristik Selisih ($n = 30$):** Seluruh `30/30` nilai $d_i$ bertanda negatif (`100%`), dengan $\bar{d} = -475{,}0280\text{ ms}$, $\text{Median}_d = -321{,}6970\text{ ms}$, $s_d = 544{,}4112\text{ ms}$, $SE_d = 99{,}3954\text{ ms}$, dan $\text{IQR}_d = 111{,}3910\text{ ms}$.
- **Uji Shapiro-Wilk pada $d_i$:** $W = 0{,}3322$, $p = 1{,}330 \times 10^{-10} < 0{,}05$ (**Tidak Normal** akibat ekor kiri ekstrem `Run 9` sebesar `-3.279,74 ms`).
- **Catatan Uji Levene:** Uji Levene berbasis pemusatan median (Brown-Forsythe) menghasilkan $p = 0{,}0559$ (3 algoritma) dan $p = 0{,}0926$ (Gzip vs. Zstandard) karena pemusatan median meredam ekor ekstrem, sedangkan Levene klasik berbasis mean menghasilkan $F = 6{,}6472$ ($p = 0{,}0021$) dan $F = 6{,}5721$ ($p = 0{,}0130$) yang mengonfirmasi heterogenitas varians fisik ($SD$ Gzip `30,20x` lebih besar dari Zstandard). Secara teoretis, uji berpasangan mereduksi dua kelompok ke satu vektor selisih $d_i$ sehingga tidak mensyaratkan kesamaan varians antarkelompok.

![Diagnostik Selisih Zstandard dikurangi Gzip](./03_analisis_inferensial/gambar_1_diagnostik_selisih_zstd_gzip.png)

---

## 5. Perumusan dan Hasil Pengujian Hipotesis (Bagian 3)

### 5.1 Formulasi Hipotesis Utama Topik 05 ($\alpha = 0{,}05$, Satu Arah Kiri)
- **Hipotesis Nol ($H_0$):** $\mu_{\text{zstd}} = \mu_{\text{gzip}}$ (batas komposit satu arah kiri: $\mu_{\text{zstd}} \ge \mu_{\text{gzip}}$ atau padanan pseudomedian $\theta_d \ge 0$). Rata-rata waktu kompresi Zstandard sama dengan atau tidak lebih cepat daripada Gzip.
- **Hipotesis Alternatif ($H_1$):** $\mu_{\text{zstd}} < \mu_{\text{gzip}}$ (ekuivalen $\mu_d < 0$ atau $\theta_d < 0$). Waktu kompresi Zstandard secara signifikan lebih singkat dibandingkan Gzip.
- **Strategi Pengujian:** Menjalankan *One-Tailed Paired t-test* sesuai mandat panduan Topik 05 ($n = 30$), didampingi *One-Tailed Wilcoxon Signed-Rank Test* sebagai rujukan non-parametrik utama yang kebal pencilan, serta tiga skenario uji sensitivitas.

### 5.2 Hasil Uji Utama dan Analisis Sensitivitas Pencilan

| Spesifikasi Pengujian | $n$ ($df$) | Estimasi Selisih / Rasio | Statistik Uji | $p$-value (Satu Arah) | Interval Kepercayaan 95% | Ukuran Efek | Keputusan |
| :--- | :---: | :--- | :---: | ---: | :---: | :---: | :---: |
| **Paired t-test (Data Penuh)** | `30 (29)` | Mean `-475,03 ms` (`SE = 99,40`) | `t = -4,7792` (`t_krit = -1,6991`) | `2,342e-05` | `[-678,31; -271,74] ms` | `d_z = -0,8726` (Besar) | **Tolak H0** |
| **Wilcoxon Signed-Rank (Exact)** | `30 (-)` | HL `-353,43 ms` (`IQR = 111,39`) | `W = 0,0` (`Z = -4,7821`) | `9,313e-10` | `[-422,41; -315,41] ms` (95,03%) | `r_rb = -1,0000` (Penuh) | **Tolak H0** |
| **Sensitivitas 1: Tanpa Run 9** | `29 (28)` | Mean `-378,31 ms` (`SE = 23,74`) | `t = -15,9388` (`t_krit = -1,7011`) | `7,085e-16` | `[-426,93; -329,69] ms` | `d_z = -2,9598` | **Tolak H0** |
| **Sensitivitas 2: Tanpa Outlier IQR** | `24 (23)` | Mean `-335,24 ms` (`SE = 12,08`) | `t = -27,7440` (`t_krit = -1,7139`) | `1,742e-19` | `[-360,23; -310,24] ms` | `d_z = -5,6632` | **Tolak H0** |
| **Sensitivitas 3: Skala $\ln(X)$** | `30 (29)` | Geometric Speedup `14,90x` | `t = -32,5034` (`t_krit = -1,6991`) | `1,148e-24` | `[12,57x; 17,66x]` | `d_z = -5,9343` | **Tolak H0** |

Pengeluaran pencilan `Run 9` menurunkan galat baku $SE_d$ lebih dari empat kali lipat (dari `99,40 ms` ke `23,74 ms`) dan melipatgandakan $|t_{\text{hitung}}|$ dari `4,78` menjadi `15,94`. Hal ini membuktikan bahwa pencilan `Run 9` bukan penyebab signifikansi semu, melainkan hanya memperlebar rentang CI parametrik pada data penuh.

![Profil 30 Run dan Forest Plot CI 95%](./03_analisis_inferensial/gambar_2_perbandingan_inferensial_ci95_dan_paired.png)

### 5.3 Analisis Omnibus Tiga Algoritma (Friedman & Post-Hoc Holm-Bonferroni)
- **Waktu Kompresi:** $\chi^2_{\text{Friedman}}(2) = 58{,}0667$, $p = 2{,}460 \times 10^{-13}$, Kendall's $W = 0{,}9678$, urutan peringkat rata-rata: **LZ4 (`1,03`) < Zstandard (`1,97`) < Gzip (`3,00`)**.
- **Waktu Dekompresi:** $\chi^2_{\text{Friedman}}(2) = 52{,}4667$, $p = 4{,}046 \times 10^{-12}$, Kendall's $W = 0{,}8744$, terjadi **pembalikan peringkat signifikan**: **Zstandard (`1,10`) < LZ4 (`1,93`) < Gzip (`2,97`)**.

| Metrik | Pasangan (A vs. B) | Dominasi Run | Hodges-Lehmann [CI Eksak 95,03%] | Wilcoxon $W$ | $p_{\text{Holm}}$ (Two-Sided) | $r_{rb}$ | Keputusan |
| :--- | :--- | :--- | :---: | :---: | ---: | ---: | :---: |
| **Kompresi** | Zstandard vs. Gzip | Zstd menang `30/30` | `-353,43 ms [-422,41; -315,41]` | `0` | `5,59e-09` | `-1,000` | Signifikan |
| **Kompresi** | LZ4 vs. Gzip | LZ4 menang `30/30` | `-373,35 ms [-447,27; -328,88]` | `0` | `5,59e-09` | `-1,000` | Signifikan |
| **Kompresi** | LZ4 vs. Zstandard | LZ4 menang `29/30` | `-13,32 ms [-16,63; -12,44]` | `29` | `3,24e-06` | `-0,875` | Signifikan |
| **Dekompresi** | Zstandard vs. Gzip | Zstd menang `30/30` | `-28,18 ms [-32,69; -25,50]` | `0` | `5,59e-09` | `-1,000` | Signifikan |
| **Dekompresi** | LZ4 vs. Gzip | LZ4 menang `29/30` | `-22,50 ms [-26,75; -20,09]` | `25` | `3,37e-06` | `-0,892` | Signifikan |
| **Dekompresi** | LZ4 vs. Zstandard | **Zstd menang `27/30`** | `+4,59 ms [+3,50; +5,93]` | `28` | `3,37e-06` | `+0,880` | Signifikan |

*Catatan Rasio Kompresi:* Karena ketiga algoritma bersifat deterministik tanpa elemen acak pada input tetap, ukuran byte terkompresi selalu konstan di seluruh 30 pengulangan ($SD = 0$). Oleh sebab itu, rasio kompresi dievaluasi secara eksak tanpa uji inferensial berbasis galat penyampelan.

---

## 6. Interpretasi Teknis, Signifikansi Praktis, dan Keterbatasan

### 6.1 Dampak Praktis (Proyeksi Beban Produksi 10 GB)
Pada simulasi pengarsipan data log sejenis sebesar **10 GB (10.000 MB desimal)** di perangkat setara mesin uji:
- **Gzip (`31,83 MB/s`):** menyita waktu CPU **314,15 detik (5 menit 14 detik)** dan menghasilkan arsip **504,11 MB**.
- **Zstandard (`473,30 MB/s`):** selesai dalam **21,13 detik** dengan arsip hanya **127,48 MB** (menghemat hampir 5 menit waktu CPU dan `376,63 MB` ruang simpan dibanding Gzip).
- **LZ4 (`1.088,87 MB/s`):** selesai paling cepat dalam **9,18 detik**, tetapi menghasilkan arsip **945,70 MB** (`7,42x` lebih besar dari Zstandard).

![Peta Trade-Off Pareto dan Perbandingan Throughput](./03_analisis_inferensial/gambar_3_tradeoff_pareto_3algoritma.png)

### 6.2 Penyebab Teknis Performa Algoritma
1. **Beban DEFLATE dan Parameter Bawaan Python `gzip.compress()`:** Pustaka standar Python menetapkan `compresslevel=9` (kompresi maksimum) secara *default* pada `gzip.compress()`, berbeda dari utilitas CLI `gzip` Linux (level 6). Penelusuran rantai *hash* maksimum pada prosesor dual-core Celeron N4020 menguras waktu hingga median `344,864 ms`, sedangkan batas jendela geser `32 KB` menahan rasio di `19,84x`.
2. **Arsitektur Zstandard sebagai Titik Pareto-Optimal:** `zstandard.ZstdCompressor()` (level 3) memadukan pencocokan kamus berjendela megabyte dengan pengkodean entropi *Finite State Entropy* (FSE / tANS) berbasis tabel transisi cepat tanpa percabangan bit yang mahal, menangkap pola repetitif lintas 100.000 baris hingga rasio `78,44x`.
3. **Mekanisme Zstandard Mengungguli LZ4 pada Dekompresi (27/30 Run):** Meskipun instruksi dekoder LZ4 per byte lebih sederhana, *buffer* input terkompresi yang harus dibaca Zstandard hanya berukuran **`139,94 KB`**, yakni **`7,42` kali lebih kecil** dibandingkan bingkai terkompresi LZ4 (**`1.038,17 KB`**). Pada CPU hemat daya dengan kapasitas *cache* kecil, aliran input `139,94 KB` jauh lebih ramah *cache locality* serta bebas dari beban pembacaan 1 MB data dan *overhead* bingkai `lz4.frame`.

### 6.3 Ancaman terhadap Validitas (*Threats to Validity*)
1. Korpus uji merupakan teks sintetis berpola sangat repetitif (`10,98 MB`), sehingga rasio `78,44x` tidak dapat digeneralisasi ke data biner, terenkripsi, atau multimedia berentropi tinggi.
2. Pengukuran dilakukan murni *in-memory* di RAM tanpa menyertakan latensi tulis/baca SSD atau HDD.
3. Urutan eksekusi di dalam setiap putaran tetap (`Gzip` -> `Zstandard` -> `LZ4`) tanpa pengacakan blok.
4. Evaluasi memotret konfigurasi *default* pustaka Python pada satu perangkat kelas *entry-level* (skenario kelompok 3 orang).

---

## 7. Struktur Repositori dan Cara Menjalankan Ulang

```text
uas-statistik-topik05-kompresi-kelompok2/
├── README.md
├── LAPORAN UAS STATISTIK KELOMPOK 2.pdf
├── requirements.txt
├── .gitignore
├── 01_benchmarking/
│   ├── buat_dataset.py
│   ├── benchmark_kompresi.py
│   ├── analisis_benchmark.py
│   ├── hasil_benchmark.csv
│   ├── grafik_waktu_kompresi.png
│   ├── grafik_waktu_dekompresi.png
│   └── grafik_rasio_kompresi.png
├── 02_analisis_deskriptif/
│   ├── analisis_deskriptif_anggota2.py
│   ├── dataset_bersih.csv
│   ├── dataset_bersih_wide.csv
│   ├── tabel_deskriptif.csv
│   ├── tabel_ci95.csv
│   ├── tabel_outlier.csv
│   ├── tabel_asumsi.csv
│   ├── log_pembersihan.txt
│   ├── grafik_boxplot_kompresi.png
│   ├── grafik_boxplot_dekompresi.png
│   ├── grafik_histogram_kompresi.png
│   ├── grafik_histogram_dekompresi.png
│   └── grafik_mean_ci95.png
└── 03_analisis_inferensial/
    ├── analisis_inferensial_anggota3.py
    ├── tabel_uji_utama_dan_sensitivitas.csv
    ├── tabel_omnibus_friedman.csv
    ├── tabel_posthoc_holm.csv
    ├── tabel_efisiensi_rekayasa.csv
    ├── gambar_1_diagnostik_selisih_zstd_gzip.png
    ├── gambar_2_perbandingan_inferensial_ci95_dan_paired.png
    ├── gambar_3_tradeoff_pareto_3algoritma.png
    └── log_validasi_dan_uji_bagian3.txt
```

### Langkah Reproduksi
1. Pasang seluruh pustaka Python yang dibutuhkan:
   ```bash
   pip install -r requirements.txt
   ```
2. *(Opsional)* Buat ulang berkas uji `dataset_benchmark.txt` dan jalankan *benchmarking* baru (catatan: menjalankan ulang *benchmark* akan menghasilkan angka waktu mikrodetik baru sesuai kondisi CPU saat itu):
   ```bash
   cd 01_benchmarking
   python buat_dataset.py
   python benchmark_kompresi.py
   python analisis_benchmark.py
   cd ..
   ```
3. Jalankan ulang pengolahan data deskriptif dan pembuatan grafik Bagian 2 dari dataset mentah `hasil_benchmark.csv`:
   ```bash
   python 02_analisis_deskriptif/analisis_deskriptif_anggota2.py
   ```
4. Jalankan ulang seluruh pengujian statistik inferensial, uji sensitivitas, dan pembuatan grafik Bagian 3:
   ```bash
   python 03_analisis_inferensial/analisis_inferensial_anggota3.py
   ```
