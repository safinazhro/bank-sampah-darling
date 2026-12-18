"""Uji pengembangan 2.0: impor, saldo awal, hak akses, Pemantau, kartu dashboard, Update Terbaru, pembersihan.
Jalankan: ECOLEDGER_DEBUG=1 python tests/uji_pengembangan.py   (SQLite sementara, tidak menyentuh data asli)."""
import os, sys, json, sqlite3, tempfile, io
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["ECOLEDGER_DEBUG"] = "1"
os.environ["HAK_AKSES_PENGURUS"] = "bertingkat"  # uji ini memeriksa level Pengurus; bawaan produksi adalah sama rata
DB = os.path.join(tempfile.mkdtemp(), "p.db"); os.environ["BANKSAMPAH_DB"] = DB
import hashlib as _h
_salt = bytes.fromhex("a1b2c3d4e5f60718293a4b5c6d7e8f90")
os.environ["PEMANTAU_PASSWORD_HASH"] = "scrypt$" + _salt.hex() + "$" + _h.scrypt("Sandi-Uji-Pemantau-1".encode(), salt=_salt, n=2**14, r=8, p=1).hex()
import streamlit as st
from streamlit.testing.v1 import AppTest
from _modul import impor, izin
APP = os.path.join(ROOT, "app.py")
JENIS0 = [("Kardus", "kg", 2000), ("Besi", "kg", 4000)]
U, O, K, N1, N2, G = "utama@uji.id", "ops@uji.id", "keu@uji.id", "n1@uji.id", "n2@uji.id", "g@uji.id"
HASIL = []


def cek(nama, ok, info=""):
    HASIL.append((nama, bool(ok)))
    print(("LULUS " if ok else "GAGAL ") + nama + (f"  [{info}]" if info and not ok else ""))


def data():
    u = lambda e, n, p, lv=None, hp="": dict(email=e, nama=n, peran=p, aktif=True, pw="", hp=hp, **({"level": lv} if lv else {}))
    d = dict(types=[dict(nama=n, satuan=s, harga=h, aktif=True) for n, s, h in JENIS0], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[],
             pengaturan={"wa": "628111222333"}, seq=0,
             users=[u(U, "Utama Uji", "Pengurus", izin.UTAMA), u(O, "Ops Uji", "Pengurus", izin.OPERASIONAL), u(K, "Keu Uji", "Pengurus", izin.KEUANGAN),
                    u(N1, "Nasabah Satu", "Nasabah", hp="628123450001"), u(N2, "Nasabah Dua", "Nasabah"), u(G, "Pengepul Uji", "Pengepul")])
    d["seq"] += 1
    d["dep"].append(dict(id=1, tgl="2026-12-01", email=N1, nama="Nasabah Satu", metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=5.0, harga=2000)],
                         status="Disetujui", sold=None, ver=1, log=[], oleh="Utama Uji"))
    d["seq"] = 1
    return d


def tulis(d):
    global DB
    st.cache_resource.clear()
    DB = os.path.join(tempfile.mkdtemp(), "p.db"); os.environ["BANKSAMPAH_DB"] = DB
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)")
    con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()


def baca():
    con = sqlite3.connect(DB); r = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); con.close()
    return json.loads(r[0])


def sesi(uid=None, page="Beranda", **kw):
    at = AppTest.from_file(APP, default_timeout=120)
    if uid:
        at.session_state["uid"] = uid; at.session_state["page"] = "Beranda"
    for k, v in kw.items(): at.session_state[k] = v
    at.run()
    if uid and page != "Beranda":  # membuka halaman lewat menu sidebar, seperti pengguna sungguhan; menu yang tidak diizinkan tidak tersedia
        ops = [o for o in at.sidebar.radio[0].options if bersih(o) == page]
        if ops:
            at.sidebar.radio[0].set_value(ops[0]); at.run()
        else:
            at.session_state["page"] = page; at.run()  # memaksa halaman terlarang lewat state
    return at


def menu(at): return [o for o in at.sidebar.radio[0].options]
def bersih(o):
    import re; return re.sub(r"\s+:orange\[\*\*\(\d+\)\*\*\]$", "", re.sub(r"\s+\(\d+\)$", "", re.sub(r"^:material/\w+:\s*", "", o)))
def nm(at): return [bersih(o) for o in at.sidebar.radio[0].options]
def teks(at): return "\n".join(str(m.value) for m in at.markdown) + "\n" + "\n".join(str(m.value) for m in at.caption) + "\n" + "\n".join(str(i.value) for i in at.info)
def pilih(at, n):
    at.sidebar.radio[0].set_value(next(o for o in at.sidebar.radio[0].options if bersih(o) == n)); return at.run()
def tombol(at, label): return next((b for b in at.button if b.label == label), None)

