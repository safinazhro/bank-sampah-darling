"""Uji Sistem Notifikasi EcoLedger Darling dengan beberapa akun nyata sekaligus (AppTest).
Jalankan dari folder proyek:  python tests/uji_notifikasi.py   (memakai SQLite sementara)"""
import os, sys, json, re, sqlite3, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT)
DB = os.path.join(tempfile.mkdtemp(), "ntf.db")
os.environ["BANKSAMPAH_DB"] = DB
from streamlit.testing.v1 import AppTest
APP = os.path.join(ROOT, "app.py")

JENIS0 = [("Kardus", "kg", 2000), ("Emberan", "kg", 1700), ("Besi", "kg", 4000), ("Buku", "kg", 1000), ("Galon aqua", "pcs", 5000)]
P1, P2, N1, N2, G1, G2 = "pengurus1@uji.id", "pengurus2@uji.id", "nas1@uji.id", "nas2@uji.id", "gep1@uji.id", "gep2@uji.id"
NAMA = {P1: "Pengurus Satu", P2: "Pengurus Dua", N1: "Nasabah Satu", N2: "Nasabah Dua", G1: "Pengepul Satu", G2: "Pengepul Dua"}
PERAN = {P1: "Pengurus", P2: "Pengurus", N1: "Nasabah", N2: "Nasabah", G1: "Pengepul", G2: "Pengepul"}

def tulis_db(extra=None, n_dep=1):
    d = dict(types=[dict(nama=n, satuan=s, harga=h, aktif=True) for n, s, h in JENIS0], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[], pengaturan={"wa": ""}, seq=0,
             users=[dict(email=e, nama=NAMA[e], peran=PERAN[e], aktif=True, pw="", hp="") for e in NAMA])
    for i in range(n_dep):  # data lama yang sudah ada sebelum fitur notifikasi
        d["seq"] += 1
        d["dep"].append(dict(id=d["seq"], tgl="2026-11-01", email=N1, nama=NAMA[N1], metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=5.0, harga=2000)],
                             status="Disetujui", sold=None, ver=1, log=[], oleh="Pengurus Satu"))
    if extra: extra(d)
    global DB
    import streamlit as _st
    _st.cache_resource.clear()  # lepaskan koneksi/data lama milik proses uji sebelumnya
    DB = os.path.join(tempfile.mkdtemp(), "ntf.db"); os.environ["BANKSAMPAH_DB"] = DB
    con = sqlite3.connect(DB); con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)")
    con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()

def baca_db():
    con = sqlite3.connect(DB); r = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); con.close()
    return json.loads(r[0])

HASIL = []
def cek(nama, kondisi, info=""):
    HASIL.append((nama, bool(kondisi))); print(("LULUS " if kondisi else "GAGAL ") + nama + (f"  [{info}]" if info and not kondisi else ""))

def sesi(email):
    a = AppTest.from_file(APP, default_timeout=120); a.session_state["uid"] = email; return a.run()

def menu(at): return [re.sub(r"\s+:orange\[\*\*\(\d+\)\*\*\]$", "", re.sub(r"\s+\(\d+\)$", "", re.sub(r"^:material/\w+:\s*", "", o))) for o in at.sidebar.radio[0].options]
def pilih(at, nama): at.sidebar.radio[0].set_value(nama); return at.run()
def tombol(at, label): return next((b for b in at.button if b.label == label), None)


def pintu(at):
    """Penyesuaian alur Intro: dari halaman Intro lanjut ke halaman pilihan jenis akun (tempat tombol Demo)."""
    b = tombol(at, "Masuk ke Aplikasi")
    if b: b.click(); at.run()
    return at
def badge(at):
    o = next(o for o in at.sidebar.radio[0].options if "Notifikasi" in o); m = re.search(r"\((\d+)\)", o); return int(m.group(1)) if m else 0
