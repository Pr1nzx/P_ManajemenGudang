"""Penataan bulanan: tiap awal bulan, tukar sedikit barang memakai data 30 hari terakhir.

Pakai: python src/bulanan.py setel   ('uji' hanya sekali, setelah semua aturan dikunci)
Dibandingkan dengan menata sekali saja dengan jumlah pemindahan yang sama.
"""

import os
import sys

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

from jarak import hemat_persen, jarak_per_nota, posisi_rak

LORONG, KAPASITAS = 20, 25  # denah utama, barang maksimum sekali jalan
PASANG = 67  # pasang barang ditukar per bulan, dipilih dari periode setel
METER_PER_MENIT = 4000 / 60  # asumsi petugas berjalan 4 km/jam


def tukar(rak, riwayat, zona, pasang):
    """Tukar barang terlaris di luar zona depan dengan yang paling jarang laku di dalamnya.

    Input : rak (array kode urut slot), riwayat (Series kode yang pernah diambil),
            zona (int, jumlah slot depan), pasang (int, maksimum pasangan).
    Output: (rak baru, slot asal barang maju, slot asal barang mundur).
    """
    laku = pd.Series(rak).map(riwayat.value_counts()).fillna(0).to_numpy()
    maju = zona + np.argsort(-laku[zona:], kind="stable")[:min(pasang, zona)]
    mundur = np.argsort(laku[:zona], kind="stable")[:len(maju)]
    untung = laku[maju] > laku[mundur]
    maju, mundur = maju[untung], mundur[untung]
    baru = rak.copy()
    baru[maju], baru[mundur] = rak[mundur], rak[maju]
    return baru, maju, mundur


def siapkan(periode):
    """Baca data satu periode dan susun rak awalnya.

    Input : periode (str, 'setel' atau 'uji').
    Output: data (semua pengambilan), per_bulan (list bulan + pengambilannya),
            lampau (pengambilan sebelum periode), awal (dict letak barang baru -> rak),
            zona (int, jumlah barang kelas A), nama (Series nama barang).
    """
    saring = "" if periode == "uji" else "WHERE periode <> 'uji'"
    with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
        data = pd.read_sql_query(
            text("SELECT no_nota, kode_barang, waktu, periode FROM transaksi_bersih " + saring), conn
        ).sort_values(["waktu", "no_nota", "kode_barang"])
        zona = pd.read_sql_query(
            text("SELECT COUNT(*) AS n FROM barang WHERE kelas_abc = 'A'"), conn
        )["n"].item()
        nama = pd.read_sql_query(
            text("SELECT kode_barang, MODE() WITHIN GROUP (ORDER BY nama) AS nama "
                 "FROM transaksi_berlabel WHERE alasan = 'dipakai' GROUP BY kode_barang"), conn
        ).set_index("kode_barang")["nama"]
    dinilai = data[data["periode"] == periode]
    assert len(dinilai), f"Periode '{periode}' kosong. Pakai 'setel' atau 'uji'."
    lampau = data[data["waktu"] < dinilai["waktu"].min().to_period("M").start_time]
    per_bulan = list(dinilai.groupby(dinilai["waktu"].dt.to_period("M")))

    lama = np.array(sorted(set(lampau["kode_barang"])), dtype=object)
    baru = [k for k in dinilai["kode_barang"].unique() if k not in set(lama)]
    acak = np.random.default_rng(42).integers(0, len(lama) + 1, len(baru))
    awal = {  # letak barang baru tidak ada di data, jadi diuji tiga kemungkinan
        "belakang": np.array([*lama, *baru], dtype=object),
        "sesuai kode": np.array(sorted([*lama, *baru]), dtype=object),
        "acak": np.insert(lama, acak, baru),
    }
    return data, per_bulan, lampau, awal, zona, nama


def sebulan_lalu(data, bulan):
    """Kode barang yang diambil pada 30 hari sebelum awal bulan.

    Input : data (DataFrame waktu + kode_barang), bulan (Period).
    Output: Series kode_barang.
    """
    mulai = bulan.start_time
    pilih = (data["waktu"] < mulai) & (data["waktu"] >= mulai - pd.Timedelta(days=30))
    return data.loc[pilih, "kode_barang"]


def jarak_semua(rak_tiap_bulan, per_bulan, kolom="no_nota", hitung=jarak_per_nota):
    """Jarak semua perjalanan, dengan susunan rak yang berlaku di bulannya.

    Input : rak_tiap_bulan (list rak), per_bulan (list bulan + pengambilan),
            kolom (str, penanda baris yang diambil bersama),
            hitung (fungsi rute: jarak_per_nota atau jarak_campuran).
    Output: Series jarak (meter), indeks = isi kolom.
    """
    return pd.concat(
        hitung(d[kolom], d["kode_barang"].map(pd.Series(range(len(r)), index=r)),
               LORONG, len(r), KAPASITAS)
        for r, (_, d) in zip(rak_tiap_bulan, per_bulan)
    )


def main(periode):
    """Uji penataan bulanan pada tiga kemungkinan letak awal barang baru.

    Input : periode (str, 'setel' atau 'uji').
    Output: DataFrame hasil; ditulis ke hasil/bulanan_<periode>.csv dan daftar kerjanya.
    Rumus : menit_impas = meter dihemat / kecepatan jalan / jumlah barang dipindah
    """
    data, per_bulan, lampau, awal, zona, nama = siapkan(periode)
    hasil, daftar = [], []
    for letak, rak_awal in awal.items():
        rak, susunan, pindah = rak_awal, [], 0
        for bulan, _ in per_bulan:
            sebelum = rak
            rak, maju, mundur = tukar(rak, sebulan_lalu(data, bulan), zona, PASANG)
            assert set(rak) == set(rak_awal), "Ada barang hilang saat ditukar"
            susunan.append(rak)
            pindah += 2 * len(maju)
            if letak == "sesuai kode":
                dari, ke = (posisi_rak(s, LORONG, len(rak))[0] + 1 for s in (maju, mundur))
                daftar.append(pd.DataFrame({
                    "bulan": bulan, "barang_maju": sebelum[maju],
                    "nama_maju": nama.reindex(sebelum[maju]).values,
                    "dari_lorong": dari, "ke_lorong": ke,
                    "barang_mundur": sebelum[mundur],
                    "nama_mundur": nama.reindex(sebelum[mundur]).values,
                }))
        sekali, maju, _ = tukar(rak_awal, lampau["kode_barang"], zona, pindah // 2)
        dasar = jarak_semua([rak_awal] * len(per_bulan), per_bulan)
        for cara, susun, jumlah in (("sekali", [sekali] * len(per_bulan), 2 * len(maju)),
                                    ("bulanan", susunan, pindah)):
            meter = jarak_semua(susun, per_bulan)
            hemat, bawah, atas = hemat_persen(dasar, meter)
            hasil.append({
                "barang_baru_di": letak, "cara": cara, "barang_dipindah": jumlah,
                "hemat_persen": hemat, "ci_bawah": bawah, "ci_atas": atas,
                "jam_hemat": (dasar.sum() - meter.sum()) / METER_PER_MENIT / 60,
                "menit_impas": (dasar.sum() - meter.sum()) / METER_PER_MENIT / jumlah,
            })
    hasil = pd.DataFrame(hasil).round(1)
    hasil.to_csv(f"hasil/bulanan_{periode}.csv", index=False)
    pd.concat(daftar).to_csv(f"hasil/daftar_bulanan_{periode}.csv", index=False)
    return hasil


if __name__ == "__main__":
    print(main(sys.argv[1]).to_string(index=False))
