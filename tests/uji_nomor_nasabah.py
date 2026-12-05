"""Uji penambahan Nomor Nasabah dan tombol Tambah Item (EcoLedger Darling) memakai streamlit.testing.AppTest.
Jalankan dari folder proyek:  python tests/uji_nomor_nasabah.py
Memakai SQLite sementara, tidak menyentuh data asli."""
import os, sys, json, copy, sqlite3, tempfile, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT)
DB = os.path.join(tempfile.mkdtemp(), "nsb.db")
os.environ["BANKSAMPAH_DB"] = DB
import streamlit as st
from streamlit.testing.v1 import AppTest
APP = os.path.join(ROOT, "app.py")

JENIS0 = [("Kardus", "kg", 2000), ("Emberan", "kg", 1700), ("Besi", "kg", 4000), ("Buku", "kg", 1000), ("Galon aqua", "pcs", 5000)]
P1, A, B, C, G = "pengurus@uji.id", "nakeisha1@uji.id", "nakeisha2@uji.id", "jihan@uji.id", "pengepul@uji.id"
HASIL = []


def cek(nama, kondisi, info=""):
    HASIL.append((nama, bool(kondisi)))
    print(("LULUS " if kondisi else "GAGAL ") + nama + (f"  [{info}]" if info and not kondisi else ""))


def data_lama():
    """Database 'lama': belum ada kunci nomor sama sekali. A dan B BERNAMA SAMA."""
    u = lambda e, n, p, hp="": dict(email=e, nama=n, peran=p, aktif=True, pw="", hp=hp)
    d = dict(types=[dict(nama=n, satuan=s, harga=h, aktif=True) for n, s, h in JENIS0], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[],
             pengaturan={"wa": "628111222333"}, seq=0,
             users=[u(P1, "Pengurus Uji", "Pengurus"), u(A, "Nakeisha Aulia Zahra", "Nasabah", "628123450001"), u(B, "Nakeisha Aulia Zahra", "Nasabah", "628123450002"),
                    u(C, "Jihan Ramadhani", "Nasabah"), u(G, "Pengepul Uji", "Pengepul")])
    def dep(email, nama, kg):
        d["seq"] += 1
        d["dep"].append(dict(id=d["seq"], tgl="2026-11-01", email=email, nama=nama, metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=kg, harga=2000)],
                             status="Disetujui", sold=None, ver=1, log=[], oleh="Pengurus Uji"))
    dep(A, "Nakeisha Aulia Zahra", 5.0)
    dep(B, "Nakeisha Aulia Zahra", 3.0)
    d["seq"] += 1
    d["wd"].append(dict(id=d["seq"], tgl="2026-11-02", waktu="2026-11-02 10:00", email=A, nama="Nakeisha Aulia Zahra", jumlah=2000, oleh="Pengurus Uji"))
    d["seq"] += 1
    d["wr"].append(dict(id=d["seq"], email=B, nama="Nakeisha Aulia Zahra", jumlah=1000, status="Menunggu Konfirmasi", diajukan="2026-11-03 09:00", jadwal="", alasan="", dibayar_pada="", wd=None, log=[]))
    return d


def tulis_db(d):
    global DB
    st.cache_resource.clear()
    DB = os.path.join(tempfile.mkdtemp(), "nsb.db"); os.environ["BANKSAMPAH_DB"] = DB
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)")
    con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()


def baca_db():
    con = sqlite3.connect(DB); r = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); con.close()
    return json.loads(r[0])


def sesi(uid=None):
    at = AppTest.from_file(APP, default_timeout=120)
    if uid:
        at.session_state["uid"] = uid
        at.session_state["page"] = "Beranda"
    return at.run()


def menu(at, nama):
    at.sidebar.radio[0].set_value(nama)
    return at.run()


def md(at): return "\n".join(str(m.value) for m in at.markdown)
def cap(at): return "\n".join(str(m.value) for m in at.caption)
def urls(at): return [e.proto.url for e in at.get("link_button")]
def teks_wa(url): return urllib.parse.unquote(url.split("text=", 1)[1])
def nomor_user(d): return {u["email"]: u.get("nomor") for u in d["users"]}


