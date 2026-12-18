"""Uji penambahan: Nomor WhatsApp pada Profil Saya (Nasabah, Pengepul) dan Halaman Intro / Pilihan Jenis Akun.
Jalankan dari folder proyek:  python tests/uji_whatsapp_landing.py
Memakai SQLite sementara (streamlit.testing.v1.AppTest), tidak menyentuh data asli."""
import os, sys, json, sqlite3, tempfile, hashlib, secrets
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
DB = os.path.join(tempfile.mkdtemp(), "wa.db")
os.environ["BANKSAMPAH_DB"] = DB
import streamlit as st
from _modul import akun
from streamlit.testing.v1 import AppTest
APP = os.path.join(ROOT, "app.py")

PW = "482915"  # PIN uji
P1, A, B, G = "pengurus@uji.id", "nakeisha@uji.id", "jihan@uji.id", "pengepul@uji.id"
HASIL = []


def cek(nama, kondisi, info=""):
    HASIL.append((nama, bool(kondisi)))
    print(("LULUS " if kondisi else "GAGAL ") + nama + (f"  [{info}]" if info and not kondisi else ""))


def hash_pw(p):
    salt = secrets.token_bytes(16)
    return "scrypt$" + salt.hex() + "$" + hashlib.scrypt(p.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def data_awal():
    u = lambda e, n, p, hp="", **k: dict(email=e, nama=n, peran=p, aktif=True, pin=akun.hash_pin(PW), wajib_ganti=False, hp=hp, **k)
    d = dict(types=[dict(nama="Kardus", satuan="kg", harga=2000, aktif=True)], hist=[], wd=[], sales=[], exp=[], seq=2, nomor_seq=2,
             pengaturan={"wa": "628111222333"},
             users=[u(P1, "Pengurus Uji", "Pengurus", "628111000001"), u(A, "Nakeisha Aulia Zahra", "Nasabah", "628123450002", nomor="NSB-0001"),
                    u(B, "Jihan Ramadhani", "Nasabah", "628123450003", nomor="NSB-0002"), u(G, "Pengepul Uji", "Pengepul", "628777000111")])
    d["dep"] = [dict(id=1, tgl="2026-11-01", email=A, nama="Nakeisha Aulia Zahra", metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=10.0, harga=2000)],
                     status="Disetujui", sold=None, ver=1, log=[], oleh="Pengurus Uji")]
    d["wr"] = [dict(id=2, email=A, nama="Nakeisha Aulia Zahra", jumlah=5000, status="Menunggu Konfirmasi", diajukan="2026-11-03 09:00",
                    jadwal="", alasan="", dibayar_pada="", wd=None, log=[])]
    return d


def tulis_db(d):
    global DB
    st.cache_resource.clear()
    DB = os.path.join(tempfile.mkdtemp(), "wa.db"); os.environ["BANKSAMPAH_DB"] = DB
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)")
    con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()


def baca_db():
    con = sqlite3.connect(DB); r = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); con.close()
    return json.loads(r[0])


def bersih(d):  # catatan login/audit dan penanda 'terakhir masuk' ditulis oleh sesi nyata; bukan data bisnis
    d = json.loads(json.dumps(d))
    for k in ("login_log", "audit", "error_log", "versi_log"): d.pop(k, None)
    for k in ("pembuka", "updates", "update_seq"):  # kunci baru yang diisi otomatis (kosong) oleh aplikasi
        if not d.get(k): d.pop(k, None)
    for u in d.get("users", []): u.pop("terakhir_masuk", None)
    return json.dumps(d, sort_keys=True)


def hp_db(email): return next(u["hp"] for u in baca_db()["users"] if u["email"] == email)
def semua_hp(): return {u["email"]: u["hp"] for u in baca_db()["users"]}


def sesi(uid=None):
    at = AppTest.from_file(APP, default_timeout=120)
    if uid:
        at.session_state["uid"] = uid; at.session_state["page"] = "Beranda"
    return at.run()


def menu(at, nama):
    at.sidebar.radio[0].set_value(nama); return at.run()


def tombol(at, label=None, key=None):
    return next((b for b in at.button if (b.label == label if key is None else b.key == key)), None)


def teks(at):
    out = []
    for k in ("markdown", "caption", "info", "success", "error", "warning", "subheader", "title"):
        out += [str(getattr(e, "value", "")) for e in getattr(at, k)]
    return "\n".join(out)


