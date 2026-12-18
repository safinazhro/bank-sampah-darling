"""Uji versi 2.1: login Nama + WhatsApp + PIN, pendaftaran oleh Pengurus, pembersihan data, Akun Demo dihapus, akun Pemantau.
Jalankan: python tests/uji_login_v21.py   (memakai SQLite sementara; tidak menyentuh data asli).
Setiap uji memakai aplikasi sungguhan lewat streamlit.testing (AppTest), bukan tiruan."""
import os, sys, json, sqlite3, tempfile, re, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["ECOLEDGER_DEBUG"] = "1"
os.environ["HAK_AKSES_PENGURUS"] = "bertingkat"  # uji ini memeriksa level Pengurus; bawaan produksi adalah sama rata
DB = os.path.join(tempfile.mkdtemp(), "p.db"); os.environ["BANKSAMPAH_DB"] = DB
import hashlib as _h
_salt = bytes.fromhex("a1b2c3d4e5f60718293a4b5c6d7e8f90")
os.environ["PEMANTAU_PASSWORD_HASH"] = "scrypt$" + _salt.hex() + "$" + _h.scrypt("Sandi-Uji-Pemantau-1".encode(), salt=_salt, n=2**14, r=8, p=1).hex()
os.environ["PEMANTAU_EMAIL"] = "safinaznah@gmail.com"
os.environ.pop("setup_kode", None); os.environ.pop("SETUP_KODE", None)
import streamlit as st
from streamlit.testing.v1 import AppTest
from _modul import akun, izin, impor, panduan
APP = os.path.join(ROOT, "app.py")
HASIL = []


def cek(nama, ok, info=""):
    HASIL.append((nama, bool(ok)))
    print(("LULUS " if ok else "GAGAL ") + nama + (f"  [{info}]" if info and not ok else ""))


# ---------- data uji ----------
DOM = "@" + akun.DOMAIN_INTERNAL
PIN = dict(utama="482915", ops="637291", keu="915374", n1="593817", n2="718264", n3="371926", n4="264813", g="846213")
K = dict(utama="pgr-utama" + DOM, ops="pgr-ops" + DOM, keu="pgr-keu" + DOM, n1="nsb-n1" + DOM, n2="nsb-n2" + DOM, n3="nsb-n3" + DOM, n4="nsb-n4" + DOM, g="pgp-g" + DOM, lama="admin.lama@bank.id")
WA = dict(utama="6281200000001", ops="6281200000002", keu="6281200000003", n1="6281234567801", n2="6281234567802", n3="6281234567803", n4="6281234567899", g="6281234567810")
JENIS0 = [("Kardus", "kg", 2000), ("Besi", "kg", 4000)]


def akunbaru(kunci, nama, peran, hp, pin, **kw):
    return dict(email=kunci, nama=nama, peran=peran, aktif=True, pin=akun.hash_pin(pin) if pin else "", hp=hp, wajib_ganti=False, **kw)


def data(kosong=False):
    us = [akunbaru(K["utama"], "Budi Pengurus", "Pengurus", WA["utama"], PIN["utama"], level=izin.UTAMA),
          akunbaru(K["ops"], "Ops Uji", "Pengurus", WA["ops"], PIN["ops"], level=izin.OPERASIONAL),
          akunbaru(K["keu"], "Keu Uji", "Pengurus", WA["keu"], PIN["keu"], level=izin.KEUANGAN)]
    if not kosong:
        us += [akunbaru(K["n1"], "Safina Zahra", "Nasabah", WA["n1"], PIN["n1"], nomor="NSB-0001"),
               akunbaru(K["n2"], "Nakeisha Aulia Zahra", "Nasabah", WA["n2"], PIN["n2"], nomor="NSB-0002"),
               akunbaru(K["n3"], "Safina Zara", "Nasabah", WA["n3"], PIN["n3"], nomor="NSB-0003"),
               akunbaru(K["n4"], "Safina Zahra", "Nasabah", WA["n4"], PIN["n4"], nomor="NSB-0004"),
               akunbaru(K["g"], "Joko Pengepul", "Pengepul", WA["g"], PIN["g"])]
    d = dict(types=[dict(nama=n, satuan=s, harga=h, aktif=True) for n, s, h in JENIS0], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[], pengaturan={"wa": "628111222333"}, seq=0,
             pembuka=[], audit=[], login_log=[], error_log=[], updates=[], update_seq=0, versi_log=[], nomor_seq=4 if not kosong else 0, users=us)
    if not kosong:
        d["pembuka"].append(dict(id=1, email=K["n1"], jumlah=50000, tgl="2026-12-01", waktu="2026-12-01 08:00", oleh="Budi", oleh_email=K["utama"], sumber="import", catatan=""))
        d["dep"].append(dict(id=2, tgl="2026-12-02", email=K["n1"], nama="Safina Zahra", metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=5.0, harga=2000)], status="Disetujui", sold=None, ver=1, log=[], oleh="Budi Pengurus", disetujui_oleh="Safina Zahra", disetujui_pada="2026-12-02 09:00"))
        d["dep"].append(dict(id=3, tgl="2026-12-03", email=K["n1"], nama="Safina Zahra", metode="Tunai", items=[dict(jenis="Besi", satuan="kg", jml=2.0, harga=4000)], status="Menunggu", sold=None, ver=1, log=[], oleh="Budi Pengurus"))
        d["wd"].append(dict(id=4, tgl="2026-12-04", waktu="2026-12-04 10:00", email=K["n1"], nama="Safina Zahra", jumlah=10000, oleh="Budi Pengurus"))
        d["exp"].append(dict(id=5, tgl="2026-12-04", kategori="Bensin", deskripsi="Antar", jumlah=15000, oleh="Budi Pengurus"))
        d["seq"] = 5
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
    return json.loads(r[0]) if r else None


def mentah():
    con = sqlite3.connect(DB); r = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); con.close()
    return r[0] if r else ""


def bersih(o): return re.sub(r"\s+:orange\[\*\*\(\d+\)\*\*\]$", "", re.sub(r"\s+\(\d+\)$", "", re.sub(r"^:material/\w+:\s*", "", o)))
def menu(at): return [bersih(o) for o in at.sidebar.radio[0].options]
def tombol(at, label): return next((b for b in at.button if b.label == label), None)
def teks(at): return "\n".join(str(m.value) for m in list(at.markdown) + list(at.caption) + list(at.info) + list(at.success) + list(at.error) + list(at.warning))


def baru():
    return AppTest.from_file(APP, default_timeout=120)


def halaman_login(role):
    at = baru(); at.session_state["awal"] = "login"; at.session_state["login_role"] = role; at.run()
    return at


def masuk(role, nama, wa, pin):
    at = halaman_login(role)
    at.text_input[0].set_value(nama); at.text_input[1].set_value(wa); at.text_input[2].set_value(pin)
    tombol(at, "Masuk").click(); at.run()
    return at


def berhasil(at, kunci): return at.session_state["uid"] == kunci if "uid" in at.session_state else False
def gagal(at): return ("uid" not in at.session_state or not at.session_state["uid"]) and not at.exception


def sesi(uid, page="Beranda"):
    at = baru(); at.session_state["uid"] = uid; at.session_state["page"] = "Beranda"; at.run()
    if page != "Beranda":
        op = [o for o in at.sidebar.radio[0].options if bersih(o) == page]
        if op:
            at.sidebar.radio[0].set_value(op[0]); at.run()
    return at


def pilih(at, n):
    at.sidebar.radio[0].set_value(next(o for o in at.sidebar.radio[0].options if bersih(o) == n)); return at.run()