# ======================================================================
# 1. Migrasi data lama
# ======================================================================
lama = data_lama()
tulis_db(lama)
at = sesi(P1)
cek("1.0 aplikasi berjalan tanpa error dengan data lama", not at.exception, at.exception)
d1 = baca_db()
n1 = nomor_user(d1)
cek("1.1 Nasabah lama otomatis mendapat nomor berurutan (NSB-0001, 0002, 0003)", (n1[A], n1[B], n1[C]) == ("NSB-0001", "NSB-0002", "NSB-0003"), n1)
cek("1.2 dua Nasabah bernama sama mendapat nomor BERBEDA", n1[A] != n1[B])
cek("1.3 Pengurus dan Pengepul tidak diberi Nomor Nasabah", n1[P1] is None and n1[G] is None, n1)
cek("1.4 tidak ada nomor ganda", len({v for v in n1.values() if v}) == len([v for v in n1.values() if v]))
bandingkan = lambda x: {k: x[k] for k in ("dep", "wd", "wr", "sales", "exp", "types", "hist", "pengaturan", "seq")}
cek("1.5 transaksi, penarikan, pengajuan, jenis sampah, harga dan pengaturan lama TIDAK berubah", bandingkan(d1) == bandingkan(lama))
cek("1.6 data pengguna lama utuh (selain tambahan kunci nomor)", [{k: v for k, v in u.items() if k != "nomor"} for u in d1["users"]] == lama["users"])
# saldo: A = 10000 - 2000, B = 6000
at = sesi(P1); at = menu(at, "Nasabah")
tabel = at.dataframe[0].value
cek("1.7 saldo tiap Nasabah tidak berubah (A Rp8.000, B Rp6.000)", dict(zip(tabel["Nomor Nasabah"], tabel["Saldo"])) == {"NSB-0001": "Rp8.000", "NSB-0002": "Rp6.000", "NSB-0003": "Rp0"}, tabel.to_dict())

# idempoten: jalankan lagi, ganti nama/WhatsApp -> nomor tetap
d2 = baca_db()
d2["users"][1]["nama"] = "Nakeisha Zahra (nama baru)"; d2["users"][1]["hp"] = "628999888777"; d2["users"][1]["email"] = A
tulis_db(d2)
sesi(P1)
n2 = nomor_user(baca_db())
cek("1.8 nomor tetap sama setelah dijalankan ulang", n2 == n1, n2)
cek("1.9 nomor tetap sama setelah nama dan nomor WhatsApp diperbarui", n2[A] == "NSB-0001")

# peran berubah lalu kembali: nomor tetap; Nasabah baru tidak memakai ulang nomor
d3 = baca_db()
for u in d3["users"]:
    if u["email"] == C: u["peran"] = "Pengepul"
tulis_db(d3); sesi(P1)
d3b = baca_db()
cek("1.10 akun yang berganti peran tetap menyimpan nomornya (tidak dipakai ulang)", nomor_user(d3b)[C] == "NSB-0003")
for u in d3b["users"]:
    if u["email"] == C: u["peran"] = "Nasabah"
tulis_db(d3b); sesi(P1)
cek("1.11 kembali jadi Nasabah: nomor lama tetap NSB-0003", nomor_user(baca_db())[C] == "NSB-0003")

# nomor ganda / sebagian sudah punya nomor
d4 = data_lama()
d4["users"][1]["nomor"] = "NSB-0007"   # A sudah punya
d4["users"][2]["nomor"] = "NSB-0007"   # B ganda (rusak)
tulis_db(d4); sesi(P1)
n4 = nomor_user(baca_db())
cek("1.12 nomor yang sudah ada dipertahankan, duplikat diganti nomor baru unik", n4[A] == "NSB-0007" and n4[B] not in (None, "NSB-0007") and n4[C] not in (None, n4[B], "NSB-0007"), n4)

