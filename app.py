import os
import re
import json
import time
import copy
import hmac
import hashlib
import secrets
import sqlite3
import threading
import urllib.parse
import base64
from functools import lru_cache
import html
from datetime import date, datetime, timedelta, timezone
import pandas as pd
import plotly.express as px
import streamlit as st

LOGO = "assets/ecoledger_darling_logo_384.png"  # logo EcoLedger Darling (salinan 384 px dari berkas asli)
FAVICON = "assets/favicon.png"
st.set_page_config(page_title="EcoLedger Darling", page_icon=FAVICON if os.path.exists(FAVICON) else "♻️", layout="wide", initial_sidebar_state="auto")
import tema  # seluruh gaya tampilan ada di tema.py
import izin

SAMA_RATA = getattr(izin, "SAMA_RATA", True)  # tahan terhadap izin.py versi lama: bawaan sama rata
import impor
import versi
import akun
import penjaga
st.markdown(tema.CSS, unsafe_allow_html=True)
penjaga.pasang()  # tampilan baca-saja Pemantau (aktif hanya jika S['_baca_saja'])

S = st.session_state
BLN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
HR = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
JENIS0 = [("Kardus", "kg", 2000), ("Emberan", "kg", 1700), ("Besi", "kg", 4000), ("Le Mineral", "kg", 800), ("Buku", "kg", 1000),
          ("Gelas botol", "kg", 2000), ("Kaleng", "kg", 2500), ("Kertas semen", "kg", 500), ("Duplek", "kg", 500), ("Stal", "kg", 3500),
          ("Emberan hitam", "kg", 1200), ("Botol beling", "kg", 500), ("Aki", "kg", 10000), ("Galon aqua", "pcs", 5000), ("Botol plastik", "kg", 1500)]


# ---------- tanggal dan waktu: selalu WIB (Asia/Jakarta), tidak bergantung zona waktu server ----------
try:
    from zoneinfo import ZoneInfo
    WIB = ZoneInfo("Asia/Jakarta")
except Exception:  # paket tzdata belum terpasang (mis. Windows): WIB tetap UTC+7 sepanjang tahun, tanpa DST
    WIB = timezone(timedelta(hours=7), "WIB")
os.environ["TZ"] = "Asia/Jakarta"  # pengaman tambahan untuk pustaka lain yang membaca jam lokal proses
if hasattr(time, "tzset"):
    time.tzset()


def now_dt(): return datetime.now(WIB)
def hari_ini(): return now_dt().date()
def tgl_panjang(d): return f"{d.day} {BLN[d.month - 1]} {d.year}"


def rp(n): n = int(round(n)); return ("-" if n < 0 else "") + "Rp" + f"{abs(n):,}".replace(",", ".")
def fmt(x): return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").rstrip("0").rstrip(",")
def tgl(iso): d = date.fromisoformat(iso); return f"{d.day} {BLN[d.month - 1][:3]} {d.year}"
def now(): return now_dt().strftime("%Y-%m-%d %H:%M")


_RE_WKT = re.compile(r"(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})")


def wkt(s):
    """Tampilan stempel waktu: '2026-11-20 08:43' -> '20 Nov 2026, 08.43'. Nilai kosong atau tak dikenal dikembalikan apa adanya."""
    def f(m):
        y, mo, d, h, mi = map(int, m.groups())
        return f"{d} {BLN[mo - 1][:3]} {y}, {h:02d}.{mi:02d}" if 1 <= mo <= 12 else m.group(0)
    return _RE_WKT.sub(f, s) if isinstance(s, str) else s
def pill(s): return f'<span class="pill {"p-o" if s in ("Disetujui", "Aktif", "Selesai") else "p-w" if s.startswith("Menunggu") else "p-x"}">{s}</span>'


DB_PATH = os.environ.get("BANKSAMPAH_DB", os.path.join("data", "banksampah.db"))


def new_db():
    return dict(types=[dict(nama=n, satuan=s, harga=h, aktif=True) for n, s, h in JENIS0], hist=[], users=[], dep=[], wd=[], sales=[], exp=[], seq=0,
                pembuka=[], audit=[], login_log=[], error_log=[], updates=[], update_seq=0, versi_log=[], wr=[], pengaturan={"wa": ""})


# ---------- Nomor Nasabah (penambahan): identitas unik, otomatis, permanen; format NSB-0001 ----------
_RE_NOMOR = re.compile(r"^NSB-(\d{4,})$")


def _no_int(n):
    m = _RE_NOMOR.match(n) if isinstance(n, str) else None
    return int(m.group(1)) if m else 0


def nomor_baru(db):
    """Nomor berikutnya. Penghitung db['nomor_seq'] hanya naik, jadi nomor tidak pernah dipakai ulang."""
    seq = max([db.get("nomor_seq", 0)] + [_no_int(u.get("nomor")) for u in db["users"]]) + 1
    db["nomor_seq"] = seq
    return f"NSB-{seq:04d}"


def pastikan_nomor(db):
    """Beri Nomor Nasabah kepada setiap Nasabah yang belum punya (urutan sesuai urutan pendaftaran).
    Aman dipanggil berulang: nomor yang sudah ada tidak diubah, dan nomor ganda/tidak sah (jika ada) diganti nomor baru untuk yang belakangan."""
    pakai, sah = set(), set()
    for u in db["users"]:
        n = u.get("nomor")
        if _no_int(n) and n not in pakai:
            pakai.add(n)
            sah.add(id(u))
    ubah = False
    for u in db["users"]:
        if u.get("peran") == "Nasabah" and id(u) not in sah:
            u["nomor"] = nomor_baru(db)
            ubah = True
    mx = max([db.get("nomor_seq", 0)] + [_no_int(n) for n in pakai])
    if mx != db.get("nomor_seq", 0):
        db["nomor_seq"] = mx
        ubah = True
    return ubah


def _db_url():
    """Alamat database Postgres (Neon). Kosong = pakai SQLite lokal."""
    u = os.environ.get("DATABASE_URL")
    if u:
        return u
    try:
        return st.secrets.get("DATABASE_URL")
    except Exception:
        return None


def _rahasia(nama):
    """Baca konfigurasi rahasia dari environment variable atau Streamlit Secrets (tidak pernah ditulis di source code)."""
    v = os.environ.get(nama)
    if v:
        return v
    try:
        return st.secrets.get(nama)
    except Exception:
        return None


DB_URL = _db_url()
PG_SQL_BUAT = "CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, diubah TEXT)"
# cadangan internal: salinan snapshot (harian otomatis, dan sebelum pembersihan/import) di database yang sama
PG_SQL_CADANGAN = "CREATE TABLE IF NOT EXISTS cadangan (id SERIAL PRIMARY KEY, waktu TEXT NOT NULL, label TEXT, data TEXT NOT NULL)"
SQLITE_SQL_CADANGAN = "CREATE TABLE IF NOT EXISTS cadangan (id INTEGER PRIMARY KEY AUTOINCREMENT, waktu TEXT NOT NULL, label TEXT, data TEXT NOT NULL)"


def _pg_connect(url):
    import psycopg2
    con = psycopg2.connect(url, connect_timeout=15, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=3)
    con.autocommit = True
    return con


@st.cache_resource
def _store(path, url=None):
    if url:  # Postgres (Neon): data tidak hilang saat aplikasi restart
        con = _pg_connect(url)
        with con.cursor() as cur:
            cur.execute(PG_SQL_BUAT)
            cur.execute(PG_SQL_CADANGAN)
            cur.execute("SELECT data FROM snapshot WHERE id = 1")
            row = cur.fetchone()
        return dict(con=con, url=url, db=json.loads(row[0]) if row else new_db(), lock=threading.RLock(), hash=None, gagal={})
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False)
    con.execute(PG_SQL_BUAT)
    con.execute(SQLITE_SQL_CADANGAN)
    row = con.execute("SELECT data FROM snapshot WHERE id = 1").fetchone()
    return dict(con=con, url=None, db=json.loads(row[0]) if row else new_db(), lock=threading.RLock(), hash=None, gagal={})


ST = _store(DB_PATH, DB_URL)
D = ST["db"]  # satu data bersama untuk semua pengguna dan semua sesi
D.setdefault("wr", [])  # pengajuan penarikan saldo
D.setdefault("pengaturan", {"wa": ""})
# kunci baru (pengembangan 2.0). Semua hanya MENAMBAH kunci; struktur lama tidak diubah.
D.setdefault("pembuka", [])      # saldo awal/pembuka Nasabah (bukan setoran): id, email, jumlah, waktu, oleh, sumber
D.setdefault("audit", [])        # riwayat aktivitas penting per akun Pengurus
D.setdefault("login_log", [])    # riwayat login (berhasil/gagal), tanpa kata sandi
D.setdefault("error_log", [])    # riwayat error aplikasi (untuk pemeliharaan)
D.setdefault("updates", [])      # informasi Update Terbaru di landing page
D.setdefault("update_seq", 0)
D.setdefault("versi_log", [])    # riwayat versi aplikasi yang pernah berjalan pada data ini
with ST["lock"]:
    pastikan_nomor(D)  # Nasabah lama otomatis mendapat Nomor Nasabah; yang sudah punya tidak diubah
    if not D["versi_log"] or D["versi_log"][-1]["versi"] != versi.VERSI:
        D["versi_log"].append(dict(versi=versi.VERSI, waktu=now()))


def _pg_simpan(txt):
    """Simpan ke Postgres; sambung ulang sekali bila koneksi sudah diputus server (Neon tidur saat idle)."""
    for percobaan in range(2):
        try:
            if ST["con"] is None or ST["con"].closed:
                ST["con"] = _pg_connect(ST["url"])
            with ST["con"].cursor() as cur:
                cur.execute("INSERT INTO snapshot (id, data, diubah) VALUES (1, %s, %s) "
                            "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, diubah = EXCLUDED.diubah", (txt, now()))
            return
        except Exception:
            try:
                ST["con"].close()
            except Exception:
                pass
            ST["con"] = None
            if percobaan:
                raise


def _cad_sql(sql_pg, sql_lite, args=()):
    """Jalankan satu perintah ke tabel cadangan (Postgres atau SQLite)."""
    if ST["url"]:
        if ST["con"] is None or ST["con"].closed:
            ST["con"] = _pg_connect(ST["url"])
        with ST["con"].cursor() as cur:
            cur.execute(sql_pg, args)
            return cur.fetchall() if cur.description else None
    cur = ST["con"].execute(sql_lite, args)
    hasil = cur.fetchall() if cur.description else None  # ambil hasil sebelum commit (RETURNING)
    ST["con"].commit()
    return hasil


def cadangan_simpan(label, txt=None):
    """Simpan salinan data produksi ke tabel cadangan. Harian otomatis disimpan 14 terakhir, lainnya 20 terakhir. -> id atau None."""
    txt = txt or json.dumps(ST["db"], ensure_ascii=False, sort_keys=True)
    with ST["lock"]:
        r = _cad_sql("INSERT INTO cadangan (waktu, label, data) VALUES (%s, %s, %s) RETURNING id",
                     "INSERT INTO cadangan (waktu, label, data) VALUES (?, ?, ?) RETURNING id", (now(), label, txt))
        batas, pola = (14, "=") if label == "otomatis-harian" else (20, "<>")
        _cad_sql(f"DELETE FROM cadangan WHERE label {pola} 'otomatis-harian' AND id NOT IN (SELECT id FROM cadangan WHERE label {pola} 'otomatis-harian' ORDER BY id DESC LIMIT {batas})",
                 f"DELETE FROM cadangan WHERE label {pola} 'otomatis-harian' AND id NOT IN (SELECT id FROM cadangan WHERE label {pola} 'otomatis-harian' ORDER BY id DESC LIMIT {batas})")
    return r[0][0] if r else None


def cadangan_daftar():
    """Daftar cadangan internal terbaru (tanpa isi): (id, waktu, label, ukuran)."""
    r = _cad_sql("SELECT id, waktu, label, LENGTH(data) FROM cadangan ORDER BY id DESC LIMIT 30",
                 "SELECT id, waktu, label, LENGTH(data) FROM cadangan ORDER BY id DESC LIMIT 30")
    return r or []


def _cadangan_harian(txt):
    """Satu cadangan otomatis per hari (WIB), dibuat setelah data berhasil disimpan. Kegagalan tidak menghentikan aplikasi."""
    hari = hari_ini().isoformat()
    if ST.get("cad_hari") == hari or not ST["db"].get("users"):
        return
    try:
        r = _cad_sql("SELECT waktu FROM cadangan WHERE label = 'otomatis-harian' ORDER BY id DESC LIMIT 1",
                     "SELECT waktu FROM cadangan WHERE label = 'otomatis-harian' ORDER BY id DESC LIMIT 1")
        if not (r and r[0][0].startswith(hari)):
            cadangan_simpan("otomatis-harian", txt)
        ST["cad_hari"] = hari
    except Exception as e:  # cadangan gagal bukan alasan menghentikan pencatatan transaksi
        ST["cad_gagal"] = str(e)[:200]


def simpan_jika_berubah(ketat=False):
    # ST["db"] sama dengan D pada pemakaian biasa. (Tampilan baca-saja milik Pemantau memakai salinan sesi,
    # sehingga yang disimpan tetap hanya data produksi.)
    # Jika penyimpanan gagal (mis. koneksi putus), perubahan tetap ada di memori dan hash tidak diubah,
    # sehingga proses berikutnya otomatis mencoba menyimpan lagi. ST["gagal_simpan"] dipakai untuk menampilkan peringatan.
    try:
        txt = json.dumps(ST["db"], ensure_ascii=False, sort_keys=True)
        h = hashlib.sha256(txt.encode()).hexdigest()
        if h != ST["hash"]:
            with ST["lock"]:
                if ST["url"]:
                    _pg_simpan(txt)
                else:
                    ST["con"].execute("INSERT OR REPLACE INTO snapshot (id, data, diubah) VALUES (1, ?, ?)", (txt, now()))
                    ST["con"].commit()
            ST["hash"] = h
            ST["gagal_simpan"] = None
            _cadangan_harian(txt)
    except Exception as e:
        ST["gagal_simpan"] = f"{type(e).__name__}: {str(e)[:160]}"
        ST["gagal_sejak"] = ST.get("gagal_sejak") or now()
        if ketat:
            raise
    else:
        ST["gagal_sejak"] = None


simpan_jika_berubah()  # menyimpan perubahan dari proses sebelumnya


