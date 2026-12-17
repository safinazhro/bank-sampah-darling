"""Membuat atau mengatur ulang akun Pengurus Utama (Nama + Nomor WhatsApp + PIN) langsung di database.

Dipakai terutama saat memperbarui dari versi lama (login email) yang akun Pengurusnya belum punya Nomor WhatsApp dan PIN.

  SQLite  : python tools/atur_pengurus_utama.py --db data/banksampah.db
  Postgres: DATABASE_URL=postgresql://... python tools/atur_pengurus_utama.py

Jika sudah ada Pengurus dengan nama dan nomor yang sama, hanya WhatsApp/PIN-nya yang diatur. Jika belum, dibuat akun Pengurus Utama baru.
PIN diminta lewat prompt tersembunyi (tidak tampil di layar dan tidak disimpan di riwayat perintah). Hentikan aplikasi dulu.
"""
import argparse
import getpass
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from _modul import akun, izin
from _basis_data import Basis, wib

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=os.environ.get("BANKSAMPAH_DB", os.path.join("data", "banksampah.db")))
ap.add_argument("--stdin", action="store_true", help="baca nama, nomor, PIN dari 3 baris masukan standar (untuk skrip/uji; PIN akan terlihat oleh proses pemanggil)")
a = ap.parse_args()
basis = Basis(a.db)
db, mentah = basis.baca()
if db is None:
    raise SystemExit("Database belum berisi data aplikasi. Buka aplikasi sekali: akun Pengurus pertama dibuat lewat layar pengaturan awal.")
baris = sys.stdin.read().splitlines() if a.stdin else None
nama = akun.rapikan_nama(baris[0] if a.stdin else input("Nama lengkap Pengurus: "))
wa, salah = akun.validasi_wa(baris[1] if a.stdin else input("Nomor WhatsApp: "))
if not nama or salah:
    raise SystemExit(salah or "Nama wajib diisi.")
pin = baris[2] if a.stdin else getpass.getpass("PIN baru (6 angka): ")
ok, salah = akun.validasi_pin(pin)
if not ok:
    raise SystemExit(salah)
if not a.stdin and pin != getpass.getpass("Ulangi PIN: "):
    raise SystemExit("Kedua isian PIN tidak sama.")
cad = basis.cadangan("sebelum-atur-pengurus", mentah)
ada = akun.cocok(db["users"], "Pengurus", nama, wa)
if not ada:  # cocokkan akun lama: nama sama (tanpa membedakan huruf) yang belum punya nomor
    ada = [u for u in db["users"] if u["peran"] == "Pengurus" and akun.norm_nama(u["nama"]) == akun.norm_nama(nama) and not akun.norm_wa(u.get("hp"))]
if ada:
    u = ada[0]
    u["hp"], u["pin"], u["aktif"], u["wajib_ganti"] = wa, akun.hash_pin(pin), True, False
    aksi = "diperbarui"
else:
    u = dict(email=akun.kunci_baru("Pengurus", {x["email"] for x in db["users"]}), nama=nama, peran="Pengurus", level=izin.UTAMA, aktif=True, pin=akun.hash_pin(pin), wajib_ganti=False, hp=wa)
    db["users"].append(u)
    aksi = "dibuat"
db["audit_seq"] = db.get("audit_seq", 0) + 1
db["audit"].append(dict(id=db["audit_seq"], waktu=wib(), email="", nama="Alat baris perintah", level="Sistem", aksi=f"Akun Pengurus {aksi} lewat alat", rinci=f"{nama} ({akun.tampil_wa(wa)}); cadangan #{cad}"))
basis.simpan(db)
print(f"Akun Pengurus {aksi}: {nama}. Cadangan sebelum perubahan: #{cad}. Masuk dengan Nama + Nomor WhatsApp + PIN tersebut.")
