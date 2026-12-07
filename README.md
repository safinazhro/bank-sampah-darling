<p align="center">
  <img src="assets/ecoledger_darling_logo.png" alt="Logo EcoLedger Darling" width="220">
</p>

# EcoLedger Darling

**Aplikasi Pengelolaan Bank Sampah Berbasis Web pada Bank Sampah Darling Berseri**

Proyek UTS mata kuliah **Sains Data Industri**, Program Studi Sains Data,
Institut Teknologi Sains Bandung (ITSB), Semester 3 (Ganjil 2026/2027).
Disusun oleh **Kelompok 11**.

## Kelengkapan UTS
| No | Ketentuan | Keterangan |
|---|---|---|
| 1 | Link aplikasi (Streamlit), status **deployed** | https://ecoledger-darling-demo.streamlit.app |
| 2 | Repository GitHub (public) | Repository ini |
| 3 | Proposal | [`Proposal_EcoLedger_Darling_Kelompok_11.docx`](Proposal_EcoLedger_Darling_Kelompok_11.docx) |
| 4 | Slide presentasi | [`Slide_Presentasi_Kelompok_11.pptx`](Slide_Presentasi_Kelompok_11.pptx) |
| 5 | Hasil wawancara (Word) | [`Hasil_Wawancara_Kelompok_11.docx`](Hasil_Wawancara_Kelompok_11.docx) |
| 6 | Source code | [`app.py`](app.py) |
| 7 | URL swimlane diagram | https://swimlanes.io/u/FxU2YbX8tN |
| 8 | Logo aplikasi | [`assets/ecoledger_darling_logo.png`](assets/ecoledger_darling_logo.png) |

## Tim
| No | Nama | NIM |
|---|---|---|
| 1 | Safina Zahra | 52250033 |
| 2 | Nakeisha Aulia Zahra | 52250023 |
| 3 | Jihan Ramadhani Deandri | 52250024 |
| 4 | Naila Syahrani Putri | 52250070 |

**Mitra:** Bank Sampah Darling Berseri, Perum Griya Hegar Asri, Cikarang Pusat,
Kabupaten Bekasi, Jawa Barat (narasumber: Pak Aris, Pengurus).

## Latar Belakang
Bank sampah menerima setoran sampah dari nasabah, memilahnya berdasarkan jenis,
lalu menjualnya kembali kepada pengepul. Berdasarkan wawancara dengan Pak Aris
pada 18 Oktober 2026, pencatatan setoran di Bank Sampah Darling Berseri masih
manual menggunakan buku: sampah ditimbang, hasilnya ditulis, lalu nilai setoran
dihitung dengan mengalikan berat dan harga tiap jenis. Cara ini memakan waktu,
rawan salah hitung, dan menyulitkan penelusuran riwayat, stok, serta penyusunan
laporan.

EcoLedger Darling mencatat proses tersebut secara digital, dari setoran sampai
laporan.

## Permasalahan yang Diidentifikasi
1. Pencatatan manual dan rawan salah hitung
2. Riwayat nasabah sulit dicari
3. Penyusunan laporan memakan waktu
4. Harga sampah berubah tanpa riwayat
5. Kas dan laba belum terhitung otomatis

## Tujuan
- Menghitung nilai setoran otomatis dari jenis, berat, dan harga sampah
- Menyimpan transaksi, saldo, dan stok secara terstruktur
- Menyediakan rekap dan laporan per periode
- Menyediakan aplikasi online (deployed) dengan dokumentasi di GitHub publik

## Pengguna
| Peran | Tugas |
|---|---|
| Pengurus | Menimbang dan menginput setoran, memproses penarikan, mencatat penjualan dan pengeluaran, mengelola stok, harga, akun, dan laporan |
| Nasabah | Menyetorkan sampah, memeriksa saldo dan riwayat, menyetujui setoran, dan mengajukan penarikan |
| Pengepul | Pembeli sampah yang dicatat pada transaksi penjualan |

## Fitur
- **Beranda:** ringkasan kas bulan ini, pembelian dari nasabah, penjualan ke pengepul, pengeluaran operasional, dan analitik setoran
- **Input dan Kelola Setoran:** memilih jenis sampah dan jumlah, metode **Tabung** (masuk saldo) atau **Tunai**, total dihitung otomatis, dengan persetujuan nasabah
- **Nasabah dan Penarikan Saldo:** saldo dan riwayat nasabah, pengajuan penarikan yang dikonfirmasi pengurus
- **Penjualan Pengepul dan Pengeluaran Operasional:** pencatatan penjualan dan biaya operasional untuk menghitung kas dan laba
- **Stok Sampah:** stok per jenis, bertambah dari setoran dan berkurang saat dijual
- **Jenis Sampah dan Harga:** pengaturan harga dengan riwayat perubahan harga
- **Data Pengguna:** pembuatan akun dan pengaturan peran
- **Laporan:** rekap berdasarkan rentang tanggal, dapat diunduh sebagai CSV (dibuka di Excel), serta cadangan data JSON

