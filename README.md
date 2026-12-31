# Analisis Performa Algoritma Kompresi Data: Gzip vs. Zstandard vs. LZ4

**Proyek Akhir Semester (UAS) Mata Kuliah Statistik (PIF251314)**  
**Kelompok 2 (Kelas 3E) | Topik 05**  
Dosen Pengampu: Siska Kurnia Gusti, S.T., M.Sc.  
Program Studi Teknik Informatika, Fakultas Sains dan Teknologi, Universitas Islam Negeri Sultan Syarif Kasim Riau  
Semester 3, Tahun Akademik 2026/2027

- **Dataset & Lembar Kerja (Excel):** [`Topik05_Kompresi_Data_Mahasiswa.xlsx`](./Topik05_Kompresi_Data_Mahasiswa.xlsx)
- **Laporan Akhir (PDF):** [`LAPORAN UAS STATISTIK KELOMPOK 2.pdf`](./LAPORAN%20UAS%20STATISTIK%20KELOMPOK%202.pdf)

---

## 1. Identitas Tim dan Pembagian Peran (Kelompok 2)

| Bagian | Nama Lengkap | NIM | Peran Anggota | Kontribusi dan Luaran Utama |
| :---: | :--- | :---: | :--- | :--- |
| **Bagian 1** | **Harshanda Milani Amaliyah** | `12550122162` | System dan Benchmarking Engineer | Menyiapkan skrip pembacaan dan validasi data mentah Excel (`n = 30`, berkas log 50 MB), konversi ke CSV terstruktur, serta grafik awal pada [`01_benchmarking/`](./01_benchmarking/). |
| **Bagian 2** | **Adya Meka Putri** | `12550122098` | Data Management dan Descriptive Analyst | Melakukan pemeriksaan kualitas data, deteksi pencilan `1,5 x IQR`, perhitungan statistik deskriptif dan 95% CI, uji normalitas Shapiro-Wilk, uji Levene, serta grafik distribusi pada [`02_analisis_deskriptif/`](./02_analisis_deskriptif/). |
| **Bagian 3** | **Abdul Malik Hakim** | `12550112081` | Inferential Statistical Analyst | Merumuskan hipotesis satu arah ($\alpha = 0{,}05$), menghitung *Paired t-test* dan *Cohen's d*, menjalankan ANOVA satu arah dan uji-$t$ berpasangan tiga algoritma, serta mengevaluasi *trade-off* kecepatan vs. rasio kompresi pada [`03_analisis_inferensial/`](./03_analisis_inferensial/). |

---

## 2. Ringkasan Hasil Utama

Dataset resmi `Topik05_Kompresi_Data_Mahasiswa.xlsx` (sheet `Data_Mentah`) memuat hasil pengukuran **waktu kompresi (ms)** dan **rasio kompresi (ukuran asli / ukuran terkompresi)** pada berkas log teks berukuran **50 MB** menggunakan algoritma **Gzip**, **Zstandard (Zstd)**, dan **LZ4** sebanyak **n = 30 pengulangan berpasangan** (90 observasi valid tanpa nilai kosong).

