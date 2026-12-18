"""Uji v2.4: header landing minimalis, skrip navigasi (scroll ke atas, sidebar HP), pengaman baca-saja, Pemantau hanya-hash.
Jalankan: python tests/uji_v24.py   (SQLite sementara; tidak menyentuh data asli).
Uji scroll/sidebar di peramban sungguhan memerlukan Playwright dan tidak termasuk di sini; bagian ini memeriksa kode dan alur lewat AppTest."""
import os, sys, ast, json, sqlite3, tempfile, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["ECOLEDGER_DEBUG"] = "1"
DB = os.path.join(tempfile.mkdtemp(), "p.db"); os.environ["BANKSAMPAH_DB"] = DB
os.environ.pop("PEMANTAU_PASSWORD_HASH", None)
os.environ["PEMANTAU_PASSWORD"] = "Sandi-Teks-Biasa-1"  # jalur teks biasa sudah dicabut: harus DIABAIKAN
from streamlit.testing.v1 import AppTest
from _modul import akun, izin
HASIL = []
def cek(n, ok, info=""):
    HASIL.append(bool(ok)); print(("LULUS " if ok else "GAGAL ") + n + (f"  [{info}]" if info and not ok else ""))
APP = os.path.join(ROOT, "app.py"); SRC = open(APP, encoding="utf-8").read()
def tombol(at, label): return next((b for b in at.button if b.label == label), None)

print("=== 1. kode")
t = ast.parse(SRC); telanjang = []
for n in ast.walk(t):
    if isinstance(n, ast.Expr) and not (isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)) and isinstance(n.value, (ast.Tuple, ast.Name, ast.Attribute, ast.Subscript, ast.BinOp, ast.Compare, ast.List, ast.Dict, ast.JoinedStr, ast.Constant, ast.BoolOp, ast.IfExp)):
        telanjang.append((n.lineno, ast.get_source_segment(SRC, n)[:60]))
cek("1.1 tidak ada ekspresi berdiri sendiri (fitur 'magic' Streamlit bisa menampilkan salt/hash di layar)", not telanjang, telanjang)
i = SRC.index('JS_SIDEBAR = """<script>'); j = SRC.index('</script>"""', i); js = SRC[i + len('JS_SIDEBAR = """<script>'):j]
cek("1.2 skrip navigasi tanpa karakter '<' (sanitizer HTML Streamlit membuang skrip yang mirip tag)", "<" not in js)
cek("1.3 skrip navigasi: sidebar hanya ditutup di layar kecil dan memakai penanda halaman", "max-width: 1024px" in js and "data-eco-view" in js)
cek("1.4 tidak ada kata sandi/hash Pemantau tertanam di source", "Sandi-Teks-Biasa" not in SRC and "scrypt$" not in SRC.replace('scrypt$...', "").replace('"scrypt$"', ""))

print("=== 2. landing dan alur login")
akun_u = dict(email="pgr-u@" + akun.DOMAIN_INTERNAL, nama="Budi", peran="Pengurus", aktif=True, pin=akun.hash_pin("482915"), hp="6281200000001", wajib_ganti=False, level=izin.UTAMA)
d = dict(types=[dict(nama="Kardus", satuan="kg", harga=2000, aktif=True)], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[], salur=[], pengaturan={"wa": ""}, seq=0, pembuka=[], audit=[], login_log=[], error_log=[], updates=[], update_seq=0, versi_log=[], nomor_seq=0, users=[akun_u])
con = sqlite3.connect(DB); con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)"); con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()
at = AppTest.from_file(APP, default_timeout=120); at.run()
cek("2.1 header landing tanpa tombol Masuk/Panduan; hero punya dua tombol", not tombol(at, "Masuk") and not tombol(at, "Panduan") and tombol(at, "Masuk ke Aplikasi") and tombol(at, "Baca Panduan") and not at.exception)
tombol(at, "Masuk ke Aplikasi").click(); at.run()
cek("2.2 halaman pilih akun: tiga pilihan, tanpa Panduan berulang", all(tombol(at, f"Masuk sebagai {p}") for p in ("Pengurus", "Nasabah", "Pengepul")) and not tombol(at, "Panduan"))
tombol(at, "Masuk sebagai Pengurus").click(); at.run()
cek("2.3 setelah memilih Pengurus langsung formulir login; tidak ada pilihan akun lagi", [x.label for x in at.text_input] == ["Nama Lengkap", "Nomor WhatsApp", "PIN"] and not tombol(at, "Masuk sebagai Nasabah"))
b_ = AppTest.from_file(APP, default_timeout=120); b_.run(); tombol(b_, "Baca Panduan").click(); b_.run()
cek("2.4 Baca Panduan membuka halaman panduan yang sudah ada; Kembali menuju landing", any("Panduan Penggunaan" in str(m.value) for m in b_.markdown) and tombol(b_, "Kembali") is not None and not b_.exception)
tombol(b_, "Kembali").click(); b_.run()
tombol(b_, "Masuk ke Aplikasi").click(); b_.run(); tombol(b_, "Masuk sebagai Nasabah").click(); b_.run(); tombol(b_, "Kembali").click(); b_.run()
cek("2.5 Kembali dari login -> pilihan akun", tombol(b_, "Masuk sebagai Pengepul") is not None)

print("=== 3. Pemantau hanya-hash")
a = AppTest.from_file(APP, default_timeout=120); a.session_state["awal"] = "login"; a.session_state["login_role"] = "Pemantau"; a.run()
txt = "\n".join(str(m.value) for m in list(a.markdown) + list(a.info) + list(a.warning))
cek("3.1 PEMANTAU_PASSWORD teks biasa diabaikan: tetap 'belum diaktifkan' + status konfigurasi", "belum diaktifkan" in txt and "Status konfigurasi" in txt)
cek("3.2 status konfigurasi tidak memuat nilai rahasia", "Sandi-Teks-Biasa" not in txt)

print(f"\nTOTAL {len(HASIL)} uji, lulus {sum(HASIL)}, gagal {len(HASIL) - sum(HASIL)}")