## Teknologi
| Kebutuhan | Tools |
|---|---|
| Aplikasi | Python dan Streamlit |
| Pengolahan data | Pandas |
| Visualisasi | Plotly |
| Penyimpanan data | PostgreSQL di Neon (SQLite sebagai cadangan untuk pemakaian lokal) |
| Pemodelan proses | Swimlanes.io |
| Editor kode | Visual Studio Code |
| Version control | Git dan GitHub |
| Deployment | Streamlit Community Cloud |

## Cara Menjalankan di Komputer
1. Pasang Python.
2. Pasang kebutuhan: `pip install -r requirements.txt`
3. Jalankan: `streamlit run app.py`
4. Buka alamat yang muncul di terminal, lalu buat akun Pengurus pertama.

Secara bawaan, aplikasi memakai SQLite lokal (`data/banksampah.db`) saat dijalankan
di komputer. Untuk memakai database Postgres, isi variabel `DATABASE_URL` pada
`.streamlit/secrets.toml` (contohnya ada di `.streamlit/secrets.toml.example`).
Berkas `secrets.toml` tidak boleh diunggah ke GitHub.

## Struktur Repository
- `app.py`: source code aplikasi
- `demo_data.py`: pembangun data simulasi untuk Mode Demo
- `panduan.py`: isi Panduan Penggunaan (per peran dan per halaman)
- `tests/uji_fitur.py`: uji fungsional (fitur lama, Mode Demo, Panduan)
- `tests/uji_notifikasi.py`: uji Sistem Notifikasi dengan beberapa akun sekaligus
- `tests/uji_nomor_nasabah.py`: uji Nomor Nasabah
- `tests/uji_whatsapp_landing.py`: uji Nomor WhatsApp di Profil Saya dan halaman Intro / pilihan jenis akun
- `requirements.txt`: daftar pustaka
- `assets/`: logo aplikasi EcoLedger Darling
- `.streamlit/`: pengaturan tema dan contoh pengaturan rahasia
- `Proposal_EcoLedger_Darling_Kelompok_11.docx`: proposal proyek
- `Slide_Presentasi_Kelompok_11.pptx`: slide presentasi
- `Hasil_Wawancara_Kelompok_11.docx`: hasil wawancara

## Catatan
- Pada versi yang di-deploy, data disimpan di database Postgres (Neon), sehingga
  tidak hilang ketika aplikasi dimulai ulang. Menu Pengaturan menyediakan unduhan
  cadangan data (JSON, tanpa kata sandi).
- Informasi koneksi database disimpan di Secrets Streamlit, bukan di repository.
- Data pada tahap pengujian berupa data contoh agar data pribadi nasabah terlindungi.

## Halaman Intro dan Alur Masuk
Saat alamat aplikasi dibuka, yang tampil lebih dulu adalah **halaman Intro** (landing page) yang memperkenalkan EcoLedger Darling. Halaman ini publik dan tidak menampilkan data pribadi, saldo, transaksi, atau informasi internal.

Alur: **Intro → Masuk ke Aplikasi → Pilih jenis akun (Pengurus / Nasabah / Pengepul) → Login sesuai jenis akun → Dashboard sesuai hak akses**.
- Login memakai sistem autentikasi yang sama seperti sebelumnya; tidak ada pendaftaran bebas (akun dibuat Pengurus).
- Jika jenis akun yang dipilih tidak sesuai dengan akun, login ditolak dengan pesan yang jelas tanpa membuka data akun.
- Setelah **Keluar**, pengguna kembali ke halaman Intro.

