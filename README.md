# Memotong jarak jalan petugas gudang

Dengan tiga perubahan sederhana, petugas gudang berjalan **30-32% lebih pendek**. Angkanya dari
simulasi atas 12 bulan transaksi asli, tanpa machine learning.

![Rute dua nota contoh sebelum dan sesudah](gambar/rute.png)

Gambar di atas hanya contoh dari dua nota asli. Grafik di bawah menghitung semua nota.

![Hemat jarak jalan semua nota](gambar/hasil.png)

## Masalah

Rak diurutkan menurut kode barang sehingga barang laris tersebar di semua lorong. Padahal
pengambilan barang diperkirakan memakan sampai 55% biaya operasional gudang
([de Koster dkk., 2007](https://repub.eur.nl/pub/11877)).

## Solusi

1. **Rute campuran.** Di tiap lorong, petugas menembus atau putar balik, mana yang lebih pendek
   ([metode *combined*](https://erim.eur.nl/material-handling-forum/research-education/tools/calc-order-picking-time/what-to-do/routing-strategies)).
2. **Gabung nota.** Nota kecil yang masuk dalam 1 jam diambil sekali jalan, maksimum 25 barang.
3. **Tata bulanan.** Tiap bulan, 67 barang laris di belakang ditukar dengan 67 barang sepi di depan.

Ini rute dua nota yang sama pada tiap percobaan:

![Rute dua nota contoh pada tiap percobaan](gambar/rute_lengkap.png)

## Yang saya coba lalu tinggalkan

- Machine learning: ramalan yang sempurna pun hanya menambah 0,7-1,5 poin.
- Menata sekali saja: hematnya 10,1-16,1%, sangat bergantung pada letak awal barang baru.
- Menata per jenis barang: jarak jalan justru naik 3,2%. Jenis ditebak dari nama barang.

![Isi tiap lorong kalau rak urut kode dan kalau per jenis barang](gambar/isi_rak.png)

## Batasan

- Denahnya asumsi: 20 lorong berjarak 4 m, meja packing di pojok depan. Hanya bagian di dalam
  garis putus-putus yang disimulasikan.
- Letak awal barang baru tidak tercatat, jadi saya menguji tiga kemungkinan. Hasilnya 30,0-31,8%;
  grafik memakai kemungkinan dengan hasil akhir terendah.
- Waktu memindahkan dan memilah barang belum dikurangkan. Batas untungnya sekitar 11 menit per
  barang yang dipindah dan 6 detik per barang yang dipilah.
- Aturan dipilih dari data Sep-Nov 2010 dan diuji pada Des 2010-Des 2011. Gabung nota dan rute
  campuran baru dirancang setelah data uji dipakai untuk tata bulanan.

![Denah umum gudang dan bagian yang disimulasikan](gambar/denah_umum.png)

## Menjalankan

Unduh [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (UCI, CC BY 4.0)
ke folder `data/`, buat database PostgreSQL kosong bernama `gudang`, lalu di PowerShell:

```powershell
pip install -r requirements.txt
$env:DATABASE_URL = "postgresql+psycopg2://postgres:PASSWORD@localhost:5432/gudang"
python src/muat_data.py data/online_retail_II.xlsx
python src/gabung.py uji
python src/gambar.py uji
```
