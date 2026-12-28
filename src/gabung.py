"""Gabung nota kecil jadi satu perjalanan, sendiri dan bersama penataan bulanan.

Pakai: python src/gabung.py setel   (di 'uji' statusnya uji tambahan, karena uji sudah terpakai)
"""

import sys

import pandas as pd

from bulanan import (
    KAPASITAS, METER_PER_MENIT, PASANG, jarak_semua, sebulan_lalu, siapkan, tukar,
)
from jarak import hemat_persen, jarak_campuran, jarak_per_nota

TUNGGU = pd.Timedelta(hours=1)  # nota pertama menunggu paling lama 1 jam, dipilih dari setel


def gabung_nota(ambil):
    """Kelompokkan nota yang masuk berdekatan supaya diambil sekali jalan.

    Input : ambil (DataFrame no_nota, kode_barang, waktu).
    Output: Series penanda perjalanan = nomor nota pertama di kelompoknya.
    Aturan: urut waktu masuk; kelompok ditutup kalau isinya akan lewat KAPASITAS,
            sudah menunggu lebih dari TUNGGU, atau ganti hari.
    """
    nota = ambil.groupby("no_nota").agg(waktu=("waktu", "min"), isi=("kode_barang", "size"))
    jalan, induk, muatan, buka = {}, None, 0, None
    for no, waktu, isi in nota.sort_values("waktu", kind="stable").itertuples():
        # shortcut: nota besar jalan sendiri dan sisa muatannya tidak diisi nota lain.
        if isi > KAPASITAS:
            jalan[no] = no
            continue
        if (induk is None or muatan + isi > KAPASITAS or waktu - buka > TUNGGU
                or waktu.date() != buka.date()):
            induk, muatan, buka = no, 0, waktu
        jalan[no] = induk
        muatan += isi
    return ambil["no_nota"].map(jalan)


def main(periode):
    """Bandingkan cara lama, gabung nota, penataan bulanan, dan keduanya, pada dua rute.

    Input : periode (str, 'setel' atau 'uji').
    Output: DataFrame hasil; ditulis ke hasil/gabung_<periode>.csv.
    Rumus : detik_impas = waktu jalan yang dihemat penggabungan / barang yang harus dipilah lagi
            (hemat bersih hanya kalau memilah satu barang lebih cepat dari ini)
    """
    data, per_bulan, _, awal, zona, _ = siapkan(periode)
    per_bulan = [(bulan, d.assign(jalan=gabung_nota(d))) for bulan, d in per_bulan]
    semua = pd.concat(d for _, d in per_bulan)
    dipilah = (semua.groupby("jalan")["no_nota"].transform("nunique") > 1).sum()
    print(f"{semua['no_nota'].nunique()} nota menjadi {semua['jalan'].nunique()} kelompok, "
          f"{dipilah} dari {len(semua)} barang perlu dipilah lagi")

    def per_hari(susunan, kolom, hitung):
        """Total meter per tanggal, supaya nota dan kelompok bisa dibandingkan berpasangan."""
        tanggal = semua.groupby(kolom)["waktu"].min().dt.date
        return jarak_semua(susunan, per_bulan, kolom, hitung).groupby(tanggal).sum()

    hasil = []
    for letak, rak in awal.items():
        tetap, bulanan = [rak] * len(per_bulan), []
        for bulan, _ in per_bulan:
            rak = tukar(rak, sebulan_lalu(data, bulan), zona, PASANG)[0]
            bulanan.append(rak)
        percobaan = {
            "lama": (tetap, "no_nota"), "gabung nota": (tetap, "jalan"),
            "tata bulanan": (bulanan, "no_nota"), "keduanya": (bulanan, "jalan"),
        }
        pembanding = {"gabung nota": "lama", "keduanya": "tata bulanan"}
        dasar = per_hari(tetap, "no_nota", jarak_per_nota)
        for rute, hitung in (("S", jarak_per_nota), ("campuran", jarak_campuran)):
            meter = {cara: per_hari(*isi, hitung) for cara, isi in percobaan.items()}
            for cara, m in meter.items():
                hemat, bawah, atas = hemat_persen(dasar, m)
                tanpa_gabung = meter[pembanding.get(cara, cara)].sum()
                hasil.append({
                    "barang_baru_di": letak, "rute": rute, "cara": cara, "km": m.sum() / 1000,
                    "jam_jalan": m.sum() / METER_PER_MENIT / 60,
                    "hemat_persen": hemat, "ci_bawah": bawah, "ci_atas": atas,
                    "detik_impas": (tanpa_gabung - m.sum()) / METER_PER_MENIT * 60 / dipilah,
                })
    hasil = pd.DataFrame(hasil).round(1)
    hasil.to_csv(f"hasil/gabung_{periode}.csv", index=False)
    return hasil


if __name__ == "__main__":
    # Cek aturan: a+b muat 25; c lewat kapasitas; d nota besar; e menunggu > 1 jam; f ganti hari.
    isi = {"a": (10, "2010-01-01 09:00"), "b": (15, "2010-01-01 09:30"),
           "c": (1, "2010-01-01 09:40"), "d": (26, "2010-01-01 09:50"),
           "e": (1, "2010-01-01 10:41"), "f": (1, "2010-01-02 08:00")}
    cek = pd.DataFrame([(no, i, pd.Timestamp(w)) for no, (n, w) in isi.items() for i in range(n)],
                       columns=["no_nota", "kode_barang", "waktu"])
    cek = cek.assign(jalan=gabung_nota(cek)).groupby("no_nota")["jalan"].first().to_dict()
    assert cek == {"a": "a", "b": "a", "c": "c", "d": "d", "e": "e", "f": "f"}, cek
    print(main(sys.argv[1]).to_string(index=False))