## Nomor WhatsApp di Profil Saya
Nasabah dan Pengepul dapat melihat dan mengubah **nomor WhatsApp milik sendiri** di menu **Profil Saya** (**Edit Nomor WhatsApp** → **Simpan** / **Batal**).
- Nomor divalidasi (nomor seluler Indonesia: 08..., 628..., atau +62...; tanpa huruf) dan ditulis ke database sebelum dinyatakan berhasil. Jika penyimpanan gagal, pesan kesalahan tampil dan nomor lama tetap berlaku.
- Nomor disimpan di satu tempat (data akun), sehingga fitur yang memakainya otomatis memakai nomor terbaru, misalnya tombol **Hubungi nasabah via WhatsApp** pada menu Penarikan Saldo (Pengurus).
- Setiap pengguna hanya bisa mengubah nomornya sendiri. Pengurus tetap dapat mengisi nomor pengguna lain di menu Data Pengguna.
- Di Mode Demo, perubahan nomor hanya berlaku di sesi demo.

## Panduan Penggunaan
- Menu **Panduan Penggunaan** tersedia untuk semua peran (juga lewat tombol di Profil Saya / Pengaturan).
- Ikon tanda tanya (**?**) kecil di bagian atas setiap halaman membuka penjelasan khusus halaman yang sedang dibuka.
- Pengepul hanya melihat panduan Pengepul; Nasabah hanya panduan Nasabah; Pengurus melihat ketiganya.

## Notifikasi Aktivitas
Menu **Notifikasi** (tepat di bawah Beranda, dengan ikon lonceng dan angka belum dibaca) tersedia untuk Pengurus, Nasabah, dan Pengepul.
- Badge angka menunjukkan notifikasi yang belum dibaca; notifikasi baru juga memunculkan pemberitahuan singkat di layar. Badge diperiksa otomatis tiap 15 detik.
- Setiap notifikasi memuat ikon, judul, ringkasan, waktu (WIB), tingkat kepentingan (Perlu tindakan / Informasi / Selesai), dan tombol **Buka halaman** menuju halaman terkait.
- Tersedia **Tandai dibaca**, **Tandai Semua Dibaca**, dan riwayat (**Semua riwayat**).
- Notifikasi dibuat otomatis dari aktivitas yang benar-benar berhasil tersimpan, tersimpan permanen di database yang sama, dan hanya terlihat oleh penerimanya.

## Menjalankan Uji
Jalankan dari folder proyek (memakai SQLite sementara, tidak menyentuh data asli):

```
ECOLEDGER_DEBUG=1 python tests/uji_fitur.py
ECOLEDGER_DEBUG=1 python tests/uji_nomor_nasabah.py
ECOLEDGER_DEBUG=1 python tests/uji_notifikasi.py
ECOLEDGER_DEBUG=1 python tests/uji_whatsapp_landing.py
ECOLEDGER_DEBUG=1 HAK_AKSES_PENGURUS=bertingkat python tests/uji_pengembangan.py   # fitur versi 2.0
ECOLEDGER_DEBUG=1 python tests/uji_sama_rata.py       # hak akses sama rata (bawaan)
ECOLEDGER_DEBUG=1 HAK_AKSES_PENGURUS=bertingkat python tests/uji_login_v21.py      # login, pendaftaran, pembersihan, Pemantau (2.1)
```
`ECOLEDGER_DEBUG=1` membuat error halaman ditampilkan ke uji, bukan hanya dicatat. Jangan dipakai di server produksi.


---

# Versi 2.0: Pengembangan Lanjutan (sebagian digantikan oleh 2.1 di bawah)

Rincian keputusan dan risiko ada di `RENCANA_PERUBAHAN.md`. Seluruh fitur 1.x dipertahankan; perubahan hanya menambah atau menata ulang.

## Yang baru
- **Tampilan**: sistem desain tunggal di `tema.py` (hijau tua, hijau sedang, hijau muda, aksen limau; logo tetap). Responsif untuk HP, tablet, laptop.
- **Landing page**: judul "Selamat Datang di EcoLedger Darling", animasi halus (dimatikan otomatis jika perangkat meminta gerakan dikurangi), Tentang, Layanan (Pengurus/Nasabah/Pengepul), **Update Terbaru** (kosong dan rapi bila belum ada), footer, dan **Panduan umum** sebelum login.
- **Menu Pengurus dikelompokkan** (Setoran; Nasabah dan Saldo; Pengepul dan Stok; Keuangan dan Laporan; Akun dan Pengaturan). Semua menu lama tetap ada.
- **Kartu dashboard bisa diklik** (Net Kas, Pembelian, Penjualan, Pengeluaran, Setoran bulan ini, Menunggu persetujuan, Nasabah terdaftar) ke halaman rincian dengan filter periode dan tombol kembali. Data diambil dari database, bukan contoh.
- **Konfirmasi dua langkah** untuk tindakan penting (batalkan setoran/penjualan, penarikan, konfirmasi pembayaran, nonaktifkan akun, dll.).
- **Import Data Nasabah dan saldo awal** (Excel/CSV).
- **Banyak akun Pengurus** dengan tiga level, serta **Riwayat Aktivitas** (siapa melakukan apa).
- **Update & Pengumuman** (Pengurus Utama) untuk mengisi Update Terbaru.
- **Pembersihan data percobaan** yang aman (Pengaturan, Pengurus Utama).
- **Cadangan internal otomatis** (harian, serta sebelum import dan pembersihan), pencatatan error, peringatan bila data belum tersimpan.
- **Halaman Pemantauan** untuk tim pembuat (akun terpisah, hanya baca).