print("=== 1. impor.py (murni): fungsi dasar yang tidak berubah di 2.1 (uji alur baru ada di uji_login_v21.py)")
ok, err = impor.baca_saldo("Rp150.000"); cek("1.1 saldo 'Rp150.000' = 150000", ok == 150000 and not err)
cek("1.2 saldo 150000 dan 0 sah", impor.baca_saldo("150000")[0] == 150000 and impor.baca_saldo("0")[0] == 0)
cek("1.3 saldo negatif, pecahan, teks, kosong ditolak", all(impor.baca_saldo(x)[1] for x in ("-5", "1.5", "abc", "", "5000000000")))
for bad, nama in ((b"", "kosong"), (b"nama;saldo_awal\nA;1\n", "kolom kurang"), (b"x" * (3 * 1024 * 1024), "besar")):
    try: impor.baca_berkas("t.csv", bad); cek(f"1.4 berkas {nama} ditolak", False)
    except impor.ImporError: cek(f"1.4 berkas {nama} ditolak", True)
try: impor.baca_berkas("t.exe", b"abc"); cek("1.5 format asing ditolak", False)
except impor.ImporError: cek("1.5 format asing ditolak", True)
from openpyxl import load_workbook, Workbook
wb = Workbook(); ws = wb.active; ws.title = "Data"; ws.append(["Nama", "No WA", "Saldo"]); ws.append(["Xl Satu", "081234567890", 150000]); bio = io.BytesIO(); wb.save(bio)
cek("1.6 xlsx dengan judul alias terbaca", impor.baca_berkas("t.xlsx", bio.getvalue())[0]["saldo_awal"] == "150000")
cek("1.7 template xlsx dan csv dapat dibuat", len(impor.template_xlsx()) > 1000 and impor.template_csv().startswith(b"\xef\xbb\xbfnama"))
import pandas as pd
cek("1.8 aman_csv menetralkan rumus", impor.aman_csv(pd.DataFrame({"a": ["=1+1", "ok"]}))["a"][0].startswith("'"))

print("=== 2. izin (hak akses)")
tulis(data())
for uid, ada, tidak in ((U, ["Riwayat Aktivitas", "Update & Pengumuman", "Import Data Nasabah", "Input Setoran", "Penarikan Saldo"], []),
                        (O, ["Input Setoran", "Kelola Setoran", "Data Pengguna"], ["Penarikan Saldo", "Laporan", "Import Data Nasabah", "Riwayat Aktivitas", "Update & Pengumuman"]),
                        (K, ["Penarikan Saldo", "Laporan", "Import Data Nasabah", "Penjualan Pengepul"], ["Input Setoran", "Data Pengguna", "Riwayat Aktivitas", "Update & Pengumuman"])):
    at = sesi(uid); m = nm(at)
    cek(f"2.{uid[:3]} menu sesuai level", not at.exception and all(x in m for x in ada) and not any(x in m for x in tidak), (m, at.exception))
    cek(f"2.{uid[:3]} Beranda, Notifikasi, Panduan ada", all(x in m for x in ("Beranda", "Notifikasi", "Panduan Penggunaan")))
at = sesi(O, page="Penarikan Saldo")
cek("2.4 memaksa halaman terlarang tidak menjalankannya (Operasional -> Penarikan)", "Proses penarikan" not in [b.label for b in at.button] and not at.exception, [b.label for b in at.button])
at = sesi(K, page="Riwayat Aktivitas")
cek("2.5 Keuangan memaksa Riwayat Aktivitas ditolak", not at.tabs or "Riwayat login" not in [t.label for t in at.tabs])
tulis({**data(), "users": [u for u in data()["users"] if u["email"] != U] + [dict(email="lama@uji.id", nama="Lama", peran="Pengurus", aktif=True, pw="", hp="")]})
at = sesi("lama@uji.id")
cek("2.6 akun Pengurus lama tanpa level = Utama (menu lengkap)", "Riwayat Aktivitas" in nm(at) and "Import Data Nasabah" in nm(at))

