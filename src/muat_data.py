"""Muat Online Retail II (Excel) ke PostgreSQL, lalu bersihkan dan hitung kelas ABC.

Pakai: python src/muat_data.py data/online_retail_II.xlsx  (butuh env DATABASE_URL)
"""

import os
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

KOLOM = ["no_nota", "kode_barang", "nama", "jumlah", "waktu", "harga", "pelanggan", "negara"]
SQL = Path(__file__).resolve().parents[1] / "sql"


def muat(path_excel, url_database):
    """Muat semua lembar Excel dan jalankan SQL di folder sql/ dalam satu transaksi.

    Input : path_excel (str), url_database (str, format SQLAlchemy).
    Output: DataFrame jumlah baris per alasan (dipakai/dibuang).
    Rumus : jumlah baris semua alasan = jumlah baris mentah.
    """
    lembar = pd.read_excel(path_excel, sheet_name=None, dtype={0: str, 1: str, 2: str})
    mentah = pd.concat(
        df.set_axis(KOLOM, axis=1).assign(lembar=i)  # error kalau jumlah kolom beda
        for i, df in enumerate(lembar.values(), start=1)
    )
    assert mentah[KOLOM[:2] + KOLOM[3:6]].notna().all(axis=None), "Kolom wajib ada yang kosong"

    with create_engine(url_database).begin() as conn:
        mentah.to_sql("transaksi_mentah", conn, if_exists="replace", index=False, chunksize=10_000)
        for berkas in ("02_bersihkan.sql", "03_abc.sql"):
            conn.exec_driver_sql((SQL / berkas).read_text(encoding="utf-8"))
        log = pd.read_sql_query(
            "SELECT alasan, COUNT(*) AS baris FROM transaksi_berlabel GROUP BY alasan ORDER BY baris DESC",
            conn,
        )
        assert log["baris"].sum() == len(mentah), "Ada baris hilang tanpa alasan"
    return log


if __name__ == "__main__":
    print(muat(sys.argv[1], os.environ["DATABASE_URL"]).to_string(index=False))