# ======================================================================
# 2. Nasabah baru lewat Data Pengguna
# ======================================================================
tulis_db(data_lama())
at = sesi(P1); at = menu(at, "Data Pengguna")


def buat(at, nama, email, peran):
    t = {x.label: x for x in at.text_input}
    t["Nama"].input(nama); t["Email"].input(email)
    next(r for r in at.radio if r.label == "Peran").set_value(peran)
    next(b for b in at.button if b.label == "Buat akun").click()
    return at.run()


at = buat(at, "Nakeisha Aulia Zahra", "nakeisha3@uji.id", "Nasabah")
dn = baca_db(); nn = nomor_user(dn)
cek("2.1 Nasabah baru (nama sama dengan yang lama) otomatis mendapat NSB-0004", nn["nakeisha3@uji.id"] == "NSB-0004", nn)
at = buat(at, "Pengepul Baru", "pengepul2@uji.id", "Pengepul")
at = buat(at, "Pengurus Baru", "pengurus2@uji.id", "Pengurus")
nn = nomor_user(baca_db())
cek("2.2 akun Pengepul dan Pengurus baru tidak mendapat Nomor Nasabah", nn["pengepul2@uji.id"] is None and nn["pengurus2@uji.id"] is None, nn)
at = buat(at, "Nasabah Lagi", "lagi@uji.id", "Nasabah")
nn = nomor_user(baca_db())
cek("2.3 Nasabah berikutnya NSB-0005 (berurutan, tanpa lompat dan tanpa ganda)", nn["lagi@uji.id"] == "NSB-0005", nn)
vals = [v for v in nn.values() if v]
cek("2.4 seluruh nomor unik", len(vals) == len(set(vals)), vals)
at = menu(at, "Data Pengguna")
tb = at.dataframe[0].value
cek("2.5 tabel Data Pengguna menampilkan kolom Nomor Nasabah", "Nomor Nasabah" in tb.columns and "NSB-0004" in set(tb["Nomor Nasabah"]), list(tb.columns))
cek("2.6 kolom lama Data Pengguna tetap ada", all(k in tb.columns for k in ("Nama", "Email", "Peran", "Status", "Login")))

# ======================================================================
# 3. Profil Nasabah / Pengepul
# ======================================================================
tulis_db(data_lama())
at = sesi(A); at = menu(at, "Profil Saya")
cek("3.1 Profil Nasabah A menampilkan Nomor Nasabah NSB-0001", "Nomor Nasabah" in md(at) and "NSB-0001" in md(at))
at = sesi(B); at = menu(at, "Profil Saya")
cek("3.2 Profil Nasabah B (nama sama) menampilkan NSB-0002, bukan NSB-0001", "NSB-0002" in md(at) and "NSB-0001" not in md(at))
cek("3.3 profil tetap memuat Nama, Email, Peran dan form ganti kata sandi", all(k in md(at) for k in ("Nama", "Email", "Peran")) and any(b.label == "Simpan kata sandi baru" for b in at.button))
at = sesi(G); at = menu(at, "Profil Saya")
cek("3.4 Profil Pengepul tidak memuat Nomor Nasabah", "Nomor Nasabah" not in md(at))
at = sesi(A)
for hal in ("Riwayat Setoran", "Saldo Saya", "Riwayat Penarikan"):
    at = menu(at, hal)
    cek(f"3.5 halaman {hal} (Nasabah A) menampilkan nomor miliknya", "NSB-0001" in cap(at) and "NSB-0002" not in cap(at) and not at.exception, at.exception)

# ======================================================================
# 4. Pengelolaan Nasabah oleh Pengurus + pencarian
# ======================================================================
at = sesi(P1); at = menu(at, "Nasabah")
tb = at.dataframe[0].value
cek("4.1 daftar Nasabah menampilkan Nomor Nasabah, Nama, Email, Saldo", list(tb.columns) == ["Nomor Nasabah", "Nama", "Email", "Saldo"], list(tb.columns))
cek("4.2 dua Nasabah bernama sama terlihat berbeda lewat nomor", sorted(tb["Nomor Nasabah"]) == ["NSB-0001", "NSB-0002", "NSB-0003"])


