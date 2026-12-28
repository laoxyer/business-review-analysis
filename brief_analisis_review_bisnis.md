# Brief Analisis: Review Paling Berpengaruh per Bisnis

## 1. Ringkasan
**Usulan:** memakai data review untuk menentukan (a) masalah pelanggan yang perlu diperbaiki lebih dulu dan (b) bisnis mana yang perlu ditindaklanjuti.

**Keputusan yang diminta:** persetujuan menjalankan analisis lanjutan dan akses ke data pelengkap (bagian 7).

## 2. Data
| Aspek | Isi |
|---|---|
| Volume | 53.340 review, 10.668 bisnis, 32.613 pengguna |
| Periode | Maret 2005 – Januari 2022 |
| Kolom | ID review, ID bisnis, ID pengguna, tanggal, bintang, teks, total interaksi |
| Kelengkapan | Tidak ada nilai kosong |
| Struktur | Tepat 5 review per bisnis |

**Batasan penting**
- Data hanya berisi review "teratas" (diduga berdasarkan interaksi), **bukan sampel seluruh review**. Angka di sini tidak boleh dibaca sebagai tingkat kepuasan pelanggan.
- Tidak ada nama bisnis, kategori, lokasi, maupun data penjualan.
- Definisi "total interaksi" perlu dikonfirmasi ke pemilik data.

## 3. Temuan Awal
- **47,8% review teratas berbintang 1–2**, dan 36,4% berbintang 1.
- **25,9% bisnis** memiliki minimal 4 dari 5 review teratas yang negatif. Sebanyak 984 bisnis (9,2%) negatif seluruhnya.
- Tema yang lebih sering muncul di review negatif dibanding positif (4–5 bintang):

| Kata terkait | Review negatif | Review positif |
|---|---|---|
| Layanan/staf | 42,9% | 36,0% |
| Waktu tunggu | 35,5% | 19,9% |
| Harga/tagihan | 17,7% | 10,4% |
| Kualitas produk | 14,6% | 10,9% |
| Kebersihan | 5,8% | 1,3% |

- **Interaksi sangat terkonsentrasi:** 10% review teratas menyumbang 54% total interaksi.
- Review 1 bintang bukan yang paling banyak direspons: median interaksinya 2, sedangkan review 3–4 bintang 4.

*Tema dihitung dengan pencocokan kata kunci berbahasa Inggris. Ini indikasi awal: penyebutan kata belum tentu berarti keluhan.*

## 4. Pertanyaan Bisnis dan Keputusannya
| Pertanyaan | Metode | Keputusan |
|---|---|---|
| Masalah apa yang paling sering dikeluhkan? | Klasifikasi topik dan sentimen, divalidasi dengan sampel manual | Prioritas program perbaikan |
| Bisnis mana yang paling berisiko reputasinya? | Skor risiko: porsi negatif, interaksi, kebaruan review | Daftar bisnis untuk ditindaklanjuti lebih dulu |
| Apakah keluhan membaik atau memburuk? | Tren topik per tahun | Lanjutkan, ubah, atau hentikan program |
| Apa yang dipuji pada bisnis berperforma baik? | Perbandingan topik positif dan negatif | Standar layanan yang direplikasi |
| Review mana yang perlu segera direspons? | Peringkat berdasarkan bintang, interaksi, dan tanggal | Aturan dan target waktu respons |

## 5. Tahapan Kerja
1. **Validasi data:** konfirmasi aturan pemilihan review dan definisi interaksi, cek duplikasi teks.
2. **Pengayaan:** gabungkan kategori, lokasi, dan seluruh review.
3. **Analisis teks:** tentukan topik, beri label sampel secara manual, ukur akurasi model.
4. **Skoring bisnis:** susun skor risiko dan uji apakah peringkatnya stabil jika bobot diubah.
5. **Rekomendasi:** setiap masalah prioritas memiliki pemilik, tindakan, dan indikator keberhasilan.

## 6. Visualisasi untuk BOD
Satu halaman utama, dengan rincian di halaman pendukung. Setiap judul grafik berupa kesimpulan.

| Urutan | Visual | Pertanyaan yang dijawab |
|---|---|---|
| 1 | 3 kartu angka: % negatif, jumlah bisnis berisiko, masalah utama | Seberapa serius? |
| 2 | Bar horizontal topik keluhan, diurutkan | Apa masalahnya? |
| 3 | Garis tren topik per tahun | Membaik atau memburuk? |
| 4 | Matriks 2x2: porsi negatif vs interaksi | Bisnis mana yang didahulukan? |
| 5 | Tabel 10 bisnis prioritas beserta tindakan | Apa langkah berikutnya? |

Hindari word cloud dan pie chart dengan banyak irisan. Gunakan satu warna sorotan untuk hal yang perlu keputusan. Tahun 2022 hanya mencakup Januari, sehingga tidak dibandingkan sebagai tahun penuh.

## 7. Kebutuhan Data Tambahan
- Seluruh review, bukan hanya 5 teratas per bisnis.
- Nama, kategori, dan lokasi bisnis.
- Pendapatan, transaksi, atau churn, agar dampak finansial bisa diukur. Tanpa data ini, analisis **tidak dapat menyimpulkan ROI** atau sebab-akibat.
- Riwayat respons terhadap review.

## 8. Hasil yang Diserahkan
Dashboard ringkas, daftar bisnis prioritas, dan memo rekomendasi satu halaman.
