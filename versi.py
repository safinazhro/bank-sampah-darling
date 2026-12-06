"""Nomor versi dan riwayat pembaruan EcoLedger Darling.

Daftar ini ditulis oleh tim pembuat dan hanya memuat perubahan yang benar-benar ada di kode.
Dipakai oleh halaman Pemantauan. Tambahkan entri baru di paling atas setiap kali aplikasi diperbarui
dan naikkan VERSI.
"""

VERSI = "2.1.0"

RIWAYAT = [
    ("2.1.0", "2026-12-06", "Sistem login baru dan persiapan data asli",
     ["Semua akun (Pengurus, Nasabah, Pengepul) masuk dengan Nama Lengkap + Nomor WhatsApp + PIN; email tidak lagi diperlukan.",
      "Nama login tidak membedakan huruf besar/kecil dan spasi berlebih; nama asli di profil tidak berubah.",
      "Pendaftaran Nasabah dan Pengepul hanya oleh Pengurus; PIN disimpan sebagai hash, ada pembatasan percobaan masuk.",
      "Mode Demo dan data contoh dihapus; dashboard Pengurus, Nasabah, dan Pengepul tetap ada.",
      "Halaman Monitoring Aplikasi untuk tim pembuat, dengan tampilan baca-saja Pengurus, Nasabah, dan Pengepul.",
      "Alat pembersihan data percobaan dari baris perintah (dengan cadangan dan uji coba tanpa mengubah data)."]),
    ("2.0.0", "2026-12-05", "Pengembangan lanjutan",
     ["Tampilan baru yang lebih rapi dan konsisten; landing page beranimasi dengan bagian Update Terbaru.",
      "Menu Pengurus dikelompokkan; kartu dashboard dapat diklik untuk melihat rincian dengan filter periode.",
      "Panduan Penggunaan tersedia sebelum dan sesudah login.",
      "Import data Nasabah dan saldo awal dari Excel/CSV; saldo awal dicatat sebagai saldo pembuka (bukan setoran).",
      "Banyak akun Pengurus dengan tiga level hak akses dan Riwayat Aktivitas.",
      "Alat pembersihan data percobaan dengan cadangan otomatis.",
      "Halaman Pemantauan untuk tim pembuat (akun terpisah, hanya baca).",
      "Cadangan harian otomatis, pencatatan error, dan peringatan jika data belum tersimpan."]),
    ("1.x", "2026-11", "Versi sebelumnya",
     ["Nomor Nasabah otomatis, Mode Demo, Panduan Penggunaan, Notifikasi, Nomor WhatsApp, Landing page awal."]),
]