def cari(at, q):
    next(t for t in at.text_input if t.label.startswith("Cari nasabah")).set_value(q)
    return at.run()


at = cari(at, "NSB-0002"); tb = at.dataframe[0].value
cek("4.3 cari berdasarkan Nomor Nasabah (NSB-0002) -> hanya B", list(tb["Email"]) == [B], tb.to_dict())
at = cari(at, "0001"); tb = at.dataframe[0].value
cek("4.4 cari sebagian nomor (0001) -> hanya A", list(tb["Email"]) == [A])
at = cari(at, "nakeisha"); tb = at.dataframe[0].value
cek("4.5 cari berdasarkan nama -> kedua Nakeisha", sorted(tb["Email"]) == [A, B])
at = cari(at, "jihan"); tb = at.dataframe[0].value
cek("4.6 cari nama lain -> hanya Jihan", list(tb["Email"]) == [C])
at = cari(at, "tidak ada"); 
cek("4.7 pencarian kosong menampilkan pesan, tanpa error", not at.exception and any("Tidak ada nasabah" in i.value for i in at.info), at.exception)
at = cari(at, "")
sb = next(s for s in at.selectbox if s.label == "Lihat riwayat")
cek("4.8 pilihan 'Lihat riwayat' memuat nama + nomor", all(("NSB-000" in o) for o in sb.options) and len(sb.options) == 3, sb.options)
sb.select_index(1); at.run()
cek("4.9 riwayat Nasabah B memakai saldo B (Rp6.000 dikurangi 0), bukan A", "Rp6.000" in md(at) and "NSB-0002" in md(at), md(at)[-300:])
sb = next(s for s in at.selectbox if s.label == "Lihat riwayat"); sb.select_index(0); at.run()
cek("4.10 riwayat Nasabah A memakai saldo A (Rp8.000)", "Rp8.000" in md(at) and "NSB-0001" in md(at))

# ======================================================================
# 5. Input Setoran: tombol Tambah Item + pemilihan Nasabah bernama sama
# ======================================================================
tulis_db(data_lama())
at = sesi(P1); at = menu(at, "Input Setoran")
labels = [b.label for b in at.button]
cek("5.1 tombol bertuliskan 'Tambah Item'", "Tambah Item" in labels, labels)
cek("5.2 tulisan lama 'Tambah baris' sudah tidak ada", "Tambah baris" not in labels and "Tambah baris" not in md(at))
tb_item = next(b for b in at.button if b.label == "Tambah Item")
cek("5.3 tombol Tambah Item tetap berikon tambah (+)", tb_item.proto.icon == ":material/add:", tb_item.proto.icon)
cek("5.4 tombol 'Jenis baru' dan 'Hapus' tetap ada", "Jenis baru" in labels and "Hapus" in labels)
n_row = lambda a: sum(1 for s in a.selectbox if s.label == "Jenis")
r0 = n_row(at)
tb_item.click(); at.run()
cek("5.5 klik Tambah Item menambah tepat satu baris rincian", n_row(at) == r0 + 1, (r0, n_row(at)))
next(b for b in at.button if b.label == "Tambah Item").click(); at.run()
cek("5.6 klik lagi -> bertambah satu lagi", n_row(at) == r0 + 2)
sb = next(s for s in at.selectbox if s.label == "Nasabah yang dilayani")
cek("5.7 pilihan Nasabah menampilkan nama + Nomor Nasabah", sb.options[0].endswith("NSB-0001") and sb.options[1].endswith("NSB-0002") and sb.options[0].split(" · ")[0] == sb.options[1].split(" · ")[0], sb.options)