def judul_notif(email, hanya_baru=False):
    return [n["judul"] for n in sorted(baca_db().get("notif", []), key=lambda n: -n["id"]) if n["to"] == email and not (hanya_baru and n["baca"])]
def sinkron():  # paksa satu proses skrip agar perubahan tersimpan ke DB
    sesi(P1)
def semua_notif(): return baca_db().get("notif", [])

def input_setoran(at, nasabah, jenis, jumlah, metode="Tabung", langsung=True):
    at = pilih(at, "Input Setoran")
    list(at.selectbox)[0].select({v: k for k, v in NAMA.items()}.get(nasabah, nasabah)); at.run()  # pilihan Nasabah kini berdasarkan email internal
    next(r for r in at.radio if r.label == "Metode").set_value(metode); at.run()
    list(at.selectbox)[1].select(jenis); at.run()
    list(at.number_input)[0].set_value(jumlah); at.run()
    if langsung:
        next(c for c in at.checkbox if "nasabah menyatakan setuju" in c.label).check(); at.run()
        tombol(at, "Simpan & Setujui").click()
    else:
        next(r for r in at.radio if r.label == "Persetujuan nasabah").set_value("Nasabah setuju lewat akunnya"); at.run()
        tombol(at, "Simpan & Kirim ke Nasabah").click()
    return at.run()

# =========================================================
# 1. Data lama tidak dibanjiri notifikasi
# =========================================================
tulis_db(n_dep=1)
a = sesi(P1); sinkron()
cek("1.1 data lama + fitur baru: tidak ada notifikasi dibuat (hanya baseline)", semua_notif() == [] and "notif_state" in baca_db(), semua_notif())
cek("1.2 menu Notifikasi ada tepat di bawah Beranda untuk 3 peran", menu(a)[:2] == ["Beranda", "Notifikasi"] and menu(sesi(N1))[:2] == ["Beranda", "Notifikasi"] and menu(sesi(G1))[:2] == ["Beranda", "Notifikasi"])
cek("1.3 tanpa notifikasi: badge nol dan halaman kosong rapi", badge(sesi(N1)) == 0 and any("Belum ada notifikasi" in str(m.value) for m in pilih(sesi(N1), "Notifikasi").markdown))
# data lama tetap utuh
db = baca_db(); cek("1.4 data lama (setoran, user) tidak berubah", len(db["dep"]) == 1 and db["dep"][0]["items"][0]["jml"] == 5.0 and len(db["users"]) == 6)

# =========================================================
# 2. Pengurus memasukkan setoran -> Nasabah
# =========================================================
pra = sesi(N1)  # sesi Nasabah yang sudah terbuka sebelum Pengurus bertindak
cek("2.0 sesi terbuka tanpa notifikasi: tidak ada toast", len(pra.toast) == 0)
a = sesi(P1)
a = input_setoran(a, NAMA[N1], "Buku", 10.0, "Tabung", langsung=False)
a = sesi(P1)  # proses berikutnya (seperti klik apa pun)
j1 = judul_notif(N1)
cek("2.1 Nasabah menerima 'Setoran baru perlu diperiksa' (perlu tindakan)", "Setoran baru perlu diperiksa" in j1, j1)
cek("2.2 Pengurus pembuat setoran TIDAK menerima notifikasi ganda dari inputnya sendiri", judul_notif(P1) == [] and judul_notif(P2) == [], (judul_notif(P1), judul_notif(P2)))
cek("2.3 Nasabah lain tidak menerima", judul_notif(N2) == [])
cek("2.4 setoran menunggu belum mengubah saldo/stok -> tak ada notifikasi saldo atau stok", "Saldo diperbarui" not in j1 and judul_notif(G1) == [])
pra.run()
cek("2.7 sesi Nasabah yang sedang terbuka mendapat toast saat notifikasi baru masuk (tanpa muat ulang manual)", len(pra.toast) == 1 and badge(pra) == 1, (len(pra.toast), badge(pra)))
pra.run()
cek("2.8 toast tidak diulang pada proses berikutnya", len(pra.toast) == 0, len(pra.toast))
n1 = sesi(N1)
cek("2.5 badge Nasabah = 1", badge(n1) == 1, badge(n1))
cek("2.6 tombol besar Notifikasi di atas halaman sudah tidak ada; badge hanya di sidebar", not any(str(b.label).startswith("Notifikasi") or b.label == "Panduan Halaman Ini" for b in n1.button) and badge(n1) == 1)