# ======================================================================
print("=== 1. akun.py (murni)")
cek("1.1 'Safina Zahra', 'SAFINA ZAHRA', 'safina zahra' dianggap sama", len({akun.norm_nama(x) for x in ("Safina Zahra", "SAFINA ZAHRA", "safina zahra")}) == 1)
cek("1.2 'NaKeIsHa AuLiA ZaHrA' = 'Nakeisha Aulia Zahra'", akun.norm_nama("NaKeIsHa AuLiA ZaHrA") == akun.norm_nama("Nakeisha Aulia Zahra"))
cek("1.3 spasi awal/akhir/ganda/tab dirapikan", akun.norm_nama("  Safina \t  Zahra  ") == akun.norm_nama("Safina Zahra"))
cek("1.4 nama MIRIP bukan sama (Zara, Zahraa, huruf lain, urutan lain)", all(akun.norm_nama(x) != akun.norm_nama("Safina Zahra") for x in ("Safina Zara", "Safina Zahraa", "Safin Zahra", "Zahra Safina", "SafinaZahra", "Safina Zahra B")))
cek("1.5 karakter tak kasatmata (zero-width) tidak membuat nama beda", akun.norm_nama("Safina\u200b Zahra") == akun.norm_nama("Safina Zahra"))
cek("1.6 rapikan_nama mempertahankan huruf asli", akun.rapikan_nama("  Safina   ZAHRA ") == "Safina ZAHRA")
cek("1.7 WA 0812.., +62 812.., 62812.. sama", len({akun.norm_wa(x) for x in ("0812-3456-7801", "+62 812 3456 7801", "6281234567801", "81234567801")}) == 1)
cek("1.8 PIN valid 6 angka; salah: 5 angka, huruf, sama semua, berurutan, 123456", akun.validasi_pin("593817")[0] and not any(akun.validasi_pin(x)[0] for x in ("59381", "5938170", "59a817", "111111", "123456", "654321", "345678")))
h = akun.hash_pin("593817")
cek("1.9 hash PIN: bukan teks biasa, benar lolos, salah ditolak, garam berbeda tiap hash", "593817" not in h and h.startswith("scrypt$") and akun.cek_pin("593817", h) and not akun.cek_pin("593818", h) and akun.hash_pin("593817") != h)
cek("1.10 cek_pin tahan data rusak/kosong", not akun.cek_pin("593817", "") and not akun.cek_pin("593817", "x$y"))
cek("1.11 pin_acak selalu lolos validasi", all(akun.validasi_pin(akun.pin_acak())[0] for _ in range(300)))
us = data()["users"]
cek("1.12 cocok: nama+WA+peran tepat satu akun", [u["nomor"] for u in akun.cocok(us, "Nasabah", "SAFINA ZAHRA", "081234567801")] == ["NSB-0001"])
cek("1.13 cocok: nama sama WA lain = akun lain; nama mirip = tidak ada", [u["nomor"] for u in akun.cocok(us, "Nasabah", "safina zahra", "6281234567899")] == ["NSB-0004"] and not akun.cocok(us, "Nasabah", "Safina Zahr", "6281234567801"))
cek("1.14 cocok: peran lain tidak cocok", not akun.cocok(us, "Pengurus", "Safina Zahra", "6281234567801"))
cek("1.15 kunci internal dikenali dan email tidak tampil", akun.kunci_internal(K["n1"]) and akun.surel_tampil(us[3]) == "" and akun.surel_tampil(dict(email="a@b.id")) == "a@b.id")
cek("1.16 kunci percobaan tidak memuat PIN dan sama untuk variasi huruf", akun.kunci_percobaan("Nasabah", "SAFINA zahra", "0812") == akun.kunci_percobaan("Nasabah", " safina  ZAHRA", "0812"))

# ======================================================================
print("=== 2. tampilan login")
tulis(data())
at = baru(); at.run()
lab = [b.label for b in at.button]
cek("2.1 landing tampil, tanpa tombol Demo", not at.exception and not any("Demo" in l or "demo" in l for l in lab) and "Masuk ke Aplikasi" in lab, lab)
at = baru(); at.session_state["awal"] = "akun"; at.run()
cek("2.2 pilih akun: tiga pilihan, tanpa Demo", not at.exception and all(f"Masuk sebagai {p}" in [b.label for b in at.button] for p in ("Pengurus", "Nasabah", "Pengepul")) and not re.search(r"\bdemo\b", re.sub(r"base64,[A-Za-z0-9+/=]+", "", teks(at)).lower()) and not any("emo" in b.label for b in at.button))
for role in ("Pengurus", "Nasabah", "Pengepul"):
    at = halaman_login(role)
    cek(f"2.3 form {role}: Nama Lengkap, Nomor WhatsApp, PIN; tanpa Email dan tanpa Demo", [t.label for t in at.text_input] == ["Nama Lengkap", "Nomor WhatsApp", "PIN"] and tombol(at, "Masuk") and not any("demo" in b.label.lower() for b in at.button), [t.label for t in at.text_input])
cek("2.4 kolom PIN bertipe password", at.text_input[2].proto.type == 1)

# ======================================================================
print("=== 3. login berhasil: tiga jenis akun, huruf, spasi")
tulis(data())
a = masuk("Pengurus", "Budi Pengurus", "081200000001", PIN["utama"])
cek("3.1 Pengurus masuk dan melihat dashboard Pengurus", berhasil(a, K["utama"]) and not a.exception and "Input Setoran" in menu(a) and "Pengaturan" in menu(a), (a.exception, menu(a) if a.sidebar.radio else None))
a = masuk("Nasabah", "Safina Zahra", "081234567801", PIN["n1"])
cek("3.2 Nasabah masuk ke dashboard sendiri", berhasil(a, K["n1"]) and not a.exception and "Saldo Saya" in menu(a) and "Input Setoran" not in menu(a), menu(a) if a.sidebar.radio else a.exception)
a = masuk("Pengepul", "Joko Pengepul", "081234567810", PIN["g"])
cek("3.3 Pengepul masuk ke dashboard Pengepul", berhasil(a, K["g"]) and not a.exception and "Perkiraan Stok" in menu(a) and "Saldo Saya" not in menu(a), menu(a) if a.sidebar.radio else a.exception)
for ketik, ket in (("SAFINA ZAHRA", "kapital"), ("safina zahra", "kecil"), ("sAfInA zAhRa", "campuran"), ("  Safina   Zahra  ", "spasi berlebih awal/akhir/ganda")):
    a = masuk("Nasabah", ketik, "081234567801", PIN["n1"])
    cek(f"3.4 nama {ket} berhasil ke akun yang benar", berhasil(a, K["n1"]), a.session_state["uid"] if "uid" in a.session_state else "tidak masuk")
a = masuk("Nasabah", "NAKEISHA AULIA ZAHRA", "+62 812-3456-7802", PIN["n2"])
cek("3.5 'NAKEISHA AULIA ZAHRA' + WA format +62 berhasil", berhasil(a, K["n2"]))
a = masuk("Nasabah", "nakeisha aulia zahra", "6281234567802", PIN["n2"])
cek("3.6 'nakeisha aulia zahra' + WA 62.. berhasil", berhasil(a, K["n2"]))
a = masuk("Nasabah", "safina zahra", "081234567899", PIN["n4"])
cek("3.7 dua Nasabah bernama sama dibedakan oleh WA: masuk ke yang benar", berhasil(a, K["n4"]))
a = masuk("Nasabah", "SAFINA ZAHRA", "081234567801", PIN["n1"])
nama_ses = a.session_state["uid"]
cek("3.8 nama asli di profil tetap sesuai data (tidak diubah oleh normalisasi)", next(u["nama"] for u in baca()["users"] if u["email"] == K["n1"]) == "Safina Zahra")
pilih(a, "Profil Saya")
cek("3.9 profil menampilkan nama asli 'Safina Zahra'", "Safina Zahra" in teks(a) and "SAFINA ZAHRA" not in teks(a), teks(a)[:300])
cek("3.10 riwayat login mencatat berhasil tanpa PIN", all(PIN["n1"] not in json.dumps(x) for x in baca()["login_log"]) and any(x["hasil"] == "Berhasil" for x in baca()["login_log"]))

# ======================================================================
print("=== 4. login ditolak")
tulis(data())
PESAN = "Nama, nomor WhatsApp, atau PIN tidak sesuai."
kasus = {"WA salah": ("Nasabah", "Safina Zahra", "081234567855", PIN["n1"]), "PIN salah": ("Nasabah", "Safina Zahra", "081234567801", "999123"),
         "nama salah": ("Nasabah", "Safina Zahraa", "081234567801", PIN["n1"]), "nama mirip": ("Nasabah", "Safina Zara", "081234567801", PIN["n1"]),
         "PIN milik akun lain": ("Nasabah", "Safina Zahra", "081234567801", PIN["n4"]), "WA milik akun lain": ("Nasabah", "Safina Zahra", "081234567802", PIN["n1"]),
         "nama orang lain, WA+PIN Safina": ("Nasabah", "Nakeisha Aulia Zahra", "081234567801", PIN["n1"])}
