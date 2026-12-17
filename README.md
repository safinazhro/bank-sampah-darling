# EcoLedger Darling – Sistem Informasi Bank Sampah

Aplikasi Streamlit (Python) untuk Bank Sampah Darling Berseri.

## Menjalankan
```bash
pip install -r requirements.txt
streamlit run app.py
```
Penyimpanan: SQLite lokal secara bawaan; untuk penggunaan nyata isi `DATABASE_URL` (Postgres) di Secrets.

## Alur masuk (v2.3)
Beranda → **Masuk ke Aplikasi** → pilih kartu **Pengurus / Nasabah / Pengepul** (satu-satunya pemilihan akun) → halaman login sesuai jenis akun (Nama Lengkap, Nomor WhatsApp, PIN) → dashboard.
Tombol **Kembali** mengembalikan ke pilihan akun; **Keluar** juga kembali ke pilihan akun.

## Mengaktifkan akun Pemantau (tim pembuat, hanya-baca)
1. Di komputer Anda: `python tools/buat_hash_pemantau.py` → masukkan kata sandi (min. 10 karakter) → salin baris `PEMANTAU_PASSWORD_HASH = "scrypt$..."`.
2. **Streamlit Community Cloud:** Manage app → Settings → Secrets, tempel di **paling atas**:
```toml
PEMANTAU_EMAIL = "safinaznah@gmail.com"
PEMANTAU_NAMA = "Safina Zahra"
PEMANTAU_PASSWORD_HASH = "scrypt$....hasil langkah 1...."
```
   Simpan, lalu **Reboot app**.
3. **Lokal:** simpan isi yang sama di `.streamlit/secrets.toml` (jangan diunggah ke GitHub; sudah ada di `.gitignore`), atau pakai environment variable bernama sama.
4. Buka beranda → "Akses tim pemeliharaan" → login dengan email dan kata sandi tadi.

Kata sandi tidak disimpan di source code; hanya hash scrypt di Secrets yang dibaca. Hash dan kata sandi tidak pernah ditampilkan. Setelah 5 percobaan gagal, login Pemantau diblokir sementara (5 menit).

## Pemantauan
Menu Pemantau: Monitoring Aplikasi (dengan filter periode), Aktivitas & Error, Tampilan Pengurus / Nasabah / Pengepul (pilih akun, buka semua halamannya), Riwayat Pembaruan.
Tampilan memakai **salinan data** di memori dan semua tombol aksi dinonaktifkan, sehingga tidak ada data operasional yang berubah. Satu-satunya hal yang dicatat adalah jejak audit "Pemantau membuka Tampilan ...".
Hak akses per level Pengurus (Operasional/Keuangan) hanya membedakan menu jika `HAK_AKSES_PENGURUS = "bertingkat"`; bawaan: sama rata.

## Pengujian
`python tests/uji_v23.py` (alur login, Pemantau, read-only) dan berkas `tests/uji_*.py` lainnya.
