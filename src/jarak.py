"""Simulasi jarak ambil barang: rak urut kode (lama) vs penataan ulang ABC.

Pakai: python src/jarak.py setel   (butuh env DATABASE_URL; 'uji' hanya sekali di akhir)
"""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

# Asumsi denah, bukan dari data.
JARAK_LORONG = 4  # meter antar lorong
BARANG_PER_METER = 8  # rak kiri + kanan, masing-masing 4 tingkat


def susun_rak(barang):
    """Urutan barang di rak untuk tiap cara penataan; baris pertama = slot terdekat.

    Input : barang (DataFrame: kode_barang, frekuensi, kelas_abc).
    Output: dict nama penataan -> DataFrame terurut.
    """
    return {
        "urut kode (lama)": barang.sort_values("kode_barang"),
        "kelas ABC": barang.sort_values(["kelas_abc", "kode_barang"]),
        "urut frekuensi": barang.sort_values(["frekuensi", "kode_barang"], ascending=[False, True]),
    }


def posisi_rak(slot, jumlah_lorong, jumlah_barang):
    """Ubah nomor slot menjadi letak di gudang. Lorong diisi penuh satu per satu.

    Input : slot (array/Series, mulai 0), jumlah_lorong, jumlah_barang (int).
    Output: (nomor lorong, meter dari depan, panjang lorong), semua mulai dari 0.
    Rumus : isi = ceil(barang / lorong); lorong = slot // isi; meter = (slot % isi) // 8
    """
    isi = -(-jumlah_barang // jumlah_lorong)
    return slot // isi, slot % isi // BARANG_PER_METER, -(-isi // BARANG_PER_METER)


def jarak_per_nota(nota, slot, jumlah_lorong, jumlah_barang, kapasitas):
    """Jarak jalan (meter) tiap nota dengan rute S.

    Input : nota, slot (Series), jumlah_lorong, jumlah_barang,
            kapasitas (int, barang maksimum sekali jalan).
    Output: Series jarak, indeks = nota.
    Rumus : n lorong dikunjungi, L panjang lorong, x jarak ke lorong terjauh.
            n genap : n*L + 2x
            n ganjil: (n-1)*L + 2*(posisi terjauh di lorong terakhir) + 2x
    """
    # shortcut: meja packing di pojok depan dan rute S saja, ganti kalau ada denah asli.
    lorong, meter, panjang = posisi_rak(slot, jumlah_lorong, jumlah_barang)
    df = pd.DataFrame({"nota": nota, "lorong": lorong, "ujung": meter + 1})
    df = df.sort_values(["nota", "lorong", "ujung"])
    df["trip"] = df.groupby("nota").cumcount() // kapasitas
    trip = df.groupby(["nota", "trip"]).agg(
        n=("lorong", "nunique"), jauh=("lorong", "last"), ujung=("ujung", "last")
    )
    ganjil = trip["n"] % 2
    jarak = (trip["n"] - ganjil) * panjang + 2 * (ganjil * trip["ujung"] + trip["jauh"] * JARAK_LORONG)
    return jarak.groupby("nota").sum()


def jarak_campuran(nota, slot, jumlah_lorong, jumlah_barang, kapasitas):
    """Jarak jalan (meter) tiap nota kalau di tiap lorong boleh tembus atau putar balik.

    Input, Output: sama dengan jarak_per_nota.
    Rumus : pemrograman dinamis (rute "combined", Roodbergen & de Koster 1998).
            D, B = jarak terpendek setelah satu lorong, dengan posisi di depan / belakang.
            D baru = min(D + 2*barang terjauh dari depan, B + L)
            B baru = min(B + 2*barang terjauh dari belakang, D + L)
            jarak  = D setelah lorong terakhir + 2x (x = jarak ke lorong terjauh)
    """
    lorong, meter, panjang = posisi_rak(slot, jumlah_lorong, jumlah_barang)
    df = pd.DataFrame({"nota": nota, "lorong": lorong, "dari_depan": meter + 1,
                       "dari_belakang": panjang - meter})
    df = df.sort_values(["nota", "lorong", "dari_depan"])
    df["trip"] = df.groupby("nota").cumcount() // kapasitas
    terjauh = df.groupby(["nota", "trip", "lorong"]).max().unstack("lorong")
    d, b = pd.Series(0.0, index=terjauh.index), pd.Series(np.inf, index=terjauh.index)
    for l in sorted(df["lorong"].unique()):
        putar_d, putar_b = 2 * terjauh["dari_depan", l], 2 * terjauh["dari_belakang", l]
        ada = putar_d.notna()
        d, b = (np.minimum(d + putar_d, b + panjang).where(ada, d),
                np.minimum(b + putar_b, d + panjang).where(ada, b))
    x = df.groupby(["nota", "trip"])["lorong"].max() * JARAK_LORONG
    return (d + 2 * x).groupby("nota").sum()


def hemat_persen(lama, baru):
    """Persen penurunan jarak dan selang kepercayaan 95% (bootstrap 1000x per nota).

    Input : lama, baru (Series jarak dengan urutan nota yang sama).
    Output: (hemat, batas bawah, batas atas) dalam persen.
    Rumus : (1 - total baru / total lama) * 100
    """
    a, b = lama.to_numpy(), baru.to_numpy()
    rng = np.random.default_rng(42)
    acak = (rng.integers(0, len(a), len(a)) for _ in range(1000))
    sampel = [100 * (1 - b[i].sum() / a[i].sum()) for i in acak]
    return 100 * (1 - b.sum() / a.sum()), *np.percentile(sampel, [2.5, 97.5])


def baca(periode):
    """Baca pengambilan pada satu periode dan daftar barang.

    Input : periode (str, 'setel' atau 'uji').
    Output: (DataFrame no_nota + kode_barang, DataFrame barang).
    """
    with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
        ambil = pd.read_sql_query(
            text("SELECT no_nota, kode_barang FROM transaksi_bersih WHERE periode = :p"),
            conn, params={"p": periode},
        )
        barang = pd.read_sql_query(text("SELECT * FROM barang"), conn)
    assert len(ambil), f"Periode '{periode}' kosong. Pakai 'setel' atau 'uji'."
    return ambil, barang


def nomor_slot(kode, rak):
    """Nomor slot tiap pengambilan. Barang yang belum ada di rak ditaruh paling belakang.

    Input : kode (Series kode barang yang diambil), rak (kode barang urut slot).
    Output: (Series nomor slot, jumlah slot terpakai).
    """
    urutan = [*rak, *sorted(set(kode) - set(rak))]
    return kode.map({k: i for i, k in enumerate(urutan)}), len(urutan)


def main(periode):
    """Bandingkan penataan pada 3 denah, lalu simpan ke hasil/jarak_<periode>.csv.

    Input : periode (str, 'setel' atau 'uji').
    Output: DataFrame hasil.
    """
    ambil, barang = baca(periode)
    nota = ambil["no_nota"]
    slot = {}
    for nama, df in susun_rak(barang).items():
        slot[nama], total = nomor_slot(ambil["kode_barang"], df["kode_barang"])
    print(f"{nota.nunique()} nota, {len(nota) / nota.nunique():.1f} barang per nota, "
          f"{total - len(barang)} barang baru")

    hasil = []
    for lorong in (10, 20, 40):
        for kapasitas in (25, len(ambil)):  # len(ambil) = nota tidak dipecah
            lama, *lainnya = (
                jarak_per_nota(nota, s, lorong, total, kapasitas)
                for s in slot.values()
            )
            for nama, jarak in zip(list(slot)[1:], lainnya):
                hemat, bawah, atas = hemat_persen(lama, jarak)
                hasil.append({
                    "lorong": lorong, "nota_dipecah": kapasitas == 25, "penataan": nama,
                    "km_lama": lama.sum() / 1000, "km_baru": jarak.sum() / 1000,
                    "hemat_persen": hemat, "ci_bawah": bawah, "ci_atas": atas,
                })
    hasil = pd.DataFrame(hasil).round(1)
    Path("hasil").mkdir(exist_ok=True)
    hasil.to_csv(f"hasil/jarak_{periode}.csv", index=False)
    return hasil


if __name__ == "__main__":
    # Cek rumus: 2 lorong isi 80 barang (L = 10 m). Nota a: lorong 0 dan 1; b: lorong 1 meter ke-5.
    cek = jarak_per_nota(pd.Series(["a", "a", "b"]), pd.Series([0, 80, 112]), 2, 160, 25)
    assert cek.to_dict() == {"a": 28, "b": 18}, cek
    # Nota a: putar balik 1 m di kedua lorong = 2 + 2 + 8, lebih pendek dari tembus (28).
    cek = jarak_campuran(pd.Series(["a", "a", "b"]), pd.Series([0, 80, 112]), 2, 160, 25)
    assert cek.to_dict() == {"a": 12, "b": 18}, cek
    print(main(sys.argv[1]).to_string(index=False))
