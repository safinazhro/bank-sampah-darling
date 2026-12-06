# Rencana Perubahan EcoLedger Darling 2.0

Dokumen ini adalah Tahap 2 (rencana) sekaligus catatan hasil Tahap 1 (audit). Ditulis sebelum dan selama pengembangan; bagian "Hasil" menyatakan apa yang benar-benar dikerjakan.

## 1. Temuan audit
- Aplikasi satu berkas `app.py` (Streamlit), data satu snapshot JSON di SQLite atau Postgres/Neon, kata sandi scrypt, notifikasi berbasis perbandingan keadaan.
- Tidak ada akun/kata sandi di source code. Akun Pengurus tunggal tanpa level; tidak ada riwayat siapa melakukan apa.
- Data percobaan: setoran, penarikan, penjualan, pengeluaran, dan akun Nasabah/Pengepul uji. Data produksi asli tidak dapat diakses dari lingkungan pengembangan, jadi pembersihan disediakan sebagai alat di aplikasi, bukan dijalankan terhadap data Anda.
- Screenshot tidak terlampir; tampilan lama dilihat dengan menjalankan aplikasi sendiri.

## 2. Fitur lama yang dipertahankan
Semua: landing dan login, tiga dashboard, Input/Kelola/Persetujuan Setoran, Nasabah dan Nomor ID, saldo, riwayat, Penarikan, Penjualan Pengepul, Stok, Jenis dan Harga, Pengeluaran, Laporan, Notifikasi, Profil, nomor WhatsApp, Panduan, Mode Demo, cadangan JSON. Nama menu lama tidak diganti. Rumus saldo, transaksi, dan laporan tidak diubah, kecuali satu penambahan: saldo awal ditambahkan ke saldo Nasabah.

## 3. Perubahan tampilan
Sistem desain tunggal `tema.py`; kartu putih seragam; menu Pengurus dikelompokkan dengan judul kelompok (tanpa menghapus menu); kartu dashboard klik; keadaan kosong yang rapi; responsif (HP satu kartu per baris); animasi halus yang mati saat prefers-reduced-motion.

## 4. Fitur baru
Landing baru + Update Terbaru; Panduan umum; rincian kartu dashboard dengan filter periode; konfirmasi dua langkah; Import Data Nasabah + saldo awal; banyak Pengurus dengan tiga level; Riwayat Aktivitas; Update & Pengumuman; pembersihan data percobaan; cadangan internal; halaman Pemantauan; notifikasi sesuai hak akses.

## 5. Perubahan struktur data (hanya menambah)
Kunci baru di snapshot: `pembuka`, `audit`, `login_log`, `error_log`, `updates`, `update_seq`, `versi_log`; kolom akun: `level`, `terakhir_masuk`, `dari_import`, `wajib_ganti` (sudah ada). Tabel baru `cadangan`. Tidak ada kunci lama yang dihapus atau diubah artinya. Akun Pengurus tanpa `level` dianggap Pengurus Utama.

## 6. Keputusan yang perlu Anda ketahui
- Saldo awal terpisah dari setoran, tidak masuk Pembelian, Stok, atau Net Kas (menghindari hitung ganda dan setoran palsu).
- Akun Pemantau bukan akun di data; autentikasi dari Secrets; hanya baca.
- Pengurus Operasional tidak melihat kartu keuangan di Beranda.
- Batas import 2 MB dan 2000 baris.

## 7. Risiko dan mitigasi
| Risiko | Mitigasi |
|---|---|
| Fitur lama rusak | Nama menu dan rumus dipertahankan; 4 rangkaian uji lama dijalankan ulang dan disesuaikan hanya untuk alur yang sengaja berubah (konfirmasi dua langkah, urutan menu, nama kolom) |
| Data hilang saat import/pembersihan | Cadangan otomatis lebih dulu; bila gagal, aksi dibatalkan; alat pemulihan |
| Akun terkunci | Level lama otomatis Utama; Utama terakhir tidak bisa dinonaktifkan |
| Snapshot JSON tumbuh besar | Dicatat sebagai batasan; batas panjang riwayat log |
| Data produksi tidak diuji langsung | Uji memakai salinan sementara; lakukan cadangan JSON sebelum memperbarui |

## 8. Hasil
Lihat README bagian "Versi 2.0" dan ringkasan akhir. Pengujian yang benar-benar dijalankan: lima rangkaian AppTest otomatis dan uji browser (Chromium) untuk landing, login, import berkas, dashboard, rincian kartu, Pemantau, dan tampilan HP.


> Catatan 2.1: rencana ini adalah versi 2.0. Mode Demo dan login email yang disebut di atas sudah digantikan; lihat PERUBAHAN_V2_1.md.