## Memasukkan data Nasabah asli
1. Masuk sebagai Pengurus Utama atau Pengurus Keuangan, buka **Import Data Nasabah**.
2. Unduh template Excel atau CSV. Kolom: `nama`, `email`, `nomor_whatsapp`, `saldo_awal`. Nomor ID (NSB-0001, dst.) dibuat otomatis.
3. Isi data, unggah, lalu periksa **pratinjau**. Baris bermasalah (email salah/ganda, nomor tidak valid, saldo negatif atau bukan angka) ditandai dan tidak diproses.
4. Centang pernyataan sudah memeriksa, lalu **Simpan data ke aplikasi**. Cadangan dibuat otomatis lebih dulu; jika cadangan gagal, import dibatalkan.
5. Opsional: centang pembuatan kata sandi sementara; unduh daftarnya sekali lalu bagikan ke tiap Nasabah secara pribadi. Nasabah diminta mengganti sandi saat pertama masuk.
- Saldo awal dicatat sebagai **saldo pembuka**, bukan setoran: tidak ada jenis sampah, berat, atau tanggal setoran palsu, dan tidak masuk Pembelian, Stok, maupun Net Kas. Saldo Nasabah = saldo awal + setoran Tabung disetujui - penarikan.
- Akun yang sudah terdaftar tidak pernah ditimpa. Nomor ID tidak dipakai ulang.
- Batas: 2 MB dan 2000 baris per berkas.

## Membuat akun Pengurus tambahan
Pengurus Utama membuka **Data Pengguna**, memilih peran Pengurus, mengisi nama, email, kata sandi sementara, dan **level**:
- **Pengurus Utama**: semua menu, termasuk akun Pengurus, Riwayat Aktivitas, Update & Pengumuman, import, pembersihan.
- **Pengurus Operasional**: setoran, data Nasabah dan Pengepul, stok, jenis dan harga sampah.
- **Pengurus Keuangan**: penarikan, penjualan, pengeluaran, laporan, import saldo awal.
Akun Pengurus dari versi lama otomatis menjadi Pengurus Utama. Sistem menolak menonaktifkan atau menurunkan Pengurus Utama yang terakhir. Tidak ada pendaftaran terbuka.

## Mengakses dashboard pemantauan (tim pembuat)
1. Di komputer Anda: `python tools/buat_hash_pemantau.py`, lalu salin baris `PEMANTAU_PASSWORD_HASH` ke Streamlit Secrets (lihat `.streamlit/secrets.toml.example`). Kata sandi tidak ditulis di kode.
2. Atur juga `PEMANTAU_EMAIL` (bawaan safinaznah@gmail.com) dan `PEMANTAU_NAMA` (bawaan Safina Zahra).
3. Di halaman awal klik **Akses tim pemeliharaan**, masuk dengan email dan kata sandi tersebut.
- Akun ini bukan bagian dari daftar akun Pengurus, tidak punya menu operasional, tidak melihat saldo, nama Nasabah, atau kata sandi, dan tidak dapat mengubah transaksi. Masuk/keluarnya dicatat. Percobaan salah dibatasi.
- Bila secrets belum diatur, akses ini menampilkan pesan "belum diaktifkan" dan tidak bisa dimasuki siapa pun.

