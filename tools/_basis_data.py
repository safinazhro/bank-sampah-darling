"""Pembantu koneksi untuk alat baris perintah: SQLite (--db) atau Postgres (DATABASE_URL). Bukan untuk dijalankan langsung."""
import json
import os
import sqlite3
from datetime import datetime, timezone, timedelta

wib = lambda: datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d %H:%M")


class Basis:
    def __init__(self, path):
        self.url = os.environ.get("DATABASE_URL")
        if self.url:
            import psycopg2
            self.con = psycopg2.connect(self.url, connect_timeout=15)
            self.con.autocommit = True
            self.ph = "%s"
        else:
            if not os.path.exists(path):
                raise SystemExit(f"Berkas database tidak ditemukan: {path}")
            self.con = sqlite3.connect(path)
            self.ph = "?"
        self.tulis("CREATE TABLE IF NOT EXISTS cadangan (id " + ("SERIAL" if self.url else "INTEGER") + " PRIMARY KEY" + ("" if self.url else " AUTOINCREMENT") + ", waktu TEXT NOT NULL, label TEXT, data TEXT NOT NULL)")

    def tulis(self, sql, args=()):
        if self.url:
            with self.con.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else None
        c = self.con.execute(sql, args)
        r = c.fetchall() if c.description else None
        self.con.commit()
        return r

    def baca(self):
        r = self.tulis("SELECT data FROM snapshot WHERE id = 1")
        return (json.loads(r[0][0]), r[0][0]) if r else (None, None)

    def simpan(self, db):
        txt = json.dumps(db, ensure_ascii=False, sort_keys=True)
        if self.url:
            self.tulis("INSERT INTO snapshot (id, data, diubah) VALUES (1, %s, %s) ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, diubah = EXCLUDED.diubah", (txt, wib()))
        else:
            self.tulis("INSERT OR REPLACE INTO snapshot (id, data, diubah) VALUES (1, ?, ?)", (txt, wib()))

    def cadangan(self, label, txt):
        r = self.tulis(f"INSERT INTO cadangan (waktu, label, data) VALUES ({self.ph}, {self.ph}, {self.ph}) RETURNING id", (wib(), label, txt))
        return r[0][0]
