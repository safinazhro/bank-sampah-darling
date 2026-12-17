# EcoLedger Darling

**Sistem Informasi Bank Sampah** untuk Bank Sampah Darling Berseri. Aplikasi web untuk mencatat penimbangan sampah, saldo tabungan nasabah, penjualan ke pengepul, pengeluaran operasional, dana sedekah, dan laporan keuangan.

Versi saat ini: **2.2.0**. Dibuat dengan Python dan [Streamlit](https://streamlit.io).

---

## Kelengkapan Tugas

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

---

## Fitur utama

### Tiga metode transaksi
Semua orang yang membawa sampah tetap disebut **Nasabah**. Perbedaannya hanya pada metode transaksi saat Pengurus menginput penimbangan.

| Metode | Uang diterima Nasabah | Saldo tabungan | Pencatatan |
|---|---|---|---|
| **Tabungan** | Tidak langsung | Bertambah setelah disetujui | Saldo Nasabah |
| **Tunai** | Ya, langsung | Tidak bertambah | Status Belum dibayar / Sudah dibayar, beserta tanggal |
| **Sedekah** | Tidak | Tidak bertambah | Dana sedekah untuk masjid, status Menunggu penyaluran / Sudah disalurkan |

Dana sedekah dicatat **terpisah** dari kas operasional dan tidak dianggap keuntungan.

### Perhitungan Net Kas
```
Net Kas = Penjualan ke Pengepul
        − Pembelian dari Nasabah (Tabungan + Tunai)
        − Dana Sedekah
        − Pengeluaran Operasional
```
Dana sedekah dikurangkan karena merupakan dana titipan untuk masjid. Penyalurannya tidak mengubah Net Kas. Semua angka dihitung dari database, dan setiap kartu dashboard bisa diklik untuk melihat transaksi yang membentuknya. Filter periode: Hari ini, Minggu ini, Bulan ini, Bulan lalu, Tahun ini, 30 hari terakhir, Semua, atau rentang tanggal.

### Tiga peran
- **Pengurus**: Beranda, Input Setoran, Kelola Setoran, Nasabah, Import Data Nasabah, Penarikan Saldo, Penjualan Pengepul, Stok Sampah, Jenis & Harga Sampah, Pengeluaran Operasional, **Dana Sedekah**, Laporan, Notifikasi, Profil, Panduan, dan pengelolaan akun. Mendukung banyak akun Pengurus dengan hak akses berbeda (Utama, Operasional, Keuangan) dan Riwayat Aktivitas.
- **Nasabah**: saldo, riwayat transaksi (dibedakan Tabungan / Tunai / Sedekah), persetujuan setoran, pengajuan dan status penarikan, notifikasi, profil, dan Nomor ID.
- **Pengepul**: dashboard, stok sampah yang relevan, riwayat dan laporan transaksi miliknya. Tidak melihat harga beli dari Nasabah, saldo kas, atau data sedekah.

### Lainnya
- Nasabah boleh hanya memiliki **nama** (tanpa WhatsApp, PIN, atau saldo awal). Nomor ID dibuat otomatis dan unik.
- Login memakai **Nama Lengkap + Nomor WhatsApp + PIN**. Nama tidak membedakan huruf besar/kecil, nomor WhatsApp dinormalisasi, PIN disimpan sebagai hash, dan ada pembatasan percobaan masuk. Akun dibuat oleh Pengurus, bukan pendaftaran bebas.
- Akun **Pemantau** (khusus pembuat aplikasi): hanya-baca, dengan halaman Monitoring Aplikasi.
- Notifikasi sesuai peran, dengan lencana jumlah yang belum dibaca.
- Tampilan kartu gradasi hijau, responsif (HP, tablet, laptop). Sidebar menutup otomatis setelah menu dipilih dan dibuka lagi dengan tombol hamburger.
- Landing page dan Panduan Penggunaan (bisa dibuka sebelum maupun sesudah login, sesuai peran).
- Cadangan otomatis, pencatatan error, dan peringatan bila data belum tersimpan.

---

## Struktur project

Seluruh kode aplikasi ada di **satu berkas: `app.py`**. Bagian-bagian di dalamnya ditandai `# MODUL: nama` (akun, izin, versi, tema, impor, penjaga, pembersihan, panduan). Gunakan pencarian teks `# MODUL:` untuk berpindah antarbagian.

```
bank-sampah-darling/
├── app.py                 # seluruh aplikasi
├── requirements.txt       # dependensi
├── assets/                # logo dan favicon
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── data/                  # database SQLite lokal (jangan dihapus, jangan diunggah)
├── tools/                 # alat bantu baris perintah (opsional)
└── tests/                 # pengujian otomatis (opsional)
```

Untuk menjalankan aplikasi cukup `app.py`, `requirements.txt`, `assets/`, dan `.streamlit/`.

---

## Menjalankan di komputer

Disarankan Python 3.12 atau 3.13.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Aplikasi terbuka di `http://localhost:8501`. Database SQLite tersimpan di folder `data/`.

### Pengaturan awal
Jika database belum punya Pengurus ber-PIN, aplikasi membuka pengaturan awal untuk membuat akun **Pengurus Utama** (nama, nomor WhatsApp, PIN). Untuk memperbarui akun Pengurus dari versi lama:

```bash
python tools/atur_pengurus_utama.py --db data/banksampah.db
```

---

## Konfigurasi (Secrets)

Salin `.streamlit/secrets.toml.example` menjadi `.streamlit/secrets.toml`. **Jangan pernah mengunggah `secrets.toml` ke GitHub.** Di Streamlit Community Cloud, isi lewat **Settings > Secrets**.

| Nama | Fungsi |
|---|---|
| `setup_kode` | Kode rahasia untuk membuat Pengurus Utama pertama (sangat disarankan) |
| `DATABASE_URL` | Alamat Postgres untuk penyimpanan permanen (mis. Neon). Disarankan untuk penggunaan nyata di hosting |
| `PEMANTAU_EMAIL`, `PEMANTAU_NAMA` | Identitas akun Pemantau |
| `PEMANTAU_PASSWORD_HASH` | Hash kata sandi Pemantau. Buat dengan `python tools/buat_hash_pemantau.py`. Kata sandi tidak ditulis di kode |

> Di hosting gratis, penyimpanan SQLite lokal bisa hilang saat aplikasi di-restart. Untuk data nyata, gunakan `DATABASE_URL` (Postgres).

---

## Alat bantu (`tools/`)

| Perintah | Fungsi |
|---|---|
| `python tools/buat_hash_pemantau.py` | Membuat hash kata sandi akun Pemantau |
| `python tools/atur_pengurus_utama.py` | Membuat/mengatur ulang akun Pengurus Utama |
| `python tools/pulihkan_cadangan.py --daftar` | Melihat cadangan internal (lalu `--pulihkan ID`; hentikan aplikasi dulu) |
| `python tools/bersihkan_data_percobaan.py` | Membersihkan data percobaan (dengan cadangan dan mode uji tanpa mengubah data) |

---

## Pengujian

```bash
python tests/uji_metode_v22.py      # metode Tabungan/Tunai/Sedekah, dana sedekah, Nasabah fleksibel (67 uji)
python tests/uji_fitur.py
python tests/uji_sama_rata.py
python tests/uji_nomor_nasabah.py
python tests/uji_notifikasi.py
python tests/uji_pengembangan.py
python tests/uji_whatsapp_landing.py
HAK_AKSES_PENGURUS=bertingkat python tests/uji_login_v21.py
```



