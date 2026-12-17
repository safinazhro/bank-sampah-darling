"""Uji fungsional EcoLedger Darling (alur dari database kosong: setup, pendaftaran, login, transaksi, Panduan) memakai streamlit.testing.AppTest.
Jalankan dari folder proyek:  python tests/uji_fitur.py
Memakai database SQLite sementara, tidak menyentuh data asli."""
import os, sys, json, sqlite3, tempfile, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
DB = os.path.join(tempfile.mkdtemp(), "uji.db")
os.environ["BANKSAMPAH_DB"] = DB
import streamlit as st
from _modul import akun
from streamlit.testing.v1 import AppTest

HASIL = []
def cek(nama, kondisi, info=""):
    HASIL.append((nama, bool(kondisi)))
    print(("LULUS " if kondisi else "GAGAL ") + nama + (f"  [{info}]" if info and not kondisi else ""))

def baru():
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=120).run()
    ib = next((b for b in at.button if b.label == "Masuk ke Aplikasi"), None)
    if ib:  # penyesuaian alur Intro: sesi baru kini dimulai di halaman Intro; lanjutkan ke halaman pilihan jenis akun
        ib.click(); at.run()
    return at

def teks(at):
    out = []
    for k in ("markdown", "caption", "info", "success", "error", "warning", "subheader", "title"):
        out += [str(getattr(e, "value", "")) for e in getattr(at, k)]
    return "\n".join(out)

def ikon_bantu(at): return next((b for b in at.button if b.key == "pnd_hal"), None)


def tombol(at, label):
    return next((b for b in at.button if b.label == label), None)

def pilih_menu(at, nama):
    r = next(r for r in at.sidebar.radio)
    r.set_value(nama)
    return at.run()

import re
def menu(at):
    return [re.sub(r"\s+:orange\[\*\*\(\d+\)\*\*\]$", "", re.sub(r"\s+\(\d+\)$", "", re.sub(r"^:material/\w+:\s*", "", o))) for o in at.sidebar.radio[0].options]

def snapshot():
    # catatan login/audit/versi dicatat otomatis dan tidak dihitung sebagai perubahan data bisnis
    con = sqlite3.connect(DB)
    row = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone()
    con.close()
    if not row: return None
    d = json.loads(row[0])
    for k in ("login_log", "audit", "error_log", "versi_log"): d.pop(k, None)
    for u in d.get("users", []): u.pop("terakhir_masuk", None)
    return json.dumps(d, sort_keys=True)

# ---------- A. dari database kosong: setup Pengurus pertama, pendaftaran, setoran ----------
at = baru()
cek("A1 halaman awal tanpa error", not at.exception, at.exception)
cek("A2 tidak ada tombol Demo", not any("Demo" in b.label for b in at.button))
cek("A3 tidak ada kata 'Dosen' di halaman", "dosen" not in teks(at).lower())
next(b for b in at.button if b.key == "lp_pilih_Pengurus").click(); at.run()
ti = {t.label: t for t in at.text_input}
ti["Nama lengkap"].input("Pengurus Uji"); ti["Nomor WhatsApp"].input("081200000001"); ti["PIN (6 angka)"].input("482915"); ti["Ulangi PIN"].input("482915")
tombol(at, "Buat akun Pengurus").click(); at.run()
cek("A4 setup Pengurus pertama (nama, WhatsApp, PIN) berhasil dan masuk dashboard", any("Ringkasan Dashboard" in str(m.value) for m in at.markdown), teks(at)[:200])
cek("A5 menu Panduan Penggunaan ada di sidebar Pengurus", "Panduan Penggunaan" in menu(at))
at = pilih_menu(at, "Data Pengguna")
WAKTU = [0]
def buat_akun(at, nama, wa, peran):
    at.text_input(key="ak_nama").set_value(nama); at.text_input(key="ak_hp").set_value(wa)
    at.radio(key="ak_peran").set_value(peran); at.run()
    at.button(key="ak_buat").click(); at.run()
    code = [c.value for c in at.code]
    return code[0] if code else None
pin_n = buat_akun(at, "Nasabah Uji", "081200000002", "Nasabah")
pin_p = buat_akun(at, "Pengepul Uji", "081200000003", "Pengepul")
cek("A6 akun Nasabah & Pengepul dibuat dengan PIN sementara 6 angka", re.fullmatch(r"\d{6}", pin_n or "") and re.fullmatch(r"\d{6}", pin_p or ""), (pin_n, pin_p))
KUNCI = {u["nama"]: u["email"] for u in json.loads(sqlite3.connect(DB).execute("SELECT data FROM snapshot WHERE id=1").fetchone()[0])["users"]}
UID_P, UID_N, UID_G = KUNCI["Pengurus Uji"], KUNCI["Nasabah Uji"], KUNCI["Pengepul Uji"]
at = pilih_menu(at, "Input Setoran")
sel = [s for s in at.selectbox]
sel[1].select("Kardus") if len(sel) > 1 else None
at.run()
nums = [n for n in at.number_input]
nums[0].set_value(10.0); at.run()
cb = next((c for c in at.checkbox if "nasabah menyatakan setuju" in c.label), None)
cb.check(); at.run()
b = tombol(at, "Simpan & Setujui")
cek("A7 tombol Simpan & Setujui aktif", b is not None and not b.disabled)
b.click(); at.run()
cek("A8 setoran tersimpan (Rp20.000)", any("tersimpan" in s.value and "Rp20.000" in s.value for s in at.success), [s.value for s in at.success])
PROD_SNAP = snapshot()
cek("A9 data produksi tersimpan di DB", PROD_SNAP and "Nasabah Uji" in PROD_SNAP)

