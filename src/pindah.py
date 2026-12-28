"""Berapa barang perlu dipindah, dan berapa persen penghematannya.

Pakai: python src/pindah.py   (butuh env DATABASE_URL)
Tiap langkah menukar barang kelas A di luar zona depan dengan barang jarang laku di dalamnya.
menit_impas = waktu maksimum memindahkan satu barang supaya balik modal dalam 12 bulan
            = meter hemat setahun / kecepatan jalan / jumlah barang yang dipindah.
tetap_laris = persen barang maju pada langkah itu yang masih kelas A di Sep-Nov 2010.
"""

import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

from jarak import baca, hemat_persen, jarak_per_nota, nomor_slot, posisi_rak, susun_rak

LORONG, KAPASITAS = 20, 25  # denah utama, barang maksimum sekali jalan
METER_PER_MENIT = 4000 / 60  # asumsi petugas berjalan 4 km/jam

ambil, barang = baca("setel")
with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
    # Des 2009-Nov 2010 pas 12 bulan, jadi musim ramai tidak dihitung berlebihan.
    faktor_tahun = pd.read_sql_query(text("""
        SELECT 1.0 * COUNT(*) / COUNT(*) FILTER (WHERE periode = 'setel') AS f
        FROM transaksi_bersih WHERE periode <> 'uji'"""), conn)["f"].item()
    info = pd.read_sql_query(text("""
        SELECT kode_barang, MODE() WITHIN GROUP (ORDER BY nama) AS nama,
               SUM(jumlah) / 9 AS unit_per_bulan
        FROM transaksi_berlabel
        WHERE alasan = 'dipakai' AND waktu < '2010-09-01'
        GROUP BY kode_barang"""), conn, index_col="kode_barang")

# Apakah barang laris tetap laris? Kelas A dihitung ulang dari periode berikutnya.
frek = ambil["kode_barang"].value_counts()
laris_baru = frek.index[frek.cumsum() - frek < 0.8 * frek.sum()]
tetap = barang.loc[barang["kelas_abc"] == "A", "kode_barang"].isin(laris_baru).mean()
print(f"Kelas A yang tetap kelas A di Sep-Nov 2010: {tetap:.0%}")
print(f"Pengambilan setahun = {faktor_tahun:.2f} x Sep-Nov")

rak = susun_rak(barang)["urut kode (lama)"].reset_index(drop=True)  # indeks = nomor slot
zona = (rak["kelas_abc"] == "A").sum()  # slot depan sebanyak barang kelas A
di_depan = rak.index < zona
masuk = rak[~di_depan & (rak["kelas_abc"] == "A")].sort_values("frekuensi", ascending=False)
keluar = rak[di_depan & (rak["kelas_abc"] != "A")].sort_values("frekuensi")
assert len(masuk) == len(keluar), "Jumlah tukar tidak seimbang"

hasil, awal, sebelumnya = [], None, 0
for tukar in [*range(0, len(masuk), 100), len(masuk)]:
    kode = rak["kode_barang"].to_numpy(copy=True)
    kode[keluar.index[:tukar]] = masuk["kode_barang"][:tukar]
    kode[masuk.index[:tukar]] = keluar["kode_barang"][:tukar]
    slot, total = nomor_slot(ambil["kode_barang"], kode)
    jarak = jarak_per_nota(ambil["no_nota"], slot, LORONG, total, KAPASITAS)
    awal = jarak if awal is None else awal
    hemat, bawah, atas = hemat_persen(awal, jarak)
    hasil.append({"barang_dipindah": 2 * tukar, "hemat_persen": hemat,
                  "ci_bawah": bawah, "ci_atas": atas, "total_meter": jarak.sum(),
                  "tetap_laris": 100 * masuk["kode_barang"][sebelumnya:tukar].isin(laris_baru).mean()})
    sebelumnya = tukar
hasil = pd.DataFrame(hasil)
hasil["menit_impas"] = (-hasil["total_meter"].diff() * faktor_tahun / METER_PER_MENIT
                        / hasil["barang_dipindah"].diff())
hasil = hasil.round(1)
hasil.to_csv("hasil/pindah.csv", index=False)
print(hasil.to_string(index=False))

# Daftar kerja untuk petugas gudang, urut prioritas; lorong dan meter mulai dari 1.
letak = np.column_stack(posisi_rak(np.arange(total), LORONG, total)[:2]) + 1
pd.DataFrame({
    "prioritas": np.arange(len(masuk)) + 1,
    "barang_maju": masuk["kode_barang"].to_numpy(),
    "dari_lorong": letak[masuk.index, 0], "dari_meter": letak[masuk.index, 1],
    "nama_maju": info["nama"].reindex(masuk["kode_barang"]).to_numpy(),
    "unit_per_bulan": info["unit_per_bulan"].reindex(masuk["kode_barang"]).to_numpy(),
    "barang_mundur": keluar["kode_barang"].to_numpy(),
    "nama_mundur": info["nama"].reindex(keluar["kode_barang"]).to_numpy(),
    "ke_lorong": letak[keluar.index, 0], "ke_meter": letak[keluar.index, 1],
}).round(0).to_csv("hasil/daftar_pindah.csv", index=False)

fig, ax = plt.subplots(figsize=(7, 4.5), layout="constrained")
ax.fill_between(hasil["barang_dipindah"], hasil["ci_bawah"], hasil["ci_atas"], alpha=0.25,
                label="Selang kepercayaan 95%")
ax.plot(hasil["barang_dipindah"], hasil["hemat_persen"], marker="o", label="Penurunan jarak")
ax.set(title=f"Penghematan jarak menurut jumlah barang yang dipindah ({LORONG} lorong)",
       xlabel="Jumlah barang yang dipindah", ylabel="Penurunan jarak ambil (%)", ylim=(0, None))
ax.legend()
fig.savefig("hasil/pindah.png", dpi=200)
