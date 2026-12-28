-- Dijalankan oleh src/muat_data.py. Jangan pakai tanda persen di sini (bentrok dengan psycopg2).
DROP TABLE IF EXISTS transaksi_berlabel, transaksi_bersih;

-- Tiap baris mendapat satu alasan; syarat paling atas menang.
CREATE TABLE transaksi_berlabel AS
SELECT
    m.no_nota, UPPER(TRIM(m.kode_barang)) AS kode_barang, m.nama, m.jumlah, m.waktu, m.harga,
    CASE
        WHEN m.lembar = 1 AND n2.no_nota IS NOT NULL THEN 'duplikat antar lembar'
        WHEN m.no_nota ~* '^C' THEN 'nota batal'
        WHEN UPPER(TRIM(m.kode_barang)) !~ '^[0-9]{5}[A-Z]*$' THEN 'bukan barang'
        WHEN m.jumlah <= 0 THEN 'jumlah tidak valid'
        WHEN m.harga <= 0 THEN 'harga tidak valid'
        ELSE 'dipakai'
    END AS alasan
FROM transaksi_mentah AS m
LEFT JOIN (SELECT DISTINCT no_nota FROM transaksi_mentah WHERE lembar = 2) AS n2 USING (no_nota);

-- Satu baris = satu barang dalam satu nota; harga = SUM(jumlah * harga) / SUM(jumlah).
CREATE TABLE transaksi_bersih AS
SELECT
    no_nota, kode_barang, SUM(jumlah)::BIGINT AS jumlah, MIN(waktu) AS waktu,
    SUM(jumlah * harga) / SUM(jumlah) AS harga,
    CASE
        WHEN MIN(waktu) < '2010-09-01' THEN 'susun'
        WHEN MIN(waktu) < '2010-12-01' THEN 'setel'
        ELSE 'uji'
    END AS periode
FROM transaksi_berlabel
WHERE alasan = 'dipakai'
GROUP BY no_nota, kode_barang;

ALTER TABLE transaksi_bersih ADD PRIMARY KEY (no_nota, kode_barang);