# ---------- B. login tiga peran ----------
def login(at_, peran, nama, wa, pin):
    ib = next((b for b in at_.button if b.label == "Masuk ke Aplikasi"), None)
    if ib: ib.click(); at_.run()
    next(b for b in at_.button if b.key == f"lp_pilih_{peran}").click(); at_.run()
    t = {x.label: x for x in at_.text_input}
    t["Nama Lengkap"].input(nama); t["Nomor WhatsApp"].input(wa); t["PIN"].input(pin)
    next(b for b in at_.button if b.label == "Masuk").click()
    return at_.run()

at = login(baru(), "Pengurus", "pengurus UJI", "081200000001", "482915")
cek("B1 login Pengurus (nama huruf kecil sebagian)", at.sidebar.radio and "Input Setoran" in menu(at) and not at.exception, at.exception)
at = login(baru(), "Nasabah", "Nasabah Uji", "081200000002", pin_n)
cek("B2 login Nasabah dengan PIN sementara meminta ganti PIN", any("Ganti PIN sementara" in t.value for t in at.title), teks(at)[:150])
t = {x.label: x for x in at.text_input}
t["PIN sekarang"].input(pin_n); t["PIN baru (6 angka)"].input("273951"); t["Ulangi PIN baru"].input("273951")
tombol(at, "Simpan PIN baru").click(); at.run()
at = login(baru(), "Nasabah", "NASABAH UJI", "081200000002", "273951")
cek("B3 Nasabah masuk: menu Nasabah + Panduan", menu(at) == ["Beranda", "Notifikasi", "Panduan Penggunaan", "Persetujuan Setoran", "Riwayat Setoran", "Saldo Saya", "Riwayat Penarikan", "Profil Saya"], menu(at))
cek("B4 Nasabah melihat saldo Rp20.000", "Rp20.000" in " ".join(str(m.value) for m in at.markdown))
at = login(baru(), "Pengepul", "Pengepul Uji", "081200000003", pin_p)
t = {x.label: x for x in at.text_input}
t["PIN sekarang"].input(pin_p); t["PIN baru (6 angka)"].input("846213"); t["Ulangi PIN baru"].input("846213")
tombol(at, "Simpan PIN baru").click(); at.run()
at = login(baru(), "Pengepul", "pengepul uji", "081200000003", "846213")
cek("B5 Pengepul masuk: menu Pengepul + Panduan", menu(at) == ["Beranda", "Notifikasi", "Panduan Penggunaan", "Perkiraan Stok", "Riwayat Penjualan", "Profil Saya"], menu(at))
at = login(baru(), "Pengurus", "Nasabah Uji", "081200000002", "273951")
cek("B6 jenis akun salah ditolak dengan pesan umum", any("tidak sesuai" in e.value for e in at.error) and not at.sidebar.radio, [e.value for e in at.error])
at = login(baru(), "Nasabah", "Nasabah Uji", "081200000002", "999111")
cek("B7 PIN salah ditolak", any("tidak sesuai" in e.value for e in at.error) and not at.sidebar.radio)

# ---------- C. jelajah seluruh menu dengan akun nyata ----------
def sesi(uid):
    a = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=120); a.session_state["uid"] = uid; a.session_state["page"] = "Beranda"; return a.run()
for peran, uid in (("Pengurus", UID_P), ("Nasabah", UID_N), ("Pengepul", UID_G)):
    a = sesi(uid); rusak = []
    for m in menu(a):
        a = pilih_menu(a, next(o for o in a.sidebar.radio[0].options if re.sub(r"^:material/\w+:\s*", "", o).startswith(m)))
        if a.exception: rusak.append((m, str(a.exception[0].value)[:100]))
    cek(f"C1 semua menu {peran} terbuka tanpa error", not rusak, rusak)

