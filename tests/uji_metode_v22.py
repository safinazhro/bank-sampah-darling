"""Uji EcoLedger Darling 2.2: metode Tabungan/Tunai/Sedekah, dana sedekah, Nasabah tanpa saldo/WhatsApp, Net Kas, notifikasi,
kartu gradasi, dan keamanan data. Memakai AppTest (aplikasi sungguhan) dengan SQLite sementara.
Jalankan dari folder proyek:  python tests/uji_metode_v22.py"""
import os, sys, json, re, sqlite3, tempfile, copy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["BANKSAMPAH_DB"] = os.path.join(tempfile.mkdtemp(), "v22.db")
import streamlit as _st
from streamlit.testing.v1 import AppTest
from _modul import akun, impor, tema
APP = os.path.join(ROOT, "app.py")
from datetime import date

JENIS0 = [("Kardus", "kg", 2000), ("Besi", "kg", 4000), ("Buku", "kg", 1000)]
P1, N1, N2, G1 = "p1@uji", "n1@uji", "n2@uji", "g1@uji"
from datetime import datetime
from zoneinfo import ZoneInfo
HARI = datetime.now(ZoneInfo("Asia/Jakarta")).date().isoformat()  # sama dengan zona waktu aplikasi (WIB)

def data_awal():
    return dict(types=[dict(nama=n, satuan=s, harga=h, aktif=True) for n, s, h in JENIS0], hist=[], dep=[], wd=[], sales=[], exp=[], wr=[], pengaturan={"wa": ""}, seq=0,
                users=[dict(email=P1, nama="Pengurus Uji", peran="Pengurus", aktif=True, pin="", hp="6281200000001"),
                       dict(email=N1, nama="Nasabah Satu", peran="Nasabah", aktif=True, pin="", hp="6281200000002"),
                       dict(email=N2, nama="Nasabah Dua", peran="Nasabah", aktif=True, pin="", hp=""),   # hanya nama
                       dict(email=G1, nama="Pengepul Uji", peran="Pengepul", aktif=True, pin="", hp="6281200000003")])

def tulis_db(d):
    _st.cache_resource.clear()
    global DB
    DB = os.path.join(tempfile.mkdtemp(), "v22.db"); os.environ["BANKSAMPAH_DB"] = DB
    con = sqlite3.connect(DB); con.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)")
    con.execute("INSERT OR REPLACE INTO snapshot VALUES (1, ?, 'x')", (json.dumps(d),)); con.commit(); con.close()

def baca_db():
    con = sqlite3.connect(DB); r = con.execute("SELECT data FROM snapshot WHERE id=1").fetchone(); con.close(); return json.loads(r[0])

HASIL = []
def cek(nama, kondisi, info=""):
    HASIL.append((nama, bool(kondisi))); print(("LULUS " if kondisi else "GAGAL ") + nama + (f"  [{info}]" if info and not kondisi else ""))

def sesi(email, page=None):
    a = AppTest.from_file(APP, default_timeout=120); a.session_state["uid"] = email; a = a.run()
    return pilih(a, page) if page else a
def pilih(at, nama):
    r = at.sidebar.radio[0]; opsi = [o for o in r.options if re.sub(r"^:material/\w+:\s*", "", o).startswith(nama)]
    r.set_value(opsi[0]); return at.run()
def tombol(at, label): return next((b for b in at.button if b.label == label), None)
def teks(at):
    out = []
    for k in ("markdown", "caption", "info", "success", "error", "warning", "subheader"):
        out += [str(getattr(e, "value", "")) for e in getattr(at, k)]
    for df in at.dataframe:
        try: out.append(df.value.to_string())
        except Exception: pass
    return "\n".join(out)

def nilai(d): return sum(i["jml"] * i["harga"] for i in d["items"])
def saldo_db(db, email):
    return sum(p["jumlah"] for p in db.get("pembuka", []) if p["email"] == email) + sum(nilai(d) for d in db["dep"] if d["email"] == email and d["status"] == "Disetujui" and d["metode"] == "Tabung") - sum(w["jumlah"] for w in db["wd"] if w["email"] == email)

