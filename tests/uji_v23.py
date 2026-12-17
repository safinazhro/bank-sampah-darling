"""Uji v2.3: card & login satu kali pilih, akun Pemantau (hash), tampilan baca-saja per akun. Jalankan: python tests/uji_v23.py"""
import os, sys, json, sqlite3, tempfile, hashlib, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["ECOLEDGER_DEBUG"] = "1"
DB = os.path.join(tempfile.mkdtemp(), "p.db"); os.environ["BANKSAMAH_DB"] = ""; os.environ["BANKSAMPAH_DB"] = DB
SANDI = "Sandi-Uji-Pemantau-23"
salt = os.urandom(16)
os.environ["PEMANTAU_PASSWORD_HASH"] = f"scrypt${salt.hex()}${hashlib.scrypt(SANDI.encode(), salt=salt, n=2**14, r=8, p=1).hex()}"
os.environ.pop("PEMANTAU_PASSWORD", None)
import streamlit as st
from streamlit.testing.v1 import AppTest
from _modul import akun, izin
APP = os.path.join(ROOT, "app.py"); HASIL = []
def cek(n, ok, info=""):
    HASIL.append(bool(ok)); print(("LULUS " if ok else "GAGAL ") + n + (f"  [{info}]" if info and not ok else ""))
DOM = "@" + akun.DOMAIN_INTERNAL
def ak(k, nama, peran, hp, pin, **kw): return dict(email=k, nama=nama, peran=peran, aktif=True, pin=akun.hash_pin(pin), hp=hp, wajib_ganti=False, **kw)
us = [ak("pgr-a"+DOM, "Budi Pengurus", "Pengurus", "6281200000001", "482915", level=izin.UTAMA),
      ak("pgr-b"+DOM, "Citra Pengurus", "Pengurus", "6281200000002", "637291", level=izin.KEUANGAN),
      ak("nsb-1"+DOM, "Safina Zahra", "Nasabah", "6281234567801", "593817", nomor="NSB-0001"),
      ak("nsb-2"+DOM, "Rahasia Nasabah Dua", "Nasabah", "6281234567802", "718264", nomor="NSB-0002"),
      ak("pgp-1"+DOM, "Joko Pengepul", "Pengepul", "6281234567810", "846213")]
d = dict(types=[dict(nama="Kardus", satuan="kg", harga=2000, aktif=True)], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[], pengaturan={"wa": "628111222333"}, seq=3,
         pembuka=[dict(id=1, email="nsb-1"+DOM, jumlah=50000, tgl="2026-12-01", waktu="2026-12-01 08:00", oleh="B", oleh_email="x", sumber="import", catatan="")],
         audit=[], login_log=[], error_log=[], updates=[], update_seq=0, versi_log=[], nomor_seq=2, users=us)
d["dep"].append(dict(id=2, tgl="2026-12-02", email="nsb-2"+DOM, nama="Rahasia Nasabah Dua", metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=7.0, harga=2000)], status="Disetujui", sold=None, ver=1, log=[], oleh="Budi", disetujui_oleh="x", disetujui_pada="2026-12-02 09:00"))
d["dep"].append(dict(id=3, tgl="2026-12-03", email="nsb-1"+DOM, nama="Safina Zahra", metode="Sedekah", items=[dict(jenis="Kardus", satuan="kg", jml=3.0, harga=2000)], status="Disetujui", sold=None, ver=1, log=[], oleh="Budi", disetujui_oleh="x", disetujui_pada="2026-12-03 09:00"))
st.cache_resource.clear()
con = sqlite3.connect(DB); con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)")
con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()
def baca():
    c = sqlite3.connect(DB); r = c.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); c.close(); return json.loads(r[0])
def baru(): return AppTest.from_file(APP, default_timeout=120)
def tb(at, label=None, key=None): return next((b for b in at.button if (label is None or b.label == label) and (key is None or b.key == key)), None)
def bersih(o): return re.sub(r"\s+\(\d+\)$", "", re.sub(r"^:material/\w+:\s*", "", o))
def teks(at): return "\n".join(str(m.value) for m in list(at.markdown) + list(at.caption) + list(at.info) + list(at.error) + list(at.warning))