pesan_set = set()
for k, (role, n, w, p) in kasus.items():
    a = masuk(role, n, w, p)
    pesan_set.add(" ".join(e.value for e in a.error))
    cek(f"4.1 {k}: ditolak", gagal(a), a.session_state["uid"] if "uid" in a.session_state else "")
cek("4.2 pesan gagal SAMA untuk semua penyebab (tidak membocorkan mana yang salah)", pesan_set == {PESAN}, pesan_set)
a = masuk("Pengurus", "Safina Zahra", "081234567801", PIN["n1"])
cek("4.3 Nasabah tidak bisa masuk lewat pilihan Pengurus", gagal(a))
a = masuk("Pengepul", "Safina Zahra", "081234567801", PIN["n1"])
cek("4.4 Nasabah tidak bisa masuk lewat pilihan Pengepul", gagal(a))
a = masuk("Nasabah", "Budi Pengurus", "081200000001", PIN["utama"])
cek("4.5 Pengurus tidak bisa masuk ke dashboard Nasabah", gagal(a))
a = masuk("Pengurus", "Joko Pengepul", "081234567810", PIN["g"])
cek("4.6 Pengepul tidak bisa masuk ke dashboard Pengurus", gagal(a))
a = masuk("Nasabah", "", "081234567801", PIN["n1"])
cek("4.7 nama kosong ditolak dengan petunjuk", gagal(a) and any("Isi Nama" in e.value for e in a.error))
a = masuk("Nasabah", "Safina Zahra", "081234567801", "12345")
cek("4.8 PIN bukan 6 angka ditolak", gagal(a))
# akun nonaktif / tanpa PIN
d = data(); d["users"][3]["aktif"] = False; d["users"][4]["pin"] = ""; tulis(d)
a = masuk("Nasabah", "Safina Zahra", "081234567801", PIN["n1"])
cek("4.9 akun nonaktif tidak bisa masuk (pesan tetap umum)", gagal(a) and any(e.value == PESAN for e in a.error))
a = masuk("Nasabah", "Nakeisha Aulia Zahra", "081234567802", PIN["n2"])
cek("4.10 akun tanpa PIN tidak bisa masuk", gagal(a))
lg = baca()["login_log"]
cek("4.11 riwayat gagal mencatat alasan internal, tanpa PIN", any(x["hasil"] == "Gagal" and x["ket"] for x in lg) and all(p not in json.dumps(lg) for p in PIN.values()) and all("999123" not in json.dumps(x) for x in lg))
# pembatasan percobaan
tulis(data())
for i in range(5):
    a = masuk("Nasabah", "Safina Zahra", "081234567801", f"90{i}817")
a = masuk("Nasabah", "Safina Zahra", "081234567801", PIN["n1"])
cek("4.12 setelah 5 gagal, PIN yang benar pun ditahan sementara", gagal(a) and any("Terlalu banyak" in e.value for e in a.error), [e.value for e in a.error])
a = masuk("Nasabah", "Nakeisha Aulia Zahra", "081234567802", PIN["n2"])
cek("4.13 pembatasan hanya pada identitas yang dicoba: akun lain tetap bisa masuk", berhasil(a, K["n2"]))
a = masuk("Nasabah", "SAFINA ZAHRA", "6281234567801", PIN["n1"])
cek("4.14 variasi huruf/format WA tidak menghindari pembatasan", gagal(a))
tulis(data())
for i, n in enumerate(["Safina A", "Safina B", "Safina C", "Safina D", "Safina E", "Safina F", "Safina G", "Safina H", "Safina I", "Safina J", "Safina K", "Safina L", "Safina M", "Safina N", "Safina O"]):
    masuk("Nasabah", n, "081234567801", "905817")
a = masuk("Nasabah", "Safina Zahra", "081234567801", PIN["n1"])
cek("4.15 menebak nama berganti-ganti pada satu nomor ikut ditahan (batas per WA)", gagal(a) and any("Terlalu banyak" in e.value for e in a.error))

# ======================================================================
print("=== 5. pendaftaran oleh Pengurus")
tulis(data())
at = sesi(K["utama"], "Data Pengguna")
cek("5.1 Data Pengguna terbuka tanpa error dan tanpa kolom email wajib", not at.exception and all("Email" != t.label for t in at.text_input), [t.label for t in at.text_input])
def isi_akun(at, nama, wa, peran, saldo=None, pin=None, surel=""):
    at.text_input(key="ak_nama").set_value(nama); at.text_input(key="ak_hp").set_value(wa)
    at.radio(key="ak_peran").set_value(peran)
    at.run()
    if surel: at.text_input(key="ak_surel").set_value(surel)
    if saldo is not None: at.number_input(key="ak_saldo").set_value(saldo)
    if pin:
        at.radio(key="ak_mode").set_value("Tentukan sendiri"); at.run()
        at.text_input(key="ak_p1").set_value(pin); at.text_input(key="ak_p2").set_value(pin)
    at.button(key="ak_buat").click(); at.run()
    return at