def input_setoran(nasabah, jenis, jumlah, metode, langsung=True, bayar=False):
    at = sesi(P1, "Input Setoran")
    list(at.selectbox)[0].select(nasabah); at.run()
    next(r for r in at.radio if r.label == "Metode transaksi").set_value(metode); at.run()
    list(at.selectbox)[1].select(jenis); at.run()
    list(at.number_input)[0].set_value(jumlah); at.run()
    if langsung:
        next(c for c in at.checkbox if "nasabah menyatakan setuju" in c.label).check(); at.run()
        if bayar:
            next(c for c in at.checkbox if "sudah diserahkan kepada nasabah" in c.label).check(); at.run()
        tombol(at, "Simpan & Setujui").click()
    else:
        next(r for r in at.radio if r.label == "Persetujuan nasabah").set_value("Nasabah setuju lewat akunnya"); at.run()
        tombol(at, "Simpan & Kirim ke Nasabah").click()
    at = at.run(); sesi(P1)  # satu proses lagi supaya perubahan (mis. notifikasi) tersimpan
    return at

print("=== 0. Migrasi aman: basis data lama (tanpa kunci salur) tetap utuh")
lama = data_awal(); lama["seq"] = 2
lama["dep"] = [dict(id=1, tgl="2026-11-01", email=N1, nama="Nasabah Satu", metode="Tabung", items=[dict(jenis="Kardus", satuan="kg", jml=5.0, harga=2000)], status="Disetujui", sold=None, ver=1, log=[], oleh="x"),
               dict(id=2, tgl="2026-11-02", email=N1, nama="Nasabah Satu", metode="Tunai", items=[dict(jenis="Besi", satuan="kg", jml=1.0, harga=4000)], status="Disetujui", sold=None, ver=1, log=[], oleh="x")]
salinan = copy.deepcopy(lama)
tulis_db(lama); at = sesi(P1); sesi(P1)
db = baca_db()
cek("0.1 aplikasi terbuka tanpa error pada data lama", not at.exception, [str(e.value)[:150] for e in at.exception])
cek("0.2 setoran dan akun lama tidak berubah/hilang", db["dep"] == salinan["dep"] and [u["email"] for u in db["users"]] == [u["email"] for u in salinan["users"]], "")
cek("0.3 hanya kunci baru yang ditambahkan (salur), tidak ada kunci lama hilang", "salur" in db and set(salinan) <= set(db), set(salinan) - set(db))
cek("0.4 saldo lama tetap Rp10.000 (Tabung saja; Tunai lama tidak menambah saldo)", saldo_db(db, N1) == 10000)

print("=== 1. Tabungan: setoran Rp10.000 -> saldo bertambah setelah disetujui")
tulis_db(data_awal())
a = input_setoran(N1, "Kardus", 5.0, "Tabung", langsung=False)
db = baca_db(); d = db["dep"][0]
cek("1.1 tersimpan metode Tabung, total Rp10.000, status Menunggu", d["metode"] == "Tabung" and nilai(d) == 10000 and d["status"] == "Menunggu", d)
cek("1.2 sebelum disetujui saldo belum bertambah", saldo_db(db, N1) == 0)
n = sesi(N1, "Persetujuan Setoran")
cek("1.3 Nasabah melihat penjelasan metode Tabungan", "saldo tabungan" in teks(n).lower() and "Tabungan" in teks(n), teks(n)[:300])
next(c for c in n.checkbox if "mencocokkan" in c.label).check(); n.run(); tombol(n, "Setujui Setoran").click(); n.run(); sesi(P1)
db = baca_db()
cek("1.4 setelah disetujui: status Disetujui dan saldo Rp10.000", db["dep"][0]["status"] == "Disetujui" and saldo_db(db, N1) == 10000)
s = sesi(N1, "Saldo Saya"); sesi(N1, "Saldo Saya")
cek("1.5 halaman Saldo Saya menampilkan Rp10.000 dan mutasi tabungan", "Rp10.000" in teks(s) and "Setoran tabung" in teks(s), teks(s)[:300])
cek("1.6 sesi berulang tidak menambah saldo dua kali", saldo_db(baca_db(), N1) == 10000 and len(baca_db()["dep"]) == 1)
cek("1.7 Nasabah mendapat notifikasi setoran", any(x["to"] == N1 for x in baca_db().get("notif", [])))

