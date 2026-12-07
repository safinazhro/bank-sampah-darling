"""Hak akses Pengurus EcoLedger Darling.

Murni data dan fungsi kecil (tanpa Streamlit), supaya mudah diuji.

Prinsip:
  - Akun Pengurus lama (belum punya kolom "level") otomatis menjadi Pengurus Utama, jadi tidak ada
    fitur yang tiba-tiba terkunci setelah pembaruan.
  - Level hanya mengatur MENU/halaman mana yang terbuka. Aturan bisnis (saldo, persetujuan, dll.) tidak berubah.
  - Pembatasan dicek di server pada setiap proses halaman (menu yang tidak diizinkan tidak pernah dijalankan),
    bukan hanya disembunyikan di tampilan.
"""

import os

# Mode hak akses Pengurus. BAWAAN: sama rata (semua akun Pengurus berhak penuh, sesuai kesepakatan dengan pengurus bank sampah).
# Untuk membedakan hak akses per level, isi Secrets/environment HAK_AKSES_PENGURUS = "bertingkat". Level yang sudah tersimpan
# di akun tidak dihapus, jadi bisa kembali ke "bertingkat" kapan saja tanpa kehilangan pengaturan.
SAMA_RATA = os.environ.get("HAK_AKSES_PENGURUS", "sama_rata").strip().lower() != "bertingkat"

UTAMA = "Pengurus Utama"
OPERASIONAL = "Pengurus Operasional"
KEUANGAN = "Pengurus Keuangan"
LEVEL = (UTAMA, OPERASIONAL, KEUANGAN)
LEVEL_BAWAAN = UTAMA  # untuk akun Pengurus lama yang belum punya level

KETERANGAN = {
    UTAMA: "Semua menu, termasuk pengelolaan akun Pengurus, pembaruan informasi, import data, dan pembersihan data.",
    OPERASIONAL: "Setoran, data nasabah dan pengepul (tanpa akun Pengurus), stok, serta jenis dan harga sampah.",
    KEUANGAN: "Saldo dan penarikan, penjualan ke pengepul, pengeluaran, import saldo awal, dan laporan keuangan.",
}

SEMUA = set(LEVEL)
_U, _O, _K = {UTAMA}, {UTAMA, OPERASIONAL}, {UTAMA, KEUANGAN}

# menu -> level yang boleh membukanya
HALAMAN = {
    "Beranda": SEMUA, "Notifikasi": SEMUA, "Panduan Penggunaan": SEMUA, "Nasabah": SEMUA, "Stok Sampah": SEMUA, "Pengaturan": SEMUA,
    "Input Setoran": _O, "Kelola Setoran": _O, "Jenis Sampah & Harga": _O, "Data Pengguna": _O,
    "Penarikan Saldo": _K, "Penjualan Pengepul": _K, "Pengeluaran Operasional": _K, "Laporan": _K, "Import Data Nasabah": _K,
    "Riwayat Aktivitas": _U, "Update & Pengumuman": _U,
}

# kartu keuangan di Beranda (angka kas) hanya untuk level ini
LIHAT_KEUANGAN = _K
# mengelola akun Pengurus (tambah, ubah level, aktif/nonaktif)
KELOLA_PENGURUS = _U
# mengatur nomor WhatsApp pengurus, cadangan data, pembersihan data percobaan
KELOLA_SISTEM = _U


def level_pengurus(u):
    """Level akun Pengurus. Nilai kosong atau tidak dikenal dianggap Pengurus Utama (akun lama)."""
    if not u or u.get("peran") != "Pengurus":
        return None
    if SAMA_RATA:
        return UTAMA  # mode sama rata: semua Pengurus setara
    lv = u.get("level")
    return lv if lv in LEVEL else LEVEL_BAWAAN


def boleh_halaman(u, halaman):
    lv = level_pengurus(u)
    return lv is not None and lv in HALAMAN.get(halaman, set())


def boleh_keuangan(u): return level_pengurus(u) in LIHAT_KEUANGAN
def boleh_kelola_pengurus(u): return level_pengurus(u) in KELOLA_PENGURUS
def boleh_sistem(u): return level_pengurus(u) in KELOLA_SISTEM


def menu_untuk(u, semua_menu):
    """Saring kamus menu Pengurus sesuai level akun. Urutan asli dipertahankan."""
    return {k: v for k, v in semua_menu.items() if boleh_halaman(u, k)}


def utama_aktif(users, kecuali=None):
    """Akun Pengurus Utama yang masih aktif (opsional: tanpa akun dengan email `kecuali`)."""
    return [x for x in users if x.get("peran") == "Pengurus" and x.get("aktif") and level_pengurus(x) == UTAMA and x["email"] != kecuali]
