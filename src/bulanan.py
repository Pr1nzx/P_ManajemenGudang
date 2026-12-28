"""Tata bulanan vs menata sekali saja. Pakai: python src/bulanan.py setel"""

import os
import sys

import numpy as np
import pandas as pd

from jarak import hemat_persen, jarak_per_nota, posisi_rak

LORONG, KAPASITAS = 20, 25  # denah utama, barang maksimum sekali jalan
PASANG = 67  # pasang barang ditukar per bulan, dipilih dari periode setel
METER_PER_MENIT = 4000 / 60  # asumsi petugas berjalan 4 km/jam


def tukar(rak, riwayat, zona, pasang):
    """Tukar barang terlaris di luar zona depan dengan yang paling jarang laku di dalamnya.

    Mengembalikan rak baru, slot asal barang maju, dan slot asal barang mundur.
    """
    laku = pd.Series(rak).map(riwayat.value_counts()).fillna(0).to_numpy()
    maju = zona + np.argsort(-laku[zona:], kind="stable")[:min(pasang, zona)]
    mundur = np.argsort(laku[:zona], kind="stable")[:len(maju)]
    untung = laku[maju] > laku[mundur]
    maju, mundur = maju[untung], mundur[untung]
    baru = rak.copy()
    baru[maju], baru[mundur] = rak[mundur], rak[maju]
    assert set(baru) == set(rak), "Ada barang hilang saat ditukar"
    return baru, maju, mundur


def tata_bulanan(rak, data, per_bulan, zona):
    """Hasil tukar() tiap awal bulan, memakai pengambilan 30 hari sebelumnya."""
    hasil = []
    for bulan, _ in per_bulan:
        mulai = bulan.start_time
        baru_laku = (data["waktu"] < mulai) & (data["waktu"] >= mulai - pd.Timedelta(days=30))
        hasil.append(tukar(rak, data.loc[baru_laku, "kode_barang"], zona, PASANG))
        rak = hasil[-1][0]
    return hasil


def siapkan(periode):
    db = os.environ["DATABASE_URL"]
    saring = "" if periode == "uji" else "WHERE periode <> 'uji'"
    data = pd.read_sql_query(
        f"SELECT no_nota, kode_barang, waktu, periode FROM transaksi_bersih {saring}", db
    ).sort_values(["waktu", "no_nota", "kode_barang"])
    zona = pd.read_sql_query("SELECT COUNT(*) FROM barang WHERE kelas_abc = 'A'", db).iat[0, 0]
    nama = pd.read_sql_query(
        "SELECT kode_barang, MODE() WITHIN GROUP (ORDER BY nama) AS nama "
        "FROM transaksi_berlabel WHERE alasan = 'dipakai' GROUP BY kode_barang",
        db, index_col="kode_barang",
    )["nama"]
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


def jarak_semua(rak_tiap_bulan, per_bulan, kolom="no_nota", hitung=jarak_per_nota):
    """Meter tiap perjalanan; kolom = penanda baris yang diambil bersama."""
    return pd.concat(
        hitung(d[kolom], d["kode_barang"].map(pd.Series(range(len(r)), index=r)),
               LORONG, len(r), KAPASITAS)
        for r, (_, d) in zip(rak_tiap_bulan, per_bulan)
    )


def main(periode):
    data, per_bulan, lampau, awal, zona, nama = siapkan(periode)
    hasil = []
    for letak, rak_awal in awal.items():
        tatanan = tata_bulanan(rak_awal, data, per_bulan, zona)
        pindah = 2 * sum(len(maju) for _, maju, _ in tatanan)
        if letak == "sesuai kode":
            pd.concat(  # sesudah ditukar, barang maju ada di slot mundur dan sebaliknya
                pd.DataFrame({
                    "bulan": bulan,
                    "barang_maju": rak[mundur], "nama_maju": nama.reindex(rak[mundur]).values,
                    "dari_lorong": posisi_rak(maju, LORONG, len(rak))[0] + 1,
                    "ke_lorong": posisi_rak(mundur, LORONG, len(rak))[0] + 1,
                    "barang_mundur": rak[maju], "nama_mundur": nama.reindex(rak[maju]).values,
                })
                for (bulan, _), (rak, maju, mundur) in zip(per_bulan, tatanan)
            ).to_csv(f"hasil/daftar_bulanan_{periode}.csv", index=False)
        sekali, maju, _ = tukar(rak_awal, lampau["kode_barang"], zona, pindah // 2)
        dasar = jarak_semua([rak_awal] * len(per_bulan), per_bulan)
        for cara, susun, jumlah in (("sekali", [sekali] * len(per_bulan), 2 * len(maju)),
                                    ("bulanan", [rak for rak, *_ in tatanan], pindah)):
            meter = jarak_semua(susun, per_bulan)
            hemat, bawah, atas = hemat_persen(dasar, meter)
            menit = (dasar.sum() - meter.sum()) / METER_PER_MENIT
            hasil.append({
                "barang_baru_di": letak, "cara": cara, "barang_dipindah": jumlah,
                "hemat_persen": hemat, "ci_bawah": bawah, "ci_atas": atas,
                "jam_hemat": menit / 60, "menit_impas": menit / jumlah,
            })
    hasil = pd.DataFrame(hasil).round(1)
    hasil.to_csv(f"hasil/bulanan_{periode}.csv", index=False)
    return hasil


if __name__ == "__main__":
    print(main(sys.argv[1]).to_string(index=False))