# pilih Nakeisha KEDUA (B) lalu simpan: transaksi harus milik B
at = sesi(P1); at = menu(at, "Input Setoran")
next(s for s in at.selectbox if s.label == "Nasabah yang dilayani").select_index(1); at.run()
next(s for s in at.selectbox if s.label == "Jenis").select("Kardus"); at.run()
next(n for n in at.number_input if n.label == "Jumlah").set_value(4.0); at.run()
next(c for c in at.checkbox if "menyatakan setuju" in c.label).check(); at.run()
b = next(x for x in at.button if x.label == "Simpan & Setujui"); b.click(); at.run()
dd = baca_db()
baru = dd["dep"][-1]
cek("5.8 setoran untuk 'Nakeisha' kedua tersimpan atas email B (tidak tertukar ke A)", baru["email"] == B and baru["nama"] == "Nakeisha Aulia Zahra", baru["email"])
cek("5.9 pesan sukses memuat Nomor Nasabah B", any("NSB-0002" in s.value for s in at.success), [s.value for s in at.success])
at2 = sesi(A); cek("5.11 saldo A tetap Rp8.000", "Rp8.000" in md(at2))
at2 = sesi(B); cek("5.12 saldo B menjadi Rp14.000", "Rp14.000" in md(at2), md(at2)[:300])

# ======================================================================
# 6. Kelola Setoran, Beranda, Penarikan Saldo (Pengurus)
# ======================================================================
at = sesi(P1); at = menu(at, "Kelola Setoran")
lab = [e.label for e in at.expander]
cek("6.1 Kelola Setoran: judul setoran memuat Nomor Nasabah pemilik", any("NSB-0001" in l for l in lab) and sum("NSB-0002" in l for l in lab) == 2 and not at.exception, lab)
at = sesi(P1)
cek("6.2 Beranda Pengurus (tabel pengajuan) memuat nomor pengaju", "NSB-0002" in md(at) and not at.exception)
at = menu(at, "Penarikan Saldo")
cek("6.3 Penarikan Saldo: kartu pengajuan memuat Nomor Nasabah B", "NSB-0002" in md(at))
wa = [u for u in urls(at) if "wa.me/628123450002" in u]
cek("6.4 tautan WhatsApp ke Nasabah B memuat Nomor Nasabah B (bukan A)", wa and "NSB-0002" in teks_wa(wa[0]) and "NSB-0001" not in teks_wa(wa[0]), urls(at))
sb = next(s for s in at.selectbox if s.label == "Nasabah")
cek("6.5 pilihan Nasabah (penarikan langsung) memuat nama + nomor", all("NSB-" in o for o in sb.options), sb.options)
sb.select_index(1); at.run()
next(n for n in at.number_input if n.label.startswith("Jumlah diambil")).set_value(1000); at.run()
next(b for b in at.button if b.label == "Proses penarikan").click(); at.run()
dw = baca_db()["wd"][-1]
cek("6.6 penarikan langsung untuk 'Nakeisha' kedua tercatat atas B", dw["email"] == B and dw["jumlah"] == 1000, dw)
tabs = [x.value for x in at.dataframe]
cek("6.7 tabel riwayat penarikan / pengajuan memuat kolom Nomor Nasabah", sum("Nomor Nasabah" in t.columns for t in tabs) >= 2, [list(t.columns) for t in tabs])

# ======================================================================
# 7. WhatsApp dari akun Nasabah
# ======================================================================
tulis_db(data_lama())
for em, no in ((A, "NSB-0001"), (B, "NSB-0002"), (C, "NSB-0003")):
    at = sesi(em); at = menu(at, "Saldo Saya")
    nominal = next(n for n in at.number_input if n.label.startswith("Nominal"))
    nominal.set_value(1000); at.run()
    ul = [u for u in urls(at) if "wa.me/628111222333" in u]
    ok = bool(ul)
    t = teks_wa(ul[0]) if ul else ""
    lain = {"NSB-0001", "NSB-0002", "NSB-0003"} - {no}
    cek(f"7.1 pesan WhatsApp pengajuan penarikan Nasabah {no}: memuat nomor sendiri, nama, nominal; tanpa nomor orang lain",
        ok and f"Nomor Nasabah: {no}" in t and "Nama Nasabah:" in t and "Rp1.000" in t and not any(x in t for x in lain), t)