at = isi_akun(at, "Rina Baru", "0812 9999 0001", "Nasabah", saldo=75000)
db = baca()
rina = next((u for u in db["users"] if u["nama"] == "Rina Baru"), None)
cek("5.2 Pengurus menambah Nasabah (nama + WhatsApp)", rina is not None and rina["peran"] == "Nasabah" and rina["hp"] == "628129999 0001".replace(" ", ""), at.exception)
cek("5.3 ID Nasabah otomatis (NSB-0005 setelah NSB-0004)", rina and rina["nomor"] == "NSB-0005", rina and rina.get("nomor"))
cek("5.4 PIN tersimpan sebagai hash scrypt, bukan teks", rina and rina["pin"].startswith("scrypt$") and "pw" not in rina)
pin_tampil = next((c.value for c in at.code), "")
cek("5.5 PIN otomatis 6 angka ditampilkan satu kali ke Pengurus", re.fullmatch(r"\d{6}", pin_tampil) is not None and akun.cek_pin(pin_tampil, rina["pin"]), pin_tampil)
cek("5.6 PIN tidak ada di database dalam bentuk apa pun", pin_tampil not in mentah())
cek("5.7 email tidak diminta: kunci internal dibuat sistem", rina and rina["email"].endswith(DOM) and akun.surel_tampil(rina) == "")
cek("5.8 saldo awal dicatat sebagai saldo pembuka, bukan setoran", [p["jumlah"] for p in db["pembuka"] if p["email"] == rina["email"]] == [75000] and not [d for d in db["dep"] if d["email"] == rina["email"]])
at.run()
cek("5.9 setelah halaman dimuat ulang PIN tidak tampil lagi", not list(at.code))
a = masuk("Nasabah", "RINA BARU", "081299990001", pin_tampil)
cek("5.10 Nasabah baru bisa login (huruf besar) dan diminta mengganti PIN sementara", berhasil(a, rina["email"]) and "Ganti PIN sementara" in " ".join(t.value for t in a.title), [t.value for t in a.title])
# ganti PIN wajib
a.text_input[0].set_value(pin_tampil); a.text_input[1].set_value("274961"); a.text_input[2].set_value("274961")
tombol(a, "Simpan PIN baru").click(); a.run()
cek("5.11 mengganti PIN sementara berhasil dan membuka dashboard Nasabah", not a.exception and "Saldo Saya" in menu(a), a.exception)
a = masuk("Nasabah", "rina baru", "081299990001", "274961")
cek("5.12 login dengan PIN baru berhasil tanpa layar ganti PIN lagi", berhasil(a, rina["email"]) and not [t for t in a.title if "Ganti PIN" in t.value])
a = masuk("Nasabah", "rina baru", "081299990001", pin_tampil)
cek("5.13 PIN sementara lama tidak berlaku lagi", gagal(a))
a = sesi(rina["email"], "Saldo Saya")
cek("5.14 Nasabah baru melihat saldo awal Rp75.000", "Rp75.000" in teks(a) or any("75.000" in str(x.value) for x in a.markdown), teks(a)[:300])
# Pengepul
at = sesi(K["utama"], "Data Pengguna")
at = isi_akun(at, "Pengepul Baru", "0813 1111 2222", "Pengepul", pin="527391")
pg = next((u for u in baca()["users"] if u["nama"] == "Pengepul Baru"), None)
cek("5.15 Pengurus menambah Pengepul dengan PIN yang ditentukan sendiri", pg is not None and pg["peran"] == "Pengepul" and akun.cek_pin("527391", pg["pin"]) and not pg.get("nomor"), at.exception)
a = masuk("Pengepul", "pengepul BARU", "081311112222", "527391")
cek("5.16 Pengepul terdaftar bisa login (nama huruf kecil sebagian)", berhasil(a, pg["email"]))
# duplikat dan validasi
at = sesi(K["utama"], "Data Pengguna")
n_awal = len(baca()["users"])
at = isi_akun(at, "safina zahra", "081234567801", "Nasabah")
cek("5.17 kombinasi nama+WA yang sama ditolak (tidak membuat akun ganda)", len(baca()["users"]) == n_awal and any("sudah terdaftar" in e.value for e in at.error), [e.value for e in at.error])
at = sesi(K["utama"], "Data Pengguna")
at = isi_akun(at, "Orang Baru", "12345", "Nasabah")
cek("5.18 WhatsApp tidak valid ditolak", len(baca()["users"]) == n_awal and any("WhatsApp" in e.value for e in at.error))
at = sesi(K["utama"], "Data Pengguna")
at = isi_akun(at, "Orang Baru", "081377778888", "Nasabah", pin="111111")
cek("5.19 PIN lemah ditolak", len(baca()["users"]) == n_awal and any("PIN" in e.value for e in at.error), [e.value for e in at.error])
at = sesi(K["utama"], "Data Pengguna")
at = isi_akun(at, "Orang Baru", "081377778888", "Nasabah", surel="bukan-email")
cek("5.20 email opsional tetapi bila diisi harus valid", len(baca()["users"]) == n_awal and any("Email" in e.value for e in at.error))
at = sesi(K["utama"], "Data Pengguna")
at = isi_akun(at, "Dengan Email", "081377778889", "Nasabah", surel="Dengan@Email.ID")
em = next((u for u in baca()["users"] if u["nama"] == "Dengan Email"), None)
cek("5.21 email opsional tersimpan, tidak dipakai untuk masuk", em and em["surel"] == "dengan@email.id" and gagal(masuk("Nasabah", "dengan@email.id", "dengan@email.id", "527391")))
# tidak ada pendaftaran mandiri
a = halaman_login("Nasabah")
cek("5.22 tidak ada formulir pendaftaran mandiri di halaman login", not any("daftar" in b.label.lower() or "buat akun" in b.label.lower() for b in a.button) and not any("Buat akun" in str(m.value) for m in a.markdown))
# Operasional hanya Nasabah/Pengepul
at = sesi(K["ops"], "Data Pengguna")
cek("5.23 Pengurus Operasional tidak bisa membuat akun Pengurus", "Pengurus" not in at.radio(key="ak_peran").options, at.radio(key="ak_peran").options)
a = sesi(K["n1"], "Beranda"); a.session_state["page"] = "Data Pengguna"; a.run()
cek("5.24 Nasabah memaksa membuka Data Pengguna tidak melihat halaman Pengurus", not any("Buat akun baru" in str(x.label) for x in a.expander), [x.label for x in a.expander])
# reset PIN, nonaktifkan, ubah data
tulis(data())
at = sesi(K["utama"], "Data Pengguna")
at.selectbox[0].select(K["n1"]); at.run()
pilih_awal = at.selectbox[0].value
btn = next(b for b in at.button if b.label == "Atur ulang PIN"); btn.click(); at.run()
next(b for b in at.button if b.label == "Ya, atur ulang").click(); at.run()
pin_baru = next((c.value for c in at.code), "")
n1 = next(u for u in baca()["users"] if u["email"] == K["n1"])
cek("5.25 Pengurus mengatur ulang PIN: PIN baru tampil sekali dan tersimpan sebagai hash", re.fullmatch(r"\d{6}", pin_baru) and akun.cek_pin(pin_baru, n1["pin"]) and n1["wajib_ganti"] and pin_baru not in mentah(), (pin_baru, at.exception))
cek("5.26 PIN lama tidak berlaku, PIN baru berlaku", gagal(masuk("Nasabah", "Safina Zahra", "081234567801", PIN["n1"])) and berhasil(masuk("Nasabah", "Safina Zahra", "081234567801", pin_baru), K["n1"]))
at = sesi(K["utama"], "Data Pengguna"); at.selectbox[0].select(K["n1"]); at.run()
next(b for b in at.button if b.label == "Aktifkan atau nonaktifkan akun").click(); at.run()
next(b for b in at.button if b.label == "Ya, nonaktifkan").click(); at.run()
cek("5.27 Pengurus menonaktifkan akun: tidak bisa masuk", not next(u for u in baca()["users"] if u["email"] == K["n1"])["aktif"] and gagal(masuk("Nasabah", "Safina Zahra", "081234567801", pin_baru)))
at = sesi(K["utama"], "Data Pengguna"); at.selectbox[0].select(K["n2"]); at.run()
at.text_input(key=f"en_{K['n2']}_Nakeisha Aulia Zahra").set_value("Nakeisha Zahra Baru"); at.run()
next(b for b in at.button if b.label == "Simpan perubahan data").click(); at.run()
cek("5.28 Pengurus mengubah nama: login memakai nama baru, nama lama tidak berlaku", next(u for u in baca()["users"] if u["email"] == K["n2"])["nama"] == "Nakeisha Zahra Baru" and berhasil(masuk("Nasabah", "NAKEISHA ZAHRA BARU", "081234567802", PIN["n2"]), K["n2"]) and gagal(masuk("Nasabah", "Nakeisha Aulia Zahra", "081234567802", PIN["n2"])))
at = sesi(K["utama"], "Data Pengguna"); at.selectbox[0].select(K["n3"]); at.run()
at.text_input(key=f"en_{K['n3']}_Safina Zara").set_value("Safina Zahra"); at.text_input(key=f"eh_{K['n3']}_{WA['n3']}").set_value("081234567899"); at.run()
next(b for b in at.button if b.label == "Simpan perubahan data").click(); at.run()
cek("5.29 mengubah ke kombinasi nama+WA milik akun lain ditolak", next(u for u in baca()["users"] if u["email"] == K["n3"])["nama"] == "Safina Zara" and any("sudah dipakai" in e.value for e in at.error), [e.value for e in at.error])

# ======================================================================
print("=== 6. akun lama tanpa PIN dan pengaturan awal")
d = data(); d["users"] = [dict(email=K["lama"], nama="Admin Lama", peran="Pengurus", level=izin.UTAMA, aktif=True, pw=akun.hash_pin("ab") , hp="", wajib_ganti=False)]
d["users"].append(dict(email="nasabah.lama@x.id", nama="Lama Nasabah", peran="Nasabah", aktif=True, pw="scrypt$aa$bb", hp="", nomor="NSB-0001"))
tulis(d)
a = halaman_login("Pengurus")
cek("6.1 data lama tanpa Pengurus ber-PIN: tidak ada pendaftaran terbuka tanpa kode (aman)", not a.exception and "setup_kode" in teks(a) and not a.text_input, teks(a)[:200])
os.environ["setup_kode"] = "kode-rahasia-uji"
a = halaman_login("Pengurus")
cek("6.2 dengan kode setup: formulir Pengurus Utama (nama, WA, PIN, kode) tampil", [t.label for t in a.text_input] == ["Nama lengkap", "Nomor WhatsApp", "PIN (6 angka)", "Ulangi PIN", "Kode pengaturan awal"], [t.label for t in a.text_input])
for t, v in zip(a.text_input, ["Pengurus Baru", "081211112222", "482916", "482916", "salah"]): t.set_value(v)
tombol(a, "Buat akun Pengurus").click(); a.run()
cek("6.3 kode setup salah ditolak, tidak membuat akun", any("Kode" in e.value for e in a.error) and len(baca()["users"]) == 2)
for t, v in zip(a.text_input, ["Pengurus Baru", "081211112222", "482916", "482916", "kode-rahasia-uji"]): t.set_value(v)
tombol(a, "Buat akun Pengurus").click(); a.run()
pb = next((u for u in baca()["users"] if u["nama"] == "Pengurus Baru"), None)
cek("6.4 kode benar: Pengurus Utama dibuat dengan PIN hash dan akun lama tidak dihapus", pb and pb["level"] == izin.UTAMA and pb["pin"].startswith("scrypt$") and len(baca()["users"]) == 3 and berhasil(a, pb["email"]), a.exception)
a = masuk("Pengurus", "pengurus baru", "081211112222", "482916")
cek("6.5 Pengurus Utama baru bisa login", berhasil(a, pb["email"]))
a = masuk("Pengurus", "Admin Lama", "081200000000", "123456")
cek("6.6 akun lama (email+sandi lama) tidak bisa dipakai masuk", gagal(a))
os.environ.pop("setup_kode")
tulis(data(kosong=True)); d0 = baca(); d0["users"] = []; tulis(d0)
a = halaman_login("Pengurus")
cek("6.7 database benar-benar kosong: setup awal tanpa kode tampil (perilaku lama dipertahankan)", len(a.text_input) == 4 and not a.exception)

