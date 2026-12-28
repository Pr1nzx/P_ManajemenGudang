"""Gambar untuk README: denah umum gudang, isi rak, dan rute tiap percobaan.

Pakai: python src/gambar.py uji   (jalankan src/gabung.py dengan periode yang sama dulu)
"""

import sys
from itertools import product
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Polygon, Rectangle

from bulanan import LORONG, PASANG, jarak_semua, sebulan_lalu, siapkan, tukar
from jarak import JARAK_LORONG, jarak_campuran, jarak_per_nota, posisi_rak

BIRU, ORANYE, HIJAU, ABU, TINTA = "#257de0", "#f47230", "#00b894", "#e6e6e6", "#191919"
CONTOH = ["532991", "532992"]  # dua nota asli, 15 Nov 2010 pukul 14:15 dan 14:22
# Data tidak punya kolom kategori, jadi jenis ditebak dari kata di nama; yang cocok duluan menang.
JENIS = {
    "Perhiasan": "NECKLACE|BRACELET|EARRING|RING|HAIR|BROOCH|CHARM|BEAD|DIAMANTE|BANGLE",
    "Natal, Paskah": "CHRISTMAS|XMAS|EASTER|SANTA|REINDEER|SNOW|ADVENT|ANGEL|TREE",
    "Lilin, lampu": "CANDLE|LIGHT|LANTERN|INCENSE|LAMP|TEALIGHT|SCENTED",
    "Dapur, makan": "MUG|CUP|CAKE|PLATE|BOWL|TEA|JUG|COFFEE|GLASS|JAR|TRAY|SPOON|DISH|KITCHEN|EGG"
                    "|LUNCH|TIN|BOTTLE|APRON|CUTLERY|NAPKIN|DOILEY|COASTER|PAN|RECIPE",
    "Kertas, tulis": "CARD|PAPER|WRAP|NOTEBOOK|PEN|PENCIL|STICKER|TAPE|ORIGAMI|TAG|RIBBON|BOOK"
                     "|STAMP|RUBBER|MAGNET",
    "Tas, kain": "BAG|SHOPPER|PURSE|CUSHION|COVER|SCARF|THROW|QUILT|FELT|TOWEL|WALLET|UMBRELLA"
                 "|PARASOL|SLIPPER|WARMER|HOTTIE",
    "Hiasan rumah": "DECORATION|HANGING|SIGN|FRAME|MIRROR|CLOCK|GARLAND|WREATH|HEART|FLOWER|ROSE"
                    "|HOOK|DOOR|WALL|CABINET|DRAWER|BOX|BASKET|ORNAMENT|STAND|HOLDER|PICTURE|VASE"
                    "|GARDEN|BUNTING|TILE",
}


def simpan(fig, nama):
    """Simpan gambar ke folder gambar/ (bukan hasil/) supaya ikut diunggah ke GitHub."""
    Path("gambar").mkdir(exist_ok=True)
    fig.savefig(f"gambar/{nama}.png", dpi=160, facecolor="white")