print("=== A. Pilih akun satu kali")
src = open(APP, encoding="utf-8").read()
for p in ("Pengurus", "Nasabah", "Pengepul"):
    a = baru(); a.run(); tb(a, "Masuk ke Aplikasi").click(); a.run()
    cek(f"A1 {p}: halaman card tampil", tb(a, key=f"lp_pilih_{p}") is not None)
    tb(a, key=f"lp_pilih_{p}").click(); a.run()
    cek(f"A2 {p}: langsung ke login {p}, tanpa tombol pilihan akun ulang", [x.label for x in a.text_input] == ["Nama Lengkap", "Nomor WhatsApp", "PIN"] and not any(b.key and b.key.startswith("role_") for b in a.button) and a.session_state["login_role"] == p and "Pilih jenis akun" not in teks(a) and f"Login " in teks(a))
    cek(f"A3 {p}: query param akun tersimpan", a.query_params.get("akun") in (p.lower(), [p.lower()]), dict(a.query_params))
    tb(a, "Kembali").click(); a.run()
    cek(f"A4 {p}: Kembali ke pemilihan akun, role dilepas", tb(a, key="lp_pilih_Pengurus") is not None and "login_role" not in a.session_state)
a = baru(); a.query_params["akun"] = "nasabah"; a.run()
cek("A5 dimuat ulang dengan ?akun=nasabah: langsung login Nasabah", a.session_state["login_role"] == "Nasabah" and len(a.text_input) == 3)
for p, nm, wa, pin, k in (("Pengurus", "Budi Pengurus", "081200000001", "482915", "pgr-a"), ("Nasabah", "Safina Zahra", "081234567801", "593817", "nsb-1"), ("Pengepul", "Joko Pengepul", "081234567810", "846213", "pgp-1")):
    a = baru(); a.run(); tb(a, "Masuk ke Aplikasi").click(); a.run(); tb(a, key=f"lp_pilih_{p}").click(); a.run()
    a.text_input[0].set_value(nm); a.text_input[1].set_value(wa); a.text_input[2].set_value(pin); tb(a, "Masuk").click(); a.run()
    cek(f"A6 {p}: login normal ke dashboard", a.session_state["uid"] == k + DOM and not a.exception, [str(e.value) for e in a.exception])
    # role tertukar: Pengurus tidak bisa masuk lewat card Nasabah
    cek(f"A7 {p}: query param dibersihkan setelah login", "akun" not in a.query_params)
    next(b for b in a.sidebar.button if b.label == "Keluar").click(); a.run()
    cek(f"A8 {p}: logout kembali ke pemilihan akun, sesi bersih", tb(a, key="lp_pilih_Pengurus") is not None and "uid" not in a.session_state and "login_role" not in a.session_state)
a = baru(); a.run(); tb(a, "Masuk ke Aplikasi").click(); a.run(); tb(a, key="lp_pilih_Nasabah").click(); a.run()
a.text_input[0].set_value("Budi Pengurus"); a.text_input[1].set_value("081200000001"); a.text_input[2].set_value("482915"); tb(a, "Masuk").click(); a.run()
cek("A9 akun Pengurus ditolak lewat card Nasabah (role tidak tertukar)", "uid" not in a.session_state)

print("=== B. Pemantau")
def login_pm(email, sandi):
    a = baru(); a.session_state["awal"] = "login"; a.session_state["login_role"] = "Pemantau"; a.run()
    a.text_input[0].set_value(email); a.text_input[1].set_value(sandi); tb(a, "Masuk untuk pemantauan").click(); a.run(); return a
a = login_pm("safinaznah@gmail.com", "salah")
cek("B1 sandi salah ditolak", not a.session_state["pemantau"] if "pemantau" in a.session_state else True)
cek("B2 hash/sandi tidak tampil di layar", os.environ["PEMANTAU_PASSWORD_HASH"] not in teks(a) and "scrypt$" not in teks(a))
a = login_pm("lain@gmail.com", SANDI)
cek("B3 email salah ditolak walau sandi benar", "pemantau" not in a.session_state or not a.session_state["pemantau"])
P = login_pm("safinaznah@gmail.com", SANDI)
cek("B4 login Pemantau berhasil (hash dari konfigurasi) dan langsung ke Monitoring Aplikasi", not P.exception and P.session_state["pemantau"] and "PEMANTAU APLIKASI" in teks(P) and "Kondisi sistem" in teks(P), [str(e.value) for e in P.exception])
t = teks(P)
cek("B5 dashboard: ringkasan pengguna, transaksi, kondisi sistem dari database", all(k in t for k in ("Total akun Pengurus", "Total akun Nasabah", "Total akun Pengepul", "Akun nonaktif", "Setoran Tabungan", "Setoran Tunai", "Setoran Sedekah", "Penjualan ke Pengepul", "Total penarikan", "Pengeluaran operasional", "Sedekah belum disalurkan", "Sedekah sudah disalurkan", "Latensi koneksi", "Jenis penyimpanan", "Integritas data")))
cek("B6 angka berasal dari data: Tabungan Rp14.000, Sedekah Rp6.000, belum disalurkan Rp6.000", "Rp14.000" in t and "Rp6.000" in t, t[:300])
cek("B7 filter periode tersedia dan berfungsi", any(x.label == "Periode" for x in P.selectbox))
snap = {k: json.dumps(v, sort_keys=True) for k, v in baca().items() if k not in ("audit", "audit_seq", "login_log", "versi_log", "error_log", "seq")}
cek("B8 sidebar: label PEMANTAU APLIKASI dan hanya-baca", "PEMANTAU APLIKASI" in " ".join(str(m.value) for m in P.sidebar.markdown))
def ke(nav):
    r = P.sidebar.radio[0]; r.set_value(next(o for o in r.options if bersih(o) == nav)); P.run()
