<p align="center">
  <img src="assets/ecoledger_darling_logo.png" alt="Logo EcoLedger Darling" width="220">
</p>

# EcoLedger Darling

**Aplikasi Pengelolaan Bank Sampah Berbasis Web pada Bank Sampah Darling Berseri**

Proyek mata kuliah **Sains Data Industri**, Program Studi Sains Data,
Institut Teknologi Sains Bandung (ITSB), Semester 3 (Ganjil 2026/2027).
<<<<<<< HEAD
Disusun oleh **Kelompok 11**. Versi aplikasi: **2.4**.
=======
Disusun oleh **Kelompok 11**. 
>>>>>>> 07a713e4f96c0b4493a1574335f0d91f1816928b

## Tautan dan Berkas
| No | Keterangan | Lokasi |
|---|---|---|
| 1 | Link aplikasi (Streamlit), status **deployed** | https://ecoledger-darling-demo.streamlit.app |
| 2 | Repository GitHub (public) | Repository ini |
| 3 | Slide presentasi | [`Slide_Presentasi_Kelompok_11.pptx`](Slide_Presentasi_Kelompok_11.pptx) |
| 4 | Hasil wawancara (Word) | [`Hasil_Wawancara_Kelompok_11.docx`](Hasil_Wawancara_Kelompok_11.docx) |
| 5 | Source code | [`app.py`](app.py) |
| 6 | URL swimlane diagram | https://swimlanes.io/u/FxU2YbX8tN |
| 7 | Logo aplikasi | [`assets/ecoledger_darling_logo.png`](assets/ecoledger_darling_logo.png) |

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
| Pengurus | Menimbang dan menginput setoran, memproses penarikan, mencatat penjualan, pengeluaran, dan penyaluran sedekah, mengelola stok, harga, akun, dan laporan. Semua akun Pengurus berhak penuh (sama rata) |
| Nasabah | Memeriksa saldo dan riwayat, menyetujui setoran, dan mengajukan penarikan |
| Pengepul | Pembeli sampah. Dapat melihat perkiraan stok dan riwayat penjualan miliknya, tanpa melihat harga beli dari nasabah, saldo nasabah, maupun kas internal |
| Pemantau | Akun khusus tim pembuat untuk memantau penggunaan aplikasi (hanya-baca), terpisah dari akun operasional |

## Sistem Login dan Akun
- **Semua akun operasional** (Pengurus, Nasabah, Pengepul) masuk dengan
  **Nama Lengkap + Nomor WhatsApp + PIN (6 angka)**. Email tidak diperlukan.
- **Alur masuk:** Beranda, lalu **Masuk ke Aplikasi**, pilih jenis akun (Pengurus, Nasabah, atau Pengepul),
  isi formulir login, lalu masuk ke dashboard sesuai peran.
- Penulisan nama **tidak membedakan huruf besar dan kecil** serta mengabaikan spasi
  berlebih (`Safina Zahra`, `SAFINA ZAHRA`, dan `safina zahra` dianggap sama).
  Nama yang hanya mirip tidak dapat masuk ke akun orang lain.
- **Pendaftaran dilakukan oleh Pengurus.** Nasabah dan Pengepul tidak mendaftar sendiri.
  ID Nasabah (NSB-0001, NSB-0002, dst.) dibuat otomatis. Nasabah boleh didaftarkan hanya dengan nama
  (tanpa WhatsApp dan PIN) bila belum memerlukan akun masuk.
- **PIN** disimpan dalam bentuk hash (tidak pernah ditampilkan atau disimpan sebagai teks).
  PIN sementara dari Pengurus wajib diganti saat masuk pertama kali. Lupa PIN diatur ulang oleh Pengurus.
- **Pembatasan percobaan masuk:** setelah beberapa kali gagal, login ditahan sementara.
  Pesan gagal selalu sama sehingga tidak membocorkan bagian mana yang salah.
- Akun dapat dinonaktifkan oleh Pengurus. Akun nonaktif tidak dapat masuk, tetapi riwayatnya tetap tersimpan.
- Aplikasi tidak memiliki Akun Demo. Setiap orang masuk dengan akunnya sendiri.

## Fitur
- **Beranda:** ringkasan kas, pembelian dari nasabah, penjualan ke pengepul, pengeluaran operasional, dana sedekah,
  dan analitik setoran. Kartu dapat diklik untuk melihat rincian, dengan filter periode (hari ini, minggu ini, bulan, tahun ini).
  Setiap peran memiliki dashboard sendiri
- **Input dan Kelola Setoran:** memilih jenis sampah dan jumlah, total dihitung otomatis, dengan persetujuan nasabah.
  Tersedia tiga metode:
  - **Tabungan:** nilai masuk ke saldo nasabah setelah disetujui
  - **Tunai:** nilai dibayar langsung (saldo tidak bertambah), dicatat dengan status belum atau sudah dibayar
  - **Sedekah:** nilai sampah disedekahkan untuk masjid