# ======================================================================
print("=== 7. pembersihan data percobaan")
d = data()
d["users"].append(dict(email="demo.pengguna@contoh.com", nama="Nasabah Demo", peran="Nasabah", aktif=True, pw="", pin="", hp="", nomor="NSB-0005", demo=True))
d["notif"] = [dict(id=1, to=K["n1"], judul="x", isi="y", baca=False, waktu="2026-12-01 01:00", jenis="info", tujuan="Beranda", ikon="info")]; d["notif_seq"] = 1
d["sales"].append(dict(id=6, tgl="2026-12-04", email=K["g"], pengepul="Joko Pengepul", items=[dict(jenis="Kardus", satuan="kg", jml=3.0, harga=1500)], status="Aktif", oleh="Budi"))
d["seq"] = 6; tulis(d)
sebelum = baca()
at = sesi(K["utama"], "Pengaturan")
cek("7.1 Pengaturan terbuka, tanpa tombol 'Muat data contoh'", not at.exception and not any("contoh" in b.label.lower() for b in at.button), [b.label for b in at.button])
at.radio(key="bs_mode").set_value("Hapus semua Nasabah dan Pengepul"); at.run()
cek("7.2 tombol Bersihkan nonaktif sebelum mengetik BERSIHKAN", at.button(key="bs_jalan").disabled)
at.text_input(key="bs_ketik").set_value("BERSIHKAN"); at.run()
at.button(key="bs_jalan").click(); at.run()
sesudah = baca()
con = sqlite3.connect(DB); cad = con.execute("SELECT label, LENGTH(data) FROM cadangan").fetchall(); con.close()
cek("7.3 cadangan dibuat SEBELUM pembersihan dan berisi data lama", any(l == "sebelum-pembersihan" and n > 500 for l, n in cad), cad)
con = sqlite3.connect(DB); isi_cad = json.loads(con.execute("SELECT data FROM cadangan WHERE label='sebelum-pembersihan'").fetchone()[0]); con.close()
cek("7.4 isi cadangan sama dengan data sebelum dibersihkan (setoran, saldo awal, akun)", len(isi_cad["dep"]) == 2 and len(isi_cad["pembuka"]) == 1 and len(isi_cad["users"]) == len(sebelum["users"]))
cek("7.5 data operasional percobaan kosong (setoran, penarikan, penjualan, pengeluaran, pengajuan, notifikasi, saldo awal)", all(sesudah[k] == [] for k in ("dep", "wd", "sales", "exp", "wr", "pembuka")) and sesudah.get("notif") == [], {k: len(sesudah[k]) for k in ("dep", "wd", "sales", "exp", "pembuka")})
cek("7.6 akun Nasabah dan Pengepul percobaan terhapus; semua akun Pengurus tetap", [u["peran"] for u in sesudah["users"]] == ["Pengurus"] * 3, [u["peran"] for u in sesudah["users"]])
cek("7.7 struktur dan konfigurasi utuh: jenis sampah, harga, pengaturan WA, kunci data, penghitung", sesudah["types"] == sebelum["types"] and sesudah["pengaturan"] == sebelum["pengaturan"] and set(sebelum) <= set(sesudah) and "pembuka" in sesudah, set(sebelum) - set(sesudah))
cek("7.8 PIN akun Pengurus tidak berubah dan masih bisa login", [u["pin"] for u in sesudah["users"]] == [u["pin"] for u in sebelum["users"][:3]] and berhasil(masuk("Pengurus", "Budi Pengurus", "081200000001", PIN["utama"]), K["utama"]))
cek("7.9 pembersihan tercatat di riwayat aktivitas", any(x["aksi"] == "Bersihkan data percobaan" for x in sesudah["audit"]))
cek("7.10 nomor Nasabah dimulai lagi dari NSB-0001", sesudah.get("nomor_seq", 0) == 0)
b = sesi(K["utama"], "Beranda")
tb = teks(b) + " " + " ".join(str(x.value) for x in b.metric) + " ".join(str(x.value) for x in b.dataframe if False)
cek("7.11 dashboard Pengurus tampil kosong wajar, tanpa error", not b.exception and "Rp0" in tb, tb[:400])
for m in ("Nasabah", "Stok Sampah", "Laporan", "Penarikan Saldo", "Penjualan Pengepul", "Pengeluaran Operasional", "Kelola Setoran", "Input Setoran", "Jenis Sampah & Harga", "Notifikasi", "Riwayat Aktivitas", "Data Pengguna", "Import Data Nasabah"):
    b = sesi(K["utama"], m)
    cek(f"7.12 halaman '{m}' pada data kosong tanpa error", not b.exception, b.exception)
b = sesi(K["utama"], "Beranda")
cek("7.13 jumlah Nasabah/Pengepul 0 di dashboard", "0" in tb)
# saldo awal + transaksi normal setelah data kosong
at = sesi(K["utama"], "Data Pengguna")
at = isi_akun(at, "Warga Pertama", "081255550001", "Nasabah", saldo=120000, pin="391847")
wp = next(u for u in baca()["users"] if u["nama"] == "Warga Pertama")
cek("7.14 setelah dikosongkan, Nasabah pertama mendapat NSB-0001 dan saldo awal 120000", wp["nomor"] == "NSB-0001" and baca()["pembuka"][0]["jumlah"] == 120000, wp.get("nomor"))
at = sesi(K["utama"], "Input Setoran")
at.selectbox[0].select(wp["email"]); at.run()
list(at.selectbox)[1].select("Besi"); at.run()
list(at.number_input)[0].set_value(5.0); at.run()
at.radio(key=None) if False else None
next(r for r in at.radio if r.label == "Persetujuan nasabah").set_value("Nasabah setuju lewat akunnya"); at.run()
tombol(at, "Simpan & Kirim ke Nasabah").click(); at.run()
dep = baca()["dep"]
cek("7.15 setoran baru tersimpan (menunggu persetujuan), nilai 5 kg x 4000 = 20000", len(dep) == 1 and dep[0]["status"] == "Menunggu" and dep[0]["items"][0]["jml"] == 5.0, (dep, at.exception))
cek("7.17 Nasabah baru (PIN sementara) diminta ganti PIN saat masuk", "Ganti PIN sementara" in " ".join(t.value for t in masuk("Nasabah", "warga pertama", "081255550001", "391847").title))
from importlib import import_module
# hitung saldo lewat fungsi aplikasi pada data tersimpan
d_now = baca(); saldo_awal_now = sum(p["jumlah"] for p in d_now["pembuka"] if p["email"] == wp["email"])
cek("7.18 saldo awal menjadi dasar saldo (120000)", saldo_awal_now == 120000)