print("=== 2. Tunai: setoran Rp15.000, pembayaran dicatat, saldo tidak bertambah")
input_setoran(N1, "Kardus", 7.5, "Tunai", langsung=True, bayar=True)
db = baca_db(); d = db["dep"][-1]
cek("2.1 tersimpan metode Tunai, total Rp15.000, Disetujui", d["metode"] == "Tunai" and nilai(d) == 15000 and d["status"] == "Disetujui", d)
cek("2.2 pembayaran dicatat: Rp15.000 pada hari ini oleh Pengurus", d.get("bayar") and d["bayar"]["jumlah"] == 15000 and d["bayar"]["tgl"] == HARI and d["bayar"]["oleh"] == "Pengurus Uji", d.get("bayar"))
cek("2.3 saldo tabungan TIDAK bertambah (tetap Rp10.000)", saldo_db(db, N1) == 10000)
l = sesi(P1, "Laporan"); next(x for x in l.selectbox if x.label == "Jenis laporan").select("Pembayaran tunai"); l.run()
tl = teks(l)
cek("2.4 laporan Pembayaran tunai memuat Rp15.000 berstatus Sudah dibayar", "15000" in tl and "Sudah dibayar" in tl, tl[:300])
l = sesi(P1, "Laporan"); tl2 = teks(l)
cek("2.5 laporan Pembelian dari nasabah memuat setoran Tunai", "Tunai" in tl2 and "15000" in tl2.replace(".", ""), tl2[:300])
# tunai belum dibayar -> dicatat kemudian
input_setoran(N1, "Besi", 1.0, "Tunai", langsung=True, bayar=False)
db = baca_db(); d2 = db["dep"][-1]
cek("2.6 Tunai tanpa centang bayar berstatus Belum dibayar", d2["metode"] == "Tunai" and not d2.get("bayar"), d2)
k = sesi(P1, "Kelola Setoran"); cek("2.7 Kelola Setoran menampilkan tombol catat pembayaran", tombol(k, "Catat sudah dibayar Rp4.000") is not None)
tombol(k, "Catat sudah dibayar Rp4.000").click(); k.run(); sesi(P1)
db = baca_db(); d2 = db["dep"][-1]
cek("2.8 pembayaran kemudian tercatat Rp4.000 tanpa mengubah saldo", d2.get("bayar", {}).get("jumlah") == 4000 and saldo_db(db, N1) == 10000, d2.get("bayar"))
k = sesi(P1, "Kelola Setoran")
cek("2.9 setoran yang sudah dibayar tidak bisa diedit/dibatalkan (ada penjelasan)", "Pembayaran tunai sudah dicatat" in teks(k), teks(k)[:200])
tombol(k, "Batalkan catatan pembayaran").click(); k.run(); tombol(k, "Ya, batalkan catatan").click(); k.run(); sesi(P1)
db = baca_db()
cek("2.10 catatan pembayaran dapat dibatalkan: kembali Belum dibayar, saldo tetap", not db["dep"][-1].get("bayar") and saldo_db(db, N1) == 10000)
cek("2.11 Nasabah menerima notifikasi pembayaran tunai", any("Pembayaran tunai dicatat" == x["judul"] and x["to"] == N1 for x in db.get("notif", [])))