def denah_umum():
    """Skema gudang aliran U; hanya rak dan meja packing yang disimulasikan di project ini."""
    fig, ax = plt.subplots(figsize=(10, 6.6), layout="constrained")
    for x, y, lebar, tinggi, isi in [
        (74, 3, 22, 9, "1. Penerimaan"), (74, 17, 22, 9, "2. Cek dan label"),
        (4, 61, 88, 9, "3. Stok cadangan (kardus, palet)"),
        (4, 17, 22, 9, "5. Meja packing"), (4, 3, 22, 9, "6. Pengiriman"),
    ]:
        ax.add_patch(Rectangle((x, y), lebar, tinggi, facecolor=ABU, edgecolor="#878787"))
        ax.text(x + lebar / 2, y + tinggi / 2, isi, ha="center", va="center", fontsize=11)
    for i in range(LORONG + 1):
        ax.add_patch(Rectangle((5.5 + 4 * i, 33), 1.6, 18, facecolor="#9ec5f4", edgecolor="none"))
    ax.text(48, 53, "4. Rak pengambilan, 20 lorong", ha="center", va="center", fontsize=11)
    batas = [(2, 14.5), (70, 14.5), (70, 30), (94, 30), (94, 56.5), (2, 56.5)]
    ax.add_patch(Polygon(batas, fill=False, edgecolor=BIRU, linestyle="--", lw=1.5))
    ax.text(48, 21.5, "Garis putus-putus =\nbagian yang disimulasikan", ha="center", va="center",
            fontsize=10, color=BIRU)
    for dari, ke in [((85, -3), (85, 3)), ((85, 12), (85, 17)), ((98, 21.5), (98, 65)),
                     ((48, 61), (48, 55.5)), ((8.3, 32.5), (8.3, 26)), ((15, 17), (15, 12)),
                     ((15, 3), (15, -3))]:
        ax.annotate("", ke, dari, arrowprops={"arrowstyle": "->", "lw": 1.8, "color": TINTA})
    ax.plot([96, 98], [21.5, 21.5], color=TINTA, lw=1.8)
    ax.annotate("", (92, 65), (98, 65), arrowprops={"arrowstyle": "->", "lw": 1.8, "color": TINTA})
    ax.text(85, -5, "truk pemasok", ha="center", va="center", fontsize=10)
    ax.text(15, -5, "truk ekspedisi", ha="center", va="center", fontsize=10)
    ax.set(xlim=(0, 101), ylim=(-7, 72), title="Denah umum gudang dengan aliran bentuk U (skema)")
    ax.axis("off")
    simpan(fig, "denah_umum")


def isi_rak(rak, nama, per_bulan, periode):
    """Isi tiap lorong kalau rak urut kode dan kalau dikelompokkan per jenis barang.

    Input : rak (array kode urut slot), nama (Series nama barang), per_bulan, periode (str).
    Output: gambar/isi_rak.png; warna = jumlah pengambilan per lorong di periode itu.
    """
    teks, jenis = nama.reindex(rak).fillna(""), pd.Series("Lainnya", index=rak)
    for label, kata in reversed(JENIS.items()):
        jenis[teks.str.contains(rf"\b(?:{kata})(?:S|ES)?\b")] = label
    ambil = pd.concat(d["kode_barang"] for _, d in per_bulan).value_counts()
    laku = ambil.reindex(rak, fill_value=0)
    urutan = laku.groupby(jenis).mean().sort_values(ascending=False).index
    per_jenis = np.concatenate([rak[(jenis == j).to_numpy()] for j in urutan])
    dasar = jarak_semua([rak] * len(per_bulan), per_bulan).sum()
    beda = 100 * (jarak_semua([per_jenis] * len(per_bulan), per_bulan).sum() / dasar - 1)
    lorong = posisi_rak(np.arange(len(rak)), LORONG, len(rak))[0]
    total = [laku[r].groupby(lorong).sum() / 1000 for r in (rak, per_jenis)]

    fig, sumbu = plt.subplots(2, 1, figsize=(13, 9), layout="constrained")
    judul = ("Urut kode barang (cara lama)",
             f"Per jenis barang, jenis terlaris di depan (jarak jalan {beda:+.1f}%)")
    norma = plt.Normalize(0, max(t.max() for t in total))
    warna = plt.matplotlib.colors.LinearSegmentedColormap.from_list("biru", ["#eef5fd", "#7fb2ee"])
    for ax, susun, jumlah, tulisan in zip(sumbu, (rak, per_jenis), total, judul):
        for i in range(LORONG):
            kode = susun[lorong == i]
            porsi = (100 * jenis[kode].value_counts(normalize=True)).head(2)
            ax.add_patch(Rectangle((i + 0.55, 0), 0.9, 1, facecolor=warna(norma(jumlah[i])),
                                   edgecolor="#878787", lw=0.5))
            baris = "  |  ".join(f"{j} {p:.0f}%" for j, p in porsi.items())
            if susun is rak:
                baris = f"{kode[0]} - {kode[-1]}\n{baris}"
            ax.text(i + 1, 0.03, baris, rotation=90, ha="center", va="bottom", ma="left",
                    fontsize=9.5)
        ax.set(xlim=(0.4, LORONG + 0.6), ylim=(0, 1), title=tulisan, xticks=range(1, LORONG + 1),
               yticks=[], xlabel="Nomor lorong (meja packing di depan lorong 1)")
        ax.spines[:].set_visible(False)
    fig.colorbar(plt.cm.ScalarMappable(norma, warna), ax=sumbu, shrink=0.5,
                 label=f"Pengambilan per lorong, periode {periode} (ribu)")
    simpan(fig, "isi_rak")


