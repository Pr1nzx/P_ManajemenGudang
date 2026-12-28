"""Gambar denah gudang sebelum dan sesudah penataan ulang, dari data asli.

Pakai: python src/denah.py 20   (20 = jumlah lorong; butuh env DATABASE_URL)
"""

import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

from jarak import JARAK_LORONG, posisi_rak, susun_rak

jumlah_lorong = int(sys.argv[1])
with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
    barang = pd.read_sql_query(text("SELECT * FROM barang"), conn)

lorong, meter, panjang = posisi_rak(np.arange(len(barang)), jumlah_lorong, len(barang))
peta = {}  # total pengambilan per meter rak
for nama, df in susun_rak(barang).items():
    peta[nama] = np.zeros((panjang, jumlah_lorong))
    np.add.at(peta[nama], (meter, lorong), df["frekuensi"])
# Batas warna di persentil 98 supaya satu barang terlaris tidak membuat sisanya pucat.
batas = np.percentile(list(peta.values()), 98)

fig, sumbu = plt.subplots(3, 1, figsize=(9, 9), sharex=True, layout="constrained")
for ax, (nama, isi) in zip(sumbu, peta.items()):
    gambar = ax.imshow(isi, origin="lower", aspect="auto", cmap="YlOrRd", vmin=0, vmax=batas,
                       extent=(0.5, jumlah_lorong + 0.5, 0, panjang))
    ax.plot(1, 0, "ks", markersize=12, clip_on=False)
    ax.set(title=f"Penataan: {nama}", ylabel="Jarak dari depan (m)")
ax.set_xlabel(f"Nomor lorong (jarak antarlorong {JARAK_LORONG} m). Kotak hitam = meja packing")
ax.xaxis.get_major_locator().set_params(integer=True)  # nomor lorong tidak pecahan
fig.colorbar(gambar, ax=sumbu, extend="max", label="Pengambilan per meter rak, Des 2009-Agu 2010")
Path("hasil").mkdir(exist_ok=True)
fig.savefig(f"hasil/denah_{jumlah_lorong}_lorong.png", dpi=200)