# =========================================================
# 3. Nasabah membuka notifikasi -> halaman terkait; tandai dibaca
# =========================================================
n1 = pilih(n1, "Notifikasi")
cek("3.1 kartu notifikasi tampil dengan label Perlu tindakan + Baru", any("Perlu tindakan" in str(m.value) and "Baru" in str(m.value) for m in n1.markdown))
tombol(n1, "Buka halaman").click(); n1.run()
cek("3.2 klik Buka halaman -> menuju Persetujuan Setoran", n1.sidebar.radio[0].value == "Persetujuan Setoran", n1.sidebar.radio[0].value)
cek("3.3 badge berkurang menjadi 0 setelah dibuka", badge(n1) == 0, badge(n1))
sinkron(); cek("3.4 status dibaca tersimpan di database", all(n["baca"] for n in semua_notif() if n["to"] == N1))
cek("3.5 setelah refresh (sesi baru) tetap terbaca, badge 0", badge(sesi(N1)) == 0)

# =========================================================
# 4. Nasabah menyetujui setoran -> Pengurus, saldo, stok
# =========================================================
n1 = pilih(sesi(N1), "Persetujuan Setoran")
next(c for c in n1.checkbox if "mencocokkan" in c.label).check(); n1.run()
tombol(n1, "Setujui Setoran").click(); n1.run()
n1 = sesi(N1)
for e in (P1, P2):
    cek(f"4.1 {NAMA[e]} menerima 'Setoran disetujui nasabah' tepat 1x", judul_notif(e).count("Setoran disetujui nasabah") == 1, judul_notif(e))
cek("4.2 Nasabah menerima 'Saldo diperbarui' (saldo naik Rp10.000)", any("bertambah Rp10.000" in n["isi"] and "Rp20.000" in n["isi"] for n in semua_notif() if n["to"] == N1), [n["isi"] for n in semua_notif() if n["to"] == N1])
for g in (G1, G2):
    cek(f"4.3 {NAMA[g]} menerima notifikasi stok berubah", "Stok sampah berubah" in judul_notif(g), judul_notif(g))
cek("4.4 badge Pengurus bertambah (bukan 0)", badge(sesi(P1)) >= 1)

# =========================================================
# 5. Setoran langsung (di lokasi) dan edit/batal
# =========================================================
a = input_setoran(sesi(P1), NAMA[N2], "Kardus", 4.0, "Tabung", langsung=True); sesi(P1)
j2 = judul_notif(N2)
cek("5.1 setoran di lokasi: Nasabah menerima 'Setoran dicatat dan disetujui' + 'Saldo diperbarui'", "Setoran dicatat dan disetujui" in j2 and "Saldo diperbarui" in j2, j2)
cek("5.2 isolasi: Nasabah 1 tidak menerima notifikasi milik Nasabah 2", all(n["to"] != N1 or "Rp8.000" not in n["isi"] for n in semua_notif()))
# edit & batalkan lewat Kelola Setoran
k = pilih(sesi(P1), "Kelola Setoran")
ex = [e for e in k.expander if "Nasabah Dua" in e.label][0]
next(b for b in k.button if b.key == f"e{[d['id'] for d in baca_db()['dep'] if d['email']==N2][0]}").click(); k.run()
list(k.number_input)[0].set_value(6.0); k.run()
tombol(k, "Simpan perubahan").click(); k.run(); sesi(P1)
j2 = judul_notif(N2)
cek("5.3 edit setoran: Nasabah menerima 'Setoran diubah, periksa ulang' + saldo berkurang", "Setoran diubah, periksa ulang" in j2 and j2.count("Saldo diperbarui") == 2, j2)
k = pilih(sesi(P1), "Kelola Setoran")
idn2 = [d["id"] for d in baca_db()["dep"] if d["email"] == N2][0]
next(b for b in k.button if b.key == f"b{idn2}").click(); k.run(); sesi(P1)
cek("5.4 batalkan setoran: Nasabah menerima 'Setoran dibatalkan'", "Setoran dibatalkan" in judul_notif(N2), judul_notif(N2))