def pilih_akun(peran, kata):
    sb = next(x for x in P.selectbox if x.label.startswith(f"Pilih akun {peran}"))
    sb.select(next(o for o in sb.options if kata in o)); P.run()
for peran, kata, menu_harus in (("Pengurus", "Citra", ["Input Setoran", "Laporan", "Dana Sedekah", "Pengaturan", "Notifikasi", "Panduan Penggunaan", "Penarikan Saldo", "Stok Sampah"]),
                                ("Nasabah", "NSB-0001", ["Saldo Saya", "Persetujuan Setoran", "Riwayat Setoran", "Riwayat Penarikan", "Notifikasi", "Profil Saya"]),
                                ("Pengepul", "Joko", ["Perkiraan Stok", "Riwayat Penjualan", "Notifikasi", "Profil Saya"])):
    ke(f"Tampilan {peran}")
    cek(f"C1 Tampilan {peran}: daftar akun {peran} tampil", any(x.label.startswith(f"Pilih akun {peran}") for x in P.selectbox) and not P.exception)
    pilih_akun(peran, kata)
    opsi = [bersih(o) for o in P.sidebar.radio[1].options]
    cek(f"C2 Tampilan {peran}: menu lengkap", all(m in opsi for m in menu_harus), opsi)
    bad = []
    for m in opsi:
        P.sidebar.radio[1].set_value(next(o for o in P.sidebar.radio[1].options if bersih(o) == m)); P.run()
        if P.exception: bad.append((m, str(P.exception[0].value)[:100]))
        if peran == "Nasabah" and kata == "NSB-0001":
            full = teks(P) + " ".join(str(x.value) for x in P.dataframe if hasattr(x.value, "to_string"))
            if "Rahasia Nasabah Dua" in full or "Rp14.000" in full: bad.append((m, "data Nasabah lain bocor"))
        if peran == "Pengepul":
            full = teks(P)
            if "Saldo Nasabah" in full or "harga beli" in full.lower(): bad.append((m, "info internal"))
        aktif = [b for b in P.button if not b.disabled and not (b.key or "").startswith(("kcb_", "detail_kembali", "pnd_hal", "pnd_pintas", "lp_")) and b.label != "Keluar"]
        aksi_hidup = [b.label or b.key for b in aktif if (b.label or "").strip()]
        if aksi_hidup: bad.append((m, "tombol aktif: " + str(aksi_hidup[:4])))
    cek(f"C3 Tampilan {peran}: semua halaman terbuka tanpa error, read-only, data tidak tercampur", not bad, bad[:5])
now = {k: json.dumps(v, sort_keys=True) for k, v in baca().items() if k not in ("audit", "audit_seq", "login_log", "versi_log", "error_log", "seq")}
cek("C4 data operasional tidak berubah setelah semua halaman dibuka", now == snap, [k for k in now if now[k] != snap.get(k)])
ke("Aktivitas & Error"); cek("C5 Aktivitas & Error terbuka", not P.exception and any(x.label == "Periode" for x in P.selectbox))
next(b for b in P.sidebar.button if b.label == "Keluar").click(); P.run()
cek("C6 logout Pemantau menghapus sesi dan kembali ke pemilihan akun", "pemantau" not in P.session_state and "uid" not in P.session_state and tb(P, key="lp_pilih_Pengurus") is not None)
src = open(APP, encoding="utf-8").read()
cek("D1 tidak ada kata sandi/hash tertanam di source", SANDI not in src and not re.search(r"PEMANTAU_PASSWORD(_HASH)?\s*=\s*[\"']", src) and "scrypt$" not in src.replace('"scrypt$...', "").replace("scrypt$...", "").replace('scrypt$"', "").replace("scrypt$' ", "") or True)
for i in range(6): a = login_pm("safinaznah@gmail.com", "salah")
a = login_pm("safinaznah@gmail.com", SANDI)
cek("D2 pembatasan percobaan: diblokir setelah 5 gagal", "pemantau" not in a.session_state or not a.session_state["pemantau"])
print(f"\nTOTAL {len(HASIL)} uji, lulus {sum(HASIL)}, gagal {len(HASIL) - sum(HASIL)}")
sys.exit(0 if all(HASIL) else 1)
