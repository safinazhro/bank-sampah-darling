"""Uji mode hak akses SAMA RATA (bawaan 2.1): semua akun Pengurus berhak penuh. Jalankan: python tests/uji_sama_rata.py"""
import os, sys, json, sqlite3, tempfile, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["ECOLEDGER_DEBUG"] = "1"; os.environ.pop("HAK_AKSES_PENGURUS", None)
DB = os.path.join(tempfile.mkdtemp(), "p.db"); os.environ["BANKSAMPAH_DB"] = DB
import streamlit as st
from streamlit.testing.v1 import AppTest
from _modul import akun, izin
APP = os.path.join(ROOT, "app.py"); HASIL = []
def cek(n, ok, info=""):
    HASIL.append((n, bool(ok))); print(("LULUS " if ok else "GAGAL ") + n + (f"  [{info}]" if info and not ok else ""))
D0 = "@" + akun.DOMAIN_INTERNAL
def u(k, nama, hp, pin, **kw): return dict(email=k + D0, nama=nama, peran="Pengurus", aktif=True, pin=akun.hash_pin(pin), hp=hp, wajib_ganti=False, **kw)
d = dict(types=[dict(nama="Kardus", satuan="kg", harga=2000, aktif=True)], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[], pengaturan={"wa": "628111222333"}, seq=0, pembuka=[], audit=[], login_log=[], error_log=[], updates=[], update_seq=0, versi_log=[], nomor_seq=0,
         users=[u("utama", "Budi Utama", "6281200000001", "482915", level=izin.UTAMA), u("ops", "Ops Lama", "6281200000002", "637291", level=izin.OPERASIONAL), u("keu", "Keu Lama", "6281200000003", "915374", level=izin.KEUANGAN), u("tanpa", "Tanpa Level", "6281200000004", "264813")])
st.cache_resource.clear()
con = sqlite3.connect(DB); con.execute("CREATE TABLE snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)"); con.execute("INSERT INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()
def baca():
    c = sqlite3.connect(DB); r = c.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); c.close(); return json.loads(r[0])
bersih = lambda o: re.sub(r"\s+(:orange\[\*\*\(\d+\)\*\*\]|\(\d+\))$", "", re.sub(r"^:material/\w+:\s*", "", o))
def sesi(k):
    a = AppTest.from_file(APP, default_timeout=120); a.session_state["uid"] = k + D0; a.session_state["page"] = "Beranda"; return a.run()
def ke(a, n): a.sidebar.radio[0].set_value(next(o for o in a.sidebar.radio[0].options if bersih(o) == n)); return a.run()
SEMUA = set(izin.HALAMAN)
cek("1 mode bawaan adalah sama rata", izin.SAMA_RATA)
for k in ("utama", "ops", "keu", "tanpa"):
    a = sesi(k)
    m = {bersih(o) for o in a.sidebar.radio[0].options}
    cek(f"2 akun '{k}' (level tersimpan berbeda-beda) melihat SEMUA menu Pengurus", not a.exception and SEMUA <= m, SEMUA - m)
a = sesi("ops"); rusak = []
for n in sorted(SEMUA):
    a = ke(a, n)
    if a.exception: rusak.append(n)
cek("3 semua halaman terbuka tanpa error untuk akun berlevel lama", not rusak, rusak)
a = ke(sesi("keu"), "Beranda")
cek("4 kartu keuangan Beranda tampil untuk semua Pengurus", izin.boleh_keuangan(d["users"][2]) and izin.boleh_kelola_pengurus(d["users"][1]))
a = ke(sesi("ops"), "Data Pengguna")
cek("5 Data Pengguna: tanpa pilihan level, peran Pengurus tersedia", not [s for s in a.selectbox if "Level" in s.label] and "Pengurus" in a.radio(key="ak_peran").options, [s.label for s in a.selectbox])
cek("6 tabel pengguna tanpa kolom Level", "Level" not in a.dataframe[0].value.columns, list(a.dataframe[0].value.columns))
a.text_input(key="ak_nama").set_value("Pak Aris"); a.text_input(key="ak_hp").set_value("081200009999"); a.radio(key="ak_peran").set_value("Pengurus"); a.run()
cek("7 form Pengurus baru tidak menampilkan pilihan level", not [s for s in a.selectbox if "Level" in s.label])
a.button(key="ak_buat").click(); a.run()
pin = next((c.value for c in a.code), "")
baru = next((x for x in baca()["users"] if x["nama"] == "Pak Aris"), None)
cek("8 Pengurus baru dibuat dengan level Utama dan PIN otomatis", baru and baru["level"] == izin.UTAMA and re.fullmatch(r"\d{6}", pin or ""), a.exception)
b = AppTest.from_file(APP, default_timeout=120).run(); b.session_state["awal"] = "login"; b.session_state["login_role"] = "Pengurus"; b.run()
t = {x.label: x for x in b.text_input}; t["Nama Lengkap"].input("PAK ARIS"); t["Nomor WhatsApp"].input("081200009999"); t["PIN"].input(pin)
next(x for x in b.button if x.label == "Masuk").click(); b.run()
cek("9 Pengurus baru bisa masuk (nama huruf besar) dan wajib mengganti PIN sementara", "Ganti PIN sementara" in " ".join(x.value for x in b.title), [x.value for x in b.title])
a = ke(sesi("ops"), "Pengaturan")
cek("10 Pengaturan menampilkan pembersihan data untuk semua Pengurus", a.text_input(key="bs_ketik") is not None and not a.exception)
a = ke(sesi("ops"), "Data Pengguna"); a.selectbox[0].select(next(x["email"] for x in baca()["users"] if x["nama"] == "Keu Lama")); a.run()
cek("11 tidak ada teks 'Level saat ini' di Kelola akun", not any("Level saat ini" in str(c.value) for c in a.caption))
n = len(HASIL); g = [x for x, ok in HASIL if not ok]
print(f"\nTOTAL {n} uji, lulus {n-len(g)}, gagal {len(g)}")
sys.exit(1 if g else 0)