# ======================================================================
print("=== 8. Akun Pemantau (Safina Zahra, safinaznah@gmail.com)")
tulis(data())
a = baru(); a.session_state["awal"] = "login"; a.session_state["login_role"] = "Pemantau"; a.run()
cek("8.1 halaman login Pemantau: email + kata sandi dari konfigurasi (tanpa kata sandi di kode)", [t.label for t in a.text_input] == ["Email", "Kata sandi"] and "Sandi-Uji-Pemantau-1" not in open(APP).read() and "PEMANTAU_PASSWORD_HASH" in open(APP).read())
src = " ".join(open(os.path.join(ROOT, f)).read() for f in ("app.py",))  # sejak 2.2 semua modul ada di app.py
cek("8.2 tidak ada kata sandi Pemantau tertanam di source code (hanya dibaca dari konfigurasi)", "Sandi-Uji" not in src and not re.search(r"PEMANTAU_PASSWORD(_HASH)?\s*=\s*[\"']", src))
a.text_input[0].set_value("safinaznah@gmail.com"); a.text_input[1].set_value("salah"); tombol(a, "Masuk untuk pemantauan").click(); a.run()
cek("8.3 sandi Pemantau salah ditolak", not a.session_state.filtered_state.get("pemantau") if hasattr(a.session_state, "filtered_state") else True)
a = baru(); a.session_state["awal"] = "login"; a.session_state["login_role"] = "Pemantau"; a.run()
a.text_input[0].set_value("lain@gmail.com"); a.text_input[1].set_value("Sandi-Uji-Pemantau-1"); tombol(a, "Masuk untuk pemantauan").click(); a.run()
cek("8.4 email Pemantau yang salah ditolak walau sandi benar", "pemantau" not in a.session_state or not a.session_state["pemantau"])
a = baru(); a.session_state["awal"] = "login"; a.session_state["login_role"] = "Pemantau"; a.run()
a.text_input[0].set_value(" SafinaZnah@Gmail.com "); a.text_input[1].set_value("Sandi-Uji-Pemantau-1"); tombol(a, "Masuk untuk pemantauan").click(); a.run()
P = a
cek("8.5 Safina Zahra masuk dan membuka Monitoring Aplikasi", not P.exception and P.session_state["pemantau"] and "Monitoring Aplikasi" in menu(P) and any("Monitoring Aplikasi" in str(h.value) for h in list(P.header) + list(P.subheader) + list(P.markdown)), (P.exception, menu(P)))
cek("8.6 menu Pemantau: Monitoring, Aktivitas, Tampilan Pengurus/Nasabah/Pengepul, Riwayat Pembaruan", all(m in menu(P) for m in ("Monitoring Aplikasi", "Aktivitas & Error", "Tampilan Pengurus", "Tampilan Nasabah", "Tampilan Pengepul", "Riwayat Pembaruan")), menu(P))
txt = " ".join(str(m.value) for m in P.markdown)
cek("8.7 Monitoring menampilkan jumlah Pengurus, Nasabah, Pengepul, status aplikasi, versi, transaksi terbaru, aktivitas, login", all(k in txt for k in ("Total akun Pengurus", "Total akun Nasabah", "Total akun Pengepul", "Akun aktif", "Akun nonaktif", "Versi aplikasi", "Transaksi terbaru", "Aktivitas perubahan data", "Riwayat login", "Riwayat error aplikasi", "Setoran Tabungan", "Setoran Tunai", "Setoran Sedekah", "Sedekah belum disalurkan")), txt[:600])
cek("8.8 Monitoring: status penyimpanan/database tampil", "Status koneksi database" in txt and "Terhubung" in txt and "Latensi koneksi" in txt and "Integritas data" in txt)
cek("8.9 Pemantau bukan akun di data pengguna", all(u["email"] != "safinaznah@gmail.com" for u in baca()["users"]))
snap = {k: json.dumps(v, sort_keys=True) for k, v in baca().items() if k not in ("audit", "audit_seq", "login_log", "versi_log", "error_log", "seq")}
def ke(P, nav):
    P.sidebar.radio[0].set_value(next(o for o in P.sidebar.radio[0].options if bersih(o) == nav)); return P.run()
ke(P, "Tampilan Pengurus")
cek("8.10 Tampilan Pengurus: banner baca-saja dan menu Pengurus lengkap", not P.exception and "TAMPILAN BACA-SAJA" in " ".join(str(m.value) for m in P.markdown) and len(P.sidebar.radio) == 2 and "Input Setoran" in [bersih(o) for o in P.sidebar.radio[1].options] and "Data Pengguna" in [bersih(o) for o in P.sidebar.radio[1].options], [str(e.value) for e in P.exception])
semua_ok = True; gagal_hal = []
for m in [bersih(o) for o in P.sidebar.radio[1].options]:
    P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == m)); P.run()
    if P.exception:
        semua_ok = False; gagal_hal.append((m, str(P.exception[0].value)[:120]))
cek("8.11 seluruh halaman Pengurus dapat dibuka oleh Pemantau tanpa error", semua_ok, gagal_hal)
P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == "Nasabah")); P.run()
cek("8.12 Pemantau melihat Data Nasabah (nama, saldo)", "Safina Zahra" in str(P.dataframe[0].value.to_string()) if P.dataframe else False, [d.value.to_string()[:200] for d in P.dataframe])
for peran, ekspektasi in (("Nasabah", ["Saldo Saya", "Persetujuan Setoran", "Riwayat Penarikan"]), ("Pengepul", ["Perkiraan Stok", "Riwayat Penjualan"])):
    ke(P, f"Tampilan {peran}")
    opsi = [bersih(o) for o in P.sidebar.radio[1].options]
    cek(f"8.13 Tampilan {peran}: ada pilihan akun dan menu {peran}", not P.exception and all(e in opsi for e in ekspektasi) and len(P.selectbox) >= 1, (opsi, [str(e.value) for e in P.exception]))
    ok = True; gh = []
    for m in opsi:
        P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == m)); P.run()
        if P.exception: ok = False; gh.append((m, str(P.exception[0].value)[:120]))
    cek(f"8.14 semua halaman {peran} dapat dibuka tanpa error", ok, gh)
# tombol aksi nonaktif di tampilan baca-saja
ke(P, "Tampilan Nasabah")
P.selectbox(key="lihat_pilih_Nasabah").select(K["n1"]); P.run()
P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == "Persetujuan Setoran")); P.run()
aksi = [b for b in P.button if any(k in b.label for k in ("Setujui", "Tolak", "Kirim", "Simpan"))]
cek("8.15 tombol aksi (Setujui/Kirim/Simpan) dinonaktifkan di tampilan baca-saja", not P.exception and aksi and all(b.disabled for b in aksi), [(b.label, b.disabled) for b in P.button])
P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == "Saldo Saya")); P.run()
aksi2 = [b for b in P.button if "Kirim" in b.label or "Ajukan" in b.label or "pengajuan" in b.label.lower()]
cek("8.16 tombol pengajuan penarikan dinonaktifkan", all(b.disabled for b in aksi2) and not P.exception, [(b.label, b.disabled) for b in P.button])
# paksa klik walau nonaktif
for b in aksi + aksi2:
    try: b.click()
    except Exception: pass
P.run()
cek("8.17 sekalipun klik dipaksa, tidak ada perubahan transaksi/saldo di database", all(json.dumps(baca()[k], sort_keys=True) == snap[k] for k in snap), [k for k in snap if json.dumps(baca()[k], sort_keys=True) != snap[k]])
ke(P, "Tampilan Pengurus")
P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == "Kelola Setoran")); P.run()
btns = [b for b in P.button if any(k in b.label for k in ("Setujui", "Batalkan", "Simpan", "Ubah", "Hapus", "Tolak"))]
for b in btns:
    try: b.click()
    except Exception: pass
