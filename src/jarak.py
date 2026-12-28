"""Rak urut kode (lama) vs penataan ulang ABC. Pakai: python src/jarak.py setel"""

import os
import sys

import numpy as np
import pandas as pd

# Asumsi denah, bukan dari data.
JARAK_LORONG = 4  # meter antar lorong
BARANG_PER_METER = 8  # rak kiri + kanan, masing-masing 4 tingkat


def posisi_rak(slot, jumlah_lorong, jumlah_barang):
    """Nomor lorong, meter dari depan, dan panjang lorong. Lorong diisi penuh satu per satu."""
    isi = -(-jumlah_barang // jumlah_lorong)
    return slot // isi, slot % isi // BARANG_PER_METER, -(-isi // BARANG_PER_METER)


def jarak_per_nota(nota, slot, jumlah_lorong, jumlah_barang, kapasitas):
    """Meter jalan tiap nota dengan rute S: semua lorong ditembus, sisa ganjil putar balik."""
    # shortcut: meja packing di pojok depan, ganti kalau ada denah asli.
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
    """Meter jalan tiap nota dengan rute "combined" (Roodbergen & de Koster 1998)."""
    lorong, meter, panjang = posisi_rak(slot, jumlah_lorong, jumlah_barang)
    df = pd.DataFrame({"nota": nota, "lorong": lorong, "dari_depan": meter + 1,
                       "dari_belakang": panjang - meter})
    df = df.sort_values(["nota", "lorong", "dari_depan"])
    df["trip"] = df.groupby("nota").cumcount() // kapasitas
    terjauh = df.groupby(["nota", "trip", "lorong"]).max().unstack("lorong")
    # d, b = jarak terpendek sejauh ini kalau petugas berakhir di depan / di belakang lorong.
    d, b = pd.Series(0.0, index=terjauh.index), pd.Series(np.inf, index=terjauh.index)
    for l in sorted(df["lorong"].unique()):
        putar_d, putar_b = 2 * terjauh["dari_depan", l], 2 * terjauh["dari_belakang", l]
        ada = putar_d.notna()
        d, b = (np.minimum(d + putar_d, b + panjang).where(ada, d),
                np.minimum(b + putar_b, d + panjang).where(ada, b))
    x = df.groupby(["nota", "trip"])["lorong"].max() * JARAK_LORONG
    return (d + 2 * x).groupby("nota").sum()


def hemat_persen(lama, baru):
    """Persen penurunan jarak dan selang kepercayaan 95% (bootstrap 1000x)."""
    a, b = lama.to_numpy(), baru.to_numpy()
    rng = np.random.default_rng(42)
    acak = (rng.integers(0, len(a), len(a)) for _ in range(1000))
    sampel = [100 * (1 - b[i].sum() / a[i].sum()) for i in acak]
    return 100 * (1 - b.sum() / a.sum()), *np.percentile(sampel, [2.5, 97.5])


def baca(periode):
    db = os.environ["DATABASE_URL"]
    ambil = pd.read_sql_query(
        "SELECT no_nota, kode_barang FROM transaksi_bersih WHERE periode = %(p)s",
        db, params={"p": periode},
    )
    assert len(ambil), f"Periode '{periode}' kosong. Pakai 'setel' atau 'uji'."
    return ambil, pd.read_sql_query("SELECT * FROM barang", db)


def nomor_slot(kode, rak):
    """Slot tiap pengambilan dan jumlah slot. Barang yang belum ada di rak ditaruh paling belakang."""
    urutan = [*rak, *sorted(set(kode) - set(rak))]
    return kode.map({k: i for i, k in enumerate(urutan)}), len(urutan)


def main(periode):
    ambil, barang = baca(periode)
    nota = ambil["no_nota"]
    slot = {}
    for nama, df in {
        "lama": barang.sort_values("kode_barang"),
        "kelas ABC": barang.sort_values(["kelas_abc", "kode_barang"]),
        "urut frekuensi": barang.sort_values(["frekuensi", "kode_barang"], ascending=[False, True]),
    }.items():
        slot[nama], total = nomor_slot(ambil["kode_barang"], df["kode_barang"])
    print(f"{nota.nunique()} nota, {len(nota) / nota.nunique():.1f} barang per nota, "
          f"{total - len(barang)} barang baru")

    hasil = []
    for lorong in (10, 20, 40):
        for kapasitas in (25, len(ambil)):  # len(ambil) = nota tidak dipecah
            jarak = {nama: jarak_per_nota(nota, s, lorong, total, kapasitas) for nama, s in slot.items()}
            lama = jarak.pop("lama")
            for nama, baru in jarak.items():
                hemat, bawah, atas = hemat_persen(lama, baru)
                hasil.append({
                    "lorong": lorong, "nota_dipecah": kapasitas == 25, "penataan": nama,
                    "km_lama": lama.sum() / 1000, "km_baru": baru.sum() / 1000,
                    "hemat_persen": hemat, "ci_bawah": bawah, "ci_atas": atas,
                })
    hasil = pd.DataFrame(hasil).round(1)
    hasil.to_csv(f"hasil/jarak_{periode}.csv", index=False)
    return hasil


if __name__ == "__main__":
    # 2 lorong @ 10 m. Nota a: meter pertama di kedua lorong; b: meter ke-5 di lorong kedua.
    contoh = pd.Series(["a", "a", "b"]), pd.Series([0, 80, 112]), 2, 160, 25
    assert jarak_per_nota(*contoh).to_dict() == {"a": 28, "b": 18}
    assert jarak_campuran(*contoh).to_dict() == {"a": 12, "b": 18}
    print(main(sys.argv[1]).to_string(index=False))