- **Dana Sedekah:** pencatatan dana sedekah dengan status menunggu penyaluran atau sudah disalurkan, beserta riwayat
  penyalurannya. Dana sedekah terpisah dari kas operasional dan dikurangkan dari Net Kas
- **Nasabah dan Penarikan Saldo:** saldo dan riwayat nasabah, pengajuan penarikan yang dikonfirmasi pengurus
- **Saldo awal:** saldo lama nasabah dapat dimasukkan sebagai saldo pembuka (bukan setoran sampah) dan menjadi dasar perhitungan saldo berikutnya
- **Import Data Nasabah:** memasukkan banyak nasabah sekaligus dari template Excel/CSV (nama, nomor WhatsApp, saldo awal)
- **Penjualan Pengepul dan Pengeluaran Operasional:** pencatatan penjualan dan biaya operasional untuk menghitung kas dan laba
- **Stok Sampah:** stok per jenis, bertambah dari setoran dan berkurang saat dijual
- **Jenis Sampah dan Harga:** pengaturan harga dengan riwayat perubahan harga
- **Data Pengguna:** pendaftaran dan pengelolaan akun (tambah, ubah data, atur ulang PIN, aktif/nonaktif)
- **Laporan:** rekap berdasarkan rentang tanggal, termasuk pembayaran tunai, dana sedekah, dan penyaluran sedekah.
  Dapat diunduh sebagai CSV (dibuka di Excel), serta cadangan data JSON
- **Notifikasi, Profil, dan Pengaturan Nomor WhatsApp**
- **Riwayat Aktivitas:** mencatat siapa melakukan apa, atas nama masing-masing Pengurus
- **Panduan Penggunaan** per peran dan per halaman
- **Monitoring Aplikasi** (khusus akun Pemantau): status aplikasi dan penyimpanan, jumlah akun, transaksi dan aktivitas terbaru,
  riwayat login, serta tampilan hanya-baca dashboard Pengurus, Nasabah, dan Pengepul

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
4. Buka alamat yang muncul di terminal. Pada pemakaian pertama (belum ada akun), aplikasi
   menampilkan layar untuk membuat akun **Pengurus Utama** (nama, nomor WhatsApp, dan PIN).
5. Setelah masuk, Pengurus mendaftarkan Pengurus lain, Nasabah, dan Pengepul di menu **Data Pengguna**.

Secara bawaan, aplikasi memakai SQLite lokal (`data/banksampah.db`) saat dijalankan
di komputer. Untuk memakai database Postgres, isi variabel `DATABASE_URL` pada
`.streamlit/secrets.toml` (contohnya ada di `.streamlit/secrets.toml.example`).
Berkas `secrets.toml` tidak boleh diunggah ke GitHub.

## Pengaturan Rahasia (Secrets)
Diisi di Streamlit Cloud (Settings, Secrets) atau `.streamlit/secrets.toml` untuk pemakaian lokal.
Nilai aslinya **tidak boleh** ditulis di repository.

| Nama | Fungsi |
|---|---|
| `DATABASE_URL` | Alamat database Postgres (Neon) |
| `setup_kode` | Kode untuk membuat akun Pengurus Utama pertama. Wajib bila database lama sudah berisi data tetapi belum ada Pengurus ber-PIN |
| `PEMANTAU_EMAIL`, `PEMANTAU_NAMA`, `PEMANTAU_PASSWORD_HASH` | Identitas dan hash kata sandi akun Pemantau. Hash dibuat dengan `python tools/buat_hash_pemantau.py`. Kata sandi tidak ditulis di source code |
| `HAK_AKSES_PENGURUS` | Opsional. Bawaan: semua Pengurus sama rata. Isi `bertingkat` untuk membedakan level Pengurus |

## Alat Bantu (folder `tools/`)
| Berkas | Fungsi |
|---|---|
| `bersihkan_data_percobaan.py` | Membersihkan data percobaan dari baris perintah. Bawaan hanya uji coba, dan cadangan dibuat sebelum menghapus |
| `atur_pengurus_utama.py` | Membuat atau mengatur ulang akun Pengurus Utama (nama, WhatsApp, PIN) langsung di database |
| `buat_hash_pemantau.py` | Membuat hash kata sandi akun Pemantau |
| `pulihkan_cadangan.py` | Memulihkan data dari cadangan |

Pembersihan data percobaan juga tersedia di aplikasi: menu **Pengaturan**, bagian
**Pembersihan data percobaan**. Pembersihan tidak menghapus akun Pengurus, jenis dan harga sampah,
maupun pengaturan.