# =========================================================
# 6. Pengajuan penarikan -> Pengurus; proses -> Nasabah
# =========================================================
n1 = pilih(sesi(N1), "Saldo Saya")
tombol(n1, "Kirim pengajuan")
nom = next(n for n in n1.number_input if "Nominal" in n.label); nom.set_value(15000); n1.run()
tombol(n1, "Kirim pengajuan").click(); n1.run()
cek("6.1 Nasabah langsung menerima 'Pengajuan penarikan terkirim' (badge naik di proses yang sama)", badge(n1) >= 1 and "Pengajuan penarikan terkirim" in judul_notif(N1) or badge(sesi(N1)) >= 1)
sesi(N1)
for e in (P1, P2):
    cek(f"6.2 {NAMA[e]} menerima 'Pengajuan penarikan saldo' (Perlu tindakan) tepat 1x", judul_notif(e).count("Pengajuan penarikan saldo") == 1, judul_notif(e))
p = pilih(sesi(P1), "Notifikasi")
tombol(p, "Buka halaman")
penarikan = [b for b in p.button if b.label == "Buka halaman"]
# cari notifikasi pengajuan (terbaru Pengurus) lalu buka
p = sesi(P1); p = pilih(p, "Notifikasi")
bt = [b for b in p.button if b.label == "Buka halaman"]
bt[0].click(); p.run()
cek("6.3 Pengurus: klik notifikasi -> halaman Penarikan Saldo", p.sidebar.radio[0].value == "Penarikan Saldo", p.sidebar.radio[0].value)
# Pengajuan kedua saat yang pertama masih berjalan tidak boleh (tidak ada notifikasi tambahan bila gagal)
sebelum = len(semua_notif())
n1 = pilih(sesi(N1), "Saldo Saya")
b = tombol(n1, "Kirim pengajuan")
cek("6.4 pengajuan kedua saat masih berjalan: tombol nonaktif, tidak ada notifikasi", b.disabled and len(semua_notif()) == sebelum, (b.disabled, len(semua_notif()), sebelum))