def jalur(kode, rak, campuran):
    """Jalur satu perjalanan untuk digambar.

    Input : kode (list barang), rak (array kode urut slot), campuran (bool; False = rute S).
    Output: (lorong, meter tiap barang, titik x dalam nomor lorong, titik y dalam meter, jarak).
    """
    slot = pd.Series(range(len(rak)), index=rak)[kode].to_numpy()
    lorong, meter, panjang = posisi_rak(slot, LORONG, len(rak))
    singgah = sorted(set(lorong))
    if campuran:
        pilihan = product((True, False), repeat=len(singgah))  # True = tembus
    else:
        pilihan = [[True] * (len(singgah) - 1) + [len(singgah) % 2 == 0]]
    terbaik = None
    for tembus in pilihan:
        if sum(tembus) % 2:  # harus berakhir di depan
            continue
        x, y, sisi = [0], [0], 0
        for l, t in zip(singgah, tembus):
            m = meter[lorong == l]
            ujung = panjang - sisi if t else (m.max() + 1 if sisi == 0 else m.min())
            x += [l, l] if t else [l - 0.08, l - 0.08, l + 0.08]
            y += [sisi, ujung] if t else [sisi, ujung, ujung]
            if t:
                sisi = ujung
            else:
                x, y = x + [l + 0.08], y + [sisi]
        jarak = np.abs(np.diff(y)).sum() + 2 * singgah[-1] * JARAK_LORONG
        if terbaik is None or jarak < terbaik[-1]:
            terbaik = lorong, meter + 0.5, x + [0], y + [0], int(jarak)
    return terbaik