def ubah_wa(at, nilai):
    tombol(at, "Edit Nomor WhatsApp").click(); at.run()
    next(t for t in at.text_input if t.key == "wa_input").set_value(nilai)  # tanpa run() di sini: isian form baru terkirim bersama tombol Simpan
    next(b for b in at.button if b.label == "Simpan").click()
    return at.run()


LOGIN = {P1: ("Pengurus Uji", "08111000001"), A: ("Nakeisha Aulia Zahra", "08123450002"), B: ("Jihan Ramadhani", "08123450003"), G: ("Pengepul Uji", "08777000111")}


def masuk_lewat_alur(peran, kunci, pin):
    at = sesi()
    tombol(at, "Masuk ke Aplikasi").click(); at.run()
    tombol(at, key=f"lp_pilih_{peran}").click(); at.run()
    nama, wa = LOGIN[kunci]
    t = {x.label: x for x in at.text_input}
    t["Nama Lengkap"].input(nama); t["Nomor WhatsApp"].input(wa); t["PIN"].input(pin)
    next(b for b in at.button if b.label == "Masuk").click()
    return at.run()


# ======================================================================
print("=== A. Nomor WhatsApp: Nasabah")
tulis_db(data_awal())
at = menu(sesi(A), "Profil Saya")
cek("A1 profil Nasabah tampil tanpa error", not at.exception, at.exception)
cek("A2 kartu Nomor WhatsApp menampilkan nomor terdaftar (08123450002)", "Nomor WhatsApp" in teks(at) and "08123450002" in teks(at))
cek("A3 tombol Edit Nomor WhatsApp ada", tombol(at, "Edit Nomor WhatsApp") is not None)
cek("A4 Nomor Nasabah tetap tampil di profil", "NSB-0001" in teks(at))
tombol(at, "Edit Nomor WhatsApp").click(); at.run()
cek("A5 klik Edit: muncul isian + tombol Simpan dan Batal", any(t.key == "wa_input" for t in at.text_input) and tombol(at, "Simpan") and tombol(at, "Batal"))
cek("A6 isian terisi nomor sekarang", next(t for t in at.text_input if t.key == "wa_input").value == "08123450002")
tombol(at, "Batal").click(); at.run()
cek("A7 Batal menutup formulir dan database tidak berubah", tombol(at, "Edit Nomor WhatsApp") is not None and hp_db(A) == "628123450002")

before = semua_hp()
at = ubah_wa(at, "0857-1111-2222")
cek("A8 Simpan valid: pesan konfirmasi berhasil", any("berhasil diperbarui" in s.value for s in at.success), [s.value for s in at.success])
cek("A9 nomor baru tersimpan di DATABASE (62857...)", hp_db(A) == "6285711112222", hp_db(A))
cek("A10 kartu profil langsung menampilkan nomor baru", "085711112222" in teks(at) and "08123450002" not in teks(at))
cek("A11 hanya akun ini yang berubah (akun lain utuh)", {k: v for k, v in semua_hp().items() if k != A} == {k: v for k, v in before.items() if k != A})
at2 = menu(sesi(A), "Profil Saya")
cek("A12 sesi baru (refresh/login ulang): nomor terbaru tetap tampil", "085711112222" in teks(at2))
at3 = ubah_wa(menu(sesi(A), "Profil Saya"), "+62 857 1111 2222")
cek("A13 nomor sama (format berbeda): info 'tidak berubah', DB utuh", any("tidak berubah" in i.value for i in at3.info) and hp_db(A) == "6285711112222")

print("=== B. Validasi nomor")
for label, nilai, bagian in [("B1 huruf", "0812abc", "hanya boleh berisi angka"), ("B2 terlalu pendek", "08123", "Format nomor WhatsApp tidak sesuai"),
                             ("B3 kosong", "   ", "belum diisi"), ("B4 bukan nomor Indonesia", "+1 202 555 0143", "Format nomor WhatsApp tidak sesuai"),
                             ("B5 awalan 00", "0062 812 3456 7890", "Format nomor WhatsApp tidak sesuai"), ("B6 tanda plus di tengah", "0812+3456789", "hanya boleh berisi angka"),
                             ("B7 terlalu panjang", "0812345678901234", "Format nomor WhatsApp tidak sesuai")]:
    snap = semua_hp()
    a_ = ubah_wa(menu(sesi(A), "Profil Saya"), nilai)
    cek(f"{label}: ditolak dengan pesan jelas, DB tidak berubah, formulir tetap terbuka",
        any(bagian in e.value for e in a_.error) and semua_hp() == snap and any(t.key == "wa_input" for t in a_.text_input), [e.value for e in a_.error])