## Struktur Repository
- `app.py`: source code aplikasi (seluruh kode aplikasi ada di satu berkas)
- `requirements.txt`: daftar pustaka
- `assets/`: logo aplikasi EcoLedger Darling
- `.streamlit/`: pengaturan tema dan contoh pengaturan rahasia
- `tools/`: alat bantu baris perintah
- `tests/`: pengujian otomatis
- `Slide_Presentasi_Kelompok_11.pptx`: slide presentasi
- `Hasil_Wawancara_Kelompok_11.docx`: hasil wawancara

## Menjalankan Pengujian
Dijalankan dari folder proyek (memakai SQLite sementara, tidak menyentuh data asli):

```
ECOLEDGER_DEBUG=1 python tests/uji_v23.py
ECOLEDGER_DEBUG=1 python tests/uji_login_v21.py
```

Berkas `tests/uji_*.py` lainnya menguji fitur lain. `ECOLEDGER_DEBUG=1` membuat error halaman
ditampilkan ke pengujian. Jangan dipakai di server produksi.

## Catatan
- Pada versi yang di-deploy, data disimpan di database Postgres (Neon), sehingga
  tidak hilang ketika aplikasi dimulai ulang. Menu Pengaturan menyediakan unduhan
  cadangan data (JSON, tanpa PIN atau kata sandi).
- Informasi koneksi database dan kata sandi Pemantau disimpan di Secrets Streamlit, bukan di repository.
- Data percobaan dibersihkan sebelum aplikasi dipakai. Data asli Bank Sampah Darling Berseri dimasukkan
  oleh Pengurus melalui aplikasi (Data Pengguna atau Import Data Nasabah) agar data pribadi nasabah terlindungi.
- Akun Pemantau hanya dapat melihat. Tampilan Pengurus, Nasabah, dan Pengepul di akun itu memakai
  salinan data, sehingga pemantauan tidak mengubah transaksi, saldo, maupun data pengguna.
<<<<<<< HEAD

## Akun Pemantau (tim pembuat) dan cara mengaktifkannya
Akun Pemantau **hanya-baca** dan terpisah dari akun Pengurus. Ia tidak memakai tabel akun, melainkan Secrets, dan hanya menerima **hash** kata sandi
(kata sandi teks biasa tidak diterima). Tidak ada kata sandi atau hash di source code.

1. Di komputer Anda: `python tools/buat_hash_pemantau.py`. Isi email, nama, dan kata sandi (minimal 10 karakter). Skrip mencetak tiga baris:
   ```toml
   PEMANTAU_EMAIL = "safinaznah@gmail.com"
   PEMANTAU_NAMA = "Safina Zahra"
   PEMANTAU_PASSWORD_HASH = "scrypt$....$...."
   ```
2. **Streamlit Community Cloud:** *Manage app* -> *Settings* -> *Secrets*. Tempel ketiga baris di **paling atas** (sebelum judul bagian `[...]` apa pun), simpan, lalu **Reboot app**.
3. **Lokal:** simpan ketiga baris di `.streamlit/secrets.toml` (berkas ini tidak boleh diunggah ke GitHub), lalu `streamlit run app.py`.
4. Buka Beranda -> **Akses tim pemeliharaan** (bagian bawah halaman awal). Bila konfigurasi belum terbaca, halaman itu menampilkan status tiap kunci
   (terbaca / belum) tanpa menampilkan nilainya.

Keamanan: pembatasan 5 percobaan gagal (jeda 5 menit), pesan kesalahan selalu sama, dan setiap pembukaan tampilan dicatat. Selama sesi Pemantau melihat
tampilan Pengurus/Nasabah/Pengepul, aplikasi memakai **salinan** data, tombol aksi dinonaktifkan, dan penyimpanan ke database serta pembuatan cadangan
**ditolak di lapisan backend**. Pemantau tidak memakai PIN pengguna mana pun.

## Navigasi (v2.4)
- Setiap berpindah halaman (menu samping, tombol di dalam halaman, atau ganti akun pada tampilan Pemantau), halaman baru dimulai dari posisi paling atas.
- Sidebar menutup otomatis setelah menu dipilih **hanya** pada layar HP/tablet (lebar 1024 px ke bawah); di laptop/desktop tetap terbuka.
- Mekanismenya skrip kecil di `tema.JS_SIDEBAR` yang membaca penanda halaman dari Python. Jangan menulis karakter `<` di skrip itu: sanitizer HTML Streamlit
  membuang seluruh skrip bila isinya mirip tag. Jangan juga menulis ekspresi berdiri sendiri di `app.py` (fitur "magic" Streamlit menampilkannya di layar).

## Pengujian
`python tests/uji_<nama>.py` untuk tiap berkas di `tests/` (memakai SQLite sementara). Berkas baru: `tests/uji_v24.py`.

=======
>>>>>>> 07a713e4f96c0b4493a1574335f0d91f1816928b