def rute(rak_lama, rak_baru, ambil, rata):
    """Rute dua nota contoh pada lima percobaan, ditambah rata-rata semua nota.

    Input : rak_lama, rak_baru (array kode urut slot), ambil (DataFrame pengambilan nota contoh),
            rata (Series persen hemat rata-rata, indeks = nama percobaan).
    Output: gambar/rute.png.
    """
    isi = [ambil.loc[ambil["no_nota"] == n, "kode_barang"].tolist() for n in CONTOH]
    gabung = [isi[0] + isi[1]]
    percobaan = [("Cara lama", rak_lama, isi, False), ("Gabung nota", rak_lama, gabung, False),
                 ("Tata bulanan", rak_baru, isi, False), ("Keduanya", rak_baru, gabung, False),
                 ("Keduanya + rute campuran", rak_baru, gabung, True)]
    fig, sumbu = plt.subplots(3, 2, figsize=(13, 12), layout="constrained")
    for ax, (nama, rak, perjalanan, campuran) in zip(sumbu.flat, percobaan):
        panjang = posisi_rak(np.array([0]), LORONG, len(rak))[2]
        for i in range(LORONG + 1):
            ax.add_patch(Rectangle((i + 0.32, 0), 0.36, panjang, facecolor=ABU, edgecolor="none"))
        jarak = []
        for i, kode in enumerate(perjalanan):
            *_, x, y, meter = jalur(kode, rak, campuran)
            hitung = jarak_campuran if campuran else jarak_per_nota
            slot = pd.Series(kode).map(pd.Series(range(len(rak)), index=rak))
            cek = hitung(pd.Series("a", index=slot.index), slot, LORONG, len(rak), 25)
            assert cek["a"] == meter, f"Gambar {meter} m, rumus {cek['a']} m"
            jarak.append(meter)
            geser, luar = 0.14 * i, 0.8 + 0.7 * i  # digeser sedikit supaya dua rute tidak bertumpuk
            y = [-luar if v == 0 else panjang + luar if v == panjang else v for v in y]
            warna = HIJAU if len(perjalanan) == 1 else (BIRU, ORANYE)[i]
            ax.plot(np.array(x) + 1 + geser, y, color=warna, lw=2, ls=("-", "--")[i])
        for kode, warna, bentuk, sisi in zip(isi, (BIRU, ORANYE), "os", (-0.3, 0.3)):
            lorong, meter, *_ = jalur(kode, rak, campuran)
            ax.plot(lorong + 1 + sisi, meter, bentuk, color=warna, ms=8, markeredgecolor="white")
        ax.plot(1, -3.4, "s", color=TINTA, markersize=11, clip_on=False)
        rinci = " + ".join(map(str, jarak)) + (f" = {sum(jarak)}" if len(jarak) > 1 else "")
        ax.set(title=f"{nama}: {rinci} meter", xlim=(0.2, LORONG + 0.8), ylim=(-4.5, panjang + 3),
               xticks=range(1, LORONG + 1), xlabel="Nomor lorong", ylabel="Jarak dari depan (m)")
        ax.spines[:].set_visible(False)
    ax = sumbu.flat[5]
    batang = ax.barh(rata.index, rata, color=BIRU, height=0.55)
    ax.bar_label(batang, fmt="%.1f%%", padding=4)
    ax.invert_yaxis()
    ax.set(title=f"Hemat jarak semua nota dibanding cara lama, periode {rata.name}", xticks=[])
    ax.spines[:].set_visible(False)
    tanda = [plt.Line2D([], [], color=BIRU, marker="o", label=f"Nota {CONTOH[0]}"),
             plt.Line2D([], [], color=ORANYE, marker="s", ls="--", label=f"Nota {CONTOH[1]}"),
             plt.Line2D([], [], color=HIJAU, lw=2, label="Satu perjalanan gabungan"),
             plt.Line2D([], [], color=TINTA, marker="s", ls="", label="Meja packing")]
    fig.legend(handles=tanda, loc="outside lower center", ncols=4, frameon=False)
    simpan(fig, "rute")


def main(periode):
    """Buat ketiga gambar.

    Input : periode (str, 'setel' atau 'uji') untuk angka rata-rata dan isi rak.
    Output: gambar/denah_umum.png, gambar/isi_rak.png, gambar/rute.png.
    """
    tabel = pd.read_csv(f"hasil/gabung_{periode}.csv")
    assert "rute" in tabel, f"Jalankan dulu: python src/gabung.py {periode}"
    tabel = tabel[tabel["barang_baru_di"] == "sesuai kode"].set_index(["rute", "cara"])
    hemat = tabel["hemat_persen"]
    rata = pd.Series({
        "Tata bulanan": hemat["S", "tata bulanan"], "Rute campuran": hemat["campuran", "lama"],
        "Gabung nota": hemat["S", "gabung nota"], "Keduanya": hemat["S", "keduanya"],
        "Keduanya +\nrute campuran": hemat["campuran", "keduanya"],
    }, name=periode)

    denah_umum()
    _, per_bulan, _, awal, _, nama = siapkan(periode)
    isi_rak(awal["sesuai kode"], nama, per_bulan, periode)
    data, per_bulan, _, awal, zona, _ = siapkan("setel")  # nota contoh ada di periode setel
    rak = awal["sesuai kode"]
    for bulan, _ in per_bulan:
        rak = tukar(rak, sebulan_lalu(data, bulan), zona, PASANG)[0]
    rute(awal["sesuai kode"], rak, data[data["no_nota"].isin(CONTOH)], rata)


if __name__ == "__main__":
    main(sys.argv[1])