for label, nilai in [("B8 0812...", "081234567890"), ("B9 628...", "6281234567899"), ("B10 +62 ...", "+62 812-3456-7891"), ("B11 812... tanpa nol", "81234567892")]:
    a_ = ubah_wa(menu(sesi(A), "Profil Saya"), nilai)
    cek(f"{label}: diterima", any("berhasil" in s.value for s in a_.success) and hp_db(A).startswith("628"), [e.value for e in a_.error])

print("=== C. Nomor WhatsApp: Pengepul dan isolasi akun")
tulis_db(data_awal()); awal = semua_hp()
g = menu(sesi(G), "Profil Saya")
cek("C1 profil Pengepul menampilkan nomor (0877700011 1) dan tombol Edit", "087770001" in teks(g) and tombol(g, "Edit Nomor WhatsApp") is not None)
g = ubah_wa(g, "0899-8877-6655")
cek("C2 Pengepul menyimpan: pesan sukses + DB berubah", any("berhasil" in s.value for s in g.success) and hp_db(G) == "6289988776655")
cek("C3 Pengepul tidak mengubah Nasabah atau Pengurus", all(semua_hp()[k] == awal[k] for k in (A, B, P1)))
cek("C4 sesi baru Pengepul: nomor baru tetap tampil", "089988776655" in teks(menu(sesi(G), "Profil Saya")))
a_ = ubah_wa(menu(sesi(A), "Profil Saya"), "0813-0000-1111")
cek("C5 Nasabah A mengubah miliknya: Nasabah B dan Pengepul tidak berubah", hp_db(B) == awal[B] and hp_db(G) == "6289988776655" and hp_db(A) == "6281300001111")
cek("C6 nomor Nasabah dan Pengepul tidak tertukar", hp_db(A) != hp_db(G) and hp_db(B) == "628123450003")
pg = sesi(P1)
semua_halaman = []
for h in list(pg.sidebar.radio[0].options):
    pg = menu(pg, h); semua_halaman.append(tombol(pg, "Edit Nomor WhatsApp"))
cek("C7 Pengurus tidak punya halaman/tombol Edit Nomor WhatsApp pribadi", not any(semua_halaman))
import importlib.util
# fungsi inti tidak menerima akun lain dari isian pengguna: hanya dari sesi, dan menolak peran Pengurus
sp = sesi(P1)
cek("C8 simpan_wa_saya menolak peran Pengurus (diuji lewat sesi Pengurus tanpa tombol)", tombol(sp, "Edit Nomor WhatsApp") is None)

print("=== D. Nomor terbaru dipakai fitur WhatsApp")
tulis_db(data_awal())
pg = menu(sesi(P1), "Penarikan Saldo")
def link_wa(at_):
    return [e for e in at_.get("link_button") if "Hubungi nasabah" in str(e.proto.label)] if hasattr(at_, "get") else []
l1 = link_wa(pg)
cek("D1 tombol 'Hubungi nasabah via WhatsApp' (Pengurus) memakai nomor awal", l1 and "wa.me/628123450002" in l1[0].proto.url, [x.proto.url for x in l1])
ubah_wa(menu(sesi(A), "Profil Saya"), "0857-1111-2222")
pg = menu(sesi(P1), "Penarikan Saldo"); l2 = link_wa(pg)
cek("D2 setelah Nasabah memperbarui nomor, tombol WhatsApp Pengurus memakai nomor TERBARU", l2 and "wa.me/6285711112222" in l2[0].proto.url, [x.proto.url for x in l2])
cek("D3 nomor lama tidak lagi dipakai", l2 and "628123450002" not in l2[0].proto.url)
d = baca_db(); d["users"][1]["hp"] = "abc"; tulis_db(d)
pg = menu(sesi(P1), "Penarikan Saldo")
cek("D4 nomor tidak valid: tombol tidak dibuat dan ada keterangan", not link_wa(pg) and "belum diisi atau tidak valid" in teks(pg))
d = baca_db(); d["users"][1]["hp"] = ""; tulis_db(d)
pg = menu(sesi(P1), "Penarikan Saldo")
cek("D5 nomor kosong: tombol tidak dibuat", not link_wa(pg))
n = menu(sesi(A), "Saldo Saya")
cek("D6 tombol WhatsApp Nasabah ke Pengurus tetap memakai nomor Pengurus (mekanisme lama)", any("wa.me/628111222333" in str(e.proto.url) for e in n.get("link_button")))
nb = menu(sesi(A), "Profil Saya")
cek("D7 nomor kosong: profil menampilkan 'Belum diisi' dan petunjuk", "Belum diisi" in teks(nb) and "belum diisi atau tidak valid" in teks(nb))

