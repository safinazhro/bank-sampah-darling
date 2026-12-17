"""Membersihkan data percobaan EcoLedger Darling dari baris perintah, dengan cadangan lebih dulu.

Bawaan: UJI COBA (tidak mengubah apa pun, hanya menampilkan apa yang AKAN dihapus). Tambahkan --jalankan untuk benar-benar menghapus.

  SQLite  : python tools/bersihkan_data_percobaan.py --db data/banksampah.db
  Postgres: DATABASE_URL=postgresql://... python tools/bersihkan_data_percobaan.py

Pilihan:
  --akun {pertahankan,semua,percobaan}   Nasabah/Pengepul: dipertahankan (bawaan), dihapus semua, atau hanya yang tampak akun percobaan
  --kosongkan-harga                      kosongkan juga riwayat perubahan harga
  --kosongkan-log                        kosongkan riwayat aktivitas, login, dan error
  --jalankan                             lakukan penghapusan (tanpa ini hanya uji coba)
  --ya                                   lewati pertanyaan konfirmasi (untuk skrip)

Sebelum menghapus: (1) salinan JSON ditulis ke folder cadangan/ (di komputer ini), (2) salinan disimpan di tabel `cadangan`.
Jika salah satu gagal, TIDAK ada yang dihapus. Dapat dipulihkan dengan tools/pulihkan_cadangan.py.
Tidak pernah menghapus: struktur tabel/kunci data, akun Pengurus, jenis sampah dan harga, pengaturan, penghitung ID. Hentikan aplikasi dulu.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from _modul import pembersihan
from _basis_data import Basis, wib

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=os.environ.get("BANKSAMPAH_DB", os.path.join("data", "banksampah.db")))
ap.add_argument("--akun", choices=("pertahankan", "semua", "percobaan"), default="pertahankan")
ap.add_argument("--kosongkan-harga", action="store_true")
ap.add_argument("--kosongkan-log", action="store_true")
ap.add_argument("--jalankan", action="store_true")
ap.add_argument("--ya", action="store_true")
ap.add_argument("--folder-cadangan", default=os.path.join(ROOT, "cadangan"))
a = ap.parse_args()

basis = Basis(a.db)
db, mentah = basis.baca()
if db is None:
    raise SystemExit("Database belum berisi data aplikasi (tabel snapshot kosong). Tidak ada yang dibersihkan.")
akun = [u for u in db["users"] if u["peran"] in ("Nasabah", "Pengepul")]
hapus = [] if a.akun == "pertahankan" else [u["email"] for u in akun] if a.akun == "semua" else [u["email"] for u in akun if pembersihan.diduga_percobaan(u)]
r = pembersihan.ringkasan(db)
print(f"Basis data: {'Postgres (DATABASE_URL)' if basis.url else a.db}")
print(f"Setoran {r['setoran']} · penarikan {r['penarikan']} · pengajuan {r['pengajuan']} · penjualan {r['penjualan']} · pengeluaran {r['pengeluaran']} · saldo awal {r['saldo_awal']} · notifikasi {r['notifikasi']}")
print(f"Nasabah {r['nasabah']} · Pengepul {r['pengepul']} · Pengurus {r['pengurus']} (Pengurus selalu dipertahankan)")
print(f"Akun yang akan dihapus: {len(hapus)}" + ("".join(f"\n   - {u['nama']} ({u['peran']})" for u in akun if u['email'] in hapus) if hapus else ""))
if not a.jalankan:
    print("\nUJI COBA: tidak ada yang diubah. Tambahkan --jalankan untuk benar-benar membersihkan.")
    raise SystemExit(0)
if not a.ya and input("\nKetik BERSIHKAN untuk melanjutkan: ").strip() != "BERSIHKAN":
    raise SystemExit("Dibatalkan. Tidak ada yang diubah.")

os.makedirs(a.folder_cadangan, exist_ok=True)
berkas = os.path.join(a.folder_cadangan, f"sebelum_bersih_{wib().replace(' ', '_').replace(':', '')}.json")
try:
    with open(berkas, "w", encoding="utf-8") as f:
        f.write(mentah)
    idc = basis.cadangan("sebelum-pembersihan", mentah)
except Exception as e:
    raise SystemExit(f"Cadangan gagal ({type(e).__name__}: {e}). TIDAK ADA data yang dihapus.")
print(f"Cadangan dibuat: {berkas} dan tabel cadangan #{idc}")

pembersihan.bersihkan(db, hapus, a.kosongkan_harga, a.kosongkan_log)
db["audit_seq"] = db.get("audit_seq", 0) + 1
db["audit"].append(dict(id=db["audit_seq"], waktu=wib(), email="", nama="Alat baris perintah", level="Sistem", aksi="Bersihkan data percobaan",
                        rinci=f"cadangan #{idc}; dihapus: {r['setoran']} setoran, {r['penarikan']} penarikan, {r['penjualan']} penjualan, {r['pengeluaran']} pengeluaran, {len(hapus)} akun"))
basis.simpan(db)
sesudah = pembersihan.ringkasan(db)
print(f"Selesai. Setoran {sesudah['setoran']} · penjualan {sesudah['penjualan']} · pengeluaran {sesudah['pengeluaran']} · Nasabah {sesudah['nasabah']} · Pengepul {sesudah['pengepul']} · Pengurus {sesudah['pengurus']}")
print("Jalankan ulang aplikasi. Dashboard akan menampilkan Rp0 sampai ada data asli.")