print("\n--- contoh isi pesan WhatsApp (Nasabah B) ---")
at = sesi(B); at = menu(at, "Saldo Saya"); next(n for n in at.number_input if n.label.startswith("Nominal")).set_value(1000); at.run()
print(teks_wa([u for u in urls(at) if "wa.me/628111222333" in u][0]))
print("--- selesai contoh ---\n")

# ======================================================================
# 8. Fitur lama tetap jalan: pengajuan lewat aplikasi, login, hak akses
# ======================================================================
at = sesi(B); at = menu(at, "Saldo Saya")
next(n for n in at.number_input if n.label.startswith("Nominal")).set_value(500); at.run()
cek("8.1 tombol 'Kirim pengajuan' tetap aktif/berfungsi", any(b.label == "Kirim pengajuan" for b in at.button))
at = sesi(G)
cek("8.2 Pengepul tetap hanya punya menu Pengepul (hak akses tidak berubah)", [o for o in at.sidebar.radio[0].options if "Nasabah" in o or "Setoran" in o] == [], at.sidebar.radio[0].options)
at = sesi(A)
cek("8.3 Nasabah tetap tidak punya menu Pengurus", not any(("Input Setoran" in o or "Data Pengguna" in o) for o in at.sidebar.radio[0].options))
at = sesi(None)
cek("8.4 tanpa login tampil halaman awal (Intro), bukan dashboard", any(b.label == "Masuk ke Aplikasi" for b in at.button) and not at.sidebar.radio and not at.exception)

# Laporan
tulis_db(data_lama())
at = sesi(P1); at = menu(at, "Laporan")
sb = next(s for s in at.selectbox if s.label == "Jenis laporan")
sb.select("Saldo nasabah"); at.run()
tb = at.dataframe[0].value
cek("8.5 Laporan 'Saldo nasabah' membedakan dua nama sama lewat Nomor_Nasabah", sorted(tb["Nomor_Nasabah"]) == ["NSB-0001", "NSB-0002", "NSB-0003"], tb.to_dict())

# ======================================================================
# 9. Mode Demo
# ======================================================================
tulis_db(data_lama()); prod_sebelum = baca_db()
at = AppTest.from_file(APP, default_timeout=120).run()
next(b for b in at.button if b.label == "Masuk ke Aplikasi").click(); at.run()  # penyesuaian alur Intro
next(b for b in at.button if b.label == "Masuk sebagai Demo").click(); at.run()
at = menu(at, "Nasabah")
tb = at.dataframe[0].value
nom = list(tb["Nomor Nasabah"])
cek("9.1 Mode Demo: seluruh Nasabah demo mendapat nomor unik", len(nom) >= 3 and all(n.startswith("NSB-") for n in nom) and len(set(nom)) == len(nom), nom)
prod_sesudah = baca_db()
cek("9.2 data demo tidak menyentuh database produksi (setoran, penarikan, pengajuan, pengguna sama persis)", all(prod_sesudah[k] == prod_sebelum[k] or k == "users" for k in ("dep", "wd", "wr", "sales", "exp")) and [u["email"] for u in prod_sesudah["users"]] == [u["email"] for u in prod_sebelum["users"]])

# ======================================================================
# 10. Unit: pastikan_nomor tidak mengubah data bila sudah lengkap
# ======================================================================
tulis_db(data_lama()); sesi(P1)
satu = baca_db()
tulis_db(satu); sesi(P1)
cek("10.1 menjalankan ulang pada data yang sudah bernomor tidak mengubah apa pun pada pengguna", baca_db()["users"] == satu["users"])

tot, lulus = len(HASIL), sum(1 for _, o in HASIL if o)
print(f"\nTOTAL {tot} uji, lulus {lulus}, gagal {tot - lulus}")
sys.exit(0 if tot == lulus else 1)