## Deployment dan pembaruan
- **Penyimpanan**: untuk data nyata gunakan Postgres (`DATABASE_URL` di Secrets, mis. Neon). SQLite lokal hanya aman bila disk server permanen; di Streamlit Community Cloud disk bersifat sementara dan data dapat hilang.
- **Pembaruan**: unggah kode baru ke repository lalu deploy ulang. Struktur data hanya ditambah (kunci baru otomatis dibuat saat start), jadi data lama tetap utuh. Versi 2.0.0 tercatat di Riwayat Pembaruan (Pemantau).
- **Sebelum memperbarui** unduh cadangan JSON di Pengaturan. Cadangan internal juga tersimpan otomatis di database yang sama (tabel `cadangan`). Pemulihan: `python tools/pulihkan_cadangan.py --daftar` lalu `--pulihkan ID` (hentikan aplikasi dulu).
- **Membersihkan data percobaan**: Pengaturan > Pembersihan data percobaan; ketik `BERSIHKAN`. Akun Pengurus, jenis dan harga sampah, pengaturan, dan struktur database tidak dihapus.
- Dependensi baru: `openpyxl` (baca/tulis Excel).

## Batasan yang perlu diketahui
- Seluruh data disimpan sebagai satu snapshot JSON (desain asli). Untuk ratusan Nasabah dan ribuan transaksi masih wajar; bila tumbuh jauh lebih besar, pertimbangkan memindahkannya ke tabel relasional.
- Penarikan dari saldo awal tidak mengurangi Net Kas (Net Kas memang tidak pernah mengurangi penarikan sejak versi awal). Ini sesuai logika lama dan sengaja tidak diubah.
- Level Pengurus Operasional tidak melihat kartu keuangan (Net Kas, Penjualan, Pengeluaran) di Beranda; ini keputusan desain.


---

# Versi 2.1: Login Nama + WhatsApp + PIN, Data Asli, dan Monitoring

Dokumen lengkap: `DOKUMENTASI_LOGIN_V2_1.md` (cara kerja login dan pengelolaan akun), `PERUBAHAN_V2_1.md` (daftar perubahan), `HASIL_PENGUJIAN_V2_1.md`.

## Ringkas
- Pengurus, Nasabah, dan Pengepul masuk dengan **Nama Lengkap + Nomor WhatsApp + PIN (6 angka)**. Email tidak lagi dipakai untuk masuk.
- Nama tidak membedakan huruf besar/kecil dan spasi berlebih. Nama yang hanya mirip tidak pernah cocok.
- Akun dibuat oleh Pengurus (menu Data Pengguna atau Import Data Nasabah). Tidak ada pendaftaran mandiri.
- **Mode Demo dan data contoh sudah dihapus.** Dashboard Pengurus, Nasabah, dan Pengepul tetap ada.
- Tim pembuat memakai akun Pemantau (email + sandi dari Secrets) untuk **Monitoring Aplikasi** dan tampilan baca-saja ketiga dashboard.

## Memperbarui dari versi 2.0 ke 2.1 (urutan yang disarankan)
1. Hentikan aplikasi. Unduh cadangan JSON dari Pengaturan (atau pastikan `DATABASE_URL` Postgres punya cadangan sendiri).
2. Ganti berkas proyek dengan isi ZIP ini.
3. Pastikan ada Pengurus Utama yang bisa masuk: jalankan `python tools/atur_pengurus_utama.py --db data/banksampah.db` (atau dengan `DATABASE_URL`). Alat ini mengisi Nomor WhatsApp dan PIN untuk akun Pengurus lama (atau membuat yang baru) dan membuat cadangan lebih dulu.
4. Uji coba pembersihan (tidak mengubah apa pun): `python tools/bersihkan_data_percobaan.py --db data/banksampah.db --akun semua`
5. Jika sesuai, jalankan sungguhan: tambahkan `--jalankan`. Cadangan JSON ditulis ke folder `cadangan/` dan ke tabel `cadangan` sebelum menghapus.
6. Buka aplikasi, login sebagai Pengurus, lalu daftarkan Nasabah/Pengepul asli (atau Import Data Nasabah dengan saldo awal).
Akun Nasabah/Pengepul lama yang tidak dihapus tidak punya PIN: Pengurus perlu mengatur PIN-nya di Data Pengguna sebelum mereka bisa masuk.

## Hak akses Pengurus
Bawaan sama rata: semua akun Pengurus berhak penuh. Untuk level bertingkat, isi Secrets `HAK_AKSES_PENGURUS = "bertingkat"`.

## Akun Pemantau (setup)
1. Di komputer Anda: `python tools/buat_hash_pemantau.py` lalu salin barisnya ke Secrets.
2. Secrets: `PEMANTAU_EMAIL = "safinaznah@gmail.com"`, `PEMANTAU_NAMA = "Safina Zahra"`, `PEMANTAU_PASSWORD_HASH = "scrypt$..."`.
3. Masuk lewat tombol kecil **Akses tim pemeliharaan** di halaman awal. Sandi tidak ada di source code maupun layar.