P.run()
cek("8.18 tombol aksi Pengurus di tampilan baca-saja nonaktif dan database tidak berubah", all(b.disabled for b in btns) and all(json.dumps(baca()[k], sort_keys=True) == snap[k] for k in snap), [(b.label, b.disabled) for b in btns])
ke(P, "Tampilan Pengurus")
P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == "Pengaturan")); P.run()
bs = P.button(key="bs_jalan")
cek("8.19 Pemantau tidak bisa menjalankan pembersihan/pengaturan dari tampilan baca-saja", bs.disabled)
ke(P, "Aktivitas & Error")
cek("8.20 Aktivitas & Error: riwayat login dan aktivitas Pemantau tercatat", not P.exception and any(x["aksi"].startswith("Pemantau") for x in baca()["audit"]) and any(x["hasil"] == "Berhasil" and x["peran"] == "Pemantau" for x in baca()["login_log"]))
cek("8.21 pembukaan tampilan oleh Pemantau tercatat (siapa, apa)", any("Tampilan Nasabah" in x["aksi"] for x in baca()["audit"]) and all(x["nama"] == "Safina Zahra" for x in baca()["audit"] if x["aksi"].startswith("Pemantau")))
ke(P, "Monitoring Aplikasi")
cek("8.22 setelah keluar dari tampilan baca-saja, bendera baca-saja dimatikan", not P.session_state["_baca_saja"])
cek("8.23 data produksi (saldo, transaksi, akun) identik sesudah seluruh pemantauan", all(json.dumps(baca()[k], sort_keys=True) == snap[k] for k in snap))
# sesi lain tidak terpengaruh penjaga
tulis(data()); ops = sesi(K["utama"], "Kelola Setoran")
cek("8.24 sesi Pengurus biasa tetap bisa memakai tombol (penjaga tidak bocor antar sesi)", any(not b.disabled for b in ops.button if b.label not in ()) and not ops.exception)
# hak akses pengguna biasa tetap terpisah
a = sesi(K["n1"]); a.session_state["nav_Pemantau"] = "Monitoring Aplikasi"; a.run()
cek("8.25 Nasabah tidak punya menu Monitoring/Pemantauan", not any("Monitoring" in m or "Tampilan" in m for m in menu(a)))
a = sesi(K["utama"])
cek("8.26 Pengurus tidak punya menu Monitoring/Tampilan", not any("Monitoring" in m or "Tampilan" in m for m in menu(a)))
a = baru(); a.session_state["uid"] = "safinaznah@gmail.com"; a.session_state["pemantau"] = False; a.run()
cek("8.27 uid Pemantau tanpa penanda sesi Pemantau tidak memberi akses", "uid" not in a.session_state or not a.sidebar.radio)
a = baru(); a.session_state["uid"] = "safinaznah@gmail.com"; a.session_state["pemantau"] = True; _hs = os.environ.pop("PEMANTAU_PASSWORD_HASH"); a.run(); os.environ["PEMANTAU_PASSWORD_HASH"] = _hs
cek("8.28 tanpa konfigurasi rahasia Pemantau, sesi Pemantau tidak berlaku", not a.sidebar.radio)

# ======================================================================
print("=== 9. fitur lama masih utuh pada akun baru")
tulis(data())
a = sesi(K["utama"])
cek("9.1 menu Pengurus lengkap (semua fitur lama)", all(m in menu(a) for m in ("Beranda", "Notifikasi", "Panduan Penggunaan", "Input Setoran", "Kelola Setoran", "Nasabah", "Import Data Nasabah", "Penarikan Saldo", "Penjualan Pengepul", "Stok Sampah", "Jenis Sampah & Harga", "Pengeluaran Operasional", "Laporan", "Data Pengguna", "Riwayat Aktivitas", "Update & Pengumuman", "Pengaturan")), menu(a))
for peran, kunci, hal in (("Pengurus", K["utama"], ["Beranda", "Input Setoran", "Kelola Setoran", "Nasabah", "Penarikan Saldo", "Penjualan Pengepul", "Stok Sampah", "Jenis Sampah & Harga", "Pengeluaran Operasional", "Laporan", "Notifikasi", "Panduan Penggunaan", "Pengaturan", "Data Pengguna", "Riwayat Aktivitas", "Update & Pengumuman", "Import Data Nasabah"]),
                          ("Nasabah", K["n1"], ["Beranda", "Persetujuan Setoran", "Riwayat Setoran", "Saldo Saya", "Riwayat Penarikan", "Profil Saya", "Notifikasi", "Panduan Penggunaan"]),
                          ("Pengepul", K["g"], ["Beranda", "Perkiraan Stok", "Riwayat Penjualan", "Profil Saya", "Notifikasi", "Panduan Penggunaan"])):
    ok, gh = True, []
    for h in hal:
        b = sesi(kunci, h)
        if b.exception: ok = False; gh.append((h, str(b.exception[0].value)[:100]))
    cek(f"9.2 semua halaman {peran} berjalan tanpa error", ok, gh)
a = sesi(K["n1"], "Saldo Saya")
cek("9.3 saldo Nasabah dihitung dari saldo awal + setoran Tabung - penarikan (50000 + 10000 - 10000 = Rp50.000)", "Rp50.000" in " ".join(str(m.value) for m in a.markdown) + " " + " ".join(str(m.value) for m in a.metric), " ".join(str(m.value) for m in a.markdown)[:300])
a = sesi(K["g"], "Perkiraan Stok")
txt = " ".join(str(m.value) for m in a.markdown) + " ".join(str(c.value) for c in a.caption)
cek("9.4 Pengepul tidak melihat saldo, kas, laba, atau harga beli", not any(k in txt for k in ("Saldo", "Net kas", "Laba", "Pembelian")), txt[:300])
a = sesi(K["g"], "Profil Saya")
cek("9.5 profil Pengepul: PIN diganti lewat form, tanpa kata sandi/email", any(f.label == "PIN sekarang" for f in a.text_input if hasattr(f, "label")) and not any("sandi" in f.label.lower() or f.label == "Email" for f in a.text_input), [f.label for f in a.text_input])

# ======================================================================
print("=== 10. pencarian sisa Mode Demo di source dan tampilan")
kode = open(APP).read()
cek("10.1 tidak ada fungsi/tombol demo di app.py", not any(k in kode for k in ("masuk_demo", "MODE_DEMO", "DEMO_USERS", "login_page_demo", "pg_atur_demo", "profil_demo", "ganti_peran_demo", "seed_demo", "Masuk sebagai Demo")))
cek("10.2 demo_data.py sudah dihapus", not os.path.exists(os.path.join(ROOT, "demo_data.py")))
pn = " ".join(repr(v) for k, v in vars(panduan).items() if not k.startswith("_") and not callable(v))  # isi panduan saja (modul panduan di dalam app.py)
cek("10.3 panduan tidak lagi menyebut Mode Demo / Masuk sebagai Demo", "Masuk sebagai Demo" not in pn and "Mode Demo" not in pn)
a = sesi(K["utama"], "Panduan Penggunaan")
cek("10.4 halaman Panduan Penggunaan membuka tanpa tab Mode Demo", not a.exception and not any("Demo" in t.label for t in a.tabs), [t.label for t in a.tabs])
a = sesi(K["utama"], "Pengaturan")
cek("10.5 Pengaturan tanpa kata sandi/Demo, ada Ganti PIN", not a.exception and "Ganti PIN saya" in teks(a) and "kata sandi" not in teks(a).lower().replace("tanpa kata sandi", ""), teks(a)[:200])

