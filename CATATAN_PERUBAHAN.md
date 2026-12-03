# Catatan Perubahan: Akun Demo dan Panduan Penggunaan

Prinsip: **tambah saja, jangan ganti.** Dari 1.593 baris `app.py` asli, hanya **2 baris lama** yang diubah
(lihat bagian A); selebihnya penambahan.

## A. Berkas
| Berkas | Status | Isi |
|---|---|---|
| `demo_data.py` | baru | Pembangun data simulasi Mode Demo (nama/angka fiktif, hanya di memori) |
| `panduan.py` | baru | Isi Panduan Penggunaan per peran dan per halaman + penyaji |
| `tests/uji_fitur.py` | baru | 68 uji fungsional |
| `CATATAN_PERUBAHAN.md` | baru | Dokumen ini |
| `README.md` | ditambah | Bagian Mode Demo, Panduan, uji, dan daftar berkas |
| `app.py` | diubah | 2 baris lama diubah + blok tambahan (lihat di bawah) |

Dua baris lama di `app.py` yang diubah:
1. `simpan_jika_berubah()`: `json.dumps(D, ...)` menjadi `json.dumps(ST["db"], ...)`. Hasilnya identik pada pemakaian biasa; pada Mode Demo memastikan yang disimpan hanya data produksi.
2. Pemanggilan `login_page()` menjadi `login_page_demo()` (membungkus halaman login lama, yang tidak diubah, dan menambah kotak "Masuk sebagai Demo").

Penambahan di `app.py` (tidak menghapus apa pun): satu blok "PENAMBAHAN: Mode Demo dan Panduan Penggunaan"
sebelum `def masuk()`, penentuan `MODE_DEMO` sebelum `CU = masuk()`, pendaftaran menu Panduan Penggunaan,
penanda di sidebar, dan pemanggilan `bar_atas()` serta `jalan_pintas_panduan()` di router.
Tidak ada perubahan pada struktur database, login, hak akses, desain, atau konfigurasi deployment.

## B. Cara kerja keamanan Mode Demo (sisi server)
- Sesi demo memegang salinan data sendiri (`S["demo_db"]`) yang **menggantikan variabel `D`** untuk sesi itu. Seluruh kode lama otomatis bekerja pada data simulasi.
- `simpan_jika_berubah()` hanya menulis `ST["db"]` (produksi), sehingga data demo tidak pernah masuk database.
- Mode Demo hanya aktif jika penanda, token, data demo, dan akun demo semuanya cocok. Memalsukan sebagian saja ditolak (diuji F1 sampai F3).
- Akun demo tidak punya kata sandi dan tidak ada di data produksi; login biasa tidak bisa memakainya.
- Halaman Pengaturan dan Profil Saya memakai versi aman di demo (tanpa cadangan, kata sandi, data contoh, atau info database).

## C. Cara memakai
**Akun Demo:** di halaman login, klik **Masuk sebagai Demo**. Ganti tampilan lewat *Lihat tampilan sebagai*. Klik *Atur ulang data demo* untuk mengulang. Klik **Keluar** untuk meninggalkan demo.
**Panduan:** menu **Panduan Penggunaan**, atau tombol **Panduan Halaman Ini** di atas setiap halaman. Tab *Mode Demo* menjelaskan 9 langkah mencoba demo.

## D. Hasil pengujian otomatis (AppTest, 68 uji, semua lulus)
- Fitur lama: setup Pengurus pertama, buat akun, input setoran, login Pengurus/Nasabah/Pengepul, ganti sandi wajib, penolakan jenis akun salah dan sandi salah.
- Mode Demo: masuk tanpa login, tiga tampilan peran, seluruh menu ketiga peran terbuka tanpa error, simulasi setoran, persetujuan, penarikan (diajukan Nasabah, diproses Pengurus), penjualan, atur ulang, keluar.
- Isolasi: snapshot database produksi **identik** sebelum dan sesudah seluruh aktivitas demo.
- Panduan: kunci panduan cocok dengan seluruh menu tiap peran; tombol Panduan Halaman Ini bekerja di semua halaman; panduan Pengepul tidak memuat harga beli, saldo, kas, atau laba.
- Server `streamlit run` nyata: start sehat (HTTP 200, tanpa error).