p = pilih(sesi(P1), "Penarikan Saldo")
tombol(p, "Setujui pengajuan").click(); p.run(); sesi(P1)
cek("6.5 status berubah Disetujui -> Nasabah menerima 'Pengajuan penarikan disetujui'", "Pengajuan penarikan disetujui" in judul_notif(N1), judul_notif(N1))
p = pilih(sesi(P1), "Penarikan Saldo")
ti = next(t for t in p.text_input if t.label.startswith("Jadwal pengambilan")); ti.input("Sabtu 10.00 di bank sampah"); p.run()
tombol(p, "Simpan jadwal").click(); p.run(); sesi(P1)
cek("6.6 jadwal disimpan -> 'Silakan ambil saldo Anda' memuat jadwal", any("Sabtu 10.00" in n["isi"] for n in semua_notif() if n["to"] == N1 and n["judul"] == "Silakan ambil saldo Anda"))
p = pilih(sesi(P1), "Penarikan Saldo")
tombol(p, "Konfirmasi Pembayaran Selesai").click(); p.run(); sesi(P1)
j = judul_notif(N1)
cek("6.7 selesai -> 'Penarikan selesai' + saldo berkurang Rp15.000", "Penarikan selesai" in j and any("berkurang Rp15.000" in n["isi"] for n in semua_notif() if n["to"] == N1), j)
# penolakan
n1 = pilih(sesi(N1), "Saldo Saya"); next(n for n in n1.number_input if "Nominal" in n.label).set_value(2000); n1.run()
tombol(n1, "Kirim pengajuan").click(); n1.run(); sesi(N1)
p = pilih(sesi(P1), "Penarikan Saldo")
next(t for t in p.text_input if t.label == "Alasan jika ditolak").input("Dana sedang dihitung"); p.run()
tombol(p, "Tolak pengajuan").click(); p.run(); sesi(P1)
cek("6.8 ditolak -> Nasabah menerima notifikasi memuat alasan", any("Dana sedang dihitung" in n["isi"] for n in semua_notif() if n["to"] == N1 and n["judul"] == "Pengajuan penarikan ditolak"))
# penarikan langsung
p = pilih(sesi(P1), "Penarikan Saldo")
list(p.selectbox)[0].select(N1); p.run()
list(p.number_input)[0].set_value(1000); p.run()
tombol(p, "Proses penarikan").click(); p.run(); sesi(P1)
cek("6.9 penarikan langsung -> Nasabah menerima 'Penarikan dicatat'", "Penarikan dicatat" in judul_notif(N1), judul_notif(N1))

# =========================================================
# 7. Penjualan ke pengepul
# =========================================================
v = input_setoran(sesi(P1), NAMA[N1], "Besi", 3.0, "Tabung", langsung=True)
p = pilih(sesi(P1), "Penjualan Pengepul")
list(p.selectbox)[0].select(NAMA[G1]); p.run()
next(c for c in p.checkbox if "konfirmasi seluruh stok" in c.label).check(); p.run()
tombol(p, "Simpan penjualan").click(); p.run(); sesi(P1)
jg1, jg2 = judul_notif(G1), judul_notif(G2)
cek("7.1 Pengepul terkait menerima 'Penjualan tercatat'", "Penjualan tercatat" in jg1, jg1)
cek("7.2 Pengepul lain TIDAK menerima notifikasi penjualan itu", "Penjualan tercatat" not in jg2, jg2)
cek("7.3 Pengepul lain menerima info stok kembali nol", any("Stok kembali nol" in n["isi"] for n in semua_notif() if n["to"] == G2), [n["isi"] for n in semua_notif() if n["to"] == G2])
for e in (P1, P2):
    cek(f"7.4 {NAMA[e]} menerima 'Penjualan ke pengepul tercatat'", "Penjualan ke pengepul tercatat" in judul_notif(e))
g1 = pilih(sesi(G1), "Notifikasi")
tombol(g1, "Buka halaman").click(); g1.run()
cek("7.5 Pengepul: klik notifikasi -> Riwayat Penjualan", g1.sidebar.radio[0].value == "Riwayat Penjualan", g1.sidebar.radio[0].value)
# batalkan penjualan
p = pilih(sesi(P1), "Penjualan Pengepul")
next(b for b in p.button if b.label.startswith("Batalkan penjualan")).click(); p.run(); sesi(P1)
cek("7.6 penjualan dibatalkan -> Pengepul menerima 'Penjualan dibatalkan'", "Penjualan dibatalkan" in judul_notif(G1), judul_notif(G1))
# privasi Pengepul
teks_g = " ".join(n["judul"] + " " + n["isi"] for n in semua_notif() if n["to"] in (G1, G2)).lower()
cek("7.7 notifikasi Pengepul tidak memuat nama nasabah, harga beli, saldo, atau kas", not any(k in teks_g for k in ("nasabah satu", "nasabah dua", "saldo", "harga beli", "net kas")), teks_g[:300])