print("=== 3. Saldo awal")
d = data(); d["pembuka"] = [dict(id=5, email=N2, jumlah=150000, tgl="2026-12-01", waktu="2026-12-01 09:00", oleh="Utama Uji", sumber="import")]
tulis(d)
at = sesi(U, page="Nasabah")
tb = at.dataframe[0].value
sal = dict(zip(tb["Nama"], tb["Saldo"])) if "Nama" in tb.columns else {}
cek("3.1 Nasabah Dua saldo Rp150.000 (saldo awal), Nasabah Satu Rp10.000 (setoran)", sal.get("Nasabah Dua") == "Rp150.000" and sal.get("Nasabah Satu") == "Rp10.000", (sal, list(tb.columns)))
at = sesi(N2, page="Saldo Saya")
cek("3.2 Nasabah melihat saldo awal di Saldo Saya", "150.000" in teks(at) and "Saldo awal" in " ".join(str(x.value) for x in at.dataframe) + teks(at), teks(at)[:300])
at = sesi(U)
t = teks(at)
# v2.2: kartu baru "Saldo Tabungan Nasabah" memang menampilkan total saldo (Rp160.000 = saldo awal + setoran); yang diuji: kartu Net Kas dan Pembelian TIDAK memuat saldo awal
kn = " ".join(str(m.value) for m in at.markdown if "Net Kas Bulan Ini" in str(m.value)); kp = " ".join(str(m.value) for m in at.markdown if "Pembelian dari Nasabah" in str(m.value))
cek("3.3 Net Kas Beranda TIDAK memuat saldo awal (pembelian hanya Rp10.000)", "Rp160.000" not in kn and "Rp160.000" not in kp and "Rp10.000" in kp and not at.exception, (kn[:200], kp[:200]))
cek("3.4 tidak ada setoran palsu: jumlah dep tetap 1", len(baca()["dep"]) == 1)

print("=== 4. Dashboard: kartu klik dan detail")
tulis(data())
at = sesi(U)
tombolk = [b.label for b in at.button if b.label.startswith("Lihat rincian")]
ASLI7 = {"Lihat rincian: " + x for x in ("Net Kas Bulan Ini", "Pembelian dari Nasabah", "Penjualan ke Pengepul", "Pengeluaran Operasional", "Setoran bulan ini", "Menunggu persetujuan", "Nasabah terdaftar")}
cek("4.1 Utama melihat ke-7 kartu klik lama (kini ditambah kartu metode dan dana sedekah)", ASLI7 <= set(tombolk) and len(tombolk) == 13, tombolk)
for lab in tombolk:
    at = sesi(U); tombol(at, lab).click(); at.run()
    cek(f"4.2 detail '{lab}' terbuka tanpa error + tombol kembali", not at.exception and any("Kembali" in b.label for b in at.button), at.exception)
at = sesi(O)
cek("4.3 Operasional tidak melihat kartu Net Kas/Penjualan/Pengeluaran", not any(b.label in ("Lihat rincian: Net Kas Bulan Ini", "Lihat rincian: Penjualan ke Pengepul", "Lihat rincian: Pengeluaran Operasional") for b in at.button), [b.label for b in at.button])
at = sesi(G)
cek("4.4 Pengepul tidak punya kartu keuangan internal", not [b for b in at.button if b.label.startswith("Lihat rincian")] and "Net Kas" not in teks(at))
tulis({**data(), "dep": [], "users": data()["users"]})
at = sesi(U)
cek("4.5 data kosong: tampil Rp0 tanpa error", "Rp0" in teks(at) and not at.exception)

print("=== 5. Landing: Update Terbaru")
tulis(data())
at = sesi(); at = at.run()
t = teks(at)
cek("5.1 landing: judul + tombol + Update Terbaru kosong rapi", "Selamat Datang di EcoLedger Darling" in t and "Update Terbaru" in t and not at.exception)
d = data(); d["updates"] = [dict(id=1, judul="Fitur Import Nasabah", kategori="Fitur Baru", tgl="2026-12-01", deskripsi="Kini tersedia.", status="Terbit", oleh="Utama Uji", dibuat="x"),
                            dict(id=2, judul="Draf Rahasia", kategori="Informasi Layanan", tgl="2026-12-01", deskripsi="belum", status="Draf", oleh="x", dibuat="x"),
                            dict(id=3, judul="Masa Depan", kategori="Informasi Layanan", tgl="2999-01-01", deskripsi="belum", status="Terbit", oleh="x", dibuat="x")]; d["update_seq"] = 3
tulis(d); at = sesi(); t = teks(at)
cek("5.2 hanya update Terbit dan sudah tiba yang tampil", "Fitur Import Nasabah" in t and "Draf Rahasia" not in t and "Masa Depan" not in t)
at = sesi(U, page="Update & Pengumuman")
cek("5.3 halaman kelola update terbuka untuk Utama", not at.exception and "Draf Rahasia" in teks(at) + " ".join(str(m.value) for m in at.markdown))