## E. Keterbatasan yang perlu Anda ketahui
- **Tampilan visual dan responsif belum diuji di browser/perangkat nyata** (tidak tersedia di lingkungan pengerjaan). Elemen baru memakai pola CSS responsif yang sama dengan yang sudah ada (kolom menumpuk di HP, tombol berukuran sentuh). Mohon cek sekali di HP, tablet, dan laptop setelah deploy.
- Beberapa permintaan tidak sesuai fitur yang ada, sehingga panduan mengikuti kenyataan aplikasi: Pengepul **tidak** mencatat penjualan sendiri (dicatat Pengurus; Pengepul hanya melihat Riwayat Penjualan); Pengepul tidak punya menu laporan terpisah; Nasabah hanya bisa mengganti kata sandi di profil; belum ada fitur cetak (hanya unduh CSV); catatan pengeluaran tidak bisa diedit.
- Perilaku lama yang saya temukan dan **tidak saya ubah**: penjualan ke pengepul menandai seluruh stok terjual walau Berat diisi sebagian (sudah dijelaskan di panduan).
- Berkas `Hasil_Wawancara_Kelompok_11.docx` yang disebut di README tidak ada di ZIP yang diunggah.

## F. Deployment ulang
Tidak ada dependensi baru (`requirements.txt` tidak berubah). Cukup commit dan push `app.py`, `demo_data.py`, `panduan.py`, `README.md`, `CATATAN_PERUBAHAN.md`, dan `tests/` ke GitHub; Streamlit Community Cloud akan men-deploy ulang otomatis. **Pastikan `demo_data.py` dan `panduan.py` ikut ter-commit**, karena `app.py` mengimpornya. Data produksi di Neon tidak terpengaruh.


---

# TAHAP 2: Sistem Notifikasi Aktivitas

Prinsip tetap **tambah saja**. Pada tahap ini **hanya 1 baris kode lama** yang berubah: label menu di sidebar mendapat `+ badge_notif(k)` di ujung ekspresi (logika lama tidak diubah). Total sejak awal: 3 dari 1.593 baris lama.

## A. Berkas
| Berkas | Status | Isi |
|---|---|---|
| `app.py` | ditambah | Blok "PENAMBAHAN: Sistem Notifikasi Aktivitas", menu Notifikasi, lonceng di bar atas, 3 titik panggil (awal proses, akhir proses, label menu) |
| `demo_data.py` | ditambah | 6 contoh notifikasi awal untuk Mode Demo (angka dihitung dari data demo) |
| `panduan.py` | ditambah | Panduan halaman Notifikasi untuk 3 peran, langkah Mulai Cepat, dan langkah ke-9 Mode Demo |
| `tests/uji_notifikasi.py` | baru | 70 uji notifikasi dengan 6 akun nyata sekaligus |
| `tests/uji_fitur.py` | disesuaikan | Daftar menu yang diharapkan kini memuat Notifikasi |

## B. Cara kerja
Aktivitas di kode lama terjadi di banyak tempat (langsung di halaman, lewat tombol callback, ada yang diikuti `st.rerun()`). Daripada menyisipkan pemanggilan notifikasi di tiap tempat, saya menambah **pengamat perubahan** (`amati_aktivitas`):
1. Tiap pemanggilan, pengamat membuat "potret" keadaan data: status+versi tiap setoran, status+jadwal tiap pengajuan penarikan, status tiap penjualan, daftar penarikan, saldo tiap nasabah, dan stok.
2. Potret dibandingkan dengan potret sebelumnya (`D["notif_state"]`, ikut tersimpan di database). **Selisihnya** menjadi notifikasi.
3. Pengamat dijalankan di **awal** (menangkap perubahan dari tombol callback dan proses yang berakhir dengan `st.rerun()`) dan di **akhir** setiap proses skrip (menangkap perubahan tanpa rerun, mis. Proses penarikan langsung).
Akibatnya: notifikasi hanya ada jika proses benar-benar tersimpan (proses gagal tidak mengubah data, jadi tidak ada notifikasi), satu kejadian tidak bisa dinotifikasi dua kali, dan kode transaksi lama tidak disentuh.
Saat pertama kali fitur dipasang pada data yang sudah ada, pengamat hanya mencatat keadaan awal **tanpa** membuat notifikasi (data lama tidak dibanjiri).

**Penyimpanan:** `D["notif"]`, `D["notif_state"]`, `D["notif_seq"]` di snapshot yang sama (Postgres/SQLite). Hanya menambah kunci baru; tabel, kolom, dan data lama tidak berubah. Nomor transaksi (`seq`) tidak terpengaruh. Riwayat dibatasi 300 per akun.
**Badge & toast:** badge dihitung tiap proses; sebuah fragmen memeriksa jumlah belum dibaca tiap 15 detik dan memuat ulang bila berubah (mis. akibat aktivitas pengguna lain). Notifikasi baru memunculkan toast satu kali.
**Privasi:** setiap notifikasi punya penerima (`to`); semua tampilan dan tombol (baca/tandai) memfilter berdasarkan akun yang sedang masuk.