print("=== 3. Sedekah: Rp20.000 untuk masjid, terpisah dari saldo dan kas")
input_setoran(N2, "Kardus", 10.0, "Sedekah", langsung=True)
db = baca_db(); sd = db["dep"][-1]
cek("3.1 tersimpan metode Sedekah, total Rp20.000, Disetujui", sd["metode"] == "Sedekah" and nilai(sd) == 20000 and sd["status"] == "Disetujui", sd)
cek("3.2 saldo Nasabah Dua tetap Rp0 dan tidak tercatat menerima uang (tanpa pembayaran)", saldo_db(db, N2) == 0 and not sd.get("bayar") and not db["wd"])
dp = sesi(P1, "Dana Sedekah"); td = teks(dp)
cek("3.3 halaman Dana Sedekah: masuk Rp20.000, menunggu Rp20.000, disalurkan Rp0", td.count("Rp20.000") >= 2 and "Rp0" in td, td[:400])
cek("3.4 status setoran: Menunggu penyaluran", "Menunggu penyaluran" in td)
b = sesi(P1); tb = " ".join(str(m.value) for m in b.markdown)
kn = " ".join(str(m.value) for m in b.markdown if "Net Kas Bulan Ini" in str(m.value))
cek("3.5 Beranda: kartu dana sedekah terpisah (Belum Disalurkan Rp20.000)", "Belum Disalurkan" in tb and "Rp20.000" in tb)
# Net kas = 0 - (10000 + 15000 + 4000) - 20000 - 0
cek("3.6 Net Kas = -Rp49.000 (sedekah dikurangkan, bukan dianggap keuntungan/kas bebas)", "-Rp49.000" in kn, kn[:200])
kp = " ".join(str(m.value) for m in b.markdown if "Pembelian dari Nasabah" in str(m.value))
cek("3.7 Pembelian dari Nasabah = Rp29.000 (tanpa sedekah)", "Rp29.000" in kp, kp[:200])
# penyaluran
dp = sesi(P1, "Dana Sedekah")
ms = next(m for m in dp.multiselect if "Setoran sedekah" in m.label); ms.select(sd["id"]); dp.run()
dp.text_input(key="salur_penerima").set_value("Masjid Al-Ikhlas"); dp.run()
tombol(dp, "Catat penyaluran").click(); dp.run()
tombol(dp, "Ya, catat penyaluran").click(); dp.run(); sesi(P1)
db = baca_db()
cek("3.8 penyaluran tercatat: Rp20.000 kepada Masjid Al-Ikhlas, status Tercatat", len(db["salur"]) == 1 and db["salur"][0]["jumlah"] == 20000 and db["salur"][0]["penerima"] == "Masjid Al-Ikhlas" and db["salur"][0]["dep_ids"] == [sd["id"]] and db["salur"][0]["tgl"] == HARI, db["salur"])
dp = sesi(P1, "Dana Sedekah"); td = teks(dp)
db_ = baca_db(); ids_s = {i for x in db_["salur"] if x["status"] == "Tercatat" for i in x["dep_ids"]}
cek("3.9 status berubah Sudah disalurkan (tabel setoran sedekah) dan tidak ada lagi yang menunggu", "Sudah disalurkan" in td and sd["id"] in ids_s and not any("Setoran sedekah" in m.label for m in dp.multiselect) and "Tidak ada dana yang menunggu penyaluran" in td, td[:300])
cek("3.10 tidak ada pencatatan ganda: klik ulang tidak menambah penyaluran", len(baca_db()["salur"]) == 1)
b = sesi(P1); kn2 = " ".join(str(m.value) for m in b.markdown if "Net Kas Bulan Ini" in str(m.value))
cek("3.11 Net Kas tidak berubah akibat penyaluran (tetap -Rp49.000): dana sedekah tidak bercampur dengan kas", "-Rp49.000" in kn2, kn2[:200])
cek("3.12 saldo Nasabah Dua tetap Rp0 setelah penyaluran", saldo_db(baca_db(), N2) == 0)
cek("3.13 Nasabah Dua menerima notifikasi sedekah disalurkan", any(x["to"] == N2 and "Sedekah Anda sudah disalurkan" == x["judul"] for x in db.get("notif", [])), [x["judul"] for x in db.get("notif", [])])
k = sesi(P1, "Kelola Setoran")
cek("3.14 setoran sedekah yang sudah disalurkan terkunci dari edit/pembatalan", "sudah dicatat disalurkan" in teks(k))
dp = sesi(P1, "Dana Sedekah"); tombol(dp, "Batalkan catatan ini").click(); dp.run(); tombol(dp, "Ya, batalkan catatan").click(); dp.run(); sesi(P1)
db = baca_db()
cek("3.15 pembatalan penyaluran: status Dibatalkan, dana kembali Menunggu, riwayat tetap ada", db["salur"][0]["status"] == "Dibatalkan" and len(db["salur"]) == 1)
dp = sesi(P1, "Dana Sedekah"); cek("3.16 dana kembali dapat dipilih untuk disalurkan", any("Setoran sedekah" in m.label for m in dp.multiselect))
nasabah_dua = sesi(N2) if False else None