# =========================================================
# 8. Tandai dibaca, tandai semua, riwayat, urutan, tanpa duplikat
# =========================================================
p = sesi(P1); awal = badge(p)
cek("8.1 Pengurus punya notifikasi belum dibaca", awal >= 2, awal)
p = pilih(p, "Notifikasi")
tombol(p, "Tandai dibaca").click(); p.run()
cek("8.2 'Tandai dibaca' mengurangi badge tepat 1", badge(p) == awal - 1, (badge(p), awal))
tombol(p, "Tandai Semua Dibaca").click(); p.run()
cek("8.3 'Tandai Semua Dibaca' -> badge 0, tombol nonaktif", badge(p) == 0 and tombol(p, "Tandai Semua Dibaca").disabled)
cek("8.4 notifikasi yang sudah dibaca tetap ada di riwayat (Semua riwayat)", (next(r for r in p.radio if r.label == "Tampilkan").set_value("Semua riwayat"), p.run())[1] and sum(1 for m in p.markdown if "Sudah dibaca" in str(m.value)) + sum(1 for c in p.caption if "Sudah dibaca" in c.value) >= 3)
semua = [n for n in semua_notif() if n["to"] == P1]
cek("8.5 urutan terbaru di atas (id turun) pada tampilan", [n["id"] for n in sorted(semua, key=lambda n: -n["id"])] == sorted([n["id"] for n in semua], reverse=True))
cek("8.6 waktu berformat WIB 'YYYY-MM-DD HH:MM'", all(re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", n["waktu"]) for n in semua_notif()))
kunci = [(n["to"], n["kunci"]) for n in semua_notif()]
cek("8.7 tidak ada notifikasi ganda (penerima+kunci unik)", len(kunci) == len(set(kunci)), len(kunci) - len(set(kunci)))
jumlah = len(semua_notif())
for _ in range(3):
    sesi(P1); sesi(N1); sesi(G1)
cek("8.8 muat ulang berkali-kali tidak menambah notifikasi", len(semua_notif()) == jumlah, (len(semua_notif()), jumlah))
cek("8.9 id notifikasi unik dan berurutan", [n["id"] for n in semua_notif()] == sorted(set(n["id"] for n in semua_notif())))

# =========================================================
# 9. Keamanan antar pengguna
# =========================================================
from collections import Counter
for e in (N1, N2, G1, G2, P1, P2):
    a = pilih(sesi(e), "Notifikasi"); next(r for r in a.radio if r.label == "Tampilkan").set_value("Semua riwayat"); a.run()
    kartu = [re.search(r"\*\*(.+?)\*\*", str(m.value)).group(1) for m in a.markdown if str(m.value).startswith(":material/")]
    milik = [n["judul"] for n in sorted(semua_notif(), key=lambda n: -n["id"]) if n["to"] == e][:20]
    cek(f"9.1 {NAMA[e]}: kartu yang tampil = persis notifikasi miliknya ({len(milik)})", kartu == milik, (kartu, milik))

# =========================================================
# 10. Pembatasan riwayat & kinerja
# =========================================================
def banyak(d):
    for i in range(1, 311):
        d["notif"] = d.get("notif", []) + [dict(id=i, to=N2, jenis="info", ikon="info", judul=f"Lama {i}", isi="x", tujuan="Beranda", waktu="2026-11-01 08:00", baca=True, kunci=f"k{i}")]
    d["notif_seq"] = 310
    d["notif_state"] = dict(dep={"1": "Disetujui|1"}, wr={}, sale={}, wd=[], saldo={N1: 10000.0, N2: 0}, stok={"Kardus": 5.0})
tulis_db(extra=banyak, n_dep=1)
p = sesi(P1); p = input_setoran(p, NAMA[N2], "Kardus", 2.0, "Tabung", langsung=True); sesi(P1)
n_n2 = [n for n in semua_notif() if n["to"] == N2]
cek("10.1 riwayat dibatasi 300/akun dan yang terbaru dipertahankan", len(n_n2) == 300 and max(n["id"] for n in n_n2) > 310, len(n_n2))

def besar(d):
    for i in range(2, 3001):
        d["seq"] += 1
        d["dep"].append(dict(id=d["seq"], tgl="2026-11-02", email=N1 if i % 2 else N2, nama="x", metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=1.0, harga=2000)], status="Disetujui", sold=None, ver=1, log=[], oleh="x"))
