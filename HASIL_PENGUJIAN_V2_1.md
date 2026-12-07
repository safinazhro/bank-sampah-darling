# Hasil Pengujian EcoLedger Darling 2.1

Dijalankan pada Streamlit 1.68 dengan SQLite sementara (AppTest = aplikasi sungguhan, bukan tiruan), ditambah pemeriksaan tampilan di Chromium.

| Rangkaian | Lulus / Total |
|---|---|
| uji_login_v21 (baru) | 184 / 184 |
| uji_fitur | 42 / 42 |
| uji_nomor_nasabah | 64 / 64 |
| uji_notifikasi | 65 / 65 |
| uji_whatsapp_landing | 81 / 81 |
| uji_pengembangan | 54 / 54 |
| uji_sama_rata (mode hak akses sama rata) | 14 / 14 |
| **Jumlah** | **504 / 504** |

Baseline sebelum perubahan: 348 uji lama lulus. Jumlah uji lama turun karena bagian Mode Demo dihapus bersama fiturnya dan uji impor lama digantikan uji baru.

## Cakupan terhadap daftar pengujian wajib
- Login (1-10): bagian 3 dan 4 (tiga jenis akun, huruf kapital/kecil/campuran, spasi berlebih/ganda, WA salah, PIN salah, silang peran, nama mirip, nama sama beda WA, akun nonaktif/tanpa PIN, pembatasan percobaan).
- Pendaftaran (1-6): bagian 5 dan 11 (Nasabah, Pengepul, ID otomatis, PIN hash dan tidak ada di database, login akun baru, ganti PIN sementara, reset PIN, nonaktif, ubah data, duplikat, validasi, import).
- Data (1-6): bagian 7 dan 13 (cadangan sebelum hapus dan isinya, data operasional kosong, struktur utuh, Pengurus tetap, dashboard Rp0 di seluruh halaman Pengurus, saldo awal, setoran baru normal).
- Pemantau (1-6): bagian 8 (Monitoring Aplikasi, seluruh halaman Pengurus/Nasabah/Pengepul terbuka, tombol aksi nonaktif, klik paksa tidak mengubah database, hak akses terpisah).
- Akun Demo dihapus: bagian 2 dan 10.

## Belum diuji / batas pengujian
- **Tidak dijalankan pada data produksi Anda.** Pembersihan hanya diuji pada data uji; jalankan uji coba (bawaan) lebih dulu di data asli.
- **Postgres/Neon tidak diuji** (hanya SQLite). Alat baris perintah dan aplikasi memakai kode Postgres yang sama dengan versi 2.0, tetapi jalur baru tabel `cadangan`/`RETURNING` belum dicoba di Postgres.
- Unggah berkas pada halaman Import tidak bisa disimulasikan AppTest; logika `terapkan_import` diuji langsung dan halamannya dibuka tanpa error, tetapi klik unggah di browser belum dicoba.
- Tangkapan layar browser hanya untuk login, dashboard Nasabah, Monitoring, dan tampilan baca-saja. Tampilan HP tidak diperiksa.
- Pembatasan percobaan login disimpan di memori proses: reset saat aplikasi restart dan tidak dibagi antar beberapa instance.
- Penjaga baca-saja membungkus beberapa widget Streamlit (button, form_submit_button, data_editor, file_uploader); diuji pada Streamlit 1.68. Lapisan keduanya (salinan data) tetap melindungi bila versi lain berubah.