Selisih waktu kompresi berpasangan $d_i = X_{\text{Zstd}, i} - X_{\text{Gzip}, i}$ berdistribusi normal berdasarkan uji Shapiro-Wilk ($W = 0{,}9664$; $p = 0{,}4447 \ge 0{,}05$). Pengujian hipotesis satu arah kiri (**Paired t-test**, $\alpha = 0{,}05$) menghasilkan $t_{\text{hitung}} = -120{,}09 < t_{\text{tabel}} (-1{,}6991)$ dengan $df = 29$ dan $p = 5{,}67 \times 10^{-41} < 0{,}05$, sehingga **$H_0$ ditolak**. Zstandard menghemat waktu kompresi sebesar **82,73%** (hemat rata-rata `1.177,00 ms` dari `1.422,73 ms` ke `245,73 ms`, *speedup* **5,79x**, $\text{Cohen's } d = -21{,}92$) sekaligus memiliki rasio kompresi lebih tinggi daripada Gzip (`4,31x` berbanding `4,13x`).

| Algoritma | Mean Waktu (ms) | Median (ms) | SD (ms) | 95% CI Waktu (ms) | Mean Rasio (95% CI) | Estimasi Hasil 50 MB | Throughput Mean | Speedup vs. Gzip |
| :--- | ---: | ---: | ---: | :---: | :---: | ---: | ---: | ---: |
| **Gzip** | `1.422,73` | `1.425,45` | `55,19` | `[1.402,12; 1.443,34]` | `4,13x [4,12; 4,13]` | `12,12 MB` (`75,77%`) | `35,14 MB/s` | `1,00x` |
| **Zstandard** | `245,73` | `246,45` | `13,90` | `[240,54; 250,92]` | `4,31x [4,30; 4,32]` | `11,60 MB` (`76,79%`) | `203,48 MB/s` | `5,79x` |
| **LZ4** | `65,42` | `66,55` | `6,04` | `[63,16; 67,67]` | `2,64x [2,63; 2,64]` | `18,95 MB` (`62,10%`) | `764,33 MB/s` | `21,75x` |

---

## 3. Rumus Statistik yang Digunakan

1. **Rata-Rata ($\bar{x}$), Standar Deviasi Sampel ($s$), dan Interval Kepercayaan 95% (95% CI):**

$$\bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i, \qquad s = \sqrt{\frac{\sum_{i=1}^{n}(x_i - \bar{x})^2}{n - 1}}, \qquad \text{CI}_{95\%} = \bar{x} \pm t_{\alpha/2,\, n-1} \cdot \frac{s}{\sqrt{n}}$$

2. **Uji-t Sampel Berpasangan (*Paired t-test*) dan *Cohen's d*:**
   Untuk selisih tiap pengulangan $d_i = X_{\text{Zstd}, i} - X_{\text{Gzip}, i}$:

$$t_{\text{hitung}} = \frac{\bar{d}}{s_d / \sqrt{n}}, \qquad df = n - 1, \qquad d_{\text{Cohen}} = \frac{\bar{d}}{s_d}$$

3. **Persentase Penghematan Waktu dan Faktor Percepatan (*Speedup*):**

$$\text{Penghematan (\%)} = \frac{\bar{X}_{\text{Gzip}} - \bar{X}_{\text{Zstd}}}{\bar{X}_{\text{Gzip}}} \times 100\%, \qquad \text{Speedup} = \frac{\bar{X}_{\text{Gzip}}}{\bar{X}_{\text{Zstd}}}$$

---

## 4. Statistik Deskriptif dan Uji Asumsi (Bagian 2)

### 4.1 Statistik Deskriptif Waktu dan Rasio Kompresi ($n = 30$)

| Ukuran Statistik | Gzip (ms) | Zstandard (ms) | LZ4 (ms) | Rasio Gzip | Rasio Zstandard | Rasio LZ4 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Mean** | `1.422,73` | `245,73` | `65,42` | `4,13` (`4,1267`) | `4,31` (`4,3087`) | `2,64` (`2,6387`) |
| **Median** | `1.425,45` | `246,45` | `66,55` | `4,13` | `4,31` | `2,64` |
| **Standar Deviasi (SD)** | `55,19` | `13,90` | `6,04` | `0,0204` | `0,0254` | `0,0168` |
| **Minimum** | `1.327,40` | `215,50` | `50,50` | `4,08` | `4,27` | `2,60` |
| **Kuartil 1 (Q1)** | `1.377,98` | `237,15` | `60,73` | `4,12` | `4,29` | `2,63` |
| **Kuartil 3 (Q3)** | `1.453,73` | `252,30` | `69,63` | `4,14` | `4,33` | `2,66` |
| **Maksimum** | `1.563,30` | `274,10` | `76,90` | `4,18` | `4,37` | `2,66` |
| **Skewness** | `0,335` | `-0,064` | `-0,223` | `0,095` | `0,457` | `-0,246` |
| **95% CI Batas Bawah** | `1.402,12` | `240,54` | `63,16` | `4,12` (`4,1190`) | `4,30` (`4,2992`) | `2,63` (`2,6324`) |
| **95% CI Batas Atas** | `1.443,34` | `250,92` | `67,67` | `4,13` (`4,1343`) | `4,32` (`4,3182`) | `2,64` (`2,6449`) |

Pemeriksaan pagar `1,5 x IQR` menunjukkan **0 outlier** pada waktu kompresi di ketiga algoritma.

![Boxplot Waktu dan Rasio Kompresi](./02_analisis_deskriptif/grafik_boxplot_kompresi.png)

### 4.2 Uji Normalitas Shapiro-Wilk dan Homogenitas Varians
- **Selisih berpasangan $d_i = X_{\text{Zstd}, i} - X_{\text{Gzip}, i}$:** $W = 0{,}9664$, $p = 0{,}4447 \ge 0{,}05$ (**Normal**).
- **Normalitas waktu kompresi tiap algoritma:** Gzip ($p = 0{,}7064$), Zstandard ($p = 0{,}8512$), dan LZ4 ($p = 0{,}2060$); seluruhnya **Normal** ($p \ge 0{,}05$).
- **Homogenitas varians:** Tidak menjadi syarat pada uji-t sampel berpasangan karena yang diuji adalah satu kolom selisih $d_i$ per *run* (sebagai catatan antarkelompok, uji Levene Gzip vs. Zstandard menghasilkan $F = 30{,}28$; $p = 1{,}01 \times 10^{-6}$).

![Diagnostik Normalitas Selisih Zstandard dikurangi Gzip](./03_analisis_inferensial/gambar_1_diagnostik_selisih_zstd_gzip.png)

---

## 5. Pengujian Hipotesis dan Evaluasi Trade-Off (Bagian 3)

### 5.1 Uji Hipotesis Satu Arah: Zstandard vs. Gzip ($\alpha = 0{,}05$)
- **$H_0$:** $\mu_{\text{Zstd}} \ge \mu_{\text{Gzip}}$ ($\mu_d \ge 0$). Rata-rata waktu kompresi Zstandard sama dengan atau lebih lama dibandingkan Gzip.
- **$H_1$:** $\mu_{\text{Zstd}} < \mu_{\text{Gzip}}$ ($\mu_d < 0$). Rata-rata waktu kompresi Zstandard lebih singkat dibandingkan Gzip.
- **Hasil perhitungan:** $\bar{d} = -1.177{,}00\text{ ms}$, $s_d = 53{,}68\text{ ms}$, $SE_d = 9{,}80\text{ ms}$, $t_{\text{hitung}} = -120{,}09$, $df = 29$, $t_{\text{tabel}} = -1{,}6991$, $p = 5{,}67 \times 10^{-41}$, 95% CI $[-1.197{,}05; -1.156{,}95]\text{ ms}$, $\text{Cohen's } d = -21{,}92$ -> **Tolak $H_0$**.

![Profil 30 Run dan Estimasi Selisih CI 95%](./03_analisis_inferensial/gambar_2_perbandingan_inferensial_ci95_dan_paired.png)

### 5.2 Perbandingan Tiga Algoritma dan Trade-Off terhadap LZ4
Uji **ANOVA satu arah** menunjukkan perbedaan rata-rata yang signifikan di antara ketiga algoritma baik pada waktu kompresi ($F(2, 87) = 14.929{,}36$; $p = 4{,}45 \times 10^{-111}$) maupun rasio kompresi ($F(2, 87) = 56.230{,}32$; $p = 4{,}32 \times 10^{-136}$):
1. **Zstandard vs. Gzip:** Zstandard lebih cepat **5,79x** (`245,73 ms` vs. `1.422,73 ms`) sekaligus menghasilkan rasio kompresi lebih tinggi (`4,31x` vs. `4,13x`, $t(29) = +29{,}16$, $p < 0{,}001$).
2. **Zstandard vs. LZ4 (*Trade-Off* Kecepatan vs. Ukuran Hasil):** LZ4 merupakan algoritma tercepat (`65,42 ms`, atau **3,76x lebih cepat** daripada Zstandard; selisih `-180,31 ms`, $t(29) = -63{,}00$, $p < 0{,}001$), namun rasio kompresinya paling rendah (`2,64x`), sehingga ukuran berkas hasilnya `18,95 MB` dibandingkan `11,60 MB` pada Zstandard.

![Peta Trade-Off Kecepatan vs Rasio Kompresi](./03_analisis_inferensial/gambar_3_tradeoff_pareto_3algoritma.png)

### 5.3 Rekomendasi Teknis
- Gunakan **Zstandard** untuk penyimpanan dan pengarsipan log yang membutuhkan keseimbangan antara kecepatan kompresi tinggi dan penghematan ruang simpan.
- Gunakan **LZ4** untuk antrean data *real-time* berlatensi rendah ketika kecepatan pemrosesan lebih diutamakan daripada ukuran berkas hasil.

---

## 6. Struktur Repositori dan Cara Menjalankan

```text
uas-statistik-topik05-kompresi-kelompok2/
├── README.md
├── Topik05_Kompresi_Data_Mahasiswa.xlsx
├── LAPORAN UAS STATISTIK KELOMPOK 2.pdf
├── requirements.txt
├── .gitignore
├── 01_benchmarking/
│   ├── buat_dataset.py
│   ├── benchmark_kompresi.py
│   ├── analisis_benchmark.py
│   ├── hasil_benchmark.csv
│   ├── grafik_waktu_kompresi.png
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
│   ├── grafik_histogram_kompresi.png
│   └── grafik_mean_ci95.png
└── 03_analisis_inferensial/
    ├── analisis_inferensial_anggota3.py
    ├── tabel_uji_paired_ttest.csv
    ├── tabel_anova_3algoritma.csv
    ├── tabel_perbandingan_pasangan.csv
    ├── tabel_efisiensi_rekayasa.csv
    ├── gambar_1_diagnostik_selisih_zstd_gzip.png
    ├── gambar_2_perbandingan_inferensial_ci95_dan_paired.png
    ├── gambar_3_tradeoff_pareto_3algoritma.png
    └── log_validasi_dan_uji_bagian3.txt
```

### Langkah Reproduksi
```bash
pip install -r requirements.txt
python 01_benchmarking/analisis_benchmark.py
python 02_analisis_deskriptif/analisis_deskriptif_anggota2.py
python 03_analisis_inferensial/analisis_inferensial_anggota3.py
```