# ---------- hash scrypt bergaram (dipakai sandi akun Pemantau dari Secrets; PIN pengguna ada di akun.py) ----------
def hash_pw(p):
    salt = secrets.token_bytes(16)
    return "scrypt$" + salt.hex() + "$" + hashlib.scrypt(p.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def cek_pw(p, simpan):
    try:
        _, salt, h = simpan.split("$")
        return hmac.compare_digest(hashlib.scrypt(p.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex(), h)
    except Exception:
        return False




def nid():
    D["seq"] += 1
    return D["seq"]


# ---------- logika inti ----------
def total(items): return sum(i["jml"] * i["harga"] for i in items)
def ok_dep(): return [d for d in D["dep"] if d["status"] == "Disetujui"]
def aktif_sales(): return [s for s in D["sales"] if s["status"] == "Aktif"]
def inr(t, a, b): return a.isoformat() <= t <= b.isoformat()


def saldo_awal(email):
    """Saldo pembuka Nasabah (dari import atau input awal). Bukan setoran: tidak masuk pembelian, stok, maupun net kas."""
    return sum(p["jumlah"] for p in D["pembuka"] if p["email"] == email)


def saldo(email):
    return (saldo_awal(email)
            + sum(total(d["items"]) for d in ok_dep() if d["email"] == email and d["metode"] == "Tabung")
            - sum(w["jumlah"] for w in D["wd"] if w["email"] == email))


def stok():
    r = {}
    for d in ok_dep():
        if not d["sold"]:
            for i in d["items"]:
                r[i["jenis"]] = r.get(i["jenis"], 0) + i["jml"]
    return r


def netkas(a, b):
    beli = sum(total(d["items"]) for d in ok_dep() if inr(d["tgl"], a, b))
    jual = sum(total(s["items"]) for s in aktif_sales() if inr(s["tgl"], a, b))
    out = sum(e["jumlah"] for e in D["exp"] if inr(e["tgl"], a, b))
    return beli, jual, out, jual - beli - out


def tipe(nama): return next(t for t in D["types"] if t["nama"] == nama)
def cari(email): return next((u for u in D["users"] if u["email"] == (email or "").lower() and u["aktif"]), None)
def nasabah_aktif(): return [u for u in D["users"] if u["peran"] == "Nasabah" and u["aktif"]]
def catat(d, teks): d["log"].append(f"{now()} · {teks}")


# ---------- riwayat aktivitas (audit), riwayat login, dan riwayat error ----------
BATAS_AUDIT, BATAS_LOGIN, BATAS_ERROR = 3000, 600, 200
_RE_EMAIL_LOG = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,100}$")


def _potong(daftar, batas):
    if len(daftar) > batas:
        del daftar[:len(daftar) - batas]


def audit(aksi, rinci="", pelaku=None):
    """Catat aktivitas penting atas nama akun yang sedang masuk (atau `pelaku`). Identitas diambil dari sesi login."""
    p = pelaku or CU
    D["audit_seq"] = D.get("audit_seq", 0) + 1
    D["audit"].append(dict(id=D["audit_seq"], waktu=now(), email=p.get("email", ""), nama=p.get("nama", ""),
                           level=izin.level_pengurus(p) or p.get("peran", ""), aksi=aksi, rinci=str(rinci)[:300]))
    _potong(D["audit"], BATAS_AUDIT)


def catat_login(identitas, peran, hasil, ket=""):
    """Riwayat login. `identitas` adalah label yang sudah aman (nama akun yang dikenal + nomor tersamar). PIN dan sandi tidak pernah dicatat."""
    D["login_log"].append(dict(waktu=now(), email=str(identitas or "")[:90], peran=peran or "-", hasil=hasil, ket=ket))  # kunci "email" dipertahankan agar riwayat lama tetap terbaca
    _potong(D["login_log"], BATAS_LOGIN)


def _label_email(e):
    """Label riwayat login Pemantau: hanya isian yang tampak seperti email (isian lain bisa saja sandi yang salah ketik)."""
    e = (e or "").strip().lower()
    return e if _RE_EMAIL_LOG.match(e) else "(bukan email)"


def catat_error(exc, halaman=""):
    import traceback
    fr = traceback.extract_tb(exc.__traceback__)[-3:]
    D["error_log"].append(dict(waktu=now(), jenis=type(exc).__name__, pesan=str(exc)[:200], halaman=halaman,
                               email=(S.get("uid") or "")[:80], lokasi=" > ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in fr)))
    _potong(D["error_log"], BATAS_ERROR)


def no_nsb(email):
    """Nomor Nasabah milik akun dengan email ini (dicari dari data pengguna, jadi selalu sesuai pemilik transaksi)."""
    u = next((x for x in D["users"] if x["email"] == email), None)
    return (u or {}).get("nomor") or ""


def nm_no(email, nama):
    n = no_nsb(email)
    return f"{nama} ({n})" if n else nama


def label_nsb(u): return f'{u["nama"]} · {u.get("nomor") or "-"}'


def tabel_items(items):
    return pd.DataFrame([dict(Jenis=i["jenis"], Jumlah=f'{fmt(i["jml"])} {i["satuan"]}', Harga=rp(i["harga"]), Subtotal=rp(i["jml"] * i["harga"])) for i in items])


_SV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
ICO = {"wallet": '<path d="M3 7a2 2 0 0 1 2-2h12v4"/><path d="M3 7v10a2 2 0 0 0 2 2h14a1 1 0 0 0 1-1v-3"/><path d="M21 9H7a2 2 0 0 0 0 4h14z"/>',
       "bag": '<path d="M6 7h12l1 13H5z"/><path d="M9 7a3 3 0 0 1 6 0"/>',
       "truck": '<path d="M3 6h11v10H3z"/><path d="M14 10h4l3 3v3h-7"/><circle cx="7" cy="18" r="1.8"/><circle cx="17" cy="18" r="1.8"/>',
       "receipt": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
       "check": '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 12l3 3 5-6"/>',
       "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
       "users": '<circle cx="9" cy="8" r="3.2"/><path d="M3 19c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5"/><path d="M16 5.5a3 3 0 0 1 0 5.6M18 14c2 .6 3 2.3 3 5"/>',
       "chart": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>'}
def ico(n): return f'<span class="ic">{_SV}{ICO[n]}</svg></span>'


def kartu(label, nilai): return f'<div class="card"><small>{label}</small><b>{nilai}</b></div>'
def grid(items): return '<div class="grid">' + "".join(kartu(l, v) for l, v in items) + "</div>"


DESC = {"Input Setoran": "Catat sampah yang ditimbang. Total dihitung otomatis.", "Kelola Setoran": "Periksa, edit, atau batalkan setoran nasabah.",
        "Nasabah": "Daftar nasabah, saldo, dan riwayat transaksi.", "Penarikan Saldo": "Proses pengajuan penarikan dari nasabah dan catat penarikan langsung.",
        "Penjualan Pengepul": "Catat hasil timbangan dan harga jual saat pengepul datang.", "Pengeluaran Operasional": "Biaya seperti bensin dan perlengkapan.",
        "Stok Sampah": "Perkiraan sampah yang terkumpul dan belum terjual.", "Jenis Sampah & Harga": "Atur harga beli dan jenis sampah yang diterima.",
        "Data Pengguna": "Daftarkan nasabah, pengepul, dan pengurus.", "Laporan": "Rekap per periode, bisa diunduh dalam CSV.", "Pengaturan": "Status aplikasi, cadangan, dan PIN.",
        "Persetujuan Setoran": "Cocokkan setoranmu dengan hasil timbangan, lalu setujui.", "Riwayat Setoran": "Semua setoran milikmu dan statusnya.",
        "Saldo Saya": "Saldo tabungan dan mutasinya.", "Riwayat Penarikan": "Pengajuan dan riwayat penarikan saldomu.", "Profil Saya": "Data akunmu.",
        "Perkiraan Stok": "Sampah yang terkumpul dan belum diangkut.", "Riwayat Penjualan": "Laporan pengangkutan yang terkait denganmu."}


def head(title, desc="", right=None):
    t = hari_ini()
    right = tgl_panjang(t) if right is None else right
    r = f'<div class="rt">{right}</div>' if right else ""
    bc = f'<div class="bc">EcoLedger Darling / <b>{title}</b></div>' if (title in DESC or title == "Ringkasan Dashboard") else ""
    st.markdown(f'<div class="hd"><div>{bc}<h1>{title}</h1><p>{desc or DESC.get(title, "")}</p></div>{r}</div>', unsafe_allow_html=True)


# ---------- formulir baris setoran ----------
def add_row(key, item):
    rid = nid()
    S[key].append(rid)
    if item:
        S[f"j{rid}"] = item["jenis"]
        S[f"q{rid}"] = float(item["jml"])


def form_rows(ctx, dep=None):
    key = f"rows_{ctx}"
    if key not in S:
        S[key] = []
        for i in (dep["items"] if dep else [None]):
            add_row(key, i)
    pre = {i["jenis"]: i["harga"] for i in dep["items"]} if dep else {}
    names = [t["nama"] for t in D["types"] if t["aktif"] or t["nama"] in pre]
    items, seen, dup = [], set(), False
    for rid in list(S[key]):
        with st.container(key=f"srow{ctx}_{rid}"):
            c = st.columns([3, 2, 3, 2])
            kj, kq = f"j{rid}", f"q{rid}"
            j = c[0].selectbox("Jenis", names, key=kj, label_visibility="collapsed", placeholder="Pilih jenis sampah", **({} if kj in S else {"index": None}))
            q = c[1].number_input("Jumlah", min_value=0.0, step=0.5, format="%.2f", key=kq, label_visibility="collapsed", **({} if kq in S else {"value": 0.0}))
            if j:
                t = tipe(j)
                h = pre.get(j, t["harga"])
                c[2].markdown(f'{t["satuan"]} · {rp(h)} → **{rp(q * h)}**' if q > 0 else f'{t["satuan"]} · {rp(h)}')
                if q > 0:
                    dup = dup or j in seen
                    seen.add(j)
                    items.append(dict(jenis=j, satuan=t["satuan"], jml=q, harga=h))
            if c[3].button("Hapus", key=f"x{rid}", icon=":material/delete:"):
                S[key].remove(rid)
                for k in (kj, kq):
                    S.pop(k, None)
                if not S[key]:
                    add_row(key, None)
                st.rerun()
    if dup:
        st.warning("Ada jenis sampah yang dipilih dua kali. Gabungkan jumlahnya jadi satu baris.")
    a, b, _ = st.columns([2, 2, 4])
    if a.button("Tambah Item", icon=":material/add:", key=f"add{ctx}"):
        add_row(key, None)
        st.rerun()
    if b.button("Jenis baru", icon=":material/add_circle:", key=f"jb{ctx}"):
        S.jb = not S.get("jb", False)
    if S.get("jb"):
        with st.container(border=True, key=f"jbox{ctx}"):
            n = st.text_input("Nama jenis sampah", key=f"jn{ctx}")
            u = st.radio("Satuan", ["kg", "pcs"], horizontal=True, key=f"ju{ctx}")
            h = st.number_input("Harga beli dari nasabah (Rp)", min_value=0, step=100, key=f"jh{ctx}")
            s1, s2, _ = st.columns([1, 1, 4])
            if s1.button("Simpan", type="primary", key=f"js{ctx}"):
                if not n.strip() or any(t["nama"].lower() == n.strip().lower() for t in D["types"]):
                    st.error("Nama kosong atau sudah ada.")
                else:
                    D["types"].append(dict(nama=n.strip(), satuan=u, harga=int(h), aktif=True))
                    D["hist"].append(dict(waktu=now(), jenis=n.strip(), lama=0, baru=int(h), oleh=CU["nama"]))
                    audit("Tambah jenis sampah", f"{n.strip()} · {rp(h)} per {u}")
                    S.jb = False
                    st.rerun()
            if s2.button("Batal", key=f"jx{ctx}"):
                S.jb = False
                st.rerun()
    return items, bool(items) and not dup


def reset_rows(ctx):
    for rid in S.pop(f"rows_{ctx}", []):
        for k in (f"j{rid}", f"q{rid}"):
            S.pop(k, None)


# ---------- halaman pengurus ----------
PERIODE = ["Bulan ini", "Bulan lalu", "30 hari terakhir", "Semua", "Pilih tanggal"]


def rentang_periode(nama, kunci):
    """Rentang tanggal (awal, akhir, label) untuk filter periode di halaman rincian."""
    t = hari_ini()
    if nama == "Bulan lalu":
        b = t.replace(day=1) - timedelta(days=1)
        return b.replace(day=1), b, f"{BLN[b.month - 1]} {b.year}"
    if nama == "30 hari terakhir":
        return t - timedelta(days=29), t, "30 hari terakhir"
    if nama == "Semua":
        return date.min, date.max, "Semua waktu"
    if nama == "Pilih tanggal":
        r = st.date_input("Dari tanggal sampai tanggal", (t.replace(day=1), t), format="DD/MM/YYYY", key=f"dtr_{kunci}")
        if len(r) != 2:
            st.info("Pilih tanggal akhir untuk melihat rincian.")
            st.stop()
        return r[0], r[1], f"{tgl(r[0].isoformat())} sampai {tgl(r[1].isoformat())}"
    return t.replace(day=1), t, f"{BLN[t.month - 1]} {t.year}"


def pilih_periode(kunci):
    pil = st.segmented_control("Periode", PERIODE, default="Bulan ini", key=f"dp_{kunci}", label_visibility="collapsed") or "Bulan ini"
    return rentang_periode(pil, kunci)


def buka_detail(k):
    S["detail"] = k


def tutup_detail():
    S.pop("detail", None)


def kartu_klik(kunci, ikon, judul, nilai, sub, hero=False, ket=""):
    """Kartu dashboard yang bisa diklik: tampilan kartu (HTML) ditutupi satu tombol transparan di atasnya."""
    with st.container(key=f"kc_{kunci}"):
        st.markdown(f'<div class="kc{" hero" if hero else ""}"><div class="kt">{ico(ikon)}<span>{judul}</span></div><b>{nilai}</b>'
                    f'<div class="ks">{sub}</div>{f"<div class=ks>{ket}</div>" if ket else ""}<div class="kgo">Lihat rincian &rarr;</div></div>', unsafe_allow_html=True)
        st.button(f"Lihat rincian: {judul}", key=f"kcb_{kunci}", on_click=buka_detail, args=(kunci,))


def baris_setoran(rows):
    return pd.DataFrame([{"Tanggal": tgl(d["tgl"]), "Nomor ID": no_nsb(d["email"]) or "-", "Nama Nasabah": d["nama"], "Metode": d["metode"],
                          "Nilai": rp(total(d["items"])), "No. setoran": f"#{d['id']}"} for d in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)])


def jenis_ringkas(items):
    return ", ".join(f'{i["jenis"]} {fmt(i["jml"])} {i["satuan"]}' for i in items)


def pg_detail(k):
    pengurus_keu = izin.boleh_keuangan(CU)
    if k in ("net", "jual", "keluar") and not pengurus_keu:
        return tutup_detail()
    judul = {"net": "Net Kas", "beli": "Pembelian dari Nasabah", "jual": "Penjualan ke Pengepul", "keluar": "Pengeluaran Operasional",
             "setoran": "Setoran yang Disetujui", "menunggu": "Setoran Menunggu Persetujuan", "nasabah": "Nasabah Terdaftar"}[k]
    ket = {"net": "Penjualan dikurangi pembelian dan pengeluaran, beserta transaksi yang membentuknya.",
           "beli": "Setoran Nasabah yang sudah disetujui. Setoran yang masih menunggu persetujuan tidak dihitung.",
           "jual": "Penjualan sampah kepada Pengepul yang masih berstatus Aktif.",
           "keluar": "Biaya operasional yang dicatat Pengurus.",
           "setoran": "Daftar setoran yang sudah disetujui pada periode yang dipilih.",
           "menunggu": "Setoran yang belum disetujui Nasabah. Saldo dan stok belum bertambah untuk setoran ini.",
           "nasabah": "Daftar Nasabah yang aktif beserta Nomor ID dan saldonya."}[k]
    with st.container(key="detailbar"):
        st.button("Kembali ke Beranda", icon=":material/arrow_back:", key="detail_kembali", on_click=tutup_detail)
    if k in ("menunggu", "nasabah"):
        head(judul, ket, "Data saat ini")
        a = b = None
    else:
        a, b, label = pilih_periode(k)
        head(judul, ket, label)
    if k == "net":
        beli, jual, out, net = netkas(a, b)
        st.markdown('<div class="rumus">'
                    f'<div class="rw plus"><span>Total penjualan ke Pengepul</span><b>{rp(jual)}</b></div>'
                    f'<div class="rw min"><span>Total pembelian dari Nasabah</span><b>&minus; {rp(beli)}</b></div>'
                    f'<div class="rw min"><span>Total pengeluaran operasional</span><b>&minus; {rp(out)}</b></div>'
                    f'<div class="rw tot"><span>Net kas</span><b>{rp(net)}</b></div></div>', unsafe_allow_html=True)
        st.caption("Perhitungan: Net kas = Penjualan − Pembelian − Pengeluaran. Saldo awal Nasabah bukan pembelian sehingga tidak masuk perhitungan ini.")
        ev = [(d["tgl"], d["id"], "Pembelian dari Nasabah", f'{no_nsb(d["email"]) or "-"} · {d["nama"]} ({d["metode"]})', -total(d["items"])) for d in ok_dep() if inr(d["tgl"], a, b)]
        ev += [(s["tgl"], s["id"], "Penjualan ke Pengepul", f'{s["pengepul"]} · {jenis_ringkas(s["items"])}', total(s["items"])) for s in aktif_sales() if inr(s["tgl"], a, b)]
        ev += [(e["tgl"], e["id"], "Pengeluaran", f'{e["kategori"]} · {e["deskripsi"] or "-"}', -e["jumlah"]) for e in D["exp"] if inr(e["tgl"], a, b)]
        st.markdown('<div class="sec"><b>Transaksi yang membentuk angka ini</b></div>', unsafe_allow_html=True)
        if ev:
            st.dataframe(pd.DataFrame([{"Tanggal": tgl(x[0]), "Jenis": x[2], "Keterangan": x[3], "Nilai": ("+" if x[4] > 0 else "−") + rp(abs(x[4]))} for x in sorted(ev, key=lambda x: (x[0], x[1]), reverse=True)]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("receipt")}<b>Belum ada transaksi pada periode ini</b><p>Net kas Rp0 karena belum ada pembelian, penjualan, atau pengeluaran yang tercatat.</p></div>', unsafe_allow_html=True)
    elif k in ("beli", "setoran"):
        rows = [d for d in ok_dep() if inr(d["tgl"], a, b)]
        menunggu = len([d for d in D["dep"] if d["status"] == "Menunggu" and inr(d["tgl"], a, b)])
        st.markdown(grid([("Total pembelian dari Nasabah", rp(sum(total(d["items"]) for d in rows))), ("Jumlah setoran disetujui", len(rows)), ("Jumlah Nasabah", len({d["email"] for d in rows}))]), unsafe_allow_html=True)
        if menunggu:
            st.caption(f"{menunggu} setoran pada periode ini masih menunggu persetujuan dan belum dihitung.")
        st.markdown('<div class="sec"><b>Rincian transaksi pembelian</b></div>', unsafe_allow_html=True)
        if rows:
            st.dataframe(baris_setoran(rows), hide_index=True, width="stretch")
            pil = st.selectbox("Lihat isi satu setoran", [d["id"] for d in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)], index=None, placeholder="Pilih nomor setoran",
                               format_func=lambda i: next(f'#{d["id"]} · {tgl(d["tgl"])} · {d["nama"]} · {rp(total(d["items"]))}' for d in rows if d["id"] == i), key=f"isi_{k}")
            if pil:
                st.dataframe(tabel_items(next(d for d in rows if d["id"] == pil)["items"]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("bag")}<b>Belum ada setoran yang disetujui</b><p>Rincian akan tampil setelah ada setoran yang disetujui pada periode ini.</p></div>', unsafe_allow_html=True)
    elif k == "jual":
        rows = [s for s in aktif_sales() if inr(s["tgl"], a, b)]
        st.markdown(grid([("Total penjualan", rp(sum(total(s["items"]) for s in rows))), ("Jumlah transaksi", len(rows)), ("Jumlah Pengepul", len({s["pengepul"] for s in rows}))]), unsafe_allow_html=True)
        st.markdown('<div class="sec"><b>Rincian penjualan</b></div>', unsafe_allow_html=True)
        if rows:
            st.dataframe(pd.DataFrame([{"Tanggal": tgl(s["tgl"]), "Pengepul": s["pengepul"], "Jenis dan jumlah": jenis_ringkas(s["items"]), "Total": rp(total(s["items"])), "No. penjualan": f"#{s['id']}"} for s in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)]), hide_index=True, width="stretch")
            agg = {}
            for s in rows:
                for i in s["items"]:
                    z = agg.setdefault(i["jenis"], [i["satuan"], 0.0, 0])
                    z[1] += i["jml"]
                    z[2] += i["jml"] * i["harga"]
            st.markdown('<div class="sec"><b>Jumlah per jenis sampah</b></div>', unsafe_allow_html=True)
            st.dataframe(pd.DataFrame([{"Jenis": j, "Jumlah": f"{fmt(v[1])} {v[0]}", "Nilai penjualan": rp(v[2])} for j, v in sorted(agg.items(), key=lambda x: -x[1][2])]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("truck")}<b>Belum ada penjualan pada periode ini</b><p>Penjualan dicatat di menu Penjualan Pengepul saat pengepul datang.</p></div>', unsafe_allow_html=True)
    elif k == "keluar":
        rows = [e for e in D["exp"] if inr(e["tgl"], a, b)]
        st.markdown(grid([("Total pengeluaran", rp(sum(e["jumlah"] for e in rows))), ("Jumlah catatan", len(rows))]), unsafe_allow_html=True)
        st.markdown('<div class="sec"><b>Rincian pengeluaran</b></div>', unsafe_allow_html=True)
        if rows:
            st.dataframe(pd.DataFrame([{"Tanggal": tgl(e["tgl"]), "Kategori": e["kategori"], "Keterangan": e["deskripsi"] or "-", "Nominal": rp(e["jumlah"]), "Dicatat oleh": e["oleh"]} for e in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("receipt")}<b>Belum ada pengeluaran pada periode ini</b><p>Biaya seperti bensin dan perlengkapan dicatat di menu Pengeluaran Operasional.</p></div>', unsafe_allow_html=True)
    elif k == "menunggu":
        rows = [d for d in D["dep"] if d["status"] == "Menunggu"]
        st.markdown(grid([("Setoran menunggu", len(rows)), ("Nilai menunggu", rp(sum(total(d["items"]) for d in rows)))]), unsafe_allow_html=True)
        if rows and izin.boleh_halaman(CU, "Kelola Setoran"):
            st.button("Buka Kelola Setoran", icon=":material/receipt_long:", key="dt_kelola", type="primary", on_click=go, args=("Kelola Setoran",))
        st.markdown('<div class="sec"><b>Daftar setoran</b></div>', unsafe_allow_html=True)
        if rows:
            st.dataframe(baris_setoran(rows), hide_index=True, width="stretch")
            st.caption("Ingatkan Nasabah untuk memeriksa dan menyetujui setoran lewat akunnya, atau hubungi lewat WhatsApp.")
        else:
            st.markdown(f'<div class="es">{ico("check")}<b>Tidak ada setoran yang menunggu</b><p>Semua setoran sudah disetujui atau dibatalkan.</p></div>', unsafe_allow_html=True)
    else:  # nasabah
        nas = nasabah_aktif()
        st.markdown(grid([("Nasabah terdaftar", len(nas)), ("Total saldo seluruh Nasabah", rp(sum(saldo(u["email"]) for u in nas)))]), unsafe_allow_html=True)
        st.button("Buka halaman Nasabah", icon=":material/groups:", key="dt_nasabah", type="primary", on_click=go, args=("Nasabah",))
        st.markdown('<div class="sec"><b>Daftar Nasabah</b></div>', unsafe_allow_html=True)
        if nas:
            st.dataframe(pd.DataFrame([{"Nomor ID": u.get("nomor") or "-", "Nama": u["nama"], "Nomor WhatsApp": tampil_wa(u.get("hp", "")) or "-", "Saldo": rp(saldo(u["email"]))} for u in nas]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("users")}<b>Belum ada Nasabah</b><p>Daftarkan Nasabah di menu Data Pengguna, atau impor banyak sekaligus lewat Import Data Nasabah.</p></div>', unsafe_allow_html=True)


def pg_beranda():
    kd = S.get("detail")
    if kd:
        return pg_detail(kd)
    t = hari_ini()
    a = t.replace(day=1)
    pb = a - timedelta(days=1)
    pa = pb.replace(day=1)
    keu = izin.boleh_keuangan(CU)
    beli, jual, out, net = netkas(a, t)
    pbeli, pjual, pout, pnet = netkas(pa, pb)
    ada_lalu = any([pbeli, pjual, pout])
    head("Ringkasan Dashboard", f"Selamat datang, {CU['nama']}. Kondisi kas dan aktivitas Bank Sampah Darling Berseri.", f"Periode {BLN[t.month - 1]} {t.year}")
    notif_wr()
    ok_b = [x for x in ok_dep() if inr(x["tgl"], a, t)]
    nj = len([x for x in aktif_sales() if inr(x["tgl"], a, t)])
    nk = len([e for e in D["exp"] if inr(e["tgl"], a, t)])

    def lalu(v): return f"Bulan lalu {rp(v)}" if ada_lalu else ""
    kartu_kas = []
    if keu:
        kartu_kas.append(("net", "wallet", "Net Kas Bulan Ini", rp(net), "Penjualan − Pembelian − Pengeluaran", True, lalu(pnet)))
    kartu_kas.append(("beli", "bag", "Pembelian dari Nasabah", rp(beli), f"{len(ok_b)} setoran disetujui", False, lalu(pbeli)))
    if keu:
        kartu_kas.append(("jual", "truck", "Penjualan ke Pengepul", rp(jual), f"{nj} penjualan", False, lalu(pjual)))
        kartu_kas.append(("keluar", "receipt", "Pengeluaran Operasional", rp(out), f"{nk} catatan", False, lalu(pout)))
    with st.container(key=f"kcg{len(kartu_kas)}"):
        for kk, ik, jd, nl, sb, hr, kt in kartu_kas:
            kartu_klik(kk, ik, jd, nl, sb, hr, kt)
    st.caption("Klik salah satu kartu untuk melihat rincian transaksinya.")
    wait = [x for x in D["dep"] if x["status"] == "Menunggu"]
    st.markdown('<div class="sec"><b>Operasional</b></div>', unsafe_allow_html=True)
    with st.container(key="kcg3"):
        kartu_klik("setoran", "check", "Setoran bulan ini", len(ok_b), "disetujui bulan ini")
        kartu_klik("menunggu", "clock", "Menunggu persetujuan", len(wait), "perlu tindakan" if wait else "tidak ada yang menunggu")
        kartu_klik("nasabah", "users", "Nasabah terdaftar", len(nasabah_aktif()), "akun Nasabah aktif")
    st.markdown('<div class="sec"><b>Analitik Setoran</b></div>', unsafe_allow_html=True)
    per = st.segmented_control("Periode grafik", ["Bulan ini", "30 hari", "Semua"], default="Bulan ini", key="per_graf", label_visibility="collapsed") or "Bulan ini"
    d1 = {"Bulan ini": a, "30 hari": t - timedelta(days=29), "Semua": date.min}[per]
    rows = [x for x in ok_dep() if inr(x["tgl"], d1, t)]
    kg = [(x["tgl"], i["jenis"], i["jml"]) for x in rows for i in x["items"] if i["satuan"] == "kg"]
    if kg:
        LAY = dict(paper_bgcolor="#fff", plot_bgcolor="#fff", height=300, margin=dict(t=44, b=10, l=10, r=10), showlegend=False,
                   font=dict(family="Plus Jakarta Sans", size=12, color="#1D3226"), title_font_size=13)
        df = pd.DataFrame(kg, columns=["Tanggal", "Jenis", "Kg"])
        h = df.groupby("Tanggal", as_index=False)["Kg"].sum()
        h["Tanggal"] = pd.to_datetime(h["Tanggal"])
        f = px.area(h, x="Tanggal", y="Kg", title="Berat setoran per hari (kg)", color_discrete_sequence=["#21834F"])
        f.update_traces(line_width=2, fillcolor="rgba(33,131,79,.14)", hovertemplate="%{x|%d %b %Y}<br>%{y:.1f} kg<extra></extra>")
        f.update_layout(**LAY)
        f.update_yaxes(gridcolor="#E3E9E0", title=None)
        f.update_xaxes(title=None, showgrid=False)
        k = df.groupby("Jenis", as_index=False)["Kg"].sum().sort_values("Kg").tail(7)
        f2 = px.bar(k, x="Kg", y="Jenis", orientation="h", title="Komposisi per jenis (kg)", color_discrete_sequence=["#21834F"])
        f2.update_traces(hovertemplate="%{y}: %{x:.1f} kg<extra></extra>")
        f2.update_layout(**LAY)
        f2.update_xaxes(gridcolor="#E3E9E0", title=None)
        f2.update_yaxes(title=None, automargin=True)
        g1, g2 = st.columns([3, 2])
        g1.plotly_chart(f, width="stretch")
        g2.plotly_chart(f2, width="stretch")
        if any(i["satuan"] == "pcs" for x in rows for i in x["items"]):
            st.caption("Barang berasatuan pcs (mis. galon) tidak ikut grafik berat.")
    else:
        st.markdown(f'<div class="es">{ico("chart")}<b>Belum ada transaksi pada periode ini</b><p>Grafik berat setoran dan komposisi jenis sampah akan muncul di sini setelah ada setoran yang disetujui. Coba pilih periode lain di atas.</p></div>', unsafe_allow_html=True)
    b1, b2 = st.columns([3, 2])
    ev = [(x["tgl"], f'Setoran {x["metode"].lower()} · {nm_no(x["email"], x["nama"])}', total(x["items"]), x["status"]) for x in D["dep"] if x["status"] != "Dibatalkan"]
    if keu:
        ev += [(w["tgl"], f'Penarikan · {nm_no(w["email"], w["nama"])}', w["jumlah"], "Selesai") for w in D["wd"]]
        ev += [(x["tgl"], f'Penjualan · {x["pengepul"]}', total(x["items"]), "Aktif") for x in aktif_sales()]
        ev += [(e["tgl"], f'Pengeluaran · {e["kategori"]}', e["jumlah"], "Tercatat") for e in D["exp"]]
    with b1:
        st.markdown('<div class="sec"><b>Aktivitas Terbaru</b></div>', unsafe_allow_html=True)
        if ev:
            tr = "".join(f'<tr><td>{tgl(a_)}</td><td>{html.escape(k_)}</td><td class="r">{rp(v_)}</td><td>{pill(s_)}</td></tr>' for a_, k_, v_, s_ in sorted(ev, reverse=True)[:6])
            st.markdown(f'<div class="tw"><table class="tbl"><tr><th>Tanggal</th><th>Aktivitas</th><th class="r">Nilai</th><th>Status</th></tr>{tr}</table></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="empty">Belum ada aktivitas. Mulai dari menu Input Setoran.</div>', unsafe_allow_html=True)
    with b2:
        st.markdown('<div class="sec"><b>Menunggu Persetujuan</b></div>', unsafe_allow_html=True)
        if wait:
            tr = "".join(f'<tr><td>{html.escape(nm_no(x["email"], x["nama"]))}</td><td>{tgl(x["tgl"])}</td><td class="r">{rp(total(x["items"]))}</td></tr>' for x in reversed(wait[-4:]))
            st.markdown(f'<div class="tw"><table class="tbl"><tr><th>Nasabah</th><th>Tanggal</th><th class="r">Total</th></tr>{tr}</table></div>', unsafe_allow_html=True)
            if izin.boleh_halaman(CU, "Kelola Setoran"):
                st.button("Kelola setoran", on_click=go, args=("Kelola Setoran",))
        else:
            st.markdown('<div class="empty">Tidak ada setoran yang menunggu persetujuan.</div>', unsafe_allow_html=True)


def simpan_setoran(u, items, metode, langsung):
    d = dict(id=nid(), tgl=hari_ini().isoformat(), email=u["email"], nama=u["nama"], metode=metode, items=items,
             status="Disetujui" if langsung else "Menunggu", sold=None, ver=1, log=[], oleh=CU["nama"], tok=S.tok)
    catat(d, f"Dibuat oleh {CU['nama']}")
    if langsung:
        d["disetujui_oleh"] = f"{CU['nama']} (konfirmasi langsung nasabah di lokasi)"
        d["disetujui_pada"] = now()
        catat(d, "Disetujui: nasabah menyetujui di lokasi, dicatat pengurus")
    D["dep"].append(d)
    audit("Input setoran", f"#{d['id']} · {nm_no(u['email'], u['nama'])} · {rp(total(items))} · {metode} · " + ("disetujui di lokasi" if langsung else "menunggu persetujuan nasabah"))
    return d


def pg_input():
    head("Input Setoran")
    S.setdefault("tok", secrets.token_hex(8))
    d = next((x for x in D["dep"] if x["id"] == S.get("terakhir")), None)
    if d:
        st.success(f"Transaksi #{d['id']} tersimpan: {nm_no(d['email'], d['nama'])} · {rp(total(d['items']))} · {d['metode']} · {d['status']}")
        st.dataframe(tabel_items(d["items"]), hide_index=True, width="stretch")
        if d["status"] == "Menunggu":
            st.info("Menunggu persetujuan nasabah lewat akunnya. Saldo dan stok belum bertambah.")
        else:
            st.caption(f"Disetujui oleh {d['disetujui_oleh']} pada {wkt(d['disetujui_pada'])}.")
        if st.button("Selesaikan & Input Nasabah Berikutnya", type="primary"):
            S.terakhir = None
            S.tok = secrets.token_hex(8)
            reset_rows("new")
            st.rerun()
        return
    nas = nasabah_aktif()
    if not nas:
        st.info("Belum ada nasabah. Buat akun nasabah di menu Data Pengguna.")
        return
    em_pilih = st.selectbox("Nasabah yang dilayani", [u["email"] for u in nas], format_func=lambda e: label_nsb(next(u for u in nas if u["email"] == e)))
    metode = st.radio("Metode", ["Tabung", "Tunai"], horizontal=True)
    st.markdown("**Rincian sampah**")
    items, ok = form_rows("new")
    st.markdown(f'<div class="net"><span>Total setoran</span><b>{rp(total(items))}</b></div>', unsafe_allow_html=True)
    st.write("")
    cara = st.radio("Persetujuan nasabah", ["Nasabah setuju di lokasi", "Nasabah setuju lewat akunnya"], horizontal=True)
    langsung = cara == "Nasabah setuju di lokasi"
    setuju = st.checkbox("Rincian sudah ditunjukkan dan nasabah menyatakan setuju") if langsung else True
    if st.button("Simpan & Setujui" if langsung else "Simpan & Kirim ke Nasabah", type="primary", disabled=not ok or not setuju):
        dup = next((x for x in D["dep"] if x.get("tok") == S.tok), None)
        S.terakhir = dup["id"] if dup else simpan_setoran(next(u for u in nas if u["email"] == em_pilih), items, metode, langsung)["id"]
        st.rerun()


def pg_kelola():
    head("Kelola Setoran")
    eid = S.get("edit_id")
    if eid:
        d = next(x for x in D["dep"] if x["id"] == eid)
        st.subheader(f"Edit setoran {nm_no(d['email'], d['nama'])} · {tgl(d['tgl'])}")
        items, ok = form_rows(f"e{eid}", d)
        st.markdown(f'<div class="net"><span>Total baru</span><b>{rp(total(items))}</b></div>', unsafe_allow_html=True)
        a, b, _ = st.columns([2, 1, 3])
        if a.button("Simpan perubahan", type="primary", disabled=not ok):
            d["items"], d["status"], d["ver"] = items, "Menunggu", d["ver"] + 1
            catat(d, f"Diedit oleh {CU['nama']}, menunggu persetujuan ulang")
            audit("Edit setoran", f"#{d['id']} · {nm_no(d['email'], d['nama'])} · total baru {rp(total(items))}, menunggu persetujuan ulang")
            reset_rows(f"e{eid}")
            S.edit_id = None
            st.rerun()
        if b.button("Batal"):
            reset_rows(f"e{eid}")
            S.edit_id = None
            st.rerun()
        return
    f = st.selectbox("Status", ["Semua", "Menunggu", "Disetujui", "Dibatalkan"])
    data = [d for d in reversed(D["dep"]) if f == "Semua" or d["status"] == f]
    if not data:
        st.info("Belum ada setoran.")
    for d in data:
        with st.expander(f'{tgl(d["tgl"])} · {nm_no(d["email"], d["nama"])} · {rp(total(d["items"]))} · {d["metode"]} · {d["status"]}'):
            st.markdown(pill(d["status"]) + f' versi {d["ver"]}', unsafe_allow_html=True)
            st.dataframe(tabel_items(d["items"]), hide_index=True, width="stretch")
            if d["sold"]:
                st.caption("Sudah masuk penjualan, batalkan penjualannya dulu untuk mengubah setoran ini.")
            elif d["status"] != "Dibatalkan":
                a, b, _ = st.columns([1, 1, 3])
                if a.button("Edit", key=f"e{d['id']}"):
                    S.edit_id = d["id"]
                    st.rerun()
                if tombol_konfirmasi("Batalkan", f"bsetor{d['id']}", f"Setoran #{d['id']} ({rp(total(d['items']))}) akan dibatalkan dan tidak lagi dihitung di saldo, stok, dan kas.", "Ya, batalkan setoran"):
                    d["status"] = "Dibatalkan"
                    catat(d, f"Dibatalkan oleh {CU['nama']}")
                    audit("Batalkan setoran", f"#{d['id']} · {nm_no(d['email'], d['nama'])} · {rp(total(d['items']))}")
                    st.rerun()
            st.caption(" | ".join(wkt(x) for x in d["log"]))


def pg_nasabah():
    head("Nasabah")
    nas = nasabah_aktif()
    if not nas:
        st.info("Belum ada nasabah. Daftarkan di menu Data Pengguna.")
        return
    cr = st.text_input("Cari nasabah (nama atau Nomor Nasabah)", key="cari_nasabah").strip().lower()
    if cr:
        nas = [u for u in nas if cr in u["nama"].lower() or cr in (u.get("nomor") or "").lower()]
        if not nas:
            st.info("Tidak ada nasabah yang cocok dengan pencarian.")
            return
    st.dataframe(pd.DataFrame([{"Nomor Nasabah": u.get("nomor") or "-", "Nama": u["nama"], "Nomor WhatsApp": tampil_wa(u.get("hp", "")) or "-", "Saldo": rp(saldo(u["email"]))} for u in nas]), hide_index=True, width="stretch")
    em = st.selectbox("Lihat riwayat", [u["email"] for u in nas], format_func=lambda e: label_nsb(next(u for u in nas if u["email"] == e)))
    nm = next(u["nama"] for u in nas if u["email"] == em)
    st.markdown(kartu(f"Saldo {nm} ({no_nsb(em) or '-'})", rp(saldo(em))), unsafe_allow_html=True)
    rows = [dict(Tanggal=tgl(d["tgl"]), Jenis="Setoran " + d["metode"], Rp=rp(total(d["items"])), Status=d["status"]) for d in D["dep"] if d["email"] == em]
    rows += [dict(Tanggal=tgl(w["tgl"]), Jenis="Penarikan", Rp=rp(w["jumlah"]), Status="Selesai") for w in D["wd"] if w["email"] == em]
    rows += [dict(Tanggal=tgl(p["tgl"]), Jenis="Saldo awal", Rp=rp(p["jumlah"]), Status="Tercatat") for p in D["pembuka"] if p["email"] == em]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada transaksi.")


# ---------- pengajuan penarikan saldo ----------
WR_OPEN = ("Menunggu Konfirmasi", "Disetujui", "Menunggu Pengambilan")
WR_INFO = {"Menunggu Konfirmasi": "sedang menunggu konfirmasi pengurus.",
           "Disetujui": "disetujui. Pengurus akan menentukan jadwal pengambilan.",
           "Menunggu Pengambilan": "disetujui. Silakan ambil uangnya ke bank sampah sesuai jadwal."}


def wr_open(email=None): return [r for r in D["wr"] if r["status"] in WR_OPEN and (email is None or r["email"] == email)]
def saldo_tersedia(email): return saldo(email) - sum(r["jumlah"] for r in wr_open(email))


norm_wa = akun.norm_wa  # satu sumber kebenaran: akun.py (dipakai juga untuk pencocokan login)


def wa_link(nomor, teks): return "https://wa.me/" + nomor + "?" + urllib.parse.urlencode({"text": teks}, quote_via=urllib.parse.quote)


def pesan_wa(nama, nominal, nomor=""):
    return ("Assalamu'alaikum, Pengurus Bank Sampah Darling Berseri.\n\n"
            "Saya ingin mengajukan penarikan saldo dengan informasi berikut:\n"
            f"Nama Nasabah: {nama}\n"
            + (f"Nomor Nasabah: {nomor}\n" if nomor else "")
            + f"Jumlah Penarikan: {rp(nominal)}\n\n"
            "Mohon informasi mengenai waktu pengambilan saldo. Terima kasih.")


def kirim_wr(me, j):
    if not me or me["peran"] != "Nasabah":
        return False, "Hanya nasabah yang bisa mengajukan penarikan."
    if j <= 0:
        return False, "Nominal harus lebih dari nol."
    if wr_open(me["email"]):
        return False, "Kamu masih punya pengajuan yang belum selesai. Tunggu sampai selesai atau ditolak."
    if j > saldo_tersedia(me["email"]):
        return False, f"Nominal melebihi saldo tersedia ({rp(saldo_tersedia(me['email']))})."
    r = dict(id=nid(), email=me["email"], nama=me["nama"], jumlah=int(j), status="Menunggu Konfirmasi", diajukan=now(), jadwal="", alasan="", dibayar_pada="", wd=None, log=[])
    catat(r, f"Diajukan oleh {me['nama']} lewat aplikasi")
    D["wr"].append(r)
    audit("Nasabah mengajukan penarikan", f"#{r['id']} · {rp(j)}", me)
    return True, f"Pengajuan penarikan {rp(j)} terkirim. Statusnya: menunggu konfirmasi pengurus. Saldo belum berkurang."


def ajukan_wr():
    ok, msg = kirim_wr(cari(S.get("uid")), int(S.get("nominal_wr") or 0))
    S.wr_msg = (ok, msg)
    if ok:
        S.nominal_wr = 0


def proses_wr(wid, aksi, teks="", alasan=""):
    me = cari(S.get("uid"))
    r = next((x for x in D["wr"] if x["id"] == wid), None)

    def gagal(m):
        S.flash = ("error", m)

    if not me or me["peran"] != "Pengurus" or not izin.boleh_keuangan(me):
        return gagal("Akses ditolak.")
    if not r or r["status"] not in WR_OPEN:
        return gagal("Pengajuan ini sudah tidak aktif.")
    if aksi == "setujui":
        if r["status"] != "Menunggu Konfirmasi":
            return gagal("Pengajuan ini sudah diproses.")
        if r["jumlah"] > saldo(r["email"]):
            return gagal("Saldo nasabah tidak cukup lagi untuk pengajuan ini.")
        r["status"] = "Disetujui"
        catat(r, f"Disetujui oleh {me['nama']}")
        msg = f"Pengajuan {r['nama']} disetujui."
        audit("Setujui pengajuan penarikan", f"#{r['id']} · {nm_no(r['email'], r['nama'])} · {rp(r['jumlah'])}", me)
    elif aksi == "jadwal":
        if r["status"] == "Menunggu Konfirmasi":
            return gagal("Setujui pengajuan dulu sebelum menentukan jadwal.")
        if not teks.strip():
            return gagal("Isi jadwal pengambilan dulu.")
        r["jadwal"], r["status"] = teks.strip(), "Menunggu Pengambilan"
        catat(r, f"Jadwal pengambilan '{r['jadwal']}' ditetapkan oleh {me['nama']}")
        msg = "Jadwal pengambilan disimpan."
        audit("Atur jadwal pengambilan", f"#{r['id']} · {nm_no(r['email'], r['nama'])} · {r['jadwal']}", me)
    elif aksi == "selesai":
        if r["status"] == "Menunggu Konfirmasi":
            return gagal("Setujui pengajuan dulu sebelum mengonfirmasi pembayaran.")
        if r.get("wd") or r["jumlah"] > saldo(r["email"]):
            return gagal("Pembayaran sudah tercatat, atau saldo nasabah tidak cukup.")
        w = dict(id=nid(), tgl=hari_ini().isoformat(), waktu=now(), email=r["email"], nama=r["nama"], jumlah=r["jumlah"], oleh=me["nama"], wr=r["id"])
        D["wd"].append(w)
        r["status"], r["dibayar_pada"], r["wd"] = "Selesai", now(), w["id"]
        catat(r, f"Pembayaran dikonfirmasi selesai oleh {me['nama']}; saldo berkurang {rp(r['jumlah'])}")
        msg = f"Pembayaran {rp(r['jumlah'])} untuk {r['nama']} tercatat. Saldo nasabah sudah berkurang."
        audit("Proses penarikan saldo", f"#{r['id']} · {nm_no(r['email'], r['nama'])} · {rp(r['jumlah'])} dibayarkan", me)
    else:
        if not alasan.strip():
            return gagal("Isi alasan penolakan.")
        r["status"], r["alasan"] = "Ditolak", alasan.strip()
        catat(r, f"Ditolak oleh {me['nama']}: {r['alasan']}")
        msg = "Pengajuan ditolak. Nasabah akan melihat alasannya."
        audit("Tolak pengajuan penarikan", f"#{r['id']} · {nm_no(r['email'], r['nama'])} · {rp(r['jumlah'])} · {r['alasan']}", me)
    S.flash = ("success", msg)


def flash():
    f = S.pop("flash", None)
    if f:
        (st.success if f[0] == "success" else st.error)(f[1])


def ket_wr(r):
    return r["alasan"] if r["status"] == "Ditolak" else (f"Jadwal: {r['jadwal']}" if r["jadwal"] else "-")


def tabel_wr(rows, nasabah=True):
    return pd.DataFrame([{**({"Nomor Nasabah": no_nsb(r["email"]) or "-", "Nasabah": r["nama"]} if nasabah else {}), "Diajukan": wkt(r["diajukan"]), "Nominal": rp(r["jumlah"]), "Status": r["status"],
                          "Dibayar": wkt(r["dibayar_pada"]) or "-", "Keterangan": ket_wr(r)} for r in sorted(rows, key=lambda r: r["id"], reverse=True)])


@st.fragment(run_every="15s")
def notif_wr():
    me = cari(S.get("uid"))
    if not me or me["peran"] != "Pengurus" or not izin.boleh_keuangan(me):
        return
    baru = [r for r in D["wr"] if r["status"] == "Menunggu Konfirmasi"]
    proses = [r for r in D["wr"] if r["status"] in ("Disetujui", "Menunggu Pengambilan")]
    if not (baru or proses):
        return
    tr = "".join(f'<tr><td>{nm_no(r["email"], r["nama"])}</td><td class="r">{rp(r["jumlah"])}</td><td>{wkt(r["diajukan"])}</td><td class="r">{rp(saldo(r["email"]))}</td><td>{pill(r["status"])}</td></tr>' for r in (baru + proses)[:4])
    st.markdown(f'<div class="notice"><b>Pengajuan penarikan saldo:</b> {len(baru)} menunggu konfirmasi, {len(proses)} menunggu pembayaran.'
                f'<div class="tw"><table class="tbl"><tr><th>Nasabah</th><th class="r">Nominal</th><th>Diajukan</th><th class="r">Saldo tersedia</th><th>Status</th></tr>{tr}</table></div></div>', unsafe_allow_html=True)
    if st.button("Buka pengajuan penarikan", key="notif_buka"):
        S["goto"] = "Penarikan Saldo"
        st.rerun()


@st.fragment(run_every="15s")
def status_wr(email):
    for r in wr_open(email):
        st.markdown(f'<div class="notice">{pill(r["status"])} Pengajuan penarikan <b>{rp(r["jumlah"])}</b> {WR_INFO[r["status"]]}'
                    + (f' Jadwal: <b>{r["jadwal"]}</b>.' if r["jadwal"] else "") + "</div>", unsafe_allow_html=True)


def kartu_wr(r):
    i = r["id"]
    with st.container(border=True, key=f"wrq{i}"):
        st.markdown(f'**{r["nama"]}**' + (f' · {no_nsb(r["email"])}' if no_nsb(r["email"]) else "") + f' · {rp(r["jumlah"])} ' + pill(r["status"]), unsafe_allow_html=True)
        st.caption(f'Diajukan {wkt(r["diajukan"])} · saldo nasabah saat ini {rp(saldo(r["email"]))}' + (f' · jadwal: {r["jadwal"]}' if r["jadwal"] else ""))
        if r["status"] == "Menunggu Konfirmasi":
            if st.button("Setujui pengajuan", key=f"wrs{i}", type="primary"):
                proses_wr(i, "setujui")
                st.rerun()
        else:
            jd = st.text_input("Jadwal pengambilan (mis. Sabtu 10.00 di bank sampah)", value=r["jadwal"], key=f"wrj{i}")
            c = st.columns(2)
            if c[0].button("Simpan jadwal", key=f"wrk{i}"):
                proses_wr(i, "jadwal", teks=jd)
                st.rerun()
            with c[1]:
                if tombol_konfirmasi("Konfirmasi Pembayaran Selesai", f"wrf{i}", f"Pastikan uang {rp(r['jumlah'])} sudah diserahkan kepada {r['nama']}. Saldo nasabah akan langsung berkurang dan tidak bisa dibatalkan.", "Ya, uang sudah diserahkan", tipe="primary"):
                    proses_wr(i, "selesai")
                    st.rerun()
        al = st.text_input("Alasan jika ditolak", key=f"wra{i}")
        if st.button("Tolak pengajuan", key=f"wrt{i}"):
            proses_wr(i, "tolak", alasan=al)
            st.rerun()
        hp = norm_wa(cari_any(r["email"]).get("hp", ""))  # selalu dibaca dari profil terbaru; nomor tidak valid dianggap belum diisi
        if hp:
            isi = f"Assalamu'alaikum {r['nama']}" + (f" (Nomor Nasabah: {no_nsb(r['email'])})" if no_nsb(r["email"]) else "") + f", pengajuan penarikan saldo Anda sebesar {rp(r['jumlah'])} di Bank Sampah Darling Berseri berstatus: {r['status']}." + (f" Jadwal pengambilan: {r['jadwal']}." if r["jadwal"] else "")
            st.link_button("Hubungi nasabah via WhatsApp", wa_link(hp, isi))
        else:
            st.caption("Nomor WhatsApp nasabah belum diisi atau tidak valid (nasabah dapat mengisinya di Profil Saya, atau isi di menu Data Pengguna).")


def pg_tarik():
    head("Penarikan Saldo")
    flash()
    st.markdown('<div class="sec"><b>Pengajuan dari nasabah</b></div>', unsafe_allow_html=True)
    aktif = wr_open()
    for r in aktif:
        kartu_wr(r)
    if not aktif:
        st.markdown('<div class="empty">Tidak ada pengajuan penarikan yang sedang berjalan.</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec"><b>Catat penarikan langsung</b></div>', unsafe_allow_html=True)
    nas = nasabah_aktif()
    if not nas:
        st.info("Belum ada nasabah.")
        return
    em = st.selectbox("Nasabah", [u["email"] for u in nas], format_func=lambda e: label_nsb(next(u for u in nas if u["email"] == e)))
    nm = next(u["nama"] for u in nas if u["email"] == em)
    st.markdown(grid([("Saldo saat ini", rp(saldo(em))), ("Saldo tersedia (tanpa pengajuan berjalan)", rp(saldo_tersedia(em)))]), unsafe_allow_html=True)
    j = st.number_input("Jumlah diambil (Rp)", min_value=0, step=1000)
    if tombol_konfirmasi("Proses penarikan", "tarik_langsung", f"Saldo {nm} akan berkurang {rp(j)} dan penarikan ini tidak bisa dibatalkan.", "Ya, proses penarikan", tipe="primary", disabled=j <= 0):
        if j <= 0:
            st.error("Jumlah harus lebih dari nol.")
        elif j > saldo_tersedia(em):
            st.error(f"Jumlah melebihi saldo tersedia ({rp(saldo_tersedia(em))}).")
        else:
            D["wd"].append(dict(id=nid(), tgl=hari_ini().isoformat(), waktu=now(), email=em, nama=nm, jumlah=int(j), oleh=CU["nama"]))
            audit("Catat penarikan langsung", f"{nm_no(em, nm)} · {rp(j)}")
            st.success(f"Diambil {rp(j)}. Sisa saldo {rp(saldo(em))}.")
    st.markdown('<div class="sec"><b>Riwayat pengajuan</b></div>', unsafe_allow_html=True)
    if D["wr"]:
        st.dataframe(tabel_wr(D["wr"]), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada pengajuan dari nasabah.")
    st.markdown('<div class="sec"><b>Riwayat penarikan</b></div>', unsafe_allow_html=True)
    if D["wd"]:
        st.dataframe(pd.DataFrame([{"Waktu": wkt(w["waktu"]), "Nomor Nasabah": no_nsb(w["email"]) or "-", "Nasabah": w["nama"], "Jumlah": rp(w["jumlah"]), "Diproses": w["oleh"], "Sumber": f"Pengajuan #{w['wr']}" if w.get("wr") else "Langsung"} for w in reversed(D["wd"])]), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada penarikan.")

def pg_jual():
    head("Penjualan Pengepul")
    pg = [u for u in D["users"] if u["peran"] == "Pengepul" and u["aktif"]]
    stk = stok()
    if not pg:
        st.info("Belum ada pengepul. Daftarkan di menu Data Pengguna.")
    elif not stk:
        st.info("Belum ada stok yang disetujui untuk dijual.")
    else:
        pn = st.selectbox("Pengepul yang datang", [u["nama"] for u in pg])
        tg = st.date_input("Tanggal penjualan", hari_ini(), format="DD/MM/YYYY")
        last = {}
        for s in aktif_sales():
            for i in s["items"]:
                last[i["jenis"]] = i["harga"]
        df = pd.DataFrame([dict(Jenis=j, Satuan=tipe(j)["satuan"], Perkiraan=round(v, 2), Berat=round(v, 2), Harga=int(last.get(j, tipe(j)["harga"]))) for j, v in stk.items()])
        st.caption("Isi berat dari timbangan pengepul dan harga jual per satuan.")
        ed = st.data_editor(df, hide_index=True, width="stretch", disabled=["Jenis", "Satuan", "Perkiraan"],
                            column_config={"Berat": st.column_config.NumberColumn(min_value=0.0, step=0.5), "Harga": st.column_config.NumberColumn(min_value=0, step=100)})
        tot = float((ed["Berat"].fillna(0) * ed["Harga"].fillna(0)).sum())
        st.markdown(f'<div class="net"><span>Total dibayar pengepul</span><b>{rp(tot)}</b></div>', unsafe_allow_html=True)
        lebih = ed[ed["Berat"].fillna(0) > ed["Perkiraan"] + 1e-9]["Jenis"].tolist()
        izin = True
        if lebih:
            st.warning("Berat timbangan melebihi perkiraan stok untuk: " + ", ".join(lebih) + ".")
            izin = st.checkbox("Berat timbangan pengepul memang lebih besar dari perkiraan stok, lanjutkan")
        yakin = st.checkbox("Saya konfirmasi seluruh stok ini sudah diangkut pengepul")
        if st.button("Simpan penjualan", type="primary", disabled=not yakin or not izin or tot <= 0):
            sid = nid()
            its = [dict(jenis=r.Jenis, satuan=r.Satuan, jml=float(r.Berat), harga=int(r.Harga)) for r in ed.itertuples() if r.Berat and r.Berat > 0]
            u = next(x for x in pg if x["nama"] == pn)
            D["sales"].append(dict(id=sid, tgl=tg.isoformat(), email=u["email"], pengepul=pn, items=its, status="Aktif", oleh=CU["nama"]))
            audit("Catat penjualan ke pengepul", f"#{sid} · {pn} · {rp(total(its))}")
            for d in ok_dep():
                if not d["sold"]:
                    d["sold"] = sid
            st.success("Penjualan tercatat dan stok kembali nol.")
            st.rerun()
    if D["sales"]:
        st.subheader("Riwayat penjualan")
        for s in reversed(D["sales"]):
            with st.expander(f'{tgl(s["tgl"])} · {s["pengepul"]} · {rp(total(s["items"]))} · {s["status"]}'):
                st.dataframe(pd.DataFrame([dict(Jenis=i["jenis"], Satuan=i["satuan"], Berat=fmt(i["jml"]), Harga=rp(i["harga"]), Jumlah=rp(i["jml"] * i["harga"])) for i in s["items"]]), hide_index=True, width="stretch")
                if s["status"] == "Aktif" and tombol_konfirmasi("Batalkan penjualan (stok dikembalikan)", f"bjual{s['id']}", f"Penjualan #{s['id']} kepada {s['pengepul']} akan dibatalkan dan stok dikembalikan.", "Ya, batalkan penjualan"):
                    s["status"] = "Dibatalkan"
                    audit("Batalkan penjualan", f"#{s['id']} · {s['pengepul']} · {rp(total(s['items']))}")
                    for d in D["dep"]:
                        if d["sold"] == s["id"]:
                            d["sold"] = None
                    st.rerun()


def pg_keluar():
    head("Pengeluaran Operasional")
    c = st.columns(2)
    tg = c[0].date_input("Tanggal", hari_ini(), format="DD/MM/YYYY")
    kat = c[1].selectbox("Kategori", ["Bensin", "Transportasi", "Perlengkapan", "Lainnya"])
    ds = st.text_input("Deskripsi")
    j = st.number_input("Jumlah (Rp)", min_value=0, step=1000)
    if st.button("Simpan pengeluaran", type="primary", disabled=j <= 0):
        D["exp"].append(dict(id=nid(), tgl=tg.isoformat(), kategori=kat, deskripsi=ds, jumlah=int(j), oleh=CU["nama"]))
        audit("Catat pengeluaran", f"{kat} · {ds} · {rp(j)}")
        st.rerun()
    if D["exp"]:
        st.dataframe(pd.DataFrame([dict(Tanggal=tgl(e["tgl"]), Kategori=e["kategori"], Deskripsi=e["deskripsi"], Jumlah=rp(e["jumlah"]), Dicatat=e["oleh"]) for e in reversed(D["exp"])]), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada pengeluaran.")


def pg_stok():
    head("Stok Sampah")
    stk = stok()
    if not stk:
        st.info("Stok kosong. Stok bertambah setelah nasabah menyetujui setoran.")
        return
    st.markdown(grid([(j, f"{fmt(v)} {tipe(j)['satuan']}") for j, v in stk.items()]), unsafe_allow_html=True)


def pg_jenis():
    head("Jenis Sampah & Harga")
    st.caption("Harga baru hanya berlaku untuk setoran berikutnya. Setoran lama tetap memakai harga saat dibuat.")
    used = {i["jenis"] for d in D["dep"] for i in d["items"]}
    for t in D["types"]:
        c = st.columns([3, 2, 2, 2])
        c[0].markdown(f'**{t["nama"]}** ' + ("" if t["aktif"] else pill("Nonaktif")), unsafe_allow_html=True)
        c[1].write(f'per {t["satuan"]}' + (" (terkunci)" if t["nama"] in used else ""))
        h = c[2].number_input("Harga", min_value=0, step=100, value=int(t["harga"]), key=f'h{t["nama"]}', label_visibility="collapsed")
        if h != t["harga"]:
            D["hist"].append(dict(waktu=now(), jenis=t["nama"], lama=t["harga"], baru=int(h), oleh=CU["nama"]))
            audit("Ubah harga sampah", f"{t['nama']}: {rp(t['harga'])} menjadi {rp(h)}")
            t["harga"] = int(h)
        if c[3].button("Nonaktifkan" if t["aktif"] else "Aktifkan", key=f'n{t["nama"]}'):
            t["aktif"] = not t["aktif"]
            audit("Aktifkan jenis sampah" if t["aktif"] else "Nonaktifkan jenis sampah", t["nama"])
            st.rerun()
    with st.expander("Tambah jenis baru"):
        n = st.text_input("Nama jenis")
        u = st.radio("Satuan", ["kg", "pcs"], horizontal=True)
        h = st.number_input("Harga beli (Rp)", min_value=0, step=100, key="hb")
        if st.button("Simpan jenis", type="primary"):
            if not n.strip() or any(t["nama"].lower() == n.strip().lower() for t in D["types"]):
                st.error("Nama kosong atau sudah ada.")
            else:
                D["types"].append(dict(nama=n.strip(), satuan=u, harga=int(h), aktif=True))
                D["hist"].append(dict(waktu=now(), jenis=n.strip(), lama=0, baru=int(h), oleh=CU["nama"]))
                audit("Tambah jenis sampah", f"{n.strip()} · {rp(h)} per {u}")
                st.rerun()
    st.subheader("Riwayat perubahan harga")
    if D["hist"]:
        st.dataframe(pd.DataFrame([dict(Waktu=wkt(x["waktu"]), Jenis=x["jenis"], Lama=rp(x["lama"]), Baru=rp(x["baru"]), Oleh=x["oleh"]) for x in reversed(D["hist"])]), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada perubahan harga.")


def ganti_pin_form(paksa=False):
    """Pengguna mengganti PIN sendiri (harus tahu PIN sekarang)."""
    with st.form("gantipin", clear_on_submit=True):
        lama = st.text_input("PIN sekarang", type="password", max_chars=6)
        b1 = st.text_input("PIN baru (6 angka)", type="password", max_chars=6)
        b2 = st.text_input("Ulangi PIN baru", type="password", max_chars=6)
        kirim = st.form_submit_button("Simpan PIN baru", type="primary")
    if kirim:
        u = cari_any(CU["email"])
        kunci = "gantipin:" + u["email"]
        ok_baru, salah_baru = akun.validasi_pin(b1)
        if _percobaan(kunci) >= BATAS_ID:
            st.error(PESAN_BLOKIR)
        elif not akun.cek_pin(lama, u.get("pin", "")):
            _catat_gagal(kunci, JEDA_ID)
            st.error("PIN sekarang salah.")
        elif not ok_baru:
            st.error(salah_baru)
        elif b1 != b2:
            st.error("Kedua isian PIN baru harus sama.")
        elif b1 == lama:
            st.error("PIN baru harus berbeda dari PIN yang lama.")
        else:
            ST["gagal"].pop(kunci, None)
            u["pin"] = akun.hash_pin(b1)
            u["wajib_ganti"] = False
            audit("Ganti PIN sendiri", "")
            st.success("PIN berhasil diganti. Gunakan PIN baru saat masuk berikutnya.")
            if paksa:
                st.rerun()


def tombol_konfirmasi(label, kunci, pesan, label_ya="Ya, lanjutkan", tipe="secondary", ikon=None, disabled=False):
    """Tombol untuk tindakan penting dengan konfirmasi dua langkah. True hanya pada saat tombol konfirmasi (ya) ditekan."""
    kk = f"kf_{kunci}"
    if not S.get(kk):
        if st.button(label, key=f"kfb_{kunci}", type=tipe, icon=ikon, disabled=disabled):
            S[kk] = True
            st.rerun()
        return False
    st.warning(pesan)
    a, b = st.columns(2)
    ya = a.button(label_ya, key=f"kfy_{kunci}", type="primary")
    if b.button("Batal", key=f"kfn_{kunci}"):
        S.pop(kk, None)
        st.rerun()
    if ya:
        S.pop(kk, None)
        return True
    return False


def pemantau_email():
    return (_rahasia("PEMANTAU_EMAIL") or "safinaznah@gmail.com").strip().lower()


def ket_login(u):
    """Keterangan kesiapan login (tanpa menampilkan PIN apa pun)."""
    if not u.get("aktif"):
        return "Nonaktif"
    if not akun.norm_wa(u.get("hp")):
        return "Belum bisa masuk: WhatsApp belum diisi"
    if not u.get("pin"):
        return "Belum bisa masuk: PIN belum diatur"
    return "Siap masuk" + (" (wajib ganti PIN)" if u.get("wajib_ganti") else "")


def baris_pengguna(u):
    return {"Nomor ID": u.get("nomor") or "-", "Nama": u["nama"], "Nomor WhatsApp": tampil_wa(u.get("hp", "")) or "-", "Peran": u["peran"],
            **({} if SAMA_RATA else {"Level": izin.level_pengurus(u) or "-"}), "Status": "Aktif" if u["aktif"] else "Nonaktif", "Masuk": ket_login(u),
            "Email (opsional)": akun.surel_tampil(u) or "-", "Terakhir masuk": wkt(u.get("terakhir_masuk", "")) or "-"}


def _pin_dari_form(kunci, jumlah_label="PIN"):
    """Bagian formulir PIN: otomatis atau tentukan sendiri. -> (pin atau None, pesan kesalahan)."""
    mode = st.radio("PIN awal", ["Buat PIN otomatis (disarankan)", "Tentukan sendiri"], key=f"{kunci}_mode", horizontal=True,
                    help="PIN otomatis ditampilkan satu kali setelah akun dibuat. PIN selalu disimpan dalam bentuk terenkripsi (hash), tidak bisa dilihat lagi.")
    if mode.startswith("Buat"):
        return "", ""
    c = st.columns(2)
    p1 = c[0].text_input("PIN (6 angka)", type="password", max_chars=6, key=f"{kunci}_p1")
    p2 = c[1].text_input("Ulangi PIN", type="password", max_chars=6, key=f"{kunci}_p2")
    ok, salah = akun.validasi_pin(p1)
    if not ok:
        return None, salah
    if p1 != p2:
        return None, "Kedua isian PIN harus sama."
    return p1, ""


def pg_pengguna():
    head("Data Pengguna", "Daftarkan Nasabah dan Pengepul" + (", serta kelola akun Pengurus." if izin.boleh_kelola_pengurus(CU) else "."))
    utama = izin.boleh_kelola_pengurus(CU)
    tampil = D["users"] if utama else [u for u in D["users"] if u["peran"] != "Pengurus"]
    if tampil:
        st.dataframe(pd.DataFrame([baris_pengguna(u) for u in tampil]), hide_index=True, width="stretch")
    else:
        st.info("Belum ada akun Nasabah atau Pengepul. Buat akun pertama di bawah ini.")
    st.caption("Nasabah, Pengepul, dan Pengurus masuk dengan Nama Lengkap + Nomor WhatsApp + PIN. Pendaftaran hanya dilakukan di halaman ini oleh Pengurus; PIN tidak pernah ditampilkan di daftar.")
    if S.get("pin_tampil"):
        nama_t, wa_t, pin_t, wajib_t = S.pop("pin_tampil")
        st.success(f"PIN untuk {nama_t} ({wa_t}):")
        st.code(pin_t)
        st.caption("Catat dan sampaikan secara pribadi sekarang. PIN ini tidak ditampilkan lagi." + (" Pengguna diminta mengganti PIN saat masuk pertama kali." if wajib_t else ""))
    with st.expander("Buat akun baru", expanded=not tampil):
        n = st.text_input("Nama lengkap", max_chars=100, key="ak_nama")
        hp_in = st.text_input("Nomor WhatsApp (dipakai untuk masuk)", placeholder="mis. 0812xxxxxxxx", max_chars=20, key="ak_hp")
        opsi_peran = ["Nasabah", "Pengepul"] + (["Pengurus"] if utama else [])
        p = st.radio("Peran", opsi_peran, horizontal=True, key="ak_peran")
        lv = None
        if p == "Pengurus" and not SAMA_RATA:
            lv = st.selectbox("Level hak akses Pengurus", izin.LEVEL, format_func=lambda x: f"{x}: {izin.KETERANGAN[x]}", key="ak_level")
        sr_in = st.text_input("Email (opsional, tidak dipakai untuk masuk)", max_chars=120, key="ak_surel")
        saldo_in = 0
        if p == "Nasabah" and izin.boleh_keuangan(CU):
            saldo_in = st.number_input("Saldo awal (Rp, opsional)", min_value=0, step=1000, key="ak_saldo", help="Dicatat sebagai saldo pembuka, bukan setoran sampah. Kosongkan jika Nasabah baru mulai menabung.")
        pin_ok, pin_salah = _pin_dari_form("ak")
        wajib = st.checkbox("Minta pengguna mengganti PIN saat masuk pertama kali", value=True, key="ak_wajib")
        if st.button("Buat akun", type="primary", key="ak_buat"):
            nama_r = akun.rapikan_nama(n)
            hp, hp_salah = akun.validasi_wa(hp_in)
            surel, surel_salah = akun.validasi_surel(sr_in)
            if not nama_r:
                st.error("Nama lengkap wajib diisi.")
            elif hp_salah:
                st.error(hp_salah)
            elif surel_salah:
                st.error(surel_salah)
            elif p == "Pengurus" and not utama:
                st.error("Hanya Pengurus Utama yang dapat membuat akun Pengurus.")
            elif akun.identitas_ganda(D["users"], p, nama_r, hp):
                st.error(f"{p} dengan nama dan nomor WhatsApp yang sama sudah terdaftar. Akun dibedakan oleh kombinasi nama + nomor WhatsApp.")
            elif pin_ok is None:
                st.error(pin_salah)
            else:
                pin = pin_ok or akun.pin_acak()
                em = akun.kunci_baru(p, {u["email"] for u in D["users"]})
                baru = dict(email=em, nama=nama_r, peran=p, aktif=True, pin=akun.hash_pin(pin), wajib_ganti=wajib, hp=hp, **({"surel": surel} if surel else {}),
                            **({"nomor": nomor_baru(D)} if p == "Nasabah" else {}), **({"level": lv or izin.UTAMA} if p == "Pengurus" else {}))
                D["users"].append(baru)
                if saldo_in > 0:
                    catat_pembuka(em, int(saldo_in), "input manual")
                audit("Buat akun " + p, f"{nama_r} ({tampil_wa(hp)})" + (f" · {baru['nomor']}" if baru.get("nomor") else "") + (f" · {lv}" if lv else "") + (f" · saldo awal {rp(saldo_in)}" if saldo_in else ""))
                S.pin_tampil = (nama_r, tampil_wa(hp), pin, wajib)
                for k in ("ak_nama", "ak_hp", "ak_surel", "ak_saldo", "ak_p1", "ak_p2"):
                    S.pop(k, None)
                st.rerun()
    lain = [u["email"] for u in tampil if u["email"] != CU["email"]]
    if not lain:
        return
    em = st.selectbox("Kelola akun", lain, format_func=lambda x: f"{cari_any(x)['nama']} · {cari_any(x)['peran']} · {tampil_wa(cari_any(x).get('hp', '')) or 'tanpa WhatsApp'}")
    ur = cari_any(em)
    if ur["peran"] == "Pengurus" and not utama:
        return
    if ur["peran"] == "Pengurus" and not SAMA_RATA:
        st.caption(f"Level saat ini: {izin.level_pengurus(ur)}. {izin.KETERANGAN[izin.level_pengurus(ur)]}")
    st.caption("Status masuk: " + ket_login(ur))
    with st.expander("Atur ulang PIN"):
        pin2, salah2 = _pin_dari_form(f"rp_{em}")
        wajib2 = st.checkbox("Minta pengguna mengganti PIN saat masuk berikutnya", value=True, key=f"rp_{em}_wajib")
        if tombol_konfirmasi("Atur ulang PIN", f"pin_{em}", f"PIN lama {ur['nama']} akan diganti dan tidak bisa dipakai lagi. Lanjutkan?", "Ya, atur ulang"):
            if pin2 is None:
                st.error(salah2)
            else:
                pin = pin2 or akun.pin_acak()
                ur["pin"], ur["wajib_ganti"] = akun.hash_pin(pin), wajib2
                for k in [k for k in ST["gagal"] if k.startswith("gantipin:" + em)]:
                    ST["gagal"].pop(k, None)
                ST["gagal"].pop(akun.kunci_percobaan(ur["peran"], ur["nama"], ur.get("hp", "")), None)  # blokir sementara akun ini dibuka agar PIN baru bisa dipakai
                audit("Atur ulang PIN", f"{ur['nama']} ({tampil_wa(ur.get('hp', ''))})")
                S.pin_tampil = (ur["nama"], tampil_wa(ur.get("hp", "")), pin, wajib2)
                st.rerun()
    c = st.columns(2)
    with c[0]:
        kata = "nonaktifkan" if ur["aktif"] else "aktifkan"
        if tombol_konfirmasi("Aktifkan atau nonaktifkan akun", f"akt_{em}", f"Anda akan {kata} akun {ur['nama']}. " + ("Akun nonaktif tidak bisa masuk ke aplikasi." if ur["aktif"] else "Akun akan bisa masuk kembali."), f"Ya, {kata}"):
            if ur["aktif"] and ur["peran"] == "Pengurus" and izin.level_pengurus(ur) == izin.UTAMA and not izin.utama_aktif(D["users"], kecuali=em):
                st.error("Tidak dapat menonaktifkan Pengurus Utama terakhir yang aktif.")
            else:
                ur["aktif"] = not ur["aktif"]
                audit("Nonaktifkan akun" if not ur["aktif"] else "Aktifkan akun", f"{ur['nama']} ({tampil_wa(ur.get('hp', ''))})")
                st.rerun()
    with st.expander("Ubah data akun (nama, nomor WhatsApp, email)"):
        st.caption("Nama dan nomor WhatsApp dipakai untuk masuk, jadi beri tahu pengguna jika diubah. Riwayat transaksi lama tetap tercatat dengan nama saat transaksi itu dibuat.")
        n_b = st.text_input("Nama lengkap", value=ur["nama"], max_chars=100, key=f"en_{em}_{ur['nama']}")
        hp_b = st.text_input("Nomor WhatsApp", value=tampil_wa(ur.get("hp", "")), max_chars=20, key=f"eh_{em}_{ur.get('hp', '')}")
        sr_b = st.text_input("Email (opsional)", value=akun.surel_tampil(ur), max_chars=120, key=f"es_{em}_{akun.surel_tampil(ur)}")
        if st.button("Simpan perubahan data", key=f"esimpan_{em}"):
            nama_r = akun.rapikan_nama(n_b)
            hp, hp_salah = akun.validasi_wa(hp_b)
            surel, surel_salah = akun.validasi_surel(sr_b)
            if not nama_r:
                st.error("Nama lengkap wajib diisi.")
            elif hp_salah:
                st.error(hp_salah)
            elif surel_salah:
                st.error(surel_salah)
            elif akun.identitas_ganda(D["users"], ur["peran"], nama_r, hp, kecuali=em):
                st.error("Nama dan nomor WhatsApp itu sudah dipakai akun lain dengan peran yang sama.")
            else:
                lama = f"{ur['nama']} / {tampil_wa(ur.get('hp', ''))}"
                ur["nama"], ur["hp"] = nama_r, hp
                if surel:
                    ur["surel"] = surel
                else:
                    ur.pop("surel", None)
                audit("Ubah data akun", f"{lama} menjadi {nama_r} / {tampil_wa(hp)}")
                st.rerun()
    if ur["peran"] == "Nasabah" and izin.boleh_keuangan(CU):
        with st.expander("Saldo awal"):
            if saldo_awal(em) > 0 or any(x["email"] == em for x in D["pembuka"]):
                st.caption(f"Saldo awal {ur['nama']} sudah dicatat sebesar {rp(saldo_awal(em))}. Saldo awal hanya dicatat sekali agar tidak terhitung ganda.")
            else:
                sa = st.number_input("Saldo awal (Rp)", min_value=0, step=1000, key=f"sa_{em}", help="Dicatat sebagai saldo pembuka, bukan setoran sampah.")
                if tombol_konfirmasi("Catat saldo awal", f"sa_{em}", f"Saldo awal {rp(sa)} akan dicatat untuk {ur['nama']}. Lanjutkan?", "Ya, catat") and sa > 0:
                    catat_pembuka(em, int(sa), "input manual")
                    audit("Catat saldo awal", f"{ur['nama']}: {rp(sa)}")
                    st.rerun()
    if utama:
        opsi = ["Nasabah", "Pengepul", "Pengurus"]
        pr = st.radio("Peran akun yang dipilih", opsi, index=opsi.index(ur["peran"]), horizontal=True, key=f"peran_{em}")
        lvb = izin.UTAMA if SAMA_RATA else (izin.level_pengurus(ur) or izin.LEVEL_BAWAAN)
        if pr == "Pengurus" and not SAMA_RATA:
            lvb = st.selectbox("Level hak akses", izin.LEVEL, index=izin.LEVEL.index(lvb), key=f"level_{em}", format_func=lambda x: f"{x}: {izin.KETERANGAN[x]}")
        berubah = pr != ur["peran"] or (pr == "Pengurus" and lvb != izin.level_pengurus(ur))
        if berubah and st.button("Simpan perubahan peran"):
            if ur["peran"] == "Pengurus" and izin.level_pengurus(ur) == izin.UTAMA and ur["aktif"] and not (pr == "Pengurus" and lvb == izin.UTAMA) and not izin.utama_aktif(D["users"], kecuali=em):
                st.error("Tidak dapat menurunkan Pengurus Utama terakhir yang aktif.")
            elif akun.identitas_ganda(D["users"], pr, ur["nama"], ur.get("hp", ""), kecuali=em):
                st.error(f"Sudah ada {pr} dengan nama dan nomor WhatsApp yang sama.")
            else:
                lama = f"{ur['peran']}" + (f" ({izin.level_pengurus(ur)})" if ur["peran"] == "Pengurus" else "")
                ur["peran"] = pr
                if pr == "Pengurus":
                    ur["level"] = lvb
                if pr == "Nasabah" and not ur.get("nomor"):
                    ur["nomor"] = nomor_baru(D)
                audit("Ubah peran akun", f"{ur['nama']}: {lama} menjadi {pr}" + (f" ({lvb})" if pr == "Pengurus" else ""))
                st.rerun()
        st.caption("Mengubah peran tidak mengubah transaksi lama. Pastikan peran baru memang sesuai.")


def cari_any(email): return next(u for u in D["users"] if u["email"] == email)


def lap(kind, a, b):
    if kind == "Pembelian dari nasabah":
        r = [dict(Tanggal=d["tgl"], Nasabah=d["nama"], Nomor_Nasabah=no_nsb(d["email"]), Metode=d["metode"], Jenis=i["jenis"], Satuan=i["satuan"], Jumlah=i["jml"], Harga=i["harga"], Total=i["jml"] * i["harga"]) for d in ok_dep() if inr(d["tgl"], a, b) for i in d["items"]]
    elif kind == "Penjualan ke pengepul":
        r = [dict(Tanggal=s["tgl"], Pengepul=s["pengepul"], Jenis=i["jenis"], Satuan=i["satuan"], Berat=i["jml"], Harga=i["harga"], Jumlah=i["jml"] * i["harga"]) for s in aktif_sales() if inr(s["tgl"], a, b) for i in s["items"]]
    elif kind == "Pengeluaran":
        r = [dict(Tanggal=e["tgl"], Kategori=e["kategori"], Deskripsi=e["deskripsi"], Jumlah=e["jumlah"], Dicatat_oleh=e["oleh"]) for e in D["exp"] if inr(e["tgl"], a, b)]
    elif kind == "Net kas":
        be, ju, ou, ne = netkas(a, b)
        r = [dict(Komponen="Penjualan ke pengepul", Rupiah=ju), dict(Komponen="Pembelian dari nasabah", Rupiah=be), dict(Komponen="Pengeluaran operasional", Rupiah=ou), dict(Komponen="Net kas", Rupiah=ne)]
    elif kind == "Penarikan saldo":
        r = [dict(Tanggal=w["tgl"], Nasabah=w["nama"], Nomor_Nasabah=no_nsb(w["email"]), Jumlah=w["jumlah"], Diproses_oleh=w["oleh"], Sumber=f"Pengajuan #{w['wr']}" if w.get("wr") else "Langsung") for w in D["wd"] if inr(w["tgl"], a, b)]
    elif kind == "Saldo nasabah":
        r = [dict(Nasabah=u["nama"], Nomor_Nasabah=u.get("nomor", ""), Saldo=saldo(u["email"])) for u in nasabah_aktif()]
    elif kind == "Saldo awal nasabah":
        r = [dict(Tanggal=p["tgl"], Nasabah=cari_any(p["email"])["nama"] if any(u["email"] == p["email"] for u in D["users"]) else p["email"], Nomor_Nasabah=no_nsb(p["email"]), Saldo_awal=p["jumlah"], Sumber=p["sumber"], Dicatat_oleh=p["oleh"]) for p in D["pembuka"] if inr(p["tgl"], a, b)]
    else:
        r = [dict(Jenis=j, Satuan=tipe(j)["satuan"], Perkiraan_stok=v) for j, v in stok().items()]
    return pd.DataFrame(r)


def pg_laporan():
    head("Laporan")
    kind = st.selectbox("Jenis laporan", ["Pembelian dari nasabah", "Penjualan ke pengepul", "Pengeluaran", "Net kas", "Penarikan saldo", "Saldo nasabah", "Saldo awal nasabah", "Stok sampah"])
    p = st.radio("Periode", ["Hari ini", "Bulan ini", "Rentang bebas"], horizontal=True)
    t = hari_ini()
    a, b = (t, t) if p == "Hari ini" else (t.replace(day=1), t) if p == "Bulan ini" else (None, None)
    if p == "Rentang bebas":
        r = st.date_input("Dari tanggal sampai tanggal", (t.replace(day=1), t), format="DD/MM/YYYY")
        if len(r) != 2:
            st.stop()
        a, b = r
    df = lap(kind, a, b)
    if df.empty:
        st.info("Tidak ada data pada periode ini.")
        return
    dfv = df.assign(Tanggal=df["Tanggal"].map(tgl)) if "Tanggal" in df.columns else df
    st.dataframe(dfv, hide_index=True, width="stretch")
    st.download_button("Unduh CSV (dibuka di Excel)", impor.aman_csv(df).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"), f"{kind.lower().replace(' ', '_')}_{a}_{b}.csv", "text/csv")


# ======================================================================
# PENAMBAHAN 2.0: saldo awal, import data Nasabah, riwayat aktivitas, update & pengumuman,
# pembersihan data percobaan, dan pengaturan sistem.
# ======================================================================
def catat_pembuka(email, jumlah, sumber, catatan=""):
    """Catat saldo awal (pembuka) Nasabah. Berbeda dari setoran: tanpa jenis sampah, berat, atau harga."""
    D["pembuka"].append(dict(id=nid(), email=email, jumlah=int(jumlah), tgl=hari_ini().isoformat(), waktu=now(),
                             oleh=CU["nama"], oleh_email=CU["email"], sumber=sumber, catatan=catatan))


def terapkan_import(hasil, perbarui_lama, buat_pin):
    """Tulis hasil periksa ke data. Dipanggil hanya setelah konfirmasi. Memeriksa ulang terhadap data terbaru supaya tidak ada duplikat."""
    punya_pembuka = {p["email"] for p in D["pembuka"]}
    r = dict(dibuat=0, diperbarui=0, dilewati=0, bermasalah=0, saldo=0, pin=[], catatan=[])
    for h in hasil:
        label = f"{h['nama']} ({tampil_wa(h['hp'])})" if h["hp"] else h["nama"]
        if h["status"] == "salah":
            r["bermasalah"] += 1
            r["catatan"].append((h["baris"], label, h["catatan"]))
            continue
        ada = akun.cocok(D["users"], "Nasabah", h["nama"], h["hp"])  # periksa ulang terhadap data terbaru
        if ada:
            u, e = ada[0], ada[0]["email"]
            if not perbarui_lama:
                r["dilewati"] += 1
                r["catatan"].append((h["baris"], label, "Sudah terdaftar, dilewati."))
                continue
            ubah = False
            if h["saldo"] > 0 and e not in punya_pembuka:
                catat_pembuka(e, h["saldo"], "import")
                punya_pembuka.add(e)
                r["saldo"] += h["saldo"]
                ubah = True
            if h.get("surel") and not akun.surel_tampil(u):
                u["surel"], ubah = h["surel"], True
            r["diperbarui" if ubah else "dilewati"] += 1
            if not ubah:
                r["catatan"].append((h["baris"], label, "Tidak ada yang perlu diperbarui."))
            continue
        e = akun.kunci_baru("Nasabah", {u["email"] for u in D["users"]})
        pin = h.get("pin") or (akun.pin_acak() if buat_pin else "")
        baru = dict(email=e, nama=h["nama"], peran="Nasabah", aktif=True, pin=akun.hash_pin(pin) if pin else "", wajib_ganti=bool(pin and not h.get("pin")),
                    hp=h["hp"], nomor=nomor_baru(D), dari_import=True, **({"surel": h["surel"]} if h.get("surel") else {}))
        D["users"].append(baru)
        if pin and not h.get("pin"):
            r["pin"].append((baru["nomor"], h["nama"], tampil_wa(h["hp"]), pin))  # hanya PIN yang dibuat sistem; PIN dari berkas sudah diketahui Pengurus
        r["dibuat"] += 1
        if h["saldo"] > 0:
            catat_pembuka(e, h["saldo"], "import")
            punya_pembuka.add(e)
            r["saldo"] += h["saldo"]
        ns = D.get("notif_state")
        if ns and "saldo" in ns:  # Nasabah baru: saldo awal bukan kejadian baru, jadi tidak perlu notifikasi "saldo bertambah"
            ns["saldo"][e] = float(h["saldo"])
    return r


def pg_import():
    head("Import Data Nasabah", "Masukkan banyak Nasabah beserta saldo awalnya sekaligus dari Excel atau CSV.")
    flash()
    st.markdown('<div class="sec"><b>1. Siapkan berkas</b></div>', unsafe_allow_html=True)
    st.markdown("Unduh template, isi data Nasabah (nama, nomor WhatsApp, saldo awal; PIN dan email boleh dikosongkan), lalu unggah di langkah berikutnya. "
                "Nasabah masuk dengan Nama Lengkap + Nomor WhatsApp + PIN. Nomor ID Nasabah (NSB-0001, dst.) dibuat otomatis. **Saldo awal dicatat sebagai saldo pembuka, bukan setoran sampah.**")
    a, b, _ = st.columns([2, 2, 3])
    a.download_button("Unduh template Excel", impor.template_xlsx(), "template_import_nasabah.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/table:", width="stretch")
    b.download_button("Unduh template CSV", impor.template_csv(), "template_import_nasabah.csv", "text/csv", icon=":material/csv:", width="stretch")
    sel = S.get("imp_selesai")
    if sel:
        st.markdown('<div class="sec"><b>Hasil import</b></div>', unsafe_allow_html=True)
        st.success(f"Import selesai: {sel['dibuat']} Nasabah baru dibuat" + (f", {sel['diperbarui']} akun lama diperbarui" if sel["diperbarui"] else "") + f", saldo awal dicatat {rp(sel['saldo'])}.")
        st.markdown(grid([("Berhasil dibuat", sel["dibuat"]), ("Diperbarui", sel["diperbarui"]), ("Dilewati", sel["dilewati"]), ("Bermasalah", sel["bermasalah"])]), unsafe_allow_html=True)
        if sel["catatan"]:
            st.markdown("**Keterangan baris yang tidak diproses**")
            st.dataframe(pd.DataFrame([{"Baris": x[0], "Data": x[1], "Keterangan": x[2]} for x in sel["catatan"]]), hide_index=True, width="stretch")
        if sel["pin"]:
            st.warning("Berkas berikut berisi PIN sementara. Bagikan ke masing-masing Nasabah secara pribadi, lalu hapus berkasnya. Berkas ini tidak dapat diunduh lagi setelah Anda menekan Selesai. Nasabah diminta mengganti PIN saat masuk pertama kali.")
            teks = "nomor_id;nama;nomor_whatsapp;pin_sementara\r\n" + "".join(f"{n};{impor.aman_csv(pd.DataFrame({'x': [m]}))['x'][0]};{w};{p}\r\n" for n, m, w, p in sel["pin"])
            st.download_button("Unduh daftar PIN sementara", teks.encode("utf-8-sig"), "pin_sementara.csv", "text/csv", icon=":material/key:")
        if st.button("Selesai", type="primary", key="imp_selesai_btn"):
            S.pop("imp_selesai", None)
            S["imp_n"] = S.get("imp_n", 0) + 1
            st.rerun()
        return
    st.markdown('<div class="sec"><b>2. Unggah berkas</b></div>', unsafe_allow_html=True)
    f = st.file_uploader("Berkas Excel (.xlsx) atau CSV", type=["xlsx", "csv"], key=f"imp_file_{S.get('imp_n', 0)}", help="Maksimal 2 MB dan 2000 baris per berkas.")
    if not f:
        st.caption("Belum ada berkas dipilih.")
        return
    try:
        baris = impor.baca_berkas(f.name, f.getvalue())
    except impor.ImporError as ex:
        st.error(str(ex))
        return
    hasil = impor.periksa(baris, D["users"], {p["email"] for p in D["pembuka"]})
    rs = impor.ringkas(hasil)
    st.markdown('<div class="sec"><b>3. Periksa pratinjau</b></div>', unsafe_allow_html=True)
    st.markdown(grid([("Baris data", rs["total"]), ("Akan dibuat", rs["baru"]), ("Sudah terdaftar", rs["ada"]), ("Bermasalah", rs["salah"]), ("Total saldo awal baru", rp(rs["saldo_baru"]))]), unsafe_allow_html=True)
    if rs["salah"]:
        st.warning(f"{rs['salah']} baris bermasalah dan tidak akan diproses. Perbaiki di berkas lalu unggah ulang, atau lanjutkan untuk baris lainnya.")
    tampil = st.radio("Tampilkan", ["Semua", "Akan dibuat", "Sudah terdaftar", "Bermasalah"], horizontal=True, key="imp_filter")
    pilih = {"Semua": None, "Akan dibuat": "baru", "Sudah terdaftar": "ada", "Bermasalah": "salah"}[tampil]
    nama_status = {"baru": "Akan dibuat", "ada": "Sudah terdaftar", "salah": "Bermasalah"}
    st.dataframe(pd.DataFrame([{"Baris": h["baris"], "Status": nama_status[h["status"]], "Nama": h["nama"], "Nomor WhatsApp": tampil_wa(h["hp"]) or "-", "PIN": "Dari berkas" if h.get("pin") else "Otomatis",
                                "Saldo awal": rp(h["saldo"]), "Keterangan": h["catatan"] or "-"} for h in hasil if pilih is None or h["status"] == pilih]), hide_index=True, width="stretch")
    if rs["salah"]:
        st.download_button("Unduh daftar baris bermasalah (CSV)", impor.aman_csv(pd.DataFrame([{"baris": h["baris"], "nama": h["nama"], "nomor_whatsapp": tampil_wa(h["hp"]), "masalah": h["catatan"]} for h in hasil if h["salah"]])).to_csv(index=False, sep=";").encode("utf-8-sig"), "baris_bermasalah.csv", "text/csv")
    st.markdown('<div class="sec"><b>4. Simpan</b></div>', unsafe_allow_html=True)
    perbarui = False
    if rs["ada"]:
        perbarui = st.checkbox("Perbarui juga akun Nasabah yang sudah terdaftar", key="imp_perbarui",
                               help="Akun lama tidak pernah ditimpa. Jika dicentang: saldo awal dicatat hanya bila akun itu belum punya saldo awal.")
        if not perbarui:
            st.caption("Akun yang sudah terdaftar akan dilewati dan tidak diubah.")
    bisa_pw = rs["baru"] <= 300
    buat_pw = st.checkbox("Buat PIN acak untuk akun baru yang PIN-nya kosong di berkas, dan sediakan berkas PIN-nya", value=True, key="imp_pw", disabled=not bisa_pw,
                          help="Tanpa ini, akun tanpa PIN belum bisa masuk; Anda bisa mengatur PIN satu per satu di Data Pengguna." + ("" if bisa_pw else " Dinonaktifkan karena akun baru lebih dari 300."))
    ada_isi = rs["baru"] > 0 or (perbarui and rs["ada"] > 0)
    yakin = st.checkbox("Saya sudah memeriksa pratinjau di atas dan data siap disimpan", key="imp_yakin")
    if st.button("Simpan data ke aplikasi", type="primary", disabled=not (yakin and ada_isi), key="imp_simpan"):
        try:
            idc = cadangan_simpan("sebelum-import")
        except Exception:
            st.error("Cadangan sebelum import gagal dibuat, jadi import dibatalkan agar data tetap aman. Periksa koneksi database lalu coba lagi.")
            return
        r = terapkan_import(hasil, perbarui, buat_pw and bisa_pw)
        audit("Import data Nasabah", f"berkas {f.name}: {r['dibuat']} baru, {r['diperbarui']} diperbarui, {r['dilewati']} dilewati, {r['bermasalah']} bermasalah, saldo awal {rp(r['saldo'])} (cadangan #{idc})")
        S["imp_selesai"] = r
        for k in ("imp_yakin", "imp_perbarui", "imp_pw"):
            S.pop(k, None)
        st.rerun()


# ---------- riwayat aktivitas (Pengurus Utama) ----------
def pg_aktivitas():
    head("Riwayat Aktivitas", "Siapa melakukan apa dan kapan. Setiap Pengurus tercatat dengan namanya sendiri.")
    t1, t2 = st.tabs(["Aktivitas Pengurus dan akun", "Riwayat login"])
    with t1:
        data = list(reversed(D["audit"]))
        orang = sorted({(x["email"], x["nama"]) for x in data}, key=lambda z: z[1].lower())
        c = st.columns([2, 2, 2])
        sel = c[0].selectbox("Pelaku", ["Semua"] + [e for e, _ in orang], format_func=lambda e: "Semua pelaku" if e == "Semua" else next(f"{n} ({e})" for em, n in orang if em == e), key="akt_pelaku")
        jenis = c[1].selectbox("Jenis aktivitas", ["Semua"] + sorted({x["aksi"] for x in data}), key="akt_jenis")
        cari_t = c[2].text_input("Cari kata", key="akt_cari").strip().lower()
        data = [x for x in data if (sel == "Semua" or x["email"] == sel) and (jenis == "Semua" or x["aksi"] == jenis) and (not cari_t or cari_t in (x["rinci"] + x["aksi"] + x["nama"]).lower())]
        st.caption(f"{len(data)} catatan" + (" (menampilkan 500 terbaru)" if len(data) > 500 else "") + ".")
        if data:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pelaku": x["nama"], "Level": x["level"], "Aktivitas": x["aksi"], "Rincian": x["rinci"]} for x in data[:500]]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("clock")}<b>Belum ada aktivitas tercatat</b><p>Aktivitas penting seperti input setoran, persetujuan, penarikan, penjualan, dan perubahan data akan muncul di sini beserta nama Pengurus yang melakukannya.</p></div>', unsafe_allow_html=True)
    with t2:
        lg = list(reversed(D["login_log"]))
        st.caption("Riwayat masuk dan gagal masuk. Kata sandi tidak pernah disimpan.")
        if lg:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pengguna": x["email"], "Jenis akun": x["peran"], "Hasil": x["hasil"], "Keterangan": x.get("ket", "")} for x in lg[:300]]), hide_index=True, width="stretch")
        else:
            st.info("Belum ada riwayat login.")


# ---------- update dan pengumuman (Pengurus Utama) ----------
KATEGORI_UPDATE = ["Pembaruan Sistem", "Penyempurnaan Tampilan", "Informasi Layanan", "Kegiatan dan Pengumuman", "Fitur Baru"]


def update_terbit():
    """Update yang boleh tampil di landing page: berstatus Terbit dan tanggalnya sudah tiba. Terbaru di atas."""
    h = hari_ini().isoformat()
    return sorted((u for u in D["updates"] if u["status"] == "Terbit" and u["tgl"] <= h), key=lambda u: (u["tgl"], u["id"]), reverse=True)


def pg_update():
    head("Update & Pengumuman", "Informasi yang tampil di bagian Update Terbaru pada halaman awal aplikasi.")
    flash()
    st.caption("Hanya update berstatus Terbit yang tampil untuk pengunjung. Tulis hanya informasi yang benar-benar sudah resmi.")
    eid = S.get("upd_edit")
    cur = next((u for u in D["updates"] if u["id"] == eid), None) if eid else None
    with st.expander("Ubah update" if cur else "Tulis update baru", expanded=bool(cur) or not D["updates"]):
        sfx = f"_{eid or 'baru'}_{S.get('upd_n', 0)}"
        jd = st.text_input("Judul", value=cur["judul"] if cur else "", max_chars=120, key=f"upd_jd{sfx}")
        c = st.columns(2)
        kt = c[0].selectbox("Kategori", KATEGORI_UPDATE, index=KATEGORI_UPDATE.index(cur["kategori"]) if cur and cur["kategori"] in KATEGORI_UPDATE else 0, key=f"upd_kt{sfx}")
        tg = c[1].date_input("Tanggal publikasi", date.fromisoformat(cur["tgl"]) if cur else hari_ini(), format="DD/MM/YYYY", key=f"upd_tg{sfx}")
        ds = st.text_area("Deskripsi singkat", value=cur["deskripsi"] if cur else "", max_chars=600, height=120, key=f"upd_ds{sfx}")
        stt = st.radio("Status", ["Terbit", "Draf"], index=0 if not cur or cur["status"] == "Terbit" else 1, horizontal=True, key=f"upd_st{sfx}", help="Draf disimpan tetapi belum tampil di halaman awal.")
        a, b = st.columns(2)
        if a.button("Simpan perubahan" if cur else "Simpan update", type="primary", key=f"upd_simpan{sfx}"):
            if not jd.strip() or not ds.strip():
                st.error("Judul dan deskripsi wajib diisi.")
            elif cur:
                cur.update(judul=jd.strip(), kategori=kt, tgl=tg.isoformat(), deskripsi=ds.strip(), status=stt)
                audit("Ubah update/pengumuman", f"{jd.strip()} · {stt}")
                S.pop("upd_edit", None)
                S["upd_n"] = S.get("upd_n", 0) + 1
                S.flash = ("success", "Update diperbarui.")
                st.rerun()
            else:
                D["update_seq"] += 1
                D["updates"].append(dict(id=D["update_seq"], judul=jd.strip(), kategori=kt, tgl=tg.isoformat(), deskripsi=ds.strip(), status=stt, oleh=CU["nama"], dibuat=now()))
                audit("Tulis update/pengumuman", f"{jd.strip()} · {stt}")
                S["upd_n"] = S.get("upd_n", 0) + 1
                S.flash = ("success", "Update disimpan." + (" Sudah tampil di halaman awal." if stt == "Terbit" else " Masih berstatus draf."))
                st.rerun()
        if cur and b.button("Batal ubah", key=f"upd_batal{sfx}"):
            S.pop("upd_edit", None)
            st.rerun()
    st.markdown('<div class="sec"><b>Daftar update</b></div>', unsafe_allow_html=True)
    if not D["updates"]:
        st.markdown(f'<div class="es">{ico("chart")}<b>Belum ada update</b><p>Halaman awal akan menampilkan keadaan kosong yang rapi sampai ada update yang diterbitkan.</p></div>', unsafe_allow_html=True)
    for u in sorted(D["updates"], key=lambda x: (x["tgl"], x["id"]), reverse=True):
        with st.container(border=True, key=f"kartu_upd{u['id']}"):
            st.markdown(f'**{html.escape(u["judul"])}** ' + pill("Aktif" if u["status"] == "Terbit" else "Draf"), unsafe_allow_html=True)
            st.caption(f'{u["kategori"]} · {tgl(u["tgl"])} · ditulis {u["oleh"]}' + (" · belum tiba tanggal publikasi" if u["status"] == "Terbit" and u["tgl"] > hari_ini().isoformat() else ""))
            st.write(u["deskripsi"])
            c = st.columns([1, 1, 2])
            if c[0].button("Ubah", key=f"upd_e{u['id']}"):
                S["upd_edit"] = u["id"]
                st.rerun()
            if c[1].button("Tarik ke draf" if u["status"] == "Terbit" else "Terbitkan", key=f"upd_t{u['id']}"):
                u["status"] = "Draf" if u["status"] == "Terbit" else "Terbit"
                audit("Terbitkan update" if u["status"] == "Terbit" else "Tarik update ke draf", u["judul"])
                st.rerun()
            with c[2]:
                if tombol_konfirmasi("Hapus", f"upd_h{u['id']}", "Update ini akan dihapus permanen dari aplikasi.", "Ya, hapus"):
                    D["updates"] = [x for x in D["updates"] if x["id"] != u["id"]]
                    audit("Hapus update/pengumuman", u["judul"])
                    st.rerun()


# ---------- pembersihan data percobaan (logika bersama ada di pembersihan.py) ----------
import pembersihan
KATA_PERCOBAAN = pembersihan.KATA_PERCOBAAN


def ringkasan_data(): return pembersihan.ringkasan(D)
def diduga_percobaan(u): return pembersihan.diduga_percobaan(u)


def bersihkan_data(hapus_akun, kosongkan_harga, kosongkan_log, ulang_nomor):
    """Hapus data percobaan secara aman. Selalu membuat cadangan lebih dulu; jika cadangan gagal, tidak ada yang dihapus.
    Tidak menyentuh: struktur database, akun Pengurus, jenis sampah dan harga saat ini, pengaturan, dan penghitung ID."""
    idc = cadangan_simpan("sebelum-pembersihan")
    sebelum = ringkasan_data()
    pembersihan.bersihkan(D, hapus_akun, kosongkan_harga, kosongkan_log, ulang_nomor)
    audit("Bersihkan data percobaan", f"cadangan #{idc}; dihapus: {sebelum['setoran']} setoran, {sebelum['penarikan']} penarikan, {sebelum['penjualan']} penjualan, {sebelum['pengeluaran']} pengeluaran, {len(set(hapus_akun))} akun")
    return idc, sebelum


def bagian_pembersihan():
    st.markdown('<div class="sec"><b>Pembersihan data percobaan</b></div>', unsafe_allow_html=True)
    st.caption("Gunakan sekali sebelum data asli dimasukkan. Semua setoran, penarikan, penjualan, pengeluaran, notifikasi, dan saldo awal percobaan dihapus. "
               "Akun Pengurus, jenis sampah dan harga saat ini, serta pengaturan tetap dipertahankan. Cadangan dibuat otomatis sebelum menghapus.")
    rs = ringkasan_data()
    st.markdown(grid([("Setoran", rs["setoran"]), ("Penarikan", rs["penarikan"] + rs["pengajuan"]), ("Penjualan", rs["penjualan"]), ("Pengeluaran", rs["pengeluaran"]),
                      ("Nasabah", rs["nasabah"]), ("Pengepul", rs["pengepul"]), ("Pengurus (dipertahankan)", rs["pengurus"])]), unsafe_allow_html=True)
    akun = [u for u in D["users"] if u["peran"] in ("Nasabah", "Pengepul")]
    mode = st.radio("Akun Nasabah dan Pengepul", ["Pertahankan semua", "Hapus semua Nasabah dan Pengepul", "Pilih sendiri"], key="bs_mode",
                    help="Akun yang dihapus tidak dapat masuk lagi. Akun Pengurus tidak pernah dihapus oleh alat ini.")
    if mode == "Pertahankan semua":
        hapus = []
    elif mode.startswith("Hapus semua"):
        hapus = [u["email"] for u in akun]
    else:
        dugaan = [u["email"] for u in akun if diduga_percobaan(u)]
        hapus = st.multiselect("Akun yang dihapus", [u["email"] for u in akun], default=dugaan, key="bs_akun", format_func=lambda e: f"{cari_any(e)['nama']} · {cari_any(e)['peran']} · {tampil_wa(cari_any(e).get('hp', '')) or 'tanpa WhatsApp'}" + (" (diduga akun percobaan)" if e in dugaan else ""))
    if mode != "Pertahankan semua":
        st.caption(f"{len(hapus)} akun akan dihapus." if hapus else "Tidak ada akun dipilih.")
    k1 = st.checkbox("Kosongkan juga riwayat perubahan harga", key="bs_harga")
    k2 = st.checkbox("Kosongkan riwayat aktivitas dan login percobaan (disarankan)", value=True, key="bs_log")
    k3 = st.checkbox("Mulai ulang Nomor Nasabah dari NSB-0001 (hanya berlaku bila tidak ada Nasabah yang tersisa)", value=True, key="bs_nomor")
    ketik = st.text_input("Ketik BERSIHKAN untuk mengonfirmasi", key="bs_ketik")
    if st.button("Bersihkan data percobaan", type="primary", disabled=ketik.strip() != "BERSIHKAN", icon=":material/cleaning_services:", key="bs_jalan"):
        try:
            idc, sb = bersihkan_data(hapus, k1, k2, k3)
        except Exception:
            st.error("Cadangan gagal dibuat, jadi pembersihan dibatalkan dan tidak ada data yang dihapus. Periksa koneksi database lalu coba lagi.")
            return
        for k in ("bs_ketik", "bs_mode", "bs_akun"):
            S.pop(k, None)
        S.flash = ("success", f"Data percobaan dibersihkan. Cadangan sebelumnya tersimpan sebagai #{idc}. Dashboard kini menampilkan Rp0 sampai ada transaksi asli.")
        st.rerun()


def bagian_cadangan():
    st.markdown('<div class="sec"><b>Cadangan data</b></div>', unsafe_allow_html=True)
    if ST["url"]:
        st.markdown("**Penyimpanan data:** database Postgres (Neon). Data tetap ada saat aplikasi dimulai ulang. Tetap disarankan mengunduh cadangan secara berkala.")
    else:
        st.markdown(f"**Penyimpanan data:** berkas SQLite `{DB_PATH}`. Data tetap ada saat aplikasi dimulai ulang selama berkas ini dipertahankan. "
                    "Di hosting dengan disk sementara (misalnya Streamlit Community Cloud) berkas ini bisa hilang, jadi unduh cadangan secara berkala.")
    aman = {**D, "users": [{k: v for k, v in u.items() if k != "pw"} for u in D["users"]]}
    st.download_button("Unduh cadangan data (JSON, tanpa kata sandi)", json.dumps(aman, ensure_ascii=False, indent=1).encode("utf-8"), f"cadangan_ecoledger_{hari_ini()}.json", "application/json", icon=":material/download:")
    try:
        daftar = cadangan_daftar()
    except Exception:
        daftar = []
    if daftar:
        with st.expander(f"Cadangan otomatis di database ({len(daftar)} terakhir)"):
            st.dataframe(pd.DataFrame([{"No.": i, "Waktu": wkt(w), "Jenis": l, "Ukuran": f"{(u or 0) / 1024:.0f} KB"} for i, w, l, u in daftar]), hide_index=True, width="stretch")
            st.caption("Cadangan harian disimpan 14 hari terakhir, cadangan sebelum import atau pembersihan disimpan 20 terakhir. Pemulihan dilakukan tim pembuat dengan tools/pulihkan_cadangan.py.")


def pg_atur():
    head("Pengaturan")
    flash()
    sistem = izin.boleh_sistem(CU)
    st.markdown("**EcoLedger Darling** adalah platform digital untuk membantu operasional **Bank Sampah Darling Berseri**.")
    st.caption(f"Versi aplikasi {versi.VERSI} · {'' if SAMA_RATA else 'Level akun Anda: ' + izin.level_pengurus(CU)}")
    if sistem:
        bagian_cadangan()
        st.markdown('<div class="sec"><b>Nomor WhatsApp pengurus</b></div>', unsafe_allow_html=True)
        st.caption("Dipakai tombol 'Hubungi Pengurus via WhatsApp' di akun nasabah. Tidak ada nomor bawaan.")
        wa_in = st.text_input("Nomor WhatsApp pengurus", value=D["pengaturan"].get("wa", ""), placeholder="mis. 0812xxxxxxx")
        if st.button("Simpan nomor WhatsApp pengurus", type="primary"):
            if wa_in.strip() and not norm_wa(wa_in):
                st.error("Nomor tidak valid. Gunakan format 08... atau 628... (10 sampai 15 digit).")
            else:
                D["pengaturan"]["wa"] = norm_wa(wa_in)
                audit("Ubah nomor WhatsApp pengurus", norm_wa(wa_in) or "dikosongkan")
                st.success("Nomor WhatsApp pengurus disimpan." if norm_wa(wa_in) else "Nomor WhatsApp pengurus dikosongkan.")
    st.markdown('<div class="sec"><b>Ganti PIN saya</b></div>', unsafe_allow_html=True)
    ganti_pin_form()
    if sistem:
        bagian_pembersihan()


# ---------- dashboard nasabah (semua data difilter dari akun yang login, bukan dari input pengguna) ----------
def mine(): return [d for d in D["dep"] if d["email"] == CU["email"]]
def mine_wd(): return [w for w in D["wd"] if w["email"] == CU["email"]]


def setujui(did):
    d = next((x for x in mine() if x["id"] == did and x["status"] == "Menunggu"), None)
    if d:
        d["status"] = "Disetujui"
        d["disetujui_oleh"] = CU["nama"] + " (nasabah, lewat akunnya)"
        d["disetujui_pada"] = now()
        catat(d, "Disetujui nasabah lewat akunnya")
        audit("Nasabah menyetujui setoran", f"#{d['id']} · {rp(total(d['items']))}")
    st.rerun()


def kartu_trx(d):
    with st.expander(f'#{d["id"]} · {tgl(d["tgl"])} · {rp(total(d["items"]))} · {d["metode"]} · {d["status"]}'):
        st.markdown(pill(d["status"]), unsafe_allow_html=True)
        st.dataframe(tabel_items(d["items"]), hide_index=True, width="stretch")


def n_beranda():
    head(f"Selamat datang, {CU['nama']}!", "Yuk, terus berkontribusi untuk lingkungan yang lebih bersih.")
    ok = [d for d in mine() if d["status"] == "Disetujui"]
    wait = [d for d in mine() if d["status"] == "Menunggu"]
    sd = saldo(CU["email"])
    info = f"{len(wait)} setoran menunggu persetujuan" if wait else "Tidak ada setoran yang menunggu persetujuan"
    st.markdown(f'<div class="net"><div class="nt"><span>Saldo Tabungan Saya</span></div><b>{rp(sd)}</b><small>Dapat ditarik: {rp(sd)} · {info}</small></div>', unsafe_allow_html=True)
    if wait:
        st.button("Periksa setoran sekarang", on_click=go, args=("Persetujuan Setoran",))
    status_wr(CU["email"])
    kg = sum(i["jml"] for d in ok for i in d["items"] if i["satuan"] == "kg")
    pcs = sum(i["jml"] for d in ok for i in d["items"] if i["satuan"] == "pcs")
    st.write("")
    sa = saldo_awal(CU["email"])
    st.markdown(grid([("Sampah disetorkan", f"{fmt(kg)} kg" + (f" + {fmt(pcs)} pcs" if pcs else "")), ("Transaksi disetujui", len(ok)),
                      ("Total pernah ditarik", rp(sum(w["jumlah"] for w in mine_wd())))] + ([("Saldo awal", rp(sa))] if sa else [])), unsafe_allow_html=True)
    st.subheader("Aktivitas terbaru")
    ev = [(d["tgl"], f"Setoran {d['metode']} {rp(total(d['items']))} · {d['status']}") for d in mine() if d["status"] != "Dibatalkan"]
    ev += [(w["tgl"], f"Penarikan {rp(w['jumlah'])}") for w in mine_wd()]
    for tg, tx in sorted(ev, reverse=True)[:5]:
        st.markdown(f"**{tgl(tg)}** · {tx}")
    if not ev:
        st.caption("Belum ada aktivitas. Setoran pertamamu akan muncul di sini.")


def n_setuju():
    head("Persetujuan Setoran")
    wait = [d for d in reversed(mine()) if d["status"] == "Menunggu"]
    if not wait:
        st.info("Tidak ada setoran yang perlu diperiksa.")
    for d in wait:
        with st.container(border=True, key=f"trx{d['id']}"):
            st.markdown(f'**Transaksi #{d["id"]}** · {tgl(d["tgl"])} · {d["metode"]} ' + pill(d["status"]), unsafe_allow_html=True)
            st.markdown(f'Total **{rp(total(d["items"]))}**')
            with st.expander("Lihat Rincian"):
                st.dataframe(tabel_items(d["items"]), hide_index=True, width="stretch")
            cek = st.checkbox("Saya sudah mencocokkan dengan hasil penimbangan", key=f'c{d["id"]}')
            st.caption("Ada yang salah? Hubungi pengurus untuk koreksi. Rincian tidak bisa diubah dari akunmu.")
            if st.button("Setujui Setoran", type="primary", key=f'ok{d["id"]}', disabled=not cek):
                setujui(d["id"])


def ket_nomor():
    if CU.get("nomor"):
        st.caption(f"Nomor Nasabah: {CU['nomor']}")


def n_riwayat():
    head("Riwayat Setoran")
    ket_nomor()
    t = hari_ini()
    f = st.selectbox("Periode", ["Semua", "Bulan ini", "30 hari terakhir"])
    a = {"Semua": date.min, "Bulan ini": t.replace(day=1), "30 hari terakhir": t - timedelta(days=30)}[f]
    data = [d for d in reversed(mine()) if d["tgl"] >= a.isoformat()]
    for d in data:
        kartu_trx(d)
    if not data:
        st.info("Belum ada setoran pada periode ini.")


def bagian_tarik_saldo():
    em = CU["email"]
    st.markdown('<div class="sec"><b>Ingin Menarik Saldo?</b></div>', unsafe_allow_html=True)
    sd, tsd = saldo(em), saldo_tersedia(em)
    st.markdown(grid([("Saldo tabungan", rp(sd)), ("Saldo tersedia untuk ditarik", rp(tsd))]), unsafe_allow_html=True)
    if tsd != sd:
        st.caption(f"{rp(sd - tsd)} sedang dalam pengajuan penarikan yang belum selesai.")
    pesan = S.pop("wr_msg", None)
    if pesan:
        (st.success if pesan[0] else st.error)(pesan[1])
    status_wr(em)
    nom = st.number_input("Nominal yang ingin ditarik (Rp)", min_value=0, step=1000, key="nominal_wr")
    if nom > tsd:
        st.warning(f"Nominal melebihi saldo tersedia ({rp(tsd)}).")
    a, b = st.columns(2)
    with a:
        with st.container(border=True, key="opsiA"):
            st.markdown("**Pilihan A · Ajukan lewat aplikasi**")
            st.caption("Pengajuan masuk ke pengurus. Saldo baru berkurang setelah pengurus mengonfirmasi uang sudah kamu terima.")
            st.button("Kirim pengajuan", type="primary", key="kirim_wr", on_click=ajukan_wr, disabled=nom <= 0 or nom > tsd or bool(wr_open(em)))
    with b:
        with st.container(border=True, key="opsiB"):
            st.markdown("**Pilihan B · Hubungi pengurus via WhatsApp**")
            st.caption("Membuka WhatsApp dengan pesan yang sudah terisi. Pesan WhatsApp tidak otomatis tercatat di aplikasi, pengurus yang mencatatnya.")
            wa = D["pengaturan"].get("wa", "")
            st.link_button("Hubungi Pengurus via WhatsApp", wa_link(wa, pesan_wa(CU["nama"], nom, CU.get("nomor", ""))) if wa else "https://wa.me/", disabled=not wa or nom <= 0)
            if not wa:
                st.caption("Nomor WhatsApp pengurus belum diatur.")


def n_saldo():
    head("Saldo Saya")
    ket_nomor()
    st.markdown(f'<div class="net"><div class="nt"><span>Saldo Tabungan Saya</span></div><b>{rp(saldo(CU["email"]))}</b><small>Terdiri dari saldo awal dan setoran Tabung yang sudah disetujui, dikurangi penarikan</small></div>', unsafe_allow_html=True)
    rows = [(d["tgl"], f"Setoran tabung #{d['id']}", total(d["items"])) for d in mine() if d["status"] == "Disetujui" and d["metode"] == "Tabung"]
    rows += [(w["tgl"], "Penarikan", -w["jumlah"]) for w in mine_wd()]
    rows += [(p["tgl"], "Saldo awal (saldo pembuka)", p["jumlah"]) for p in D["pembuka"] if p["email"] == CU["email"]]
    bagian_tarik_saldo()
    st.subheader("Mutasi tabungan")
    if rows:
        st.dataframe(pd.DataFrame([dict(Tanggal=tgl(t), Keterangan=k, Jumlah=("+" if v > 0 else "−") + rp(abs(v))) for t, k, v in sorted(rows, reverse=True)]), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada mutasi.")


def n_tarik():
    head("Riwayat Penarikan")
    ket_nomor()
    wd, rq = mine_wd(), [r for r in D["wr"] if r["email"] == CU["email"]]
    st.markdown(grid([("Total pernah ditarik", rp(sum(w["jumlah"] for w in wd))), ("Jumlah penarikan", len(wd)), ("Pengajuan berjalan", len(wr_open(CU["email"])))]), unsafe_allow_html=True)
    status_wr(CU["email"])
    st.markdown('<div class="sec"><b>Pengajuan penarikan</b></div>', unsafe_allow_html=True)
    if rq:
        st.dataframe(tabel_wr(rq, nasabah=False), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada pengajuan. Ajukan dari menu Saldo Saya.")
    st.markdown('<div class="sec"><b>Penarikan yang sudah dibayarkan</b></div>', unsafe_allow_html=True)
    if wd:
        st.dataframe(pd.DataFrame([dict(Tanggal=tgl(w["tgl"]), Jumlah=rp(w["jumlah"]), Diproses=w["oleh"]) for w in reversed(wd)]), hide_index=True, width="stretch")
    else:
        st.info("Belum ada penarikan.")


def profil():
    head("Profil Saya")
    st.markdown(grid([("Nama", CU["nama"])] + ([("Nomor Nasabah", CU.get("nomor") or "-")] if CU["peran"] == "Nasabah" else []) + kartu_wa_profil() + ([("Email", akun.surel_tampil(CU))] if akun.surel_tampil(CU) else []) + [("Peran", CU["peran"])]), unsafe_allow_html=True)
    st.caption("Data profil dikelola pengurus. Hubungi pengurus untuk mengubah nama. Nama dan nomor WhatsApp dipakai untuk masuk.")
    bagian_wa_profil()  # penambahan: lihat dan ubah Nomor WhatsApp sendiri (Nasabah dan Pengepul)
    st.subheader("Ganti PIN")
    ganti_pin_form()


# ---------- dashboard pengepul (tidak pernah memuat harga beli, saldo, kas, laba, atau pengeluaran) ----------
NOTE = "Stok merupakan perkiraan berdasarkan pencatatan internal. Berat akhir mengikuti hasil penimbangan saat pengangkutan."


def daftar_stok(stk):
    if not stk:
        st.info("Belum ada sampah terkumpul. Stok kembali nol setelah pengangkutan.")
        return
    mx = max(stk.values())
    st.markdown('<div class="grid">' + "".join(f'<div class="card"><small>{j} · <span class="pill p-o">Tersedia</span></small><b>{fmt(v)} {tipe(j)["satuan"]}</b><div class="bar"><i style="width:{max(6, v / mx * 100):.0f}%"></i></div></div>' for j, v in stk.items()) + "</div>", unsafe_allow_html=True)


def p_beranda():
    head(f"Selamat datang, {CU['nama']}!", "Berikut ringkasan stok sampah yang tersedia.")
    stk = stok()
    kg = sum(v for j, v in stk.items() if tipe(j)["satuan"] == "kg")
    pcs = sum(v for j, v in stk.items() if tipe(j)["satuan"] == "pcs")
    upd = max([d["tgl"] for d in ok_dep() if not d["sold"]], default=None)
    st.markdown(grid([("Jenis sampah tersedia", len(stk)), ("Perkiraan berat", f"{fmt(kg)} kg"), ("Perkiraan barang", f"{fmt(pcs)} pcs"), ("Stok diperbarui", tgl(upd) if upd else "-")]), unsafe_allow_html=True)
    st.subheader("Stok per jenis")
    daftar_stok(stk)
    st.caption(NOTE)


def p_stok():
    head("Perkiraan Stok")
    stk = stok()
    daftar_stok(stk)
    if stk:
        st.dataframe(pd.DataFrame([dict(Jenis=j, Satuan=tipe(j)["satuan"], Perkiraan=fmt(v)) for j, v in stk.items()]), hide_index=True, width="stretch")
    st.caption(NOTE)


def p_riwayat():
    head("Riwayat Penjualan")
    mine_s = [x for x in reversed(D["sales"]) if x["email"] == CU["email"]]
    for x in mine_s:
        with st.expander(f'#{x["id"]} · {tgl(x["tgl"])} · {rp(total(x["items"]))} · {x["status"]}'):
            st.dataframe(pd.DataFrame([dict(Jenis=i["jenis"], Satuan=i["satuan"], Berat=fmt(i["jml"]), Harga=rp(i["harga"]), Jumlah=rp(i["jml"] * i["harga"])) for i in x["items"]]), hide_index=True, width="stretch")
            st.markdown(f"Total penjualan **{rp(total(x['items']))}**")
    if not mine_s:
        st.info("Belum ada laporan penjualan untukmu.")


# ---------- login dan router ----------
def logo(side=False):
    if os.path.exists(LOGO):
        st.image(LOGO, width=150 if side else 200)
    else:
        st.markdown('<div class="brand">EcoLedger Darling<span>Sistem Informasi Bank Sampah</span></div>', unsafe_allow_html=True)


PESAN_GAGAL = "Nama, nomor WhatsApp, atau PIN tidak sesuai."  # selalu sama: tidak membocorkan bagian mana yang salah
PESAN_BLOKIR = "Terlalu banyak percobaan masuk. Coba lagi dalam beberapa menit."
BATAS_ID, JEDA_ID = 5, 300     # per kombinasi jenis akun + nama + nomor
BATAS_WA, JEDA_WA = 15, 600    # per nomor WhatsApp (menahan penebakan nama berganti-ganti)


def _percobaan(kunci):
    """Jumlah gagal yang masih berlaku untuk kunci ini; hitungan kedaluwarsa dibuang."""
    n, sampai = ST["gagal"].get(kunci, (0, 0.0))
    if n and time.time() >= sampai:
        ST["gagal"].pop(kunci, None)
        return 0
    return n


def _catat_gagal(kunci, jeda):
    ST["gagal"][kunci] = (_percobaan(kunci) + 1, time.time() + jeda)


def _label_akun(u, hp): return f"{u['nama']} · {akun.topeng_wa(hp)}"


def coba_login(nama, wa, pin, peran):
    """Masuk dengan Nama lengkap + Nomor WhatsApp + PIN untuk jenis akun `peran`. -> (akun atau None, pesan).
    Ketiganya harus cocok dengan SATU akun berjenis `peran`. Nama dibandingkan tanpa membedakan huruf besar/kecil dan spasi berlebih."""
    nama_r, wa_n = akun.rapikan_nama(nama), akun.norm_wa(wa)
    if not nama_r or not (wa or "").strip() or not pin:
        return None, "Isi Nama Lengkap, Nomor WhatsApp, dan PIN."
    if not wa_n or not (len(pin) == akun.PANJANG_PIN and pin.isascii() and pin.isdigit()):
        return None, PESAN_GAGAL  # bentuk isian jelas tidak mungkin cocok; tidak dihitung sebagai percobaan terhadap akun tertentu
    k_id, k_wa = akun.kunci_percobaan(peran, nama_r, wa_n), akun.kunci_percobaan_wa(wa_n)
    tamu = f"(belum dikenali) {akun.topeng_wa(wa_n)}"
    if _percobaan(k_id) >= BATAS_ID or _percobaan(k_wa) >= BATAS_WA:
        catat_login(tamu, peran, "Diblokir sementara")
        return None, PESAN_BLOKIR
    cocok = akun.cocok(D["users"], peran, nama_r, wa_n)
    u, diperiksa = None, False
    for c in cocok:
        if c.get("aktif") and c.get("pin"):
            diperiksa = True
            if akun.cek_pin(pin, c["pin"]):
                u = c
                break
    if not diperiksa:
        akun.cek_pin_palsu(pin)  # waktu respons sama baik akun ada maupun tidak
    if u:
        ST["gagal"].pop(k_id, None)
        u["terakhir_masuk"] = now()
        catat_login(_label_akun(u, wa_n), u["peran"], "Berhasil")
        return u, ""
    _catat_gagal(k_id, JEDA_ID)
    _catat_gagal(k_wa, JEDA_WA)
    if not cocok:
        alasan = "nama atau nomor tidak terdaftar untuk jenis akun ini"
    elif not any(c.get("aktif") for c in cocok):
        alasan = "akun nonaktif"
    elif not any(c.get("pin") for c in cocok):
        alasan = "akun belum memiliki PIN"
    else:
        alasan = "PIN salah"
    catat_login(_label_akun(cocok[0], wa_n) if cocok else tamu, peran, "Gagal", alasan)  # alasan hanya untuk riwayat internal, tidak ditampilkan ke pengguna
    return None, PESAN_GAGAL


def ada_pengurus_siap():
    """True bila sudah ada akun Pengurus aktif yang punya Nomor WhatsApp sah dan PIN."""
    return any(u.get("peran") == "Pengurus" and akun.siap_login(u) for u in D["users"])


def setup_awal():
    """Membuat akun Pengurus Utama pertama (Nama + WhatsApp + PIN). Dengan data lama yang belum punya Pengurus ber-PIN, kode setup WAJIB."""
    kode = _rahasia("setup_kode") or _rahasia("SETUP_KODE")
    if D["users"] and not kode:
        st.warning("Belum ada akun Pengurus yang memiliki Nama, Nomor WhatsApp, dan PIN, sementara data lama masih ada. "
                   "Tim pembuat perlu mengisi `setup_kode` pada Secrets lalu memuat ulang, atau menjalankan `python tools/atur_pengurus_utama.py` (lihat README).")
        return
    st.info("Belum ada akun Pengurus yang bisa masuk. Buat akun Pengurus Utama untuk memulai.")
    with st.form("setup"):
        n, hp = st.text_input("Nama lengkap", max_chars=100), st.text_input("Nomor WhatsApp", placeholder="mis. 0812xxxxxxxx", max_chars=20)
        p1, p2 = st.text_input("PIN (6 angka)", type="password", max_chars=6), st.text_input("Ulangi PIN", type="password", max_chars=6)
        k = st.text_input("Kode pengaturan awal", type="password") if kode else ""
        kirim = st.form_submit_button("Buat akun Pengurus", type="primary")
    if not kirim:
        return
    if _percobaan("setup") >= 5:
        st.error(PESAN_BLOKIR)
        return
    nama_r = akun.rapikan_nama(n)
    wa_n, wa_salah = akun.validasi_wa(hp)
    ok_pin, pin_salah = akun.validasi_pin(p1)
    if kode and not hmac.compare_digest(hashlib.sha256((k or "").encode()).digest(), hashlib.sha256(kode.encode()).digest()):
        _catat_gagal("setup", 300)
        st.error("Kode pengaturan awal salah.")
    elif not nama_r:
        st.error("Nama lengkap wajib diisi.")
    elif wa_salah:
        st.error(wa_salah)
    elif not ok_pin:
        st.error(pin_salah)
    elif p1 != p2:
        st.error("Kedua isian PIN harus sama.")
    elif akun.identitas_ganda(D["users"], "Pengurus", nama_r, wa_n):
        st.error("Pengurus dengan nama dan nomor WhatsApp ini sudah terdaftar. Minta Pengurus Utama mengatur ulang PIN-nya.")
    else:
        em = akun.kunci_baru("Pengurus", {u["email"] for u in D["users"]})
        u = dict(email=em, nama=nama_r, peran="Pengurus", level=izin.UTAMA, aktif=True, pin=akun.hash_pin(p1), wajib_ganti=False, hp=wa_n, terakhir_masuk=now())
        D["users"].append(u)
        catat_login(_label_akun(u, wa_n), "Pengurus", "Berhasil", "akun Pengurus Utama pertama dibuat")
        S.uid, S.page = em, "Beranda"
        st.rerun()


PERAN_LOGIN = {"Pengurus": ("admin_panel_settings", "Pengurus Bank Sampah", "Masuk untuk mengelola operasional dan transaksi bank sampah."),
               "Nasabah": ("person", "Nasabah", "Masuk untuk melihat saldo, riwayat setoran, dan tabungan."),
               "Pengepul": ("local_shipping", "Pengepul", "Masuk untuk melihat stok dan riwayat penjualan sampah.")}


def pilih_peran(p): S.login_role = p


@lru_cache(maxsize=1)
def _logo_login():
    return base64.b64encode(open(LOGO, "rb").read()).decode() if os.path.exists(LOGO) else ""


def login_brand():
    img = f'<img src="data:image/png;base64,{_logo_login()}" alt="Logo EcoLedger Darling">' if _logo_login() else ""
    st.markdown(f'<div class="lg">{img}<b>EcoLedger Darling</b><span>Sistem Informasi Bank Sampah</span><em>Kelola Sampah, Catat Nilai, Ciptakan Dampak.</em><i>Platform digital yang digunakan oleh Bank Sampah Darling Berseri</i></div>', unsafe_allow_html=True)


def login_page():
    _, c, _ = st.columns([1, 1.7, 1])
    with c:
        with st.container(border=True, key="loginbox"):
            login_brand()
            if not ada_pengurus_siap():
                setup_awal()
                return
            st.markdown('<div class="lgt">Pilih jenis akun</div>', unsafe_allow_html=True)
            sel = S.get("login_role")
            for col, (p, (ik, _, _)) in zip(st.columns(3), PERAN_LOGIN.items()):
                col.button(p, key=f"role_{p}", icon=f":material/{ik}:", type="primary" if sel == p else "secondary", width="stretch", on_click=pilih_peran, args=(p,))
            if sel not in PERAN_LOGIN:
                st.caption("Pilih salah satu jenis akun di atas untuk melanjutkan.")
                return
            ik, nama, ket = PERAN_LOGIN[sel]
            with st.container(border=True, key="rolebox"):
                st.markdown(f":material/{ik}: **{nama}**")
                st.caption(ket)
            with st.form("login"):
                nama_in = st.text_input("Nama Lengkap", placeholder="Nama sesuai yang didaftarkan pengurus", max_chars=100, help="Huruf besar atau kecil tidak berpengaruh.")
                wa_in = st.text_input("Nomor WhatsApp", placeholder="mis. 0812xxxxxxxx", max_chars=20)
                pin_in = st.text_input("PIN", type="password", placeholder="6 angka", max_chars=6)
                kirim = st.form_submit_button("Masuk", type="primary")
            if kirim:
                u, pesan = coba_login(nama_in, wa_in, pin_in, sel)
                if u:
                    S.uid, S.page = u["email"], "Beranda"
                    st.rerun()
                st.error(pesan)
            st.caption("Lupa PIN? Hubungi pengurus untuk mengatur ulang PIN.")


# ======================================================================
# Panduan Penggunaan (isi ada di panduan.py).
# Mode Demo / Akun Demo sudah dihapus pada versi 2.1: semua orang masuk dengan akun sendiri.
# ======================================================================
import panduan as pnd

DESC["Panduan Penggunaan"] = "Tutorial lengkap setiap menu, disusun sesuai fitur yang tersedia di aplikasi."


# ---------- panduan ----------
@st.dialog("Panduan Halaman Ini", width="large")
def dialog_panduan(peran, halaman):
    g = pnd.PANDUAN.get(peran, {}).get(halaman)
    st.markdown(f"#### {pnd.JUDUL.get((peran, halaman), halaman)}")
    if g:
        pnd.sajikan(st, g)
    else:
        st.info("Panduan untuk halaman ini belum tersedia. Buka menu Panduan Penggunaan.")


def bar_atas():
    """Di atas setiap halaman: ikon tanda tanya kecil untuk Panduan Halaman Ini, dan pemantau notifikasi.
    Notifikasi dibuka lewat menu di sidebar (lonceng + angka)."""
    peran, hal = CU["peran"], S.page
    with st.container(key="barx_bantu"):
        buka = st.button(" ", icon=":material/help:", key="pnd_hal", type="tertiary", help="Panduan halaman ini")
    pantau_notif()
    if buka:
        dialog_panduan(peran, hal)


def jalan_pintas_panduan():
    """Pintasan ke Panduan Penggunaan di halaman akun (Profil Saya untuk Nasabah/Pengepul, Pengaturan untuk Pengurus)."""
    if S.page in ("Profil Saya", "Pengaturan"):
        st.markdown('<div class="sec"><b>Bantuan</b></div>', unsafe_allow_html=True)
        st.button("Buka Panduan Penggunaan", icon=":material/menu_book:", key="pnd_pintas", on_click=go, args=("Panduan Penggunaan",))


def pg_panduan():
    head("Panduan Penggunaan")
    peran = CU["peran"]
    semua = ["Pengurus", "Nasabah", "Pengepul"]
    if peran == "Pengurus":
        tab = ["Mulai Cepat"] + [f"Panduan {r}" for r in semua]
    else:
        tab = ["Mulai Cepat", f"Panduan {peran}"]
    for nama, kontainer in zip(tab, st.tabs(tab)):
        with kontainer:
            if nama == "Mulai Cepat":
                pnd.sajikan_langkah(st, pnd.MULAI_CEPAT)
            else:
                r = nama.split(" ", 1)[1]
                st.caption(f"Pilih halaman di bawah ini untuk membaca tutorial lengkapnya. Panduan untuk tampilan {r}.")
                for hal, g in pnd.PANDUAN[r].items():
                    if hal != "Panduan Penggunaan" and not (r == "Pengurus" and CU["peran"] == "Pengurus" and not izin.boleh_halaman(CU, hal)):
                        with st.expander(pnd.JUDUL.get((r, hal), hal)):
                            pnd.sajikan(st, g)


# ======================================================================
# PENAMBAHAN: Sistem Notifikasi Aktivitas
# Cara kerja: pengamat (amati_aktivitas) membandingkan keadaan data sekarang dengan keadaan
# yang tersimpan sebelumnya (D["notif_state"]), lalu membuat notifikasi dari selisihnya.
# Karena hanya melihat hasil akhir yang sudah tersimpan di data, notifikasi tidak pernah dibuat
# untuk proses yang gagal, dan satu kejadian tidak bisa menghasilkan notifikasi dua kali.
# Penyimpanan: D["notif"] (daftar), D["notif_state"], D["notif_seq"] di snapshot yang sama dengan
# data lain (Postgres/SQLite). Hanya menambah kunci baru, struktur lama tidak berubah.
# ======================================================================
NTF_MAKS_PER_AKUN = 300
NTF_JENIS = {"tindakan": ("Perlu tindakan", "p-w"), "info": ("Informasi", "p-x"), "selesai": ("Selesai", "p-o")}

# (gaya Notifikasi kini bagian dari tema.py)
DESC["Notifikasi"] = "Pemberitahuan aktivitas yang berkaitan dengan akunmu. Notifikasi terbaru ada di atas."


# ---------- keadaan data yang diamati ----------
def _saldo_semua():
    """Saldo semua nasabah dalam satu putaran data. Rumusnya sama dengan saldo(): setoran Tabung disetujui dikurangi penarikan."""
    s = {u["email"]: 0 for u in D["users"] if u["peran"] == "Nasabah"}
    for p in D["pembuka"]:
        if p["email"] in s:
            s[p["email"]] += p["jumlah"]
    for d in ok_dep():
        if d["metode"] == "Tabung" and d["email"] in s:
            s[d["email"]] += total(d["items"])
    for w in D["wd"]:
        if w["email"] in s:
            s[w["email"]] -= w["jumlah"]
    return {e: round(v, 2) for e, v in s.items()}


def _keadaan():
    return dict(dep={str(d["id"]): f'{d["status"]}|{d.get("ver", 1)}' for d in D["dep"]},
                wr={str(r["id"]): f'{r["status"]}|{r["jadwal"]}' for r in D["wr"]},
                sale={str(s["id"]): s["status"] for s in D["sales"]},
                wd=[str(w["id"]) for w in D["wd"]],
                saldo=_saldo_semua(),
                stok={j: round(v, 4) for j, v in stok().items()})


def _penerima(peran): return [u["email"] for u in D["users"] if u["peran"] == peran and u["aktif"]]


def _daftar_stok(dic):
    bagian = [f'{j} {"+" if v > 0 else "-"}{fmt(abs(v))} {tipe(j)["satuan"]}' for j, v in dic.items()]
    return ", ".join(bagian[:4]) + (f" dan {len(bagian) - 4} jenis lain" if len(bagian) > 4 else "")


def _hasilkan(lama, baru):
    ada = {(n["to"], n["kunci"]) for n in D["notif"]}
    dep = {str(d["id"]): d for d in D["dep"]}
    wrs = {str(r["id"]): r for r in D["wr"]}
    sls = {str(s["id"]): s for s in D["sales"]}
    wds = {str(w["id"]): w for w in D["wd"]}
    pengurus, pengepul = _penerima("Pengurus"), _penerima("Pengepul")
    pengurus_ops = [e for e in pengurus if izin.boleh_halaman(cari(e), "Kelola Setoran")]  # setoran: Utama dan Operasional
    pengurus_keu = [e for e in pengurus if izin.boleh_keuangan(cari(e))]  # penarikan dan penjualan: Utama dan Keuangan
    dapat_penjualan = set()

    def tambah(to, jenis, ikon, judul, isi, tujuan, kunci):
        if not to or not cari(to) or (to, kunci) in ada:
            return
        ada.add((to, kunci))
        D["notif_seq"] += 1
        D["notif"].append(dict(id=D["notif_seq"], to=to, jenis=jenis, ikon=ikon, judul=judul, isi=isi, tujuan=tujuan, waktu=now(), baca=False, kunci=kunci))

    # --- setoran ---
    for did, s in baru["dep"].items():
        if lama["dep"].get(did) == s:
            continue
        d, (status, ver) = dep[did], s.split("|")
        ls, lv = lama["dep"][did].split("|") if did in lama["dep"] else (None, None)
        nilai, kunci = rp(total(d["items"])), f"dep:{did}:{s}"
        if ls is None and status == "Menunggu":
            tambah(d["email"], "tindakan", "task_alt", "Setoran baru perlu diperiksa", f"Pengurus mencatat setoran #{did} senilai {nilai} ({d['metode']}). Periksa rinciannya dan setujui jika sudah sesuai timbangan.", "Persetujuan Setoran", kunci)
        elif ls is None and status == "Disetujui":
            tambah(d["email"], "selesai", "receipt_long", "Setoran dicatat dan disetujui", f"Setoran #{did} senilai {nilai} ({d['metode']}) sudah dicatat dan disetujui di lokasi.", "Riwayat Setoran", kunci)
        elif status == "Disetujui" and ls == "Menunggu":
            for e in pengurus_ops:
                tambah(e, "selesai", "task_alt", "Setoran disetujui nasabah", f"{nm_no(d['email'], d['nama'])} menyetujui setoran #{did} senilai {nilai} ({d['metode']}).", "Kelola Setoran", kunci)
        elif status == "Menunggu" and ls is not None and (ls != "Menunggu" or lv != ver):
            tambah(d["email"], "tindakan", "edit_note", "Setoran diubah, periksa ulang", f"Setoran #{did} diubah Pengurus (kini {nilai}). Mohon periksa dan setujui ulang.", "Persetujuan Setoran", kunci)
        elif status == "Dibatalkan" and ls is not None:
            tambah(d["email"], "info", "cancel", "Setoran dibatalkan", f"Setoran #{did} dibatalkan oleh Pengurus dan tidak lagi dihitung.", "Riwayat Setoran", kunci)

    # --- pengajuan penarikan saldo ---
    for wid, s in baru["wr"].items():
        if lama["wr"].get(wid) == s:
            continue
        r, (status, jadwal) = wrs[wid], s.split("|", 1)
        nilai, kunci = rp(r["jumlah"]), f"wr:{wid}:{s}"
        if wid not in lama["wr"]:
            for e in pengurus_keu:
                tambah(e, "tindakan", "payments", "Pengajuan penarikan saldo", f"{nm_no(r['email'], r['nama'])} mengajukan penarikan {nilai}. Saldo nasabah saat ini {rp(saldo(r['email']))}.", "Penarikan Saldo", kunci)
            tambah(r["email"], "info", "payments", "Pengajuan penarikan terkirim", f"Pengajuan penarikan {nilai} menunggu konfirmasi Pengurus. Saldo belum berkurang.", "Riwayat Penarikan", kunci)
        elif status == "Disetujui":
            tambah(r["email"], "info", "payments", "Pengajuan penarikan disetujui", f"Pengajuan {nilai} disetujui. Pengurus akan menentukan jadwal pengambilan.", "Riwayat Penarikan", kunci)
        elif status == "Menunggu Pengambilan":
            tambah(r["email"], "tindakan", "event", "Silakan ambil saldo Anda", f"Penarikan {nilai} siap diambil. Jadwal: {jadwal or '-'}.", "Riwayat Penarikan", kunci)
        elif status == "Selesai":
            tambah(r["email"], "selesai", "task_alt", "Penarikan selesai", f"Penarikan {nilai} sudah dibayarkan dan dicatat.", "Riwayat Penarikan", kunci)
        elif status == "Ditolak":
            tambah(r["email"], "info", "cancel", "Pengajuan penarikan ditolak", f"Pengajuan {nilai} ditolak. Alasan: {r.get('alasan') or '-'}.", "Riwayat Penarikan", kunci)

    # --- penarikan yang dicatat langsung oleh Pengurus (tanpa pengajuan) ---
    for wid in baru["wd"]:
        if wid not in lama["wd"] and not wds[wid].get("wr"):
            w = wds[wid]
            tambah(w["email"], "selesai", "payments", "Penarikan dicatat", f"Pengurus mencatat penarikan langsung {rp(w['jumlah'])}.", "Riwayat Penarikan", f"wd:{wid}")

    # --- penjualan ke pengepul ---
    for sid, s in baru["sale"].items():
        if lama["sale"].get(sid) == s:
            continue
        x, kunci = sls[sid], f"sale:{sid}:{s}"
        nilai = rp(total(x["items"]))
        if sid not in lama["sale"] and s == "Aktif":
            tambah(x["email"], "selesai", "local_shipping", "Penjualan tercatat", f"Penjualan #{sid} tanggal {tgl(x['tgl'])} dicatat atas nama Anda, total {nilai}.", "Riwayat Penjualan", kunci)
            dapat_penjualan.add(x["email"])
            for e in pengurus_keu:
                tambah(e, "selesai", "local_shipping", "Penjualan ke pengepul tercatat", f"Penjualan #{sid} kepada {x['pengepul']} senilai {nilai} berhasil dicatat.", "Penjualan Pengepul", kunci)
        elif s == "Dibatalkan" and sid in lama["sale"]:
            tambah(x["email"], "info", "cancel", "Penjualan dibatalkan", f"Penjualan #{sid} dibatalkan oleh Pengurus.", "Riwayat Penjualan", kunci)
            dapat_penjualan.add(x["email"])
            for e in pengurus_keu:
                tambah(e, "info", "cancel", "Penjualan dibatalkan", f"Penjualan #{sid} kepada {x['pengepul']} dibatalkan dan stok dikembalikan.", "Penjualan Pengepul", kunci)

    # --- saldo nasabah berubah (dari sebab apa pun: setoran, edit, pembatalan, penarikan) ---
    for email, v in baru["saldo"].items():
        o = lama["saldo"].get(email, 0)
        if abs(v - o) >= 0.005:
            arah = "bertambah" if v > o else "berkurang"
            tambah(email, "info", "account_balance_wallet", "Saldo diperbarui", f"Saldo Anda {arah} {rp(abs(v - o))}. Saldo sekarang {rp(v)}.", "Saldo Saya", f"saldo:{email}:{D['notif_seq'] + 1}")

    # --- stok berubah (untuk pengepul; tanpa harga) ---
    delta = {j: round(baru["stok"].get(j, 0) - lama["stok"].get(j, 0), 4) for j in set(baru["stok"]) | set(lama["stok"])}
    delta = {j: v for j, v in sorted(delta.items()) if abs(v) >= 0.0001}
    if delta:
        kosong = not baru["stok"]
        isi = "Stok kembali nol setelah pengangkutan." if kosong and all(v < 0 for v in delta.values()) else "Perubahan stok: " + _daftar_stok(delta) + "."
        for e in pengepul:
            if e not in dapat_penjualan:
                tambah(e, "info", "inventory_2", "Stok sampah berubah", isi, "Perkiraan Stok", f"stok:{e}:{D['notif_seq'] + 1}")

    if len(D["notif"]) > NTF_MAKS_PER_AKUN:  # batasi riwayat per akun agar data tidak membengkak
        hitung, simpan = {}, []
        for n in reversed(D["notif"]):
            hitung[n["to"]] = hitung.get(n["to"], 0) + 1
            if hitung[n["to"]] <= NTF_MAKS_PER_AKUN:
                simpan.append(n)
        D["notif"] = simpan[::-1]


def amati_aktivitas():
    """Dipanggil di awal dan akhir setiap proses skrip. Pertama kali (belum ada catatan sebelumnya) hanya mencatat
    keadaan awal tanpa membuat notifikasi, supaya data lama tidak dibanjiri notifikasi."""
    with ST["lock"]:
        D.setdefault("notif", [])
        D.setdefault("notif_seq", 0)
        baru, lama = _keadaan(), D.get("notif_state")
        if lama is None:
            D["notif_state"] = baru
        elif lama != baru:
            _hasilkan(lama, baru)
            D["notif_state"] = baru


# ---------- akses notifikasi: selalu difilter dari akun yang sedang masuk ----------
def notif_saya(email): return sorted((n for n in D.get("notif", []) if n["to"] == email), key=lambda n: n["id"], reverse=True)
def jumlah_belum_baca(email): return sum(1 for n in D.get("notif", []) if n["to"] == email and not n["baca"])


def tandai_baca(i):
    for n in D.get("notif", []):
        if n["id"] == i and n["to"] == S.get("uid"):
            n["baca"] = True


def tandai_semua():
    for n in D.get("notif", []):
        if n["to"] == S.get("uid"):
            n["baca"] = True


def buka_notif(i, tujuan):
    tandai_baca(i)
    S["goto"] = tujuan


def badge_notif(k):
    return f"  :orange[**({NOTIF_BELUM})**]" if k == "Notifikasi" and NOTIF_BELUM else ""  # badge angka di samping tulisan Notifikasi


def siapkan_notifikasi():
    """Awal proses skrip: amati perubahan, hitung badge, dan beri toast sekali untuk notifikasi yang baru masuk."""
    amati_aktivitas()
    em = CU["email"]
    mine_ = notif_saya(em)
    mx = mine_[0]["id"] if mine_ else 0
    jml = jumlah_belum_baca(em)
    tanda = S.get("notif_terlihat")
    if tanda and tanda[0] == em and mx > tanda[1]:
        baru = [n for n in mine_ if n["id"] > tanda[1] and not n["baca"]]
        if baru:
            st.toast(baru[0]["judul"] if len(baru) == 1 else f"{len(baru)} notifikasi baru", icon=":material/notifications:")
    S["notif_terlihat"] = (em, mx)
    S["notif_n_tampil"] = jml
    return jml


@st.fragment(run_every="15s")
def pantau_notif():
    """Memeriksa tiap 15 detik apakah jumlah notifikasi belum dibaca berubah (mis. dari aktivitas pengguna lain); jika ya, muat ulang agar badge ikut berubah."""
    if jumlah_belum_baca(S.get("uid")) != S.get("notif_n_tampil"):
        st.rerun()


def pg_notifikasi():
    head("Notifikasi")
    em = CU["email"]
    semua = notif_saya(em)
    belum = [n for n in semua if not n["baca"]]
    a, b = st.columns([3, 2])
    mode = a.radio("Tampilkan", ["Belum dibaca", "Semua riwayat"], horizontal=True, key="ntf_filter")
    b.button("Tandai Semua Dibaca", icon=":material/done_all:", key="ntf_semua", on_click=tandai_semua, disabled=not belum, width="stretch")
    st.caption(f"{len(belum)} belum dibaca dari {len(semua)} notifikasi.")
    data = belum if mode == "Belum dibaca" else semua
    if not data:
        pesan = ("Tidak ada notifikasi baru. Semua sudah dibaca." if semua else "Belum ada notifikasi. Pemberitahuan tentang aktivitas akunmu akan muncul di sini.")
        st.markdown(f'<div class="es">{ico("check")}<b>Semua beres</b><p>{pesan}</p></div>', unsafe_allow_html=True)
        return
    batas = S.get("ntf_batas", 20)
    for n in data[:batas]:
        label, kelas = NTF_JENIS.get(n["jenis"], NTF_JENIS["info"])
        with st.container(border=True, key=f"{'ntfr' if n['baca'] else 'ntfu'}{n['id']}"):
            baru_ = "" if n["baca"] else ' <span class="pill p-o">Baru</span>'
            ikon = re.sub(r"[^a-z_]", "", n.get("ikon") or "notifications")
            st.markdown(f':material/{ikon}: **{n["judul"]}** <span class="pill {kelas}">{label}</span>{baru_}', unsafe_allow_html=True)
            st.markdown(html.escape(n["isi"]).replace("$", "\\$"))
            st.caption(f'{wkt(n["waktu"])} · {"Sudah dibaca" if n["baca"] else "Belum dibaca"}')
            c = st.columns([2, 2, 3])
            if n["tujuan"] in PAGES.get(CU["peran"], {}):
                c[0].button("Buka halaman", icon=":material/open_in_new:", key=f"nb{n['id']}", type="primary", on_click=buka_notif, args=(n["id"], n["tujuan"]), width="stretch")
            if not n["baca"]:
                c[1].button("Tandai dibaca", icon=":material/check:", key=f"nr{n['id']}", on_click=tandai_baca, args=(n["id"],), width="stretch")
    if len(data) > batas:
        st.button(f"Tampilkan lebih banyak ({len(data) - batas} lagi)", key="ntf_lagi", on_click=lambda: S.__setitem__("ntf_batas", S.get("ntf_batas", 20) + 20))


# ======================================================================
# PENAMBAHAN: Nomor WhatsApp pada Profil Saya, Halaman Intro (Landing Page), dan Halaman Pilihan Jenis Akun
# Semua kode di bagian ini baru. Kode lama hanya disentuh pada titik sambung berikut:
#  - profil(): kartu Nomor WhatsApp + bagian edit (kartu_wa_profil, bagian_wa_profil)
#  - kartu_wr(): nomor WhatsApp nasabah dibaca dari profil terbaru dan divalidasi sebelum dipakai
#  - pintu masuk aplikasi di bawah: halaman_awal() tampil lebih dulu, lalu login_page() (Nama + WhatsApp + PIN)
# Nomor WhatsApp disimpan di kolom lama u["hp"] (satu-satunya sumber nomor), jadi semua fitur yang
# memakai nomor itu otomatis mendapat nomor terbaru tanpa salinan data.
# ======================================================================
PERAN_WA = ("Nasabah", "Pengepul")  # hanya peran ini yang mengubah nomornya sendiri lewat Profil Saya
validasi_wa = akun.validasi_wa
tampil_wa = akun.tampil_wa


def simpan_wa_saya(email, teks):
    """Ubah nomor WhatsApp milik akun `email` saja (diambil dari sesi login, bukan dari isian pengguna).
    -> (jenis, pesan) dengan jenis success / error / info. Nomor ditulis ke database sebelum dinyatakan berhasil."""
    me = cari(email)
    if not me or me.get("peran") not in PERAN_WA:
        return "error", "Akses ditolak. Nomor WhatsApp hanya dapat diubah oleh Nasabah atau Pengepul pemilik akun."
    baru, salah = validasi_wa(teks)
    if salah:
        return "error", salah
    lama = me.get("hp", "")
    if akun.identitas_ganda(D["users"], me["peran"], me["nama"], baru, kecuali=me["email"]):
        return "error", "Nomor itu sudah dipakai akun lain dengan nama yang sama. Hubungi pengurus."
    if baru == norm_wa(lama):
        return "info", "Nomor WhatsApp tidak berubah karena sama dengan nomor yang sudah tersimpan."
    me["hp"] = baru
    try:
        simpan_jika_berubah(ketat=True)  # langsung ke database sebelum dinyatakan berhasil
    except Exception:
        me["hp"] = lama
        return "error", "Nomor WhatsApp gagal disimpan ke database, jadi belum diubah. Periksa koneksi lalu coba lagi."
    return "success", f"Nomor WhatsApp berhasil diperbarui menjadi {tampil_wa(baru)}."


def _wa_mulai():
    me = cari(S.get("uid"))
    if me and me.get("peran") in PERAN_WA:
        S["wa_edit"], S["wa_input"] = True, tampil_wa(me.get("hp", ""))
        S.pop("wa_pesan", None)


def _wa_batal():
    S["wa_edit"] = False
    S.pop("wa_pesan", None)


def _wa_simpan():
    jenis, pesan = simpan_wa_saya(S.get("uid"), S.get("wa_input", ""))
    S["wa_pesan"] = (jenis, pesan)
    if jenis != "error":  # gagal: formulir tetap terbuka supaya isian tidak hilang
        S["wa_edit"] = False


def kartu_wa_profil():
    """Kartu 'Nomor WhatsApp' untuk grid profil (kosong untuk Pengurus, yang tidak memakai halaman ini)."""
    if CU.get("peran") not in PERAN_WA:
        return []
    raw = CU.get("hp", "")
    return [("Nomor WhatsApp", tampil_wa(raw) or ("Tidak valid" if raw else "Belum diisi"))]


def bagian_wa_profil():
    me = cari(S.get("uid"))
    if not me or me.get("peran") not in PERAN_WA:
        return
    st.markdown('<style>[class*="st-key-wa_form"]{max-width:26rem}</style>', unsafe_allow_html=True)
    st.markdown('<div class="sec"><b>Nomor WhatsApp</b></div>', unsafe_allow_html=True)
    pesan = S.pop("wa_pesan", None)
    if pesan:
        {"success": st.success, "error": st.error}.get(pesan[0], st.info)(pesan[1])
    ada = bool(norm_wa(me.get("hp", "")))
    if me["peran"] == "Nasabah":
        st.caption("Nomor ini dipakai untuk masuk ke aplikasi dan oleh pengurus untuk menghubungi kamu lewat WhatsApp. Jika diubah, gunakan nomor baru saat masuk berikutnya." if ada else
                   "Nomor WhatsApp belum diisi atau tidak valid. Isi nomor yang aktif agar pengurus dapat menghubungi kamu lewat WhatsApp.")
    else:
        st.caption("Nomor WhatsApp yang tersimpan di profilmu." if ada else "Nomor WhatsApp belum diisi atau tidak valid. Isi nomor yang aktif pada Edit Nomor WhatsApp.")
    if S.get("wa_edit"):
        with st.container(key="wa_form"):
            with st.form("form_wa", clear_on_submit=False):
                st.text_input("Nomor WhatsApp baru", key="wa_input", placeholder="mis. 0812xxxxxxxx", max_chars=20, help="Boleh diawali 08, 628, atau +62.")
                a, b = st.columns(2)
                a.form_submit_button("Simpan", type="primary", width="stretch", on_click=_wa_simpan)
                b.form_submit_button("Batal", width="stretch", on_click=_wa_batal)
    else:
        st.button("Edit Nomor WhatsApp", icon=":material/edit:", key="wa_edit_btn", on_click=_wa_mulai)


# ---------- Halaman Intro (Landing Page) dan Halaman Pilihan Jenis Akun ----------
# Alur: Intro -> (Masuk ke Aplikasi) -> Pilih jenis akun -> Login sesuai jenis akun -> dashboard.
# Status alur disimpan di S["awal"] (intro / akun / login). Halaman-halaman ini tidak membaca data apa pun
# selain jumlah akun (untuk pengaturan awal), jadi tidak menampilkan data pribadi, saldo, atau transaksi.
_CSS_LANDING = tema.CSS_LANDING

_LP_IKON = {
    "pengurus": '<path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1"/><path d="M9 12h6M9 16h4"/>',
    "nasabah": '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c0-3.6 3.1-6 7-6s7 2.4 7 6"/>',
    "pengepul": ICO["truck"],
    "setoran": ICO["receipt"], "saldo": ICO["wallet"], "transaksi": ICO["truck"], "terstruktur": ICO["chart"]}


def _lp_ik(n): return f'<span class="lp-ic">{_SV}{_LP_IKON[n]}</svg></span>'


def _logo_img():
    b = _logo_login()
    return f'<img src="data:image/png;base64,{b}" alt="Logo EcoLedger Darling">' if b else ""


def _ke(hal): S["awal"] = hal


def _pilih_akun(p):
    S["login_role"], S["awal"] = p, "login"  # login_role dibaca login_page() yang lama


_MANFAAT = [("setoran", "Pencatatan Setoran Lebih Mudah", "Membantu Pengurus mencatat setoran sampah Nasabah."),
            ("saldo", "Pengelolaan Saldo", "Memudahkan Nasabah melihat saldo dan riwayat transaksinya."),
            ("transaksi", "Pengelolaan Transaksi", "Membantu pencatatan penjualan sampah kepada Pengepul."),
            ("terstruktur", "Informasi Lebih Terstruktur", "Data dan aktivitas bank sampah dapat dikelola melalui satu aplikasi.")]
_PENGGUNA = [("pengurus", "Pengurus", "lp-u1", "Pengurus bertugas mengelola operasional Bank Sampah Darling Berseri, mulai dari pencatatan setoran, pengelolaan Nasabah, penarikan saldo, stok, transaksi, hingga laporan."),
             ("nasabah", "Nasabah", "lp-u2", "Nasabah dapat melihat saldo tabungan, riwayat setoran, melakukan persetujuan setoran, mengajukan penarikan saldo, dan mengelola profil sesuai fitur yang tersedia."),
             ("pengepul", "Pengepul", "lp-u3", "Pengepul dapat melihat informasi stok dan mengakses aktivitas transaksi yang berkaitan dengan perannya sesuai hak akses yang tersedia.")]
_AKUN_INFO = {"Pengurus": "Untuk pengguna yang memiliki akun Pengurus.", "Nasabah": "Untuk pengguna yang memiliki akun Nasabah.", "Pengepul": "Untuk pengguna yang memiliki akun Pengepul."}


_LP_IKON["daun"] = '<path d="M5 19c0-8 5-14 14-14 0 9-6 14-14 14z"/><path d="M5 19c3-4 6-7 10-9"/>'
_LP_IKON["panduan"] = '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/><path d="M9 8h6M9 12h4"/>'
_SVG_DAUN = ('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M5 20C4 11 9 4 20 3c1 11-5 17-13 17z"/></svg>')
_SVG_DAUR = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
             '<path d="M7 11 4 6l5-1"/><path d="M4 6l3 5"/><path d="M17 13l3 5-5 1"/><path d="M20 18l-3-5"/><path d="M9 20H6l-2-4M15 4h3l2 4"/></svg>')
ALAMAT_BS = "Perum Griya Hegar Asri, Cikarang Pusat, Kabupaten Bekasi, Jawa Barat"


def _lp_kepala(tombol):
    """Bagian atas halaman awal: identitas di kiri, tombol di kanan. tombol: daftar (label, ikon, tujuan, kunci, tipe)."""
    with st.container(key="lp_head"):
        st.markdown(f'<div class="lp-brand">{_logo_img()}<div><b>EcoLedger Darling</b><span>Bank Sampah Darling Berseri</span></div></div>', unsafe_allow_html=True)
        for label, ikon, tujuan, kunci, tipe in tombol:
            st.button(label, icon=ikon, key=kunci, type=tipe, on_click=_ke, args=(tujuan,))


def _lp_teks(s):
    return html.escape(s).replace("\n", "<br>")


def _lp_update_html():
    ups = update_terbit()[:6]
    if not ups:
        return (f'<div class="lp-kosong">{_lp_ik("daun")}<div><b>Belum ada pembaruan yang diterbitkan</b>'
                'Informasi terbaru tentang EcoLedger Darling dan kegiatan Bank Sampah Darling Berseri akan tampil di sini.</div></div>')
    kartu = "".join(f'<article class="lp-nw"><div class="nm"><span class="nk">{html.escape(u["kategori"])}</span><span>{tgl_panjang(date.fromisoformat(u["tgl"]))}</span></div>'
                    f'<b>{html.escape(u["judul"])}</b><p>{_lp_teks(u["deskripsi"])}</p></article>' for u in ups)
    return f'<div class="lp-berita">{kartu}</div>'


def halaman_intro():
    _lp_kepala([("Panduan", ":material/menu_book:", "panduan", "lp_panduan_atas", "secondary"), ("Masuk", ":material/login:", "akun", "lp_masuk_atas", "primary")])
    with st.container(key="lp_hero"):
        st.markdown(f'<span class="lp-daun lp-d1">{_SVG_DAUN}</span><span class="lp-daun lp-d2">{_SVG_DAUN}</span><span class="lp-daun lp-d3">{_SVG_DAUR}</span>'
                    '<div class="lp-hero-in"><div class="lp-hero-tx"><span class="lp-kicker">Bank Sampah Darling Berseri</span>'
                    '<div class="lp-h1" role="heading" aria-level="1">Selamat Datang di EcoLedger Darling</div>'
                    '<div class="lp-lead">Platform digital Bank Sampah Darling Berseri untuk mengelola setoran sampah, tabungan nasabah, transaksi, dan operasional bank sampah secara lebih mudah, teratur, dan transparan.</div></div>'
                    f'<div class="lp-hero-logo">{_logo_img()}</div></div>', unsafe_allow_html=True)
        with st.container(key="lp_cta"):
            st.button("Masuk ke Aplikasi", icon=":material/login:", key="lp_masuk", type="primary", on_click=_ke, args=("akun",))
            st.button("Baca Panduan", icon=":material/menu_book:", key="lp_panduan", type="secondary", on_click=_ke, args=("panduan",))
    manfaat = "".join(f'<div class="lp-mf">{_lp_ik(k)}<div><b>{j}</b><div>{t}</div></div></div>' for k, j, t in _MANFAAT)
    pengguna = "".join(f'<div class="lp-user {c}">{_lp_ik(k)}<b>{n}</b><div>{t}</div></div>' for k, n, c, t in _PENGGUNA)
    st.markdown(
        '<section class="lp-sec lp-split"><div><div class="lp-eyebrow">Tentang</div><div class="lp-h2" role="heading" aria-level="2">Tentang EcoLedger Darling</div></div><div class="lp-body">'
        '<div>EcoLedger Darling adalah aplikasi untuk membantu kegiatan Bank Sampah Darling Berseri. Sampah yang disetorkan warga dicatat, ditimbang, dan dihitung nilainya secara otomatis, lalu masuk ke tabungan Nasabah.</div>'
        '<div>Dengan aplikasi ini, pencatatan setoran, saldo Nasabah, penjualan kepada Pengepul, stok sampah, dan laporan menjadi lebih teratur, tidak lagi bergantung pada catatan buku, dan dapat diperiksa kapan saja.</div></div></section>'
        f'<section class="lp-sec"><div class="lp-eyebrow">Manfaat</div><div class="lp-h2" role="heading" aria-level="2">Lebih mudah untuk semua pihak</div><div class="lp-manfaat">{manfaat}</div></section>'
        '<section class="lp-sec"><div class="lp-eyebrow">Layanan</div><div class="lp-h2" role="heading" aria-level="2">Pengguna EcoLedger Darling</div>'
        '<div class="lp-note">Aplikasi ini digunakan oleh tiga jenis pengguna, masing-masing dengan akses sesuai perannya.</div>'
        f'<div class="lp-users">{pengguna}</div></section>'
        '<section class="lp-sec"><div class="lp-eyebrow">Kabar terbaru</div><div class="lp-h2" role="heading" aria-level="2">Update Terbaru EcoLedger Darling</div>'
        '<div class="lp-note">Pembaruan sistem, informasi layanan, dan pengumuman kegiatan Bank Sampah Darling Berseri.</div>'
        f'{_lp_update_html()}</section>'
        f'<footer class="lp-foot"><div class="lp-foot-in">{_logo_img()}<div class="lf"><b>Bank Sampah Darling Berseri</b>'
        f'<span>EcoLedger Darling adalah sistem informasi Bank Sampah Darling Berseri.<br>{ALAMAT_BS}</span></div></div>'
        '<div class="lp-copy">&copy; 2026 EcoLedger Darling</div></footer>', unsafe_allow_html=True)
    with st.container(key="lp_pemeliharaan"):
        st.button("Akses tim pemeliharaan", icon=":material/build:", key="lp_pemantau", type="tertiary", on_click=_pilih_akun, args=("Pemantau",), help="Khusus tim pembuat aplikasi. Tetap memerlukan email dan kata sandi.")


def halaman_panduan_umum():
    _lp_kepala([("Kembali", ":material/arrow_back:", "intro", "lp_kembali_pnd", "secondary"), ("Masuk ke Aplikasi", ":material/login:", "akun", "lp_masuk_pnd", "primary")])
    st.markdown('<div class="lp-title" role="heading" aria-level="1">Panduan Penggunaan</div>'
                '<div class="lp-desc">Penjelasan singkat untuk pengunjung yang belum memiliki akun atau belum masuk. Panduan lengkap per menu tersedia setelah Anda masuk.</div>', unsafe_allow_html=True)
    for judul, isi in pnd.PANDUAN_UMUM:
        with st.expander(judul, expanded=judul.startswith("1.")):
            for bagian in isi:
                if bagian[0] == "p":
                    st.markdown(bagian[1])
                elif bagian[0] == "u":
                    st.markdown("\n".join(f"- {x}" for x in bagian[1]))
                elif bagian[0] == "n":
                    st.markdown("\n".join(f"{i}. {x}" for i, x in enumerate(bagian[1], 1)))
    st.caption("Butuh akun? Akun dibuat oleh Pengurus Bank Sampah Darling Berseri. Hubungi pengurus untuk mendapatkan akun.")


def halaman_pilih_akun():
    _lp_kepala([("Kembali", ":material/arrow_back:", "intro", "lp_kembali_awal", "secondary"), ("Panduan", ":material/menu_book:", "panduan", "lp_panduan_akun", "tertiary")])
    st.markdown('<div class="lp-title" role="heading" aria-level="1">Masuk ke EcoLedger Darling</div>'
                '<div class="lp-desc">Pilih jenis akun sesuai peran Anda. Setiap jenis akun masuk ke halaman login dan dashboard yang berbeda. '
                'Akun dibuat oleh Pengurus Bank Sampah Darling Berseri; jika belum memiliki akun, silakan hubungi pengurus.</div>', unsafe_allow_html=True)
    with st.container(key="lp_akun"):
        for p, info in _AKUN_INFO.items():
            with st.container(key=f"lp_k_{p.lower()}"):
                st.markdown(f'<div>{_lp_ik(p.lower())}<div class="lp-kt">{p}</div><div class="lp-kd">{PERAN_LOGIN[p][2]}<i>{info}</i></div></div>', unsafe_allow_html=True)
                st.button(f"Masuk sebagai {p}", key=f"lp_pilih_{p}", type="primary", width="stretch", on_click=_pilih_akun, args=(p,))


def halaman_login():
    _, c, _ = st.columns([1, 1.7, 1])
    with c:
        st.button("Pilih jenis akun lain", icon=":material/arrow_back:", key="lp_kembali_akun", type="secondary", on_click=_ke, args=("akun",))
    if S.get("login_role") == "Pemantau":
        return login_pemantau()
    login_page()  # formulir Nama Lengkap + Nomor WhatsApp + PIN untuk jenis akun yang sudah dipilih


def halaman_awal():
    """Pintu masuk untuk pengunjung yang belum login."""
    hal = S.get("awal")
    if hal == "login" and S.get("login_role") not in PERAN_LOGIN and S.get("login_role") != "Pemantau":
        hal = "akun"
    if hal == "login":
        return halaman_login()
    st.markdown(_CSS_LANDING, unsafe_allow_html=True)
    if hal == "akun":
        halaman_pilih_akun()
    elif hal == "panduan":
        halaman_panduan_umum()
    else:
        halaman_intro()


# ---------- akun pemantau (tim pembuat): autentikasi dari konfigurasi rahasia, terpisah dari akun Pengurus ----------
def pemantau_terkonfigurasi():
    return bool(_rahasia("PEMANTAU_PASSWORD_HASH") or _rahasia("PEMANTAU_PASSWORD"))


def pemantau_user():
    return dict(email=pemantau_email(), nama=_rahasia("PEMANTAU_NAMA") or "Safina Zahra", peran="Pemantau", aktif=True)


def cek_sandi_pemantau(pw):
    h = _rahasia("PEMANTAU_PASSWORD_HASH")
    if h:
        return cek_pw(pw, h)
    polos = _rahasia("PEMANTAU_PASSWORD") or ""
    return bool(polos) and hmac.compare_digest(hashlib.sha256(pw.encode()).digest(), hashlib.sha256(polos.encode()).digest())


def coba_login_pemantau(email, pw):
    e = (email or "").strip().lower()
    kunci = "pemantau"
    n, sampai = ST["gagal"].get(kunci, (0, 0.0))
    if n >= 5 and time.time() < sampai:
        catat_login(_label_email(e), "Pemantau", "Diblokir sementara")
        return False, "Terlalu banyak percobaan gagal. Coba lagi dalam beberapa menit."
    if n >= 5:
        n = 0
    if not pemantau_terkonfigurasi():
        return False, "Akses pemantauan belum dikonfigurasi di server ini."
    ok_sandi = cek_sandi_pemantau(pw)  # selalu dihitung agar waktu respons tidak membocorkan email yang benar
    if ok_sandi and e == pemantau_email():
        ST["gagal"].pop(kunci, None)
        catat_login(_label_email(e), "Pemantau", "Berhasil")
        return True, ""
    ST["gagal"][kunci] = (n + 1, time.time() + 300)
    catat_login(_label_email(e), "Pemantau", "Gagal", "email atau kata sandi salah")
    return False, "Email atau kata sandi salah."


def login_pemantau():
    _, c, _ = st.columns([1, 1.7, 1])
    with c:
        with st.container(border=True, key="loginbox"):
            login_brand()
            with st.container(border=True, key="rolebox"):
                st.markdown(":material/monitor_heart: **Tim Pemeliharaan Aplikasi**")
                st.caption("Khusus tim pembuat EcoLedger Darling. Akses hanya-baca untuk memantau kondisi aplikasi; tidak dapat mengubah transaksi atau saldo.")
            if not pemantau_terkonfigurasi():
                st.info("Akses pemantauan belum diaktifkan di server ini. Atur PEMANTAU_PASSWORD_HASH pada Streamlit Secrets (lihat README).")
                return
            with st.form("login_pemantau"):
                e, pw = st.text_input("Email"), st.text_input("Kata sandi", type="password")
                kirim = st.form_submit_button("Masuk untuk pemantauan", type="primary")
            if kirim:
                ok, pesan = coba_login_pemantau(e, pw)
                if ok:
                    S.uid, S.pemantau, S.page = pemantau_email(), True, "Monitoring Aplikasi"
                    audit("Pemantau masuk", "", pemantau_user())
                    st.rerun()
                st.error(pesan)




def masuk():
    if S.get("pemantau") and S.get("uid") == pemantau_email() and pemantau_terkonfigurasi():
        return pemantau_user()  # sesi pemantau: bukan akun di data Pengurus
    return cari(S.get("uid"))


# ======================================================================
# Monitoring Aplikasi untuk tim pembuat (akun Pemantau, HANYA BACA).
# Pemantau melihat ringkasan sistem dan dapat membuka tampilan Pengurus, Nasabah, dan Pengepul (baca-saja, memakai SALINAN data).
# Tidak ada PIN atau kata sandi yang ditampilkan, dan tidak ada tindakan operasional yang dapat dilakukan.
# ======================================================================
def uji_koneksi_db():
    """-> (ok, milidetik, keterangan). Tidak mengubah data."""
    t0 = time.time()
    try:
        with ST["lock"]:
            if ST["url"]:
                if ST["con"] is None or ST["con"].closed:
                    ST["con"] = _pg_connect(ST["url"])
                with ST["con"].cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
            else:
                ST["con"].execute("SELECT 1").fetchone()
        return True, int((time.time() - t0) * 1000), "Postgres (Neon)" if ST["url"] else f"SQLite ({DB_PATH})"
    except Exception as e:
        return False, int((time.time() - t0) * 1000), f"{type(e).__name__}: {str(e)[:120]}"


def periksa_integritas():
    """Pemeriksaan konsistensi data (hanya baca). -> daftar (nama, lulus, keterangan)."""
    r = []
    neg = [u for u in D["users"] if u["peran"] == "Nasabah" and saldo(u["email"]) < 0]
    r.append(("Tidak ada saldo Nasabah yang negatif", not neg, f"{len(neg)} akun bersaldo negatif" if neg else "Semua saldo wajar"))
    nomor = [u.get("nomor") for u in D["users"] if u.get("nomor")]
    r.append(("Nomor Nasabah unik", len(nomor) == len(set(nomor)), "Tidak ada nomor ganda" if len(nomor) == len(set(nomor)) else "Ada nomor ganda"))
    tanpa = [u for u in D["users"] if u["peran"] == "Nasabah" and not u.get("nomor")]
    r.append(("Setiap Nasabah punya Nomor Nasabah", not tanpa, f"{len(tanpa)} Nasabah belum bernomor" if tanpa else "Lengkap"))
    sid = {s["id"] for s in D["sales"]}
    yatim = [d for d in D["dep"] if d.get("sold") and d["sold"] not in sid]
    r.append(("Setoran terjual merujuk penjualan yang ada", not yatim, f"{len(yatim)} setoran merujuk penjualan hilang" if yatim else "Konsisten"))
    em = [u["email"] for u in D["users"]]
    r.append(("Kunci akun unik", len(em) == len(set(em)), "Tidak ada kunci ganda" if len(em) == len(set(em)) else "Ada kunci akun ganda"))
    idn = [(u["peran"], akun.norm_nama(u["nama"]), akun.norm_wa(u.get("hp"))) for u in D["users"] if akun.norm_wa(u.get("hp"))]
    ganda = len(idn) - len(set(idn))
    r.append(("Nama + WhatsApp unik per jenis akun", ganda == 0, "Tidak ada kombinasi ganda" if ganda == 0 else f"{ganda} kombinasi ganda: salah satunya tidak bisa dibedakan saat masuk"))
    belum = [u for u in D["users"] if u.get("aktif") and not akun.siap_login(u)]
    r.append(("Akun aktif siap masuk (WhatsApp dan PIN ada)", not belum, "Semua siap" if not belum else f"{len(belum)} akun aktif belum bisa masuk (WhatsApp atau PIN belum diatur)"))
    r.append(("Ada minimal satu Pengurus Utama aktif", bool(izin.utama_aktif(D["users"])), "Ada" if izin.utama_aktif(D["users"]) else "Tidak ada Pengurus Utama aktif"))
    sisa = {w["email"] for w in D["wd"]} - {u["email"] for u in D["users"]}
    r.append(("Penarikan terhubung ke akun yang ada", not sisa, f"{len(sisa)} akun penarikan tidak ditemukan" if sisa else "Konsisten"))
    return r


def laporan_kesehatan():
    ok, ms, ket = uji_koneksi_db()
    return dict(waktu=now(), versi=versi.VERSI, penyimpanan=ket, koneksi_ok=ok, latensi_ms=ms, gagal_simpan=ST.get("gagal_simpan"),
                ukuran_data_kb=round(len(json.dumps(D, ensure_ascii=False)) / 1024, 1), ringkasan=ringkasan_data(),
                integritas=[dict(nama=n, lulus=l, ket=k) for n, l, k in periksa_integritas()], error_terakhir=D["error_log"][-20:])


def transaksi_terbaru(n=10):
    """Transaksi terbaru lintas jenis (setoran, penarikan, penjualan, pengeluaran) untuk halaman Monitoring. Hanya baca."""
    baris = []
    for d in D["dep"]:
        baris.append((d["tgl"], d["id"], "Setoran", d["nama"], rp(total(d["items"])), d["status"]))
    for w in D["wd"]:
        baris.append((w["tgl"], w["id"], "Penarikan", w["nama"], rp(w["jumlah"]), "Selesai"))
    for x in D["sales"]:
        baris.append((x["tgl"], x["id"], "Penjualan", x["pengepul"], rp(total(x["items"])), x["status"]))
    for e in D["exp"]:
        baris.append((e["tgl"], e["id"], "Pengeluaran", e.get("kategori", ""), rp(e["jumlah"]), "Tercatat"))
    baris.sort(key=lambda b: (b[0], b[1]), reverse=True)
    return [{"Tanggal": tgl(b[0]), "Jenis": b[2], "Pihak": b[3], "Nilai": b[4], "Status": b[5]} for b in baris[:n]]


def pm_ringkasan():
    head("Monitoring Aplikasi", "Kondisi dan penggunaan aplikasi untuk tim pembuat. Halaman ini hanya-baca.", f"Diperbarui {wkt(now())}")
    ok, ms, ket = uji_koneksi_db()
    gagal = ST.get("gagal_simpan")
    cad = []
    try:
        cad = cadangan_daftar()
    except Exception:
        pass
    kb = len(json.dumps(D, ensure_ascii=False)) / 1024
    st.markdown('<div class="sec"><b>Status</b></div>', unsafe_allow_html=True)
    st.markdown(grid([("Status aplikasi", "Berjalan"), ("Versi", versi.VERSI), ("Koneksi penyimpanan", f"{'Terhubung' if ok else 'GAGAL'} ({ms} ms)"),
                      ("Penyimpanan data", "Postgres" if ST["url"] else "SQLite"), ("Ukuran data", f"{kb:,.0f} KB".replace(",", ".")), ("Jam server (WIB)", now_dt().strftime("%H.%M"))]), unsafe_allow_html=True)
    st.caption(ket)
    if gagal:
        st.error(f"Data belum tersimpan ke database sejak {wkt(ST.get('gagal_sejak') or '')}. Penyebab: {gagal}. Aplikasi mencoba lagi pada setiap aksi pengguna.")
    if ST.get("cad_gagal"):
        st.warning("Cadangan otomatis terakhir gagal: " + ST["cad_gagal"])
    if kb > 5000:
        st.warning("Ukuran data di atas 5 MB. Pertimbangkan memindahkan penyimpanan ke tabel terpisah (lihat README bagian skalabilitas).")
    if not ST["url"]:
        st.warning("Memakai SQLite lokal. Di hosting dengan disk sementara (Streamlit Community Cloud) data dapat hilang. Gunakan DATABASE_URL (Postgres) untuk penggunaan nyata.")
    st.markdown('<div class="sec"><b>Akun</b></div>', unsafe_allow_html=True)
    pe = [u for u in D["users"] if u["peran"] == "Pengurus"]
    ns = [u for u in D["users"] if u["peran"] == "Nasabah"]
    pg = [u for u in D["users"] if u["peran"] == "Pengepul"]
    st.markdown(grid([("Akun Pengurus", f"{len([u for u in pe if u['aktif']])} aktif / {len(pe)}"), ("Nasabah terdaftar", f"{len([u for u in ns if u['aktif']])} aktif / {len(ns)}"),
                      ("Nasabah siap masuk", len([u for u in ns if akun.siap_login(u)])), ("Nasabah punya WhatsApp", len([u for u in ns if norm_wa(u.get("hp", ""))])), ("Pengepul", f"{len([u for u in pg if u['aktif']])} aktif / {len(pg)}")]), unsafe_allow_html=True)
    if pe:
        st.dataframe(pd.DataFrame([{"Nama": u["nama"], "Level": izin.level_pengurus(u), "Status": "Aktif" if u["aktif"] else "Nonaktif", "Terakhir masuk": wkt(u.get("terakhir_masuk", "")) or "-"} for u in pe]), hide_index=True, width="stretch")
    st.markdown('<div class="sec"><b>Penggunaan aplikasi</b></div>', unsafe_allow_html=True)
    rs = ringkasan_data()
    tujuh = (now_dt() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M")
    st.markdown(grid([("Setoran tercatat", rs["setoran"]), ("Penarikan", rs["penarikan"]), ("Penjualan", rs["penjualan"]), ("Pengeluaran", rs["pengeluaran"]),
                      ("Login berhasil 7 hari", len([x for x in D["login_log"] if x["hasil"] == "Berhasil" and x["waktu"] >= tujuh])),
                      ("Aktivitas Pengurus 7 hari", len([x for x in D["audit"] if x["waktu"] >= tujuh]))]), unsafe_allow_html=True)
    st.markdown('<div class="sec"><b>Transaksi terbaru</b></div>', unsafe_allow_html=True)
    tr = transaksi_terbaru(10)
    if tr:
        st.dataframe(pd.DataFrame(tr), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada transaksi tercatat.")
    a, b = st.columns(2)
    with a:
        st.markdown('<div class="sec"><b>Aktivitas terbaru</b></div>', unsafe_allow_html=True)
        ad = list(reversed(D["audit"]))[:8]
        if ad:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pelaku": x["nama"], "Aktivitas": x["aksi"]} for x in ad]), hide_index=True, width="stretch")
        else:
            st.caption("Belum ada aktivitas tercatat.")
    with b:
        st.markdown('<div class="sec"><b>Riwayat login terbaru</b></div>', unsafe_allow_html=True)
        lg = list(reversed(D["login_log"]))[:8]
        if lg:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pengguna": x["email"], "Jenis": x["peran"], "Hasil": x["hasil"]} for x in lg]), hide_index=True, width="stretch")
        else:
            st.caption("Belum ada riwayat login.")
    er = D["error_log"][-3:]
    st.markdown('<div class="sec"><b>Error terakhir</b></div>', unsafe_allow_html=True)
    if er:
        st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Jenis": x["jenis"], "Halaman": x["halaman"], "Lokasi": x["lokasi"]} for x in reversed(er)]), hide_index=True, width="stretch")
    else:
        st.caption("Tidak ada error tercatat.")
    st.markdown('<div class="sec"><b>Pemeriksaan data</b></div>', unsafe_allow_html=True)
    hasil = periksa_integritas()
    st.dataframe(pd.DataFrame([{"Pemeriksaan": n, "Hasil": "Lulus" if l else "Perlu dicek", "Keterangan": k} for n, l, k in hasil]), hide_index=True, width="stretch")
    st.markdown('<div class="sec"><b>Cadangan</b></div>', unsafe_allow_html=True)
    if cad:
        st.markdown(grid([("Cadangan terakhir", wkt(cad[0][1])), ("Jenis", cad[0][2]), ("Jumlah cadangan tersimpan", len(cad))]), unsafe_allow_html=True)
    else:
        st.info("Belum ada cadangan internal. Cadangan harian dibuat otomatis setelah ada akun dan perubahan data.")
    st.download_button("Unduh laporan kesehatan (JSON, tanpa data pribadi)", json.dumps(laporan_kesehatan(), ensure_ascii=False, indent=1).encode("utf-8"), f"laporan_kesehatan_{hari_ini()}.json", "application/json",
                       icon=":material/download:", on_click=lambda: audit("Pemantau mengunduh laporan kesehatan", "", CU))


def pm_aktivitas():
    head("Aktivitas & Error", "Riwayat login, aktivitas sistem, dan error aplikasi.", "Hanya-baca")
    t1, t2, t3 = st.tabs(["Aktivitas login", "Aktivitas sistem", "Riwayat error"])
    with t1:
        lg = list(reversed(D["login_log"]))
        if lg:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pengguna": x["email"], "Jenis akun": x["peran"], "Hasil": x["hasil"], "Keterangan": x.get("ket", "")} for x in lg[:300]]), hide_index=True, width="stretch")
        else:
            st.info("Belum ada riwayat login.")
    with t2:
        st.caption("Jenis dan waktu aktivitas saja. Rincian transaksi tidak ditampilkan di halaman ini.")
        ad = list(reversed(D["audit"]))
        if ad:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pelaku": x["nama"], "Level": x["level"], "Aktivitas": x["aksi"]} for x in ad[:300]]), hide_index=True, width="stretch")
        else:
            st.info("Belum ada aktivitas tercatat.")
    with t3:
        er = list(reversed(D["error_log"]))
        if er:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Jenis": x["jenis"], "Pesan": x["pesan"], "Halaman": x["halaman"], "Lokasi": x["lokasi"]} for x in er]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("check")}<b>Belum ada error tercatat</b><p>Error yang terjadi di halaman aplikasi akan dicatat di sini beserta lokasinya.</p></div>', unsafe_allow_html=True)


def pm_versi():
    head("Riwayat Pembaruan", f"Versi berjalan: {versi.VERSI}", "Hanya-baca")
    for v, tg_, judul, isi in versi.RIWAYAT:
        with st.expander(f"Versi {v} · {judul} · {tg_}", expanded=(v == versi.VERSI)):
            st.markdown("\n".join(f"- {x}" for x in isi))
    st.markdown('<div class="sec"><b>Versi yang pernah berjalan pada data ini</b></div>', unsafe_allow_html=True)
    if D["versi_log"]:
        st.dataframe(pd.DataFrame([{"Versi": x["versi"], "Pertama dijalankan": wkt(x["waktu"])} for x in reversed(D["versi_log"])]), hide_index=True, width="stretch")


PEMANTAU = {"Monitoring Aplikasi": ("monitor_heart", pm_ringkasan), "Aktivitas & Error": ("receipt_long", pm_aktivitas), "Riwayat Pembaruan": ("update", pm_versi)}
LIHAT = {"Tampilan Pengurus": ("admin_panel_settings", "Pengurus"), "Tampilan Nasabah": ("person", "Nasabah"), "Tampilan Pengepul": ("local_shipping", "Pengepul")}
MENU_PEMANTAU = {**{k: v[0] for k, v in PEMANTAU.items() if k != "Riwayat Pembaruan"}, **{k: v[0] for k, v in LIHAT.items()}, "Riwayat Pembaruan": PEMANTAU["Riwayat Pembaruan"][0]}


def audit_pemantau(aksi, rinci=""):
    """Catat aktivitas Pemantau di data asli (bukan di salinan). Dicatat hanya saat tujuan berubah, bukan setiap kali halaman dimuat ulang."""
    kunci = (aksi, rinci)
    if S.get("_pm_terakhir") == kunci:
        return
    S["_pm_terakhir"] = kunci
    audit(aksi, rinci, pemantau_user())


def _kartu_pilih(u):
    return f"{u['nama']} · {u.get('nomor') or tampil_wa(u.get('hp', '')) or '-'}" + ("" if u.get("aktif") else " (nonaktif)")


def tampil_lihat(peran):
    """Tampilan baca-saja untuk Pemantau. Memakai SALINAN data (tidak pernah disimpan) dan menonaktifkan semua tombol aksi."""
    global D, CU, NOTIF_BELUM
    asli = ST["db"]
    kunci = f"nav_lihat_{peran}"
    target = None
    if peran != "Pengurus":
        daftar = [u for u in asli["users"] if u["peran"] == peran]
        if not daftar:
            head(f"Tampilan {peran}", f"Belum ada akun {peran} yang terdaftar.", "Hanya-baca")
            st.info(f"Belum ada {peran} terdaftar. Tampilan akan tersedia setelah Pengurus menambahkan akun {peran}.")
            return
        pilih = st.selectbox(f"Lihat sebagai {peran}", [u["email"] for u in daftar], key=f"lihat_pilih_{peran}",
                             format_func=lambda e: _kartu_pilih(next(u for u in daftar if u["email"] == e)))
        target = pilih
    audit_pemantau(f"Pemantau membuka Tampilan {peran}", _kartu_pilih(next(u for u in asli["users"] if u["email"] == target)) if target else "")
    D = copy.deepcopy(asli)  # salinan sesi: apa pun yang terjadi di sini tidak pernah sampai ke database
    CU = (next(u for u in D["users"] if u["email"] == target) if target
          else dict(email="pemantau-lihat@" + akun.DOMAIN_INTERNAL, nama="Tampilan Pengurus", peran="Pengurus", level=izin.UTAMA, aktif=True, hp=""))
    NOTIF_BELUM = sum(1 for n in D.get("notif", []) if n["to"] == CU["email"] and not n["baca"])
    menu = PAGES[peran]
    with st.sidebar:
        st.markdown(f'<div class="sec"><b>Menu {peran}</b></div>', unsafe_allow_html=True)
        if S.get(kunci) not in menu:
            S[kunci] = "Beranda"
        st.radio(f"Menu {peran}", list(menu), key=kunci, format_func=lambda k: f":material/{menu[k][0]}: {k}" + badge_notif(k), label_visibility="collapsed", width="stretch")
    S.page = S[kunci]
    st.markdown(f'<div class="ro ro-bar"><b>TAMPILAN BACA-SAJA</b><span>Anda melihat tampilan {peran}' + (f" atas nama {html.escape(CU['nama'])}" if target else "") +
                '. Tombol aksi dinonaktifkan dan tidak ada perubahan yang disimpan.</span></div>', unsafe_allow_html=True)
    S["_baca_saja"] = True
    try:
        menu[S.page][1]()
    except Exception as ex:
        if os.environ.get("ECOLEDGER_DEBUG"):
            raise
        catat_error_asli(ex, f"Tampilan {peran}: {S.page}", asli)
        st.error("Halaman ini gagal ditampilkan dalam mode pemantauan. Catatannya sudah disimpan di Riwayat error.")
    finally:
        S["_baca_saja"] = False
        D = asli  # kembalikan ke data asli: simpan_jika_berubah() hanya melihat ST["db"], salinan dibuang


def catat_error_asli(exc, halaman, db):
    """catat_error() menulis ke D global; di tampilan baca-saja D adalah salinan, jadi catat langsung ke data asli."""
    import traceback
    fr = traceback.extract_tb(exc.__traceback__)[-3:]
    db["error_log"].append(dict(waktu=now(), jenis=type(exc).__name__, pesan=str(exc)[:200], halaman=halaman, email=(S.get("uid") or "")[:80],
                                lokasi=" > ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in fr)))
    _potong(db["error_log"], BATAS_ERROR)


def jalankan_pemantau():
    """Router khusus Pemantau (hanya baca): halaman Monitoring Aplikasi dan tampilan baca-saja Pengurus, Nasabah, dan Pengepul."""
    S["_baca_saja"] = False
    with st.sidebar:
        brand()
        st.markdown('<span class="chip">PEMANTAU</span>', unsafe_allow_html=True)
        if S.get("nav_Pemantau") not in MENU_PEMANTAU:
            S["nav_Pemantau"] = "Monitoring Aplikasi"
        st.radio("Menu", list(MENU_PEMANTAU), key="nav_Pemantau", format_func=lambda k: f":material/{MENU_PEMANTAU[k]}: {k}", label_visibility="collapsed", width="stretch")
        if st.button("Keluar", icon=":material/logout:", type="tertiary", width="stretch"):
            keluar_sesi()
    pilih = S["nav_Pemantau"]
    try:
        if pilih in LIHAT:
            tampil_lihat(LIHAT[pilih][1])
        else:
            S.pop("_pm_terakhir", None)
            PEMANTAU[pilih][1]()
    except Exception as ex:
        if os.environ.get("ECOLEDGER_DEBUG"):
            raise
        catat_error(ex, pilih)
        st.error("Terjadi kesalahan saat menampilkan halaman ini. Catatannya sudah disimpan di Riwayat error.")
    simpan_jika_berubah()


def keluar_sesi():
    S.page = "Beranda"
    for k in [k for k in S if str(k).startswith("nav_")]:
        S.pop(k)
    S.pop("uid", None)
    S.pop("pemantau", None)
    st.rerun()


CU = masuk()
if CU:
    S["awal"] = "intro"  # penambahan: setelah masuk atau keluar, alur pengunjung kembali dimulai dari halaman Intro
if not CU:
    halaman_awal()  # Intro -> Pilih jenis akun -> formulir login
    st.stop()
if CU.get("wajib_ganti"):
    st.caption("EcoLedger Darling · Bank Sampah Darling Berseri")
    st.title("Ganti PIN sementara")
    st.write(f"Halo, {CU['nama']}. PIN-mu masih sementara dari pengurus. Buat PIN baru (6 angka) untuk melanjutkan.")
    ganti_pin_form(True)
    if st.button("Keluar"):
        S.pop("uid", None)
        st.rerun()
    st.stop()

@lru_cache(maxsize=1)
def logo_b64(): return base64.b64encode(open(LOGO, "rb").read()).decode()


def brand():
    img = f'<img src="data:image/png;base64,{logo_b64()}" alt="Logo EcoLedger Darling">' if os.path.exists(LOGO) else ""
    # identitas aplikasi dan identitas pengguna dalam satu blok, supaya jarak dan garis pemisahnya tidak bergantung pada margin antar-elemen Streamlit
    sub = CU["peran"] + (f" · {izin.level_pengurus(CU).replace('Pengurus ', '')}" if CU["peran"] == "Pengurus" and not SAMA_RATA else "")
    st.markdown(f'<div class="bx">{img}<div><b>EcoLedger Darling</b><span>Sistem Informasi Bank Sampah</span></div></div>'
                f'<div class="me"><b>{html.escape(CU["nama"])}</b><span>{html.escape(sub or "Belum terdaftar")} · Bank Sampah Darling Berseri</span></div>', unsafe_allow_html=True)


PENGURUS = {"Beranda": ("home", pg_beranda), "Input Setoran": ("add_circle", pg_input), "Kelola Setoran": ("receipt_long", pg_kelola),
            "Nasabah": ("groups", pg_nasabah), "Import Data Nasabah": ("upload_file", pg_import), "Penarikan Saldo": ("payments", pg_tarik),
            "Penjualan Pengepul": ("local_shipping", pg_jual), "Stok Sampah": ("inventory_2", pg_stok), "Jenis Sampah & Harga": ("sell", pg_jenis),
            "Pengeluaran Operasional": ("account_balance_wallet", pg_keluar), "Laporan": ("bar_chart", pg_laporan),
            "Data Pengguna": ("manage_accounts", pg_pengguna), "Riwayat Aktivitas": ("history", pg_aktivitas),
            "Update & Pengumuman": ("campaign", pg_update), "Pengaturan": ("settings", pg_atur)}
# kelompok menu Pengurus (judul kecil di panel samping). Menu pertama kelompok yang tampil diberi judul.
KELOMPOK_PENGURUS = [("Setoran", ["Input Setoran", "Kelola Setoran"]), ("Nasabah dan Saldo", ["Nasabah", "Import Data Nasabah", "Penarikan Saldo"]),
                     ("Pengepul dan Stok", ["Penjualan Pengepul", "Stok Sampah", "Jenis Sampah & Harga"]),
                     ("Keuangan dan Laporan", ["Pengeluaran Operasional", "Laporan"]),
                     ("Akun dan Pengaturan", ["Data Pengguna", "Riwayat Aktivitas", "Update & Pengumuman", "Pengaturan"])]

S.setdefault("page", "Beranda")


NASABAH = {"Beranda": ("home", n_beranda), "Persetujuan Setoran": ("task_alt", n_setuju), "Riwayat Setoran": ("receipt_long", n_riwayat),
           "Saldo Saya": ("account_balance_wallet", n_saldo), "Riwayat Penarikan": ("payments", n_tarik), "Profil Saya": ("person", profil)}
PENGEPUL = {"Beranda": ("home", p_beranda), "Perkiraan Stok": ("inventory_2", p_stok), "Riwayat Penjualan": ("local_shipping", p_riwayat), "Profil Saya": ("person", profil)}
PAGES = {"Pengurus": PENGURUS, "Nasabah": NASABAH, "Pengepul": PENGEPUL}
for _menu in PAGES.values():  # Notifikasi dan Panduan Penggunaan tepat di bawah Beranda, supaya mudah ditemukan
    _item = list(_menu.items())
    _menu.clear()
    for _k, _v in _item:
        _menu[_k] = _v
        if _k == "Beranda":
            _menu["Notifikasi"] = ("notifications", pg_notifikasi)
            _menu["Panduan Penggunaan"] = ("menu_book", pg_panduan)
if CU["peran"] == "Pengurus":  # hak akses: menu yang tidak diizinkan untuk level akun ini tidak ada, sehingga halamannya tidak pernah dijalankan
    PAGES["Pengurus"] = izin.menu_untuk(CU, PENGURUS)


def go(p): S["goto"] = p


NOTIF_BELUM = 0
if CU["peran"] == "Pemantau":
    jalankan_pemantau()  # akun tim pembuat: Monitoring Aplikasi + tampilan baca-saja; tidak mengubah data apa pun
    st.stop()
NOTIF_BELUM = siapkan_notifikasi()  # penambahan: notifikasi


with st.sidebar:
    brand()
    if CU["peran"] in PAGES:
        menu = PAGES[CU["peran"]]
        kunci = f"nav_{CU['peran']}"
        if "goto" in S:
            tujuan = S.pop("goto")
            if tujuan in menu:
                S[kunci] = tujuan
        if S.get(kunci) not in menu:
            S[kunci] = "Beranda"
        lencana = len(wr_open()) if CU["peran"] == "Pengurus" and "Penarikan Saldo" in menu else 0
        if CU["peran"] == "Pengurus":
            judul_kel = {next((m for m in lst if m in menu), None): j for j, lst in KELOMPOK_PENGURUS}
            judul_kel.pop(None, None)
            st.markdown(tema.css_kelompok_menu(list(menu), judul_kel), unsafe_allow_html=True)
        st.radio("Menu", list(menu), key=kunci, format_func=lambda k: f":material/{menu[k][0]}: {k}" + (f"  ({lencana})" if k == "Penarikan Saldo" and lencana else "") + badge_notif(k), label_visibility="collapsed", width="stretch")
        S.page = S[kunci]
        if S.page != "Beranda":
            S.pop("detail", None)  # rincian kartu dashboard tertutup saat berpindah halaman
    if st.button("Keluar", icon=":material/logout:", type="tertiary", width="stretch"):
        keluar_sesi()

if CU["peran"] is None:
    st.error("Akunmu belum terdaftar. Hubungi pengurus bank sampah.")
else:
    halaman = PAGES[CU["peran"]]
    bar_atas()
    if ST.get("gagal_simpan"):
        st.warning("Perubahan terakhir belum berhasil disimpan ke database (koneksi bermasalah). Jangan menutup aplikasi dulu; sistem mencoba menyimpan lagi pada setiap aksi. Jika berlanjut, hubungi tim pembuat.")
    try:
        halaman[S.page if S.page in halaman else "Beranda"][1]()
        jalan_pintas_panduan()
    except Exception as ex:  # error halaman tidak menjatuhkan seluruh aplikasi; dicatat untuk tim pemeliharaan
        if os.environ.get("ECOLEDGER_DEBUG"):
            raise
        catat_error(ex, S.page)
        st.error("Maaf, terjadi kesalahan pada halaman ini. Data Anda aman. Silakan kembali ke Beranda dan coba lagi. Tim pembuat dapat melihat catatan kesalahannya.")
        st.button("Kembali ke Beranda", icon=":material/home:", key="err_beranda", on_click=go, args=("Beranda",))

amati_aktivitas()  # penambahan: notifikasi untuk perubahan pada proses ini
simpan_jika_berubah()