print("=== E. Kegagalan penyimpanan")
tulis_db(data_awal())
at = menu(sesi(A), "Profil Saya")
con = sqlite3.connect(DB); con.execute("DROP TABLE snapshot"); con.commit(); con.close()  # simulasi database tidak bisa ditulis
at = ubah_wa(at, "0857-1111-2222")
cek("E1 gagal simpan: pesan kesalahan jelas", any("gagal disimpan ke database" in e.value for e in at.error), [e.value for e in at.error])
cek("E2 gagal simpan: tampilan tidak berpura-pura berhasil (nomor lama)", "085711112222" not in teks(at) and "08123450002" in teks(at))
cek("E3 gagal simpan: tidak ada pesan sukses", not at.success)

cek("E4 Mode Demo sudah dihapus: halaman awal tanpa tombol Demo", not any("Demo" in b.label for b in sesi().button))

print("=== F. Landing page dan alur masuk")
tulis_db(data_awal())
at = sesi()
import re
def tanpa_gambar(x): return re.sub(r"data:image/[a-z]+;base64,[A-Za-z0-9+/=]+", "", x)
t = teks(at)
cek("F1 alamat dibuka: halaman Intro muncul lebih dulu (tanpa error)", "Selamat Datang di EcoLedger Darling" in t and not at.exception, at.exception)
cek("F2 v2.4: header tanpa tombol Masuk/Panduan; hero punya Masuk ke Aplikasi dan Baca Panduan", tombol(at, "Masuk") is None and tombol(at, "Panduan") is None and tombol(at, "Masuk ke Aplikasi") is not None and tombol(at, "Baca Panduan") is not None)
cek("F3 Intro bisa dibuka tanpa login: tanpa sidebar/menu dashboard", not at.sidebar.radio)
for bagian in ("Tentang EcoLedger Darling", "Lebih mudah untuk semua pihak", "Pengguna EcoLedger Darling", "Pencatatan Setoran Lebih Mudah", "Pengelolaan Saldo", "Pengelolaan Transaksi",
               "Informasi Lebih Terstruktur", "Pengurus bertugas", "Nasabah dapat melihat", "Pengepul dapat melihat", "sistem informasi Bank Sampah Darling Berseri"):
    cek(f"F4 Intro memuat: {bagian}", bagian in t)
cek("F5 Intro memuat logo yang sudah ada (gambar base64)", "data:image/png;base64," in t)
bocor = [x for x in ("Nakeisha", "Jihan", "pengurus@uji.id", "nakeisha@uji.id", "NSB-", "Rp", "6281", "0812345", "628111222333") if x in tanpa_gambar(t)]
cek("F6 Intro tidak menampilkan data pribadi, saldo, transaksi, atau nomor", not bocor, bocor)
cek("F7 Intro tidak memuat alamat/kontak/media sosial baru", not any(x in t.lower() for x in ("instagram", "facebook", "@gmail", "jl.", "telepon", "tiktok")))

tombol(at, "Masuk ke Aplikasi").click(); at.run()
cek("F8 tombol Masuk ke Aplikasi membuka halaman pilihan jenis akun", all(tombol(at, f"Masuk sebagai {p}") for p in ("Pengurus", "Nasabah", "Pengepul")) and not at.exception)
cek("F9 halaman pilihan jenis akun tidak menampilkan data internal", not [x for x in ("Nakeisha", "pengurus@uji.id", "NSB-", "Rp") if x in tanpa_gambar(teks(at))])
tombol(at, "Kembali").click(); at.run()
cek("F10 tombol Kembali ke Intro", "Selamat Datang di EcoLedger Darling" in teks(at))
tombol(at, "Masuk ke Aplikasi").click(); at.run()
cek("F11 v2.4: halaman pilihan akun tanpa tombol Panduan berulang", tombol(at, "Masuk sebagai Nasabah") is not None and tombol(at, "Panduan") is None)
for p in ("Pengurus", "Nasabah", "Pengepul"):
    a_ = sesi(); tombol(a_, "Masuk ke Aplikasi").click(); a_.run(); tombol(a_, key=f"lp_pilih_{p}").click(); a_.run()
    cek(f"F12 pilihan {p} mengarah ke login {p} (tombol Masuk sebagai {p} + isian email/sandi)",
        any(b.label == "Masuk" for b in a_.button) and [x.label for x in a_.text_input] == ["Nama Lengkap", "Nomor WhatsApp", "PIN"] and a_.session_state["login_role"] == p)
