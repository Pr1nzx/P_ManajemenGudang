-- Dijalankan oleh src/muat_data.py setelah 02_bersihkan.sql.
-- Kelas ABC dari berapa nota yang memuat barang itu, hanya periode susun supaya tidak mengintip masa depan.
-- A = barang terlaris sampai menutup 80 persen pengambilan, B = sampai 95 persen, C = sisanya.
DROP TABLE IF EXISTS barang;

CREATE TABLE barang AS
WITH urut AS (
    SELECT
        kode_barang, COUNT(*) AS frekuensi,
        SUM(COUNT(*)) OVER (ORDER BY COUNT(*) DESC, kode_barang COLLATE "C") AS sampai_sini,
        SUM(COUNT(*)) OVER () AS total
    FROM transaksi_bersih
    WHERE periode = 'susun'
    GROUP BY kode_barang
)
SELECT
    kode_barang, frekuensi,
    CASE
        WHEN sampai_sini - frekuensi < 0.80 * total THEN 'A'
        WHEN sampai_sini - frekuensi < 0.95 * total THEN 'B'
        ELSE 'C'
    END AS kelas_abc
FROM urut;

ALTER TABLE barang ADD PRIMARY KEY (kode_barang);
