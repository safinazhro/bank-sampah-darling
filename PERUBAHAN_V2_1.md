# Daftar Perubahan EcoLedger Darling 2.1

Dasar: ZIP EcoLedger-Darling-v2_0. Tidak ada fitur lama yang dihapus selain mekanisme Akun Demo dan tombol data contoh.

## Baru
- `akun.py`: identitas akun (normalisasi nama, nomor WhatsApp, PIN, hash scrypt, kunci internal, pencocokan login).
- `pembersihan.py`: logika pembersihan data percobaan (dipakai menu Pengaturan dan alat baris perintah).
- `penjaga.py`: penjaga baca-saja untuk tampilan Pemantau.
- `tools/bersihkan_data_percobaan.py` (uji coba bawaan, cadangan sebelum hapus), `tools/atur_pengurus_utama.py`, `tools/_basis_data.py`.
- Halaman **Monitoring Aplikasi** dan menu **Tampilan Pengurus / Nasabah / Pengepul** (baca-saja) untuk Pemantau.
- `tests/uji_login_v21.py` (184 uji), `DOKUMENTASI_LOGIN_V2_1.md`.

## Diubah
- Login semua akun: Nama Lengkap + Nomor WhatsApp + PIN; pembatasan percobaan; pesan gagal seragam.
- Pendaftaran: hanya oleh Pengurus; form tanpa email wajib; PIN otomatis atau ditentukan; ubah nama/WA/email; atur ulang PIN; saldo awal sekali.
- Import Data Nasabah: kolom `nama, nomor_whatsapp, saldo_awal` (+ `pin`, `email` opsional); PIN sementara diunduh sekali.
- Tabel Nasabah: kolom Email diganti Nomor WhatsApp. Riwayat login: kolom "Pengguna".
- Pemeriksaan data: kunci akun unik, nama+WA unik per jenis akun, akun aktif siap masuk.
- Panduan Penggunaan, README, contoh Secrets, versi 2.1.0.
- Tes lama disesuaikan ke login baru (bagian Demo dan login email diganti).

## Hak akses Pengurus: sama rata (bawaan)
Sesuai kesepakatan dengan pengurus bank sampah, semua akun Pengurus berhak penuh, tanpa pilihan level di layar. Level yang sudah tersimpan di akun tidak dihapus. Untuk kembali membedakan Utama/Operasional/Keuangan, isi Secrets `HAK_AKSES_PENGURUS = "bertingkat"`.

## Dihapus
- Masuk sebagai Demo, ganti peran demo, atur ulang data demo, profil/pengaturan versi demo, `demo_data.py`, penanda demo, tab Mode Demo di panduan, tombol Muat/Hapus data contoh.
- Login email + kata sandi untuk akun operasional (data `pw` lama tidak dihapus dari database, hanya tidak dipakai).

## Tidak diubah
Rumus saldo, setoran, penarikan, penjualan, stok, dan laporan; struktur data (hanya menambah kolom akun `pin`, `surel`); hak akses level Pengurus; notifikasi; landing page.

## Keputusan yang perlu Anda ketahui
- Kolom `email` tetap menjadi kunci internal akun (semua transaksi bergantung padanya). Akun baru memakai kunci buatan sistem, bukan email.
- Dalam satu jenis akun, nama + WhatsApp harus unik.
- Tombol "Akses tim pemeliharaan" untuk Pemantau tetap ada di halaman awal (terlihat, bukan tersembunyi); Pemantau memakai email + sandi dari Secrets, bukan Nama/WhatsApp/PIN.
- Sistem ini tidak memakai ID khusus Pengepul, jadi tidak dibuat.