print("=== 4. Data Nasabah fleksibel")
a = sesi(P1, "Data Pengguna")
a.text_input(key="ak_nama").set_value("Ibu Sari"); a.run()
cek("4.0 formulir menjelaskan Nasabah tanpa WhatsApp tidak butuh PIN", "Tanpa nomor WhatsApp" in teks(a))
a.button(key="ak_buat").click(); a.run()
db = baca_db(); sari = next((u for u in db["users"] if u["nama"] == "Ibu Sari"), None)
cek("4.1 Nasabah hanya nama tersimpan tanpa saldo awal, WhatsApp, PIN, email", sari and sari["hp"] == "" and not sari["pin"] and not any(p["email"] == sari["email"] for p in db.get("pembuka", [])) and saldo_db(db, sari["email"]) == 0 and not sari.get("surel"), sari)
cek("4.2 mendapat Nomor ID otomatis", sari and re.match(r"^NSB-\d{4,}$", sari.get("nomor", "")), sari)
a = sesi(P1, "Data Pengguna"); a.text_input(key="ak_nama").set_value("Ibu Sari"); a.run(); a.button(key="ak_buat").click(); a.run()
cek("4.3 nama yang sama tanpa WhatsApp tidak dibuat dobel tanpa konfirmasi", len([u for u in baca_db()["users"] if u["nama"] == "Ibu Sari"]) == 1)
a.checkbox(key="ak_orang_lain").check(); a.run(); a.button(key="ak_buat").click(); a.run()
cek("4.4 dengan konfirmasi 'orang berbeda' dibuat dan Nomor ID berbeda", len({u["nomor"] for u in baca_db()["users"] if u["nama"] == "Ibu Sari"}) == 2)
a = sesi(P1, "Data Pengguna"); a.text_input(key="ak_nama").set_value("Pak Budi"); a.text_input(key="ak_hp").set_value("0812-3456-7000"); a.run(); a.button(key="ak_buat").click(); a.run()
db = baca_db(); budi = next((u for u in db["users"] if u["nama"] == "Pak Budi"), None)
nomor_all = [u["nomor"] for u in db["users"] if u.get("nomor")]
cek("4.5 Nasabah dengan WhatsApp: nomor ternormalisasi 62..., PIN berupa hash", budi and budi["hp"] == "6281234567000" and budi["pin"] and not re.fullmatch(r"\d{6}", budi["pin"]), budi)
cek("4.6 seluruh Nomor ID unik", len(nomor_all) == len(set(nomor_all)), nomor_all)
cek("4.7 satu Nasabah memakai metode berbeda (Tabungan, Tunai, Sedekah) pada kesempatan berbeda", {"Tabung", "Tunai"} <= {d["metode"] for d in db["dep"] if d["email"] == N1})
input_setoran(budi["email"], "Buku", 3.0, "Sedekah", langsung=True)
input_setoran(budi["email"], "Buku", 2.0, "Tabung", langsung=True)
db = baca_db()
cek("4.8 Nasabah baru bisa bertransaksi Sedekah dan Tabungan; saldo hanya dari Tabungan (Rp2.000)", saldo_db(db, budi["email"]) == 2000, saldo_db(db, budi["email"]))
hasil = impor.periksa([dict(baris=2, nama="Warga Satu", nomor_whatsapp="", saldo_awal="", email="", pin=""), dict(baris=3, nama="Warga Dua", nomor_whatsapp="081234500001", saldo_awal="0", email="", pin="")], db["users"], set())
cek("4.10 import: baris hanya nama dan tanpa saldo awal diterima (status baru)", hasil[0]["status"] == "baru" and hasil[0]["saldo"] == 0 and hasil[1]["status"] == "baru", hasil)

print("=== 5. Tampilan dan hak akses")
for em, label in ((P1, "Pengurus"), (N1, "Nasabah"), (G1, "Pengepul")):
    at = sesi(em); menu_ = [re.sub(r"^:material/\w+:\s*", "", o) for o in at.sidebar.radio[0].options]; gagal = []
    for m in menu_:
        r = sesi(em)
        r.sidebar.radio[0].set_value(next(o for o in r.sidebar.radio[0].options if re.sub(r"^:material/\w+:\s*", "", o) == m)); r = r.run()
        if r.exception: gagal.append((m, [str(e.value)[:120] for e in r.exception]))
    cek(f"5.{label} seluruh {len(menu_)} menu {label} terbuka tanpa error", not gagal, gagal)
    if label != "Pengurus":
        cek(f"5.{label}.2 menu {label} tidak memuat Dana Sedekah", not any("Dana Sedekah" in o for o in at.sidebar.radio[0].options))
