"""Melihat dan memulihkan cadangan internal EcoLedger Darling.

SQLite :  python tools/pulihkan_cadangan.py --db data/banksampah.db --daftar
          python tools/pulihkan_cadangan.py --db data/banksampah.db --pulihkan 7
Postgres: DATABASE_URL=postgresql://... python tools/pulihkan_cadangan.py --daftar
          DATABASE_URL=postgresql://... python tools/pulihkan_cadangan.py --pulihkan 7

Hentikan aplikasi dulu sebelum memulihkan. Sebelum menimpa, data yang sedang berjalan disimpan lebih dulu
sebagai cadangan baru berlabel 'sebelum-pemulihan', jadi pemulihan sendiri bisa dibatalkan.
"""
import argparse
import os
import sqlite3
from datetime import datetime, timezone, timedelta

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=os.environ.get("BANKSAMPAH_DB", os.path.join("data", "banksampah.db")))
ap.add_argument("--daftar", action="store_true")
ap.add_argument("--pulihkan", type=int, metavar="ID")
a = ap.parse_args()
url = os.environ.get("DATABASE_URL")
wib = lambda: datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d %H:%M")

if url:
    import psycopg2
    con = psycopg2.connect(url); con.autocommit = True; ph = "%s"
    q = lambda sql, args=(): (lambda c: (c.execute(sql, args), c.fetchall() if c.description else None)[1])(con.cursor())
else:
    con = sqlite3.connect(a.db); ph = "?"
    def q(sql, args=()):
        c = con.execute(sql, args); r = c.fetchall() if c.description else None; con.commit(); return r

if a.daftar or a.pulihkan is None:
    for i, w, l, n in q("SELECT id, waktu, label, LENGTH(data) FROM cadangan ORDER BY id DESC LIMIT 40") or []:
        print(f"#{i:<5} {w}  {l:<22} {n/1024:.1f} KB")
    if a.pulihkan is None:
        raise SystemExit(0)
r = q(f"SELECT data FROM cadangan WHERE id = {ph}", (a.pulihkan,))
if not r:
    raise SystemExit(f"Cadangan #{a.pulihkan} tidak ditemukan.")
if input(f"Pulihkan cadangan #{a.pulihkan}? Data sekarang akan diganti. Ketik YA untuk lanjut: ").strip() != "YA":
    raise SystemExit("Dibatalkan.")
now = q("SELECT data FROM snapshot WHERE id = 1")
if now:
    q(f"INSERT INTO cadangan (waktu, label, data) VALUES ({ph}, {ph}, {ph})", (wib(), "sebelum-pemulihan", now[0][0]))
if url:
    q("INSERT INTO snapshot (id, data, diubah) VALUES (1, %s, %s) ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, diubah = EXCLUDED.diubah", (r[0][0], wib()))
else:
    q("INSERT OR REPLACE INTO snapshot (id, data, diubah) VALUES (1, ?, ?)", (r[0][0], wib()))
print("Selesai. Jalankan ulang aplikasi.")
