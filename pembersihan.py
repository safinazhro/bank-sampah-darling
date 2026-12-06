"""Logika pembersihan data percobaan, dipakai bersama oleh aplikasi (menu Pengaturan) dan tools/bersihkan_data_percobaan.py.

Murni (tanpa Streamlit/database): menerima kamus data `db` dan mengubahnya di tempat. Pembuatan cadangan SEBELUM memanggil
fungsi ini adalah tanggung jawab pemanggil.

Yang dikosongkan : setoran, penarikan, pengajuan penarikan, penjualan, pengeluaran, notifikasi, saldo awal (pembuka),
                   sisa data contoh bertanda demo, dan (opsional) akun Nasabah/Pengepul, riwayat harga, riwayat aktivitas/login/error.
Yang TIDAK disentuh: struktur data (semua kunci tetap ada), akun Pengurus, jenis sampah dan harga saat ini, pengaturan (nomor WhatsApp
                   pengurus), penghitung ID (seq), pengumuman, riwayat versi. Akun Pemantau tidak ada di data (ada di Secrets).
"""

KATA_PERCOBAAN = ("demo", "contoh", "test", "tes.", "coba", "dummy", "percobaan")
KUNCI_OPERASIONAL = ("dep", "wd", "wr", "sales", "exp", "pembuka")


def diduga_percobaan(u):
    s = (u.get("email", "") + " " + (u.get("surel") or "") + " " + u.get("nama", "")).lower()
    return bool(u.get("demo")) or any(k in s for k in KATA_PERCOBAAN)


def ringkasan(db):
    us = db.get("users", [])
    return dict(setoran=len(db.get("dep", [])), penarikan=len(db.get("wd", [])), pengajuan=len(db.get("wr", [])), penjualan=len(db.get("sales", [])),
                pengeluaran=len(db.get("exp", [])), nasabah=sum(u["peran"] == "Nasabah" for u in us), pengepul=sum(u["peran"] == "Pengepul" for u in us),
                pengurus=sum(u["peran"] == "Pengurus" for u in us), saldo_awal=len(db.get("pembuka", [])), notifikasi=len(db.get("notif", [])),
                harga=len(db.get("hist", [])), aktivitas=len(db.get("audit", [])))


def bersihkan(db, hapus_akun=(), kosongkan_harga=False, kosongkan_log=False, ulang_nomor=True):
    """Ubah `db` di tempat. hapus_akun = kunci akun (kolom 'email') Nasabah/Pengepul yang dihapus; akun Pengurus tidak pernah dihapus."""
    for k in KUNCI_OPERASIONAL:
        db[k] = []
    db["notif"], db["notif_state"] = [], None  # keadaan diamati ulang dari data bersih, tanpa membanjiri notifikasi
    ems = set(hapus_akun)
    db["users"] = [u for u in db["users"] if not (u["email"] in ems and u["peran"] != "Pengurus") and not u.get("demo")]
    if kosongkan_harga:
        db["hist"] = []
    if kosongkan_log:
        db["audit"], db["login_log"], db["error_log"] = [], [], []
    db["demo_loaded"] = False
    if ulang_nomor and not any(u["peran"] == "Nasabah" for u in db["users"]):
        db["nomor_seq"] = 0
    return db