n = sesi(N1, "Riwayat Setoran"); tn = teks(n)
cek("5.N1 Nasabah melihat metode dan akibatnya: Tunai tidak menambah saldo", "Tunai" in tn and "Tidak menambah saldo" in tn or "tidak menambah saldo" in tn.lower(), tn[:300])
n = sesi(N2, "Riwayat Setoran"); tn2 = teks(n)
cek("5.N2 Nasabah sedekah melihat keterangan untuk masjid dan tidak ada tambahan saldo", "masjid" in tn2.lower() and "tidak menerima uang" in tn2.lower(), tn2[:300])
g = sesi(G1); tg = teks(g)
cek("5.G1 Pengepul tidak melihat informasi sedekah, tunai, atau saldo", not any(x in (tg + teks(sesi(G1, 'Perkiraan Stok'))).lower() for x in ("sedekah", "tunai", "saldo tabungan")))
cek("5.CSS semua jenis kartu memakai gradasi hijau (kartu, kartu klik, net, rumus, kosong, landing, tabel, expander, metrik)",
    all(x in tema.CSS for x in ("--gr-a:linear-gradient", ".card,.kc,.net,.rumus,.es,.empty,.lp-mf,.lp-user,.lp-nw", '[data-testid="stExpander"]', ".tbl th{background:var(--gr-b)", '[data-testid="stMetric"]', "--gr-soft")))
cek("5.JS sidebar menutup otomatis hanya mengklik tombol tutup bawaan (tanpa menyentuh state)", "stSidebarCollapseButton" in tema.JS_SIDEBAR and "stRadioOption" in tema.JS_SIDEBAR and "session" not in tema.JS_SIDEBAR.lower())
cek("5.hamburger tombol buka sidebar tersedia", "stExpandSidebarButton" in tema.CSS and "z-index:1000002" in tema.CSS)

print("=== 6. Keamanan")
l = AppTest.from_file(APP, default_timeout=120).run()
sem = " ".join(str(x.label) for x in l.button) + " " + re.sub(r"<style.*?</style>|data:image/[^\"')]+", " ", teks(l), flags=re.S)  # abaikan CSS dan gambar base64
cek("6.1 tidak ada Akun Demo / login demo pada halaman awal", not re.search(r"\bdemo\b", sem, re.I) and "Masuk sebagai" not in sem, sem[:200])
cek("6.2 PIN tidak tersimpan sebagai teks di database", not any(re.fullmatch(r"\d{6}", u.get("pin", "") or "") for u in baca_db()["users"]))
cek("6.3 akun Nasabah tanpa PIN tidak bisa dipakai masuk (siap_login False)", not akun.siap_login(next(u for u in baca_db()["users"] if u["email"] == N2)))

print("=== 7. Database")
db = baca_db()
dep_ids = [d["id"] for d in db["dep"]]
cek("7.1 tidak ada ID transaksi ganda", len(dep_ids) == len(set(dep_ids)), dep_ids)
cek("7.2 tidak ada setoran yang tercatat di dua penyaluran aktif", len([i for x in db["salur"] if x["status"] == "Tercatat" for i in x["dep_ids"]]) == len({i for x in db["salur"] if x["status"] == "Tercatat" for i in x["dep_ids"]}))
cek("7.3 penyaluran hanya merujuk setoran Sedekah yang ada", all(next(d for d in db["dep"] if d["id"] == i)["metode"] == "Sedekah" for x in db["salur"] for i in x["dep_ids"]))
cek("7.4 tidak ada pembayaran tunai pada metode lain", all(d["metode"] == "Tunai" for d in db["dep"] if d.get("bayar")))
cek("7.5 saldo seluruh Nasabah tidak negatif", all(saldo_db(db, u["email"]) >= 0 for u in db["users"] if u["peran"] == "Nasabah"))

print()
lulus = sum(1 for _, k in HASIL if k)
print(f"TOTAL {len(HASIL)} uji, lulus {lulus}, gagal {len(HASIL) - lulus}")
for n_, k in HASIL:
    if not k: print("  GAGAL:", n_)
sys.exit(0 if lulus == len(HASIL) else 1)