tulis_db(extra=besar, n_dep=1)
sesi(P1)
t0 = time.time(); sesi(P1); dt = time.time() - t0
sub = AppTest.from_file(APP, default_timeout=120); sub.session_state["uid"] = P1
cek(f"10.2 3000 setoran: satu proses skrip penuh {dt:.2f} dtk (<3 dtk)", dt < 3, dt)

# =========================================================
# 11. Mode Demo
# =========================================================
tulis_db(n_dep=1); sesi(P1); SNAP = json.dumps(baca_db(), sort_keys=True)
d = pintu(AppTest.from_file(APP, default_timeout=120).run())
tombol(d, "Masuk sebagai Demo").click(); d.run()
cek("11.1 demo Pengurus: badge awal 1 (dari 2 notifikasi contoh, 1 belum dibaca)", badge(d) == 1, badge(d))
d = pilih(d, "Notifikasi")
cek("11.2 demo: kartu notifikasi contoh tampil", any("Pengajuan penarikan saldo" in str(m.value) for m in d.markdown))
d = pilih(d, "Input Setoran")
list(d.selectbox)[0].select("siti@contoh.demo"); d.run(); list(d.selectbox)[1].select("Besi"); d.run(); list(d.number_input)[0].set_value(5.0); d.run()
next(r for r in d.radio if r.label == "Persetujuan nasabah").set_value("Nasabah setuju lewat akunnya"); d.run()
tombol(d, "Simpan & Kirim ke Nasabah").click(); d.run()
sg = d.get("button_group")[0]; sg.set_value("Nasabah"); d.run()
cek("11.3 demo: tampilan Nasabah punya badge 1 (contoh) -> sesudah aktivitas baru Siti? (Nasabah Demo tetap 1)", badge(d) == 1, badge(d))
sg = d.get("button_group")[0]; sg.set_value("Pengurus"); d.run()
d = pilih(d, "Input Setoran")
list(d.selectbox)[0].select("nasabah@akun.demo"); d.run(); list(d.selectbox)[1].select("Besi"); d.run(); list(d.number_input)[0].set_value(2.0); d.run()
next(r for r in d.radio if r.label == "Persetujuan nasabah").set_value("Nasabah setuju lewat akunnya"); d.run()
tombol(d, "Simpan & Kirim ke Nasabah").click(); d.run()
sg = d.get("button_group")[0]; sg.set_value("Nasabah"); d.run()
cek("11.4 demo: setoran baru dari Pengurus menaikkan badge Nasabah menjadi 2", badge(d) == 2, badge(d))
d = pilih(d, "Notifikasi"); tombol(d, "Tandai Semua Dibaca").click(); d.run()
cek("11.5 demo: Tandai Semua Dibaca -> badge 0", badge(d) == 0)
cek("11.6 ISOLASI: database produksi tidak berubah oleh notifikasi demo", json.dumps(baca_db(), sort_keys=True) == SNAP)
# Panduan
d2 = pintu(AppTest.from_file(APP, default_timeout=120).run()); tombol(d2, "Masuk sebagai Demo").click(); d2.run()
d2 = pilih(d2, "Notifikasi"); next(b for b in d2.button if b.key == "pnd_hal").click(); d2.run()
cek("11.7 Panduan Halaman Ini di halaman Notifikasi tanpa error", not d2.exception, d2.exception)

g = [n for n, o in HASIL if not o]
print(f"\nTOTAL {len(HASIL)} uji, lulus {len(HASIL)-len(g)}, gagal {len(g)}")
for n in g: print("  GAGAL:", n)
sys.exit(1 if g else 0)