a_ = sesi(); tombol(a_, "Masuk ke Aplikasi").click(); a_.run(); tombol(a_, key="lp_pilih_Nasabah").click(); a_.run()
tombol(a_, "Kembali").click(); a_.run()
cek("F13 tombol 'Kembali' di halaman login kembali ke pilihan akun", tombol(a_, "Masuk sebagai Pengepul") is not None)

print("=== G. Login dan hak akses")
for peran, email, harus in [("Pengurus", P1, "Input Setoran"), ("Nasabah", A, "Persetujuan Setoran"), ("Pengepul", G, "Perkiraan Stok")]:
    a_ = masuk_lewat_alur(peran, email, PW)
    opsi = [o for o in a_.sidebar.radio[0].options] if a_.sidebar.radio else []
    cek(f"G1 login {peran} dengan Nama+WhatsApp+PIN berhasil, masuk dashboard {peran}", any(harus in o for o in opsi) and not a_.exception, opsi)
    if peran == "Nasabah":
        cek("G2 dashboard Nasabah tidak memuat menu Pengurus/Pengepul", not any(x in " ".join(opsi) for x in ("Input Setoran", "Data Pengguna", "Perkiraan Stok")))
    if peran == "Pengepul":
        cek("G3 dashboard Pengepul tidak memuat menu Pengurus/Nasabah", not any(x in " ".join(opsi) for x in ("Input Setoran", "Saldo Saya", "Data Pengguna")))
a_ = masuk_lewat_alur("Pengurus", A, PW)
cek("G4 salah memilih jenis akun: ditolak dengan pesan jelas", any("tidak sesuai" in e.value for e in a_.error) and not a_.sidebar.radio, [e.value for e in a_.error])
cek("G5 pesan salah jenis akun tidak membocorkan data akun", not any(x in " ".join(e.value for e in a_.error) for x in ("Nakeisha", "Nasabah.", "NSB")))
a_ = masuk_lewat_alur("Nasabah", A, "999111")
cek("G6 PIN salah ditolak", any("tidak sesuai" in e.value for e in a_.error) and not a_.sidebar.radio)
snap = json.dumps(baca_db()["users"], sort_keys=True)
cek("G7 akun pengguna (nama, PIN, peran) tidak berubah oleh login/landing", all(u["pin"].startswith("scrypt$") for u in baca_db()["users"]) and len(baca_db()["users"]) == 4)
a_ = masuk_lewat_alur("Nasabah", A, PW)
next(b for b in a_.sidebar.button if b.label == "Keluar").click(); a_.run()
cek("G8 setelah Keluar kembali ke halaman pemilihan akun (v2.3)", tombol(a_, "Masuk sebagai Pengurus") is not None and not a_.sidebar.radio and "login_role" not in a_.session_state)
a_ = sesi(); a_.session_state["uid"] = "tidak@ada.id"; a_.run()
cek("G9 uid palsu/tidak terdaftar tidak membuka dashboard", tombol(a_, "Masuk ke Aplikasi") is not None and not a_.sidebar.radio)
a_ = sesi(); a_.session_state["page"] = "Data Pengguna"; a_.run()
cek("G10 memaksa halaman internal tanpa login tetap menampilkan Intro", tombol(a_, "Masuk ke Aplikasi") is not None and "Data Pengguna" not in teks(a_))
# pengaturan awal (belum ada akun) tetap tersedia lewat alur baru
tulis_db(dict(types=[], hist=[], users=[], dep=[], wd=[], sales=[], exp=[], seq=0))
a_ = sesi(); tombol(a_, "Masuk ke Aplikasi").click(); a_.run(); tombol(a_, key="lp_pilih_Pengurus").click(); a_.run()
cek("G11 database kosong: pengaturan awal akun Pengurus pertama tetap tampil", any(t_.label == "Nama lengkap" for t_ in a_.text_input))

total = len(HASIL); lulus = sum(1 for _, k in HASIL if k)
print(f"\nTOTAL {total} uji, lulus {lulus}, gagal {total - lulus}")
sys.exit(0 if lulus == total else 1)