print("=== 6. Pemantau")
tulis(data())
at = sesi(); tombol(at, "Masuk ke Aplikasi").click(); at.run()
cek("6.1 pilihan akun ada tombol tim pemeliharaan atau akses di landing", any("emeliharaan" in b.label for b in sesi().button) or any("emeliharaan" in b.label for b in at.button), [b.label for b in at.button])
pem = sesi(); b = next((b for b in pem.button if "emeliharaan" in b.label), None)
if b: b.click(); pem.run()
cek("6.2 halaman login Pemantau terbuka", "Tim Pemeliharaan" in teks(pem), teks(pem)[:200])
ti = list(pem.text_input)
if len(ti) >= 2:
    ti[0].input("safinaznah@gmail.com"); ti[1].input("salah"); next(x for x in pem.get("form_submit_button")).click(); pem.run()
    cek("6.3 sandi salah ditolak", "salah" in " ".join(e.value for e in pem.error).lower())
    ti = list(pem.text_input); ti[0].input("safinaznah@gmail.com"); ti[1].input("Sandi-Uji-Pemantau-1"); next(x for x in pem.get("form_submit_button")).click(); pem.run()
    cek("6.4 sandi benar masuk halaman Pemantauan", not pem.exception and "Monitoring Aplikasi" in nm(pem), (pem.exception, nm(pem) if pem.sidebar.radio else None))
    if pem.sidebar.radio:
        m = nm(pem)
        cek("6.5 menu Pemantau tidak memuat menu operasional", not any(x in m for x in ("Input Setoran", "Penarikan Saldo", "Data Pengguna", "Laporan")), m)
        for hal in m:
            pem = pilih(pem, hal)
            if pem.exception: cek(f"6.6 halaman {hal} tanpa error", False, pem.exception)
        cek("6.6 semua halaman Pemantau terbuka", True)
        db = baca()
        cek("6.7 login Pemantau dicatat di audit, bukan di daftar akun", any(a["aksi"] == "Pemantau masuk" for a in db["audit"]) and not any(u["email"] == "safinaznah@gmail.com" for u in db["users"]))
        cek("6.8 data bisnis tidak berubah", db["dep"] == data()["dep"] and db["wd"] == [])
else:
    cek("6.3 form login Pemantau ditemukan", False, [t.label for t in ti])
sala = sesi(); 
cek("6.9 sandi pemantau tidak ada di source", "Sandi-Uji" not in open(APP, encoding="utf-8").read() and "PEMANTAU_PASSWORD" in open(APP, encoding="utf-8").read())

print("=== 7. Pembersihan data percobaan")
d = data(); d["pembuka"] = [dict(id=5, email=N2, jumlah=1000, tgl="2026-12-01", waktu="x", oleh="x", sumber="import")]; tulis(d)
at = sesi(U, page="Pengaturan")
cek("7.1 bagian pembersihan ada, tombol nonaktif tanpa ketikan", tombol(at, "Bersihkan data percobaan") is not None and tombol(at, "Bersihkan data percobaan").disabled, [b.label for b in at.button])
sesi(O, page="Pengaturan")
at = sesi(O, page="Pengaturan"); cek("7.2 Operasional tidak melihat pembersihan", tombol(at, "Bersihkan data percobaan") is None)
at = sesi(U, page="Pengaturan")
ti = next(t for t in at.text_input if t.label.startswith("Ketik BERSIHKAN")); ti.input("BERSIHKAN"); at.run()
tombol(at, "Bersihkan data percobaan").click(); at.run()
db = baca()
con = sqlite3.connect(DB); nc = con.execute("SELECT COUNT(*) FROM cadangan").fetchone()[0]; con.close()
cek("7.3 cadangan dibuat sebelum pembersihan", nc >= 1, nc)
cek("7.4 transaksi dan saldo awal percobaan hilang; akun (Pengurus, Nasabah default dipertahankan) dan struktur utuh", db["dep"] == [] and db["pembuka"] == [] and any(u["peran"] == "Nasabah" for u in db["users"]) and any(u["email"] == U for u in db["users"]) and db["types"], db.keys())
at = sesi(U); cek("7.5 setelah pembersihan Beranda Rp0 tanpa error", "Rp0" in teks(at) and not at.exception)

print("=== 8. Panduan umum dan konfirmasi")
at = sesi(); tombol_p = next((b for b in at.button if "Panduan" in b.label), None)
if tombol_p: tombol_p.click(); at.run()
cek("8.1 Panduan umum terbuka sebelum login", tombol_p is not None and not at.exception and "EcoLedger Darling" in teks(at))
tulis(data()); at = sesi(U, page="Kelola Setoran")
b = next((b for b in at.button if b.label == "Batalkan"), None)
if b: b.click(); at.run()
cek("8.2 Batalkan setoran meminta konfirmasi dan belum membatalkan", b is not None and tombol(at, "Ya, batalkan setoran") is not None and baca()["dep"][0]["status"] == "Disetujui")
at = sesi(U, page="Data Pengguna")
cek("8.3 Data Pengguna Utama terbuka tanpa error", not at.exception)

g = [n for n, o in HASIL if not o]
print(f"TOTAL {len(HASIL)} uji, lulus {len(HASIL)-len(g)}, gagal {len(g)}")
for n in g: print("  GAGAL:", n)