# ---------- D. PANDUAN ----------
from _modul import panduan
at = sesi(UID_P)
at = pilih_menu(at, next(o for o in at.sidebar.radio[0].options if o.endswith("Panduan Penggunaan")))
cek("D1 Pengurus: halaman Panduan Penggunaan terbuka dengan tab Mulai Cepat + tiga panduan", not at.exception and [t.label for t in at.tabs] == ["Mulai Cepat", "Panduan Pengurus", "Panduan Nasabah", "Panduan Pengepul"], [t.label for t in at.tabs])
cek("D2 panduan memuat banyak halaman", sum(1 for e in at.expander) >= 12 + 6 + 4, len(at.expander))
at = sesi(UID_P); at = pilih_menu(at, next(o for o in at.sidebar.radio[0].options if o.endswith("Input Setoran")))
ikon_bantu(at).click(); at.run()
cek("D3 Panduan Halaman Ini membuka panduan Input Setoran", not at.exception, at.exception)
for peran, uid in (("Pengurus", UID_P), ("Nasabah", UID_N), ("Pengepul", UID_G)):
    a = sesi(uid); menu_ = menu(a)
    cek(f"D4 panduan {peran} mencakup seluruh menu ({len(menu_)})", set(menu_) == set(panduan.PANDUAN[peran]), set(menu_) ^ set(panduan.PANDUAN[peran]))
    rusak = []
    for m in menu_:
        a = pilih_menu(a, next(o for o in a.sidebar.radio[0].options if re.sub(r"\s+(:orange\[\*\*\(\d+\)\*\*\]|\(\d+\))$", "", re.sub(r"^:material/\w+:\s*", "", o)) == m))
        b = ikon_bantu(a)
        if b is None: rusak.append((m, "tombol tak ada")); continue
        b.click(); a.run()
        if a.exception: rusak.append((m, str(a.exception)[:150]))
    cek(f"D5 ikon ? Panduan Halaman Ini bekerja di semua halaman {peran}", not rusak, rusak)
import json as _j
pengepul_txt = _j.dumps(panduan.PENGEPUL, ensure_ascii=False).lower()
for kata in ("harga beli", "kas", "saldo", "net kas", "laba"):
    cek(f"D6 panduan Pengepul tidak memuat '{kata}'", not re.search(r"\b" + kata + r"\b", pengepul_txt))
at = sesi(UID_N); at = pilih_menu(at, next(o for o in at.sidebar.radio[0].options if o.endswith("Panduan Penggunaan")))
cek("D7 Nasabah: hanya tab Mulai Cepat + Panduan Nasabah", [t.label for t in at.tabs] == ["Mulai Cepat", "Panduan Nasabah"], [t.label for t in at.tabs])
at = pilih_menu(at, next(o for o in at.sidebar.radio[0].options if o.endswith("Profil Saya")))
cek("D8 Profil Saya punya pintasan Panduan", tombol(at, "Buka Panduan Penggunaan") is not None)
tombol(at, "Buka Panduan Penggunaan").click(); at.run()
cek("D9 pintasan membuka halaman Panduan", at.sidebar.radio[0].value.endswith("Panduan Penggunaan"), at.sidebar.radio[0].value)
at = sesi(UID_G); at = pilih_menu(at, next(o for o in at.sidebar.radio[0].options if o.endswith("Panduan Penggunaan")))
cek("D10 Pengepul: hanya tab Mulai Cepat + Panduan Pengepul", [t.label for t in at.tabs] == ["Mulai Cepat", "Panduan Pengepul"], [t.label for t in at.tabs])

# ---------- F. alur lengkap dengan akun nyata: setoran -> persetujuan -> penjualan -> Pengepul ----------
def nav(a, nama): return pilih_menu(a, next(o for o in a.sidebar.radio[0].options if re.sub(r"\s+(:orange\[\*\*\(\d+\)\*\*\]|\(\d+\))$", "", re.sub(r"^:material/\w+:\s*", "", o)) == nama))
d = sesi(UID_P); d = nav(d, "Input Setoran")
list(d.selectbox)[0].select(UID_N); d.run(); list(d.selectbox)[1].select("Besi"); d.run(); list(d.number_input)[0].set_value(5.0); d.run()
next(r for r in d.radio if r.label == "Persetujuan nasabah").set_value("Nasabah setuju lewat akunnya"); d.run()
tombol(d, "Simpan & Kirim ke Nasabah").click(); d.run()
cek("F1 setoran baru tersimpan, menunggu persetujuan Nasabah", any("tersimpan" in s.value for s in d.success), [s.value for s in d.success] + [e.value for e in d.error])
n = sesi(UID_N); n = nav(n, "Persetujuan Setoran")
cek("F2 Nasabah melihat setoran yang menunggu", tombol(n, "Setujui Setoran") is not None, [b.label for b in n.button])
d = sesi(UID_P); d = nav(d, "Penjualan Pengepul")
cek("F3 halaman Penjualan Pengepul menampilkan form (stok ada)", next((c for c in d.checkbox if "konfirmasi seluruh stok" in c.label), None) is not None, [c.label for c in d.checkbox])
next(c for c in d.checkbox if "konfirmasi seluruh stok" in c.label).check(); d.run()
tombol(d, "Simpan penjualan").click(); d.run()
cek("F4 penjualan pengepul tersimpan, stok kembali nol", not d.exception and any("Belum ada stok" in i.value for i in d.info), [i.value for i in d.info] + [str(d.exception)])
g = sesi(UID_G); g = nav(g, "Perkiraan Stok")
cek("F5 stok Pengepul kosong setelah penjualan", any("Belum ada sampah terkumpul" in i.value for i in g.info), [i.value for i in g.info])

g = [n for n, o in HASIL if not o]
print(f"\nTOTAL {len(HASIL)} uji, lulus {len(HASIL)-len(g)}, gagal {len(g)}")
for n in g: print("  GAGAL:", n)
sys.exit(1 if g else 0)
