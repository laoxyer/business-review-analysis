# Analisis Review Bisnis dan Produk

Proyek ini berisi dua analisis eksploratif yang berdiri sendiri: review bisnis dari korpus Yelp yang tersedia secara lokal, dan review produk Amazon All Beauty. Keduanya menggunakan aturan kata kunci untuk menandai topik, perbandingan rating, tren, serta daftar kandidat prioritas. Korpus Yelp dan Amazon tidak digabungkan.

## Ringkasan temuan

### Review bisnis

- Data berisi 53.340 review teratas dari 10.668 bisnis dan 32.613 pengguna, masing-masing tepat lima review per bisnis. Periode data: 9 Maret 2005–19 Januari 2022.
- 47,8% review memiliki rating 1–2; 36,4% memiliki rating 1. Sebanyak 2.768 bisnis (25,9%) memiliki setidaknya empat dari lima review dengan rating 1–2.
- Kata kunci layanan/staf muncul pada 54,0% review negatif dan 54,1% review positif. Waktu tunggu muncul pada 42,1% review negatif dan 27,4% positif.
- Sepuluh persen review dengan interaksi tertinggi menyumbang 54,4% dari seluruh interaksi.

### Amazon All Beauty

- Data berisi 701.528 baris review; 7.275 salinan baris identik dihapus, sehingga 694.253 review dianalisis. Rentang tanggal: 1 November 2000–9 September 2023.
- 20,7% review memiliki rating 1–2. Produk dengan kurang dari 20 review tidak dimasukkan ke daftar prioritas produk.
- Topik kualitas/kondisi disebut pada 14,0% review rating 1–2 dan 9,0% review rating 4–5. Penyebutan topik tidak otomatis berarti keluhan.
- Data review cocok dengan metadata produk melalui `parent_asin`; korpus ini terpisah dari data bisnis Yelp.

## Batasan

Hasil bersifat historis dan eksploratif. Dataset bisnis hanya memuat lima review teratas per bisnis, bukan seluruh review; periode berakhir Januari 2022 dan tidak dapat digunakan sebagai gambaran kondisi terkini. Label topik dibuat dengan pencocokan kata kunci dan diaudit pada sampel manual kecil, sehingga bukan klasifikasi sentimen yang tervalidasi. Skor prioritas bukan ukuran dampak finansial atau sebab-akibat. Data penjualan, churn, seluruh review, dan riwayat respons tidak tersedia.

## Isi repositori

| Berkas | Keterangan |
|---|---|
| `analisis_review.py` | Analisis kualitas data, topik, tren, skor risiko bisnis, sensitivitas peringkat, dan dashboard Yelp. |
| `analisis_amazon_all_beauty.py` | Deduplikasi dan analisis topik, tren, prioritas produk, sensitivitas peringkat, serta dashboard Amazon All Beauty. |
| `brief_analisis_review_bisnis.md` | Brief pertanyaan bisnis, metode, batasan, dan kebutuhan data tambahan untuk analisis review bisnis. |
| `requirements-analysis.txt` | Dependensi Python. |

Data sumber dan hasil eksekusi tidak disertakan. Skrip menyimpan hasil lokal ke `hasil_analisis/` dan `hasil_amazon_beauty/`.

## Menjalankan analisis

Gunakan Python 3.10 atau lebih baru, lalu pasang dependensi:

```bash
python -m pip install -r requirements-analysis.txt
```

Tempatkan berkas input secara lokal di direktori proyek, kemudian jalankan skrip yang sesuai:

```bash
python analisis_review.py
python analisis_amazon_all_beauty.py
```

Input yang diperlukan:

- Analisis bisnis: `top_reviews_per_business.parquet`, dengan kolom `review_id`, `business_id`, `user_id`, `date`, `stars`, `text`, dan `total_interaction`.
- Amazon All Beauty: `All_Beauty.jsonl.gz` dan `full-00000-of-00001.parquet` (metadata produk).

Berkas input harus diperoleh secara terpisah dan tidak masuk ke repositori.