## C. Notifikasi per peran
**Pengurus** (tiap akun Pengurus aktif menerima salinannya sendiri)
- Pengajuan penarikan saldo dari nasabah (Perlu tindakan, menuju Penarikan Saldo)
- Setoran disetujui nasabah (Selesai, menuju Kelola Setoran)
- Penjualan ke pengepul tercatat / dibatalkan (menuju Penjualan Pengepul)
- Setoran yang diinput Pengurus sendiri **tidak** menimbulkan notifikasi untuknya.

**Nasabah** (hanya miliknya sendiri)
- Setoran baru perlu diperiksa (Perlu tindakan, menuju Persetujuan Setoran); setoran dicatat dan disetujui di lokasi; setoran diubah (perlu periksa ulang); setoran dibatalkan
- Saldo diperbarui (bertambah/berkurang, dari sebab apa pun)
- Pengajuan penarikan terkirim, disetujui, siap diambil (memuat jadwal), selesai, atau ditolak (memuat alasan); penarikan langsung dicatat

**Pengepul**
- Penjualan tercatat / dibatalkan atas namanya (Pengepul lain tidak menerima)
- Stok sampah berubah (jenis dan jumlah saja; tanpa harga, nama nasabah, saldo, atau kas)

## D. Hasil pengujian (otomatis, semua lulus)
- `uji_notifikasi.py`: **70 uji** dengan 2 Pengurus, 2 Nasabah, 2 Pengepul pada satu database. Mencakup seluruh butir bagian J permintaan: notifikasi pengajuan penarikan ke semua Pengurus; setoran ke Nasabah; semua perubahan status setoran dan penarikan (disetujui, jadwal, selesai, ditolak, langsung); notifikasi Pengepul; badge naik dan turun; Tandai Semua Dibaca; tetap tersimpan setelah refresh; tidak tertukar antar pengguna (kartu yang tampil sama persis dengan milik sendiri); tanpa duplikat (muat ulang berulang tidak menambah); klik notifikasi menuju halaman benar (Persetujuan Setoran, Penarikan Saldo, Riwayat Penjualan); proses gagal tidak membuat notifikasi; waktu WIB; urutan terbaru di atas; data lama tidak dibanjiri; pembatasan 300/akun; Mode Demo (notifikasi simulasi, isolasi dari database produksi).
- Kinerja: satu proses skrip penuh dengan 3.000 setoran = 0,26 detik.
- `uji_fitur.py`: **68 uji** (fitur lama + Mode Demo + Panduan) tetap lulus.
- Server `streamlit run` nyata: start sehat, log tanpa error.

## E. Keterbatasan yang perlu Anda ketahui
- **Tampilan visual dan responsif (HP/tablet/laptop) belum diuji di browser nyata.** Panel notifikasi memakai komponen Streamlit biasa (kartu, kolom, tombol) dengan pola CSS responsif yang sama dengan aplikasi; lonceng juga ada di bar atas agar terlihat saat sidebar tertutup di HP. Mohon cek sekali setelah deploy.
- **Penyegaran badge otomatis tiap 15 detik** (fragmen berjangka) tidak bisa disimulasikan oleh alat uji; yang diuji adalah perilaku tiap proses skrip. Penyegaran per 15 detik memakai mekanisme yang sama dengan notifikasi pengajuan penarikan yang sudah ada di Beranda Pengurus. Ini bukan push real-time: pengguna yang tidak membuka aplikasi baru melihat notifikasi saat aplikasi dibuka.
- Aplikasi **belum punya fitur Nasabah menolak setoran** (hanya Setujui), jadi hanya persetujuan yang diberitahukan ke Pengurus.
- Waktu notifikasi adalah saat aplikasi mendeteksi perubahan (dalam interaksi yang sama, jadi praktis sama). Notifikasi tidak mencatat Pengurus mana yang melakukan.
- Notifikasi stok dikirim ke semua Pengepul tiap stok berubah (tiap setoran disetujui). Jika terasa terlalu sering, ini mudah dipersempit di versi berikutnya.
- Pengurus yang mencatat penjualan juga menerima konfirmasi "Penjualan ke pengepul tercatat" (sesuai permintaan C4).
- Data sebelum fitur ini dipasang tidak dibuatkan notifikasi mundur.

## F. Deployment ulang
Tidak ada dependensi baru. Commit dan push `app.py`, `demo_data.py`, `panduan.py`, `README.md`, `CATATAN_PERUBAHAN.md`, dan `tests/`. Setelah deploy, pada proses pertama aplikasi mencatat keadaan awal (tanpa notifikasi), dan notifikasi mulai muncul dari aktivitas berikutnya. Tidak ada migrasi database: kunci baru ditambahkan otomatis ke snapshot yang sudah ada. Data di Neon tidak terpengaruh.
