# Dokumentasi Sistem Login EcoLedger Darling 2.1

## Untuk pengguna
**Masuk:** pilih jenis akun (Pengurus, Nasabah, atau Pengepul), isi Nama Lengkap, Nomor WhatsApp, dan PIN (6 angka), lalu klik Masuk.
- Huruf besar atau kecil pada nama tidak berpengaruh: `Safina Zahra`, `SAFINA ZAHRA`, dan `safina zahra` sama. Spasi berlebih diabaikan.
- Nomor boleh ditulis `0812...`, `+62 812...`, atau `62812...`.
- Jika gagal, pesan selalu sama (*Nama, nomor WhatsApp, atau PIN tidak sesuai*). Setelah 5 kali gagal untuk kombinasi yang sama, masuk ditahan sekitar 5 menit.
- Lupa PIN: hubungi Pengurus untuk mengatur ulang. PIN sementara dari Pengurus harus diganti saat masuk pertama kali.

## Untuk Pengurus
**Menambah akun** (menu Data Pengguna → Buat akun baru): isi Nama lengkap, Nomor WhatsApp, Peran. Untuk Nasabah, saldo awal opsional (dicatat sebagai saldo pembuka, bukan setoran). PIN: otomatis (ditampilkan satu kali) atau ditentukan sendiri. ID Nasabah (NSB-0001, dst.) dibuat otomatis. Email boleh dikosongkan.
**Mengelola akun** (pilih di *Kelola akun*): atur ulang PIN, aktifkan/nonaktifkan, ubah nama/WhatsApp/email, catat saldo awal (sekali), ubah peran/level (Pengurus Utama saja).
**Banyak Nasabah sekaligus:** menu Import Data Nasabah (kolom `nama`, `nomor_whatsapp`, `saldo_awal`; `pin` dan `email` opsional).
Dalam satu jenis akun, kombinasi **nama + nomor WhatsApp harus unik** (dua orang bernama sama boleh asal nomornya berbeda; satu keluarga boleh berbagi nomor asal namanya berbeda).

## Hak akses Pengurus
Bawaan: **sama rata**. Semua akun Pengurus melihat semua menu, bisa membuat/menonaktifkan Pengurus lain, melihat Riwayat Aktivitas, dan memakai pembersihan data (jadi batasi siapa yang tahu fungsi BERSIHKAN). Setiap tindakan tetap tercatat atas nama masing-masing. Untuk membedakan level, tambahkan `HAK_AKSES_PENGURUS = "bertingkat"` di Secrets (level lama di akun tetap berlaku).

## Aturan keamanan yang berlaku
- PIN disimpan sebagai hash scrypt bergaram. Tidak pernah ditampilkan di daftar/profil, dicatat di riwayat, atau disimpan sebagai teks.
- PIN harus 6 angka dan bukan pola mudah ditebak (111111, 123456, dst.).
- Pembatasan percobaan: 5 gagal per kombinasi jenis+nama+nomor (tahan 5 menit) dan 15 gagal per nomor (tahan 10 menit). Berlaku juga untuk akun yang tidak ada, sehingga tidak membocorkan akun mana yang terdaftar. Waktu respons disamakan.
- Ketiganya (nama, nomor, PIN) harus berasal dari satu akun berjenis yang dipilih. Nasabah tidak bisa masuk lewat pilihan Pengurus/Pengepul, dan sebaliknya.
- Riwayat login mencatat nama akun yang dikenal dan nomor tersamar (3 angka terakhir). PIN tidak pernah dicatat.
- Akun nonaktif tidak bisa masuk.

## Kunci internal akun
Semua transaksi menunjuk akun lewat kolom `email`. Agar riwayat tidak putus, kolom itu dipertahankan sebagai **kunci internal**. Akun baru tanpa email mendapat kunci buatan sistem (`nsb-xxxxxxxxxx@akun.ecoledger.lokal`) yang tidak pernah tampil dan tidak dipakai untuk masuk. Email asli (opsional) ada di kolom `surel`.

## Pengurus pertama / data lama
- Database kosong: layar pengaturan awal membuat Pengurus Utama (nama, WhatsApp, PIN; kode setup bila `setup_kode` diisi).
- Data lama tanpa Pengurus ber-PIN: layar yang sama hanya tersedia bila `setup_kode` diisi di Secrets; jika tidak, aplikasi menolak membuka pendaftaran terbuka dan meminta memakai `tools/atur_pengurus_utama.py`.

## Akun Pemantau (tim pembuat)
Terpisah dari semua akun operasional; bukan bagian dari data pengguna. Identitas: Safina Zahra, safinaznah@gmail.com. Masuk dengan email + sandi yang di-hash di Secrets (`PEMANTAU_PASSWORD_HASH`), lewat tombol *Akses tim pemeliharaan* di halaman awal. Setelah masuk:
- **Monitoring Aplikasi:** status, versi, koneksi dan jenis penyimpanan, jumlah Pengurus/Nasabah/Pengepul, transaksi terbaru, aktivitas terbaru, riwayat login, error terakhir, pemeriksaan integritas data.
- **Tampilan Pengurus / Nasabah / Pengepul:** dashboard dan seluruh menu masing-masing, **baca-saja**. Dua lapis pengaman: (1) halaman memakai salinan data sesi yang tidak pernah disimpan; (2) semua tombol aksi, kirim formulir, editor tabel, dan unggah berkas dinonaktifkan. Hanya tombol "lihat rincian" yang aktif.
- Setiap pembukaan tampilan dicatat di Riwayat Aktivitas atas nama Safina Zahra. Pemantau tidak memakai akun siapa pun dan tidak mengubah status transaksi atau data pengguna.