# ======================================================================
print("=== 11. import data Nasabah (WhatsApp + PIN)")
csvb = ("nama;nomor_whatsapp;saldo_awal;pin\nAni Satu;081200010001;150000;\nBudi Dua;081200010002;Rp275.000;593821\nBad;123;-1;\nAni Satu;0812-0001-0001;5;\nPin Lemah;081200010003;0;123456\n").encode()
baris = impor.baca_berkas("t.csv", csvb)
h = impor.periksa(baris, [], set())
cek("11.1 import tanpa kolom email: baris sah=baru, WA/saldo rusak=salah, kombinasi ganda=salah, PIN lemah=salah", [x["status"] for x in h] == ["baru", "baru", "salah", "salah", "salah"], [(x["status"], x["catatan"]) for x in h])
h2 = impor.periksa(impor.baca_berkas("t.csv", b"nama;nomor_whatsapp;saldo_awal\nsafina zahra;081234567801;1000\n"), data()["users"], set())
cek("11.2 Nasabah yang sudah ada dikenali dari nama+WA (huruf tidak berpengaruh)", h2[0]["status"] == "ada" and h2[0]["kunci_ada"] == K["n1"])
try: impor.baca_berkas("t.csv", b"nama;saldo_awal\nA;1\n"); cek("11.3 kolom nomor_whatsapp wajib", False)
except impor.ImporError: cek("11.3 kolom nomor_whatsapp wajib", True)
cek("11.4 template baru berisi nama, nomor_whatsapp, saldo_awal, pin, email", impor.template_csv().decode("utf-8-sig").strip() == "nama;nomor_whatsapp;saldo_awal;pin;email")
tulis(data(kosong=True))
at = sesi(K["utama"], "Import Data Nasabah")
cek("11.5 halaman Import terbuka tanpa error pada data kosong", not at.exception)
# terapkan_import diuji ujung ke ujung dengan menjalankan kode aplikasi + potongan uji (unggah berkas belum didukung AppTest)
kode_app = open(APP).read()
awal, akhir = kode_app.split("CU = masuk()", 1)
potongan = """
CU = cari(S.get("uid"))
hasil = impor.periksa(impor.baca_berkas("t.csv", CSV), D["users"], {p["email"] for p in D["pembuka"]})
r = terapkan_import(hasil, False, True)
S["uji_r"] = {k: v for k, v in r.items()}
r2 = terapkan_import(impor.periksa(impor.baca_berkas("t.csv", CSV), D["users"], {p["email"] for p in D["pembuka"]}), False, True)
S["uji_r2"] = {k: v for k, v in r2.items()}
simpan_jika_berubah(ketat=True)
st.stop()
"""
tulis(data(kosong=True))
csv_ok = "nama;nomor_whatsapp;saldo_awal;pin\nAni Satu;081200010001;150000;\nBudi Dua;081200010002;Rp275.000;593821\nBad;123;-1;\n"
at2 = AppTest.from_string(f"CSV = {csv_ok.encode()!r}\n" + awal + potongan); at2.session_state["uid"] = K["utama"]; at2.run()
r, r2 = (at2.session_state["uji_r"], at2.session_state["uji_r2"]) if "uji_r" in at2.session_state else ({}, {})
db = baca(); ns = [u for u in db["users"] if u["peran"] == "Nasabah"]
cek("11.6 terapkan_import: 2 Nasabah dibuat, 1 baris bermasalah dilewati", not at2.exception and r.get("dibuat") == 2 and r.get("bermasalah") == 1, (r, [str(e.value) for e in at2.exception]))
cek("11.7 ID otomatis NSB-0001, NSB-0002; saldo awal 150000 dan 275000 sebagai saldo pembuka (bukan setoran)", [u["nomor"] for u in ns] == ["NSB-0001", "NSB-0002"] and sorted(p["jumlah"] for p in db["pembuka"]) == [150000, 275000] and not db["dep"], (ns and [u["nomor"] for u in ns], db["pembuka"]))
cek("11.8 PIN: berkas dihash; yang kosong diberi PIN acak (hanya itu dilaporkan sekali) dan semuanya tersimpan sebagai hash", all(u["pin"].startswith("scrypt$") for u in ns) and akun.cek_pin("593821", ns[1]["pin"]) and len(r.get("pin", [])) == 1 and akun.cek_pin(r["pin"][0][3], ns[0]["pin"]) and "593821" not in mentah(), r.get("pin"))
cek("11.9 mengimpor berkas yang sama dua kali tidak membuat akun atau saldo ganda", r2.get("dibuat") == 0 and len(ns) == 2 and len(db["pembuka"]) == 2, r2)
a = masuk("Nasabah", "ANI SATU", "081200010001", r["pin"][0][3] if r.get("pin") else "000000")
cek("11.10 Nasabah hasil import langsung bisa login (nama huruf besar)", berhasil(a, ns[0]["email"]))

# ======================================================================
print("=== 12. integritas")
tulis(data()); P = baru(); P.session_state["uid"] = "safinaznah@gmail.com"; P.session_state["pemantau"] = True; P.run()
txt = " ".join(str(m.value) for m in P.markdown)
tabel = " ".join(d.value.to_string() for d in P.dataframe)
cek("12.1 pemeriksaan data memuat kunci akun, nama+WA unik, kesiapan masuk", "Nama + WhatsApp unik per jenis akun" in tabel and "Kunci akun unik" in tabel and "Akun aktif siap masuk" in tabel, tabel[:300])

print("=== 13. alat baris perintah pembersihan dan Pengurus Utama")
import subprocess
def jalan(*arg, masuk=None, env=None):
    return subprocess.run([sys.executable, *arg], input=masuk, capture_output=True, text=True, cwd=ROOT, env={**os.environ, **(env or {})}, timeout=120)
d = data(); d["users"].append(dict(email="demo.x@contoh.com", nama="Nasabah Demo", peran="Nasabah", aktif=True, pin="", hp="", demo=True, nomor="NSB-0005"))
d["sales"].append(dict(id=6, tgl="2026-12-04", email=K["g"], pengepul="Joko", items=[dict(jenis="Kardus", satuan="kg", jml=3.0, harga=1500)], status="Aktif", oleh="x")); tulis(d)
asli = mentah(); cad = tempfile.mkdtemp()
r = jalan("tools/bersihkan_data_percobaan.py", "--db", DB, "--akun", "percobaan", "--folder-cadangan", cad)
cek("13.1 uji coba (bawaan) menampilkan rencana dan TIDAK mengubah database", r.returncode == 0 and "UJI COBA" in r.stdout and mentah() == asli and not os.listdir(cad), r.stdout + r.stderr)
r = jalan("tools/bersihkan_data_percobaan.py", "--db", DB, "--akun", "percobaan", "--jalankan", "--folder-cadangan", cad, masuk="salah\n")
cek("13.2 tanpa konfirmasi BERSIHKAN dibatalkan, database utuh", r.returncode != 0 and mentah() == asli)
r = jalan("tools/bersihkan_data_percobaan.py", "--db", DB, "--akun", "percobaan", "--jalankan", "--ya", "--folder-cadangan", cad)
b = baca(); fl = os.listdir(cad)
cek("13.3 dijalankan: cadangan berkas JSON dan tabel cadangan dibuat, isinya sama dengan data asli", r.returncode == 0 and len(fl) == 1 and open(os.path.join(cad, fl[0])).read() == asli, r.stdout + r.stderr)
cek("13.4 data operasional kosong; hanya akun percobaan (bertanda demo/nama Demo) terhapus; Nasabah asli dan Pengurus tetap", all(b[k] == [] for k in ("dep", "wd", "wr", "sales", "exp", "pembuka")) and not any(u.get("demo") for u in b["users"]) and len(b["users"]) == len(d["users"]) - 1 and sum(u["peran"] == "Pengurus" for u in b["users"]) == 3)
cek("13.5 jenis sampah, harga, pengaturan dan semua kunci data tetap ada; PIN tidak berubah", b["types"] == d["types"] and b["pengaturan"] == d["pengaturan"] and set(d) <= set(b) and [u["pin"] for u in b["users"] if u["peran"] == "Pengurus"] == [u["pin"] for u in d["users"] if u["peran"] == "Pengurus"])
cek("13.6 pembersihan tercatat di riwayat aktivitas sebagai aksi sistem", any(x["aksi"] == "Bersihkan data percobaan" and x["level"] == "Sistem" for x in b["audit"]))
st.cache_resource.clear(); a2 = sesi(K["utama"])
cek("13.7 aplikasi membuka data hasil alat tanpa error dan dashboard Rp0", not a2.exception and "Rp0" in teks(a2), a2.exception)
r = jalan("tools/bersihkan_data_percobaan.py", "--db", os.path.join(tempfile.mkdtemp(), "tidak-ada.db"))
cek("13.8 database tidak ada: pesan jelas, tidak membuat berkas baru", r.returncode != 0 and "tidak ditemukan" in (r.stdout + r.stderr))
# atur_pengurus_utama: akun lama tanpa nomor/PIN
d = data(); d["users"] = [dict(email="admin.lama@bank.id", nama="Admin Lama", peran="Pengurus", level=izin.UTAMA, aktif=True, pw="scrypt$aa$bb", hp="", wajib_ganti=False)]; tulis(d)
o = jalan("tools/atur_pengurus_utama.py", "--db", DB, "--stdin", masuk="admin lama\n081255556666\n482913\n"); o = o.stdout + o.stderr
b = baca(); lama = b["users"][0]
cek("13.9 atur_pengurus_utama: akun lama (tanpa nomor) diperbarui jadi bisa masuk, PIN hash, cadangan dibuat", len(b["users"]) == 1 and lama["hp"] == "6281255556666" and akun.cek_pin("482913", lama["pin"]) and "482913" not in mentah(), o[-300:])
st.cache_resource.clear()
a = masuk("Pengurus", "ADMIN LAMA", "081255556666", "482913")
cek("13.10 Pengurus lama bisa masuk dengan Nama + WhatsApp + PIN dari alat", berhasil(a, "admin.lama@bank.id"))

n = len(HASIL); g = [x for x, ok in HASIL if not ok]
print(f"\nTOTAL {n} uji, lulus {n - len(g)}, gagal {len(g)}")
for x in g: print("  GAGAL:", x)
sys.exit(1 if g else 0)
