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
import types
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


# ==========================================================================
# MODUL: akun  (dahulu berkas akun.py, kini digabung ke app.py; dipakai sebagai `akun.nama_fungsi`)
# ==========================================================================
def _modul_akun():
    """Identitas akun EcoLedger Darling 2.1: Nama lengkap + Nomor WhatsApp + PIN.

Murni fungsi kecil (tanpa Streamlit dan tanpa akses database) supaya mudah diuji dan bisa dipakai
juga oleh skrip di folder tools/.

Prinsip:
  - Pencocokan nama tidak membedakan huruf besar/kecil dan tidak terpengaruh spasi berlebih, tetapi tetap
    pencocokan PERSIS setelah dinormalisasi. Nama yang hanya mirip tidak pernah dianggap sama.
  - Nama, nomor WhatsApp, dan PIN harus berasal dari SATU akun yang sama.
  - PIN tidak pernah disimpan sebagai teks: hanya hash scrypt bergaram.
  - Kolom `email` di data akun adalah KUNCI INTERNAL (dipakai semua transaksi sebagai penghubung).
    Akun baru yang dibuat tanpa email memakai kunci internal buatan sistem berakhiran DOMAIN_INTERNAL.
    Email asli, jika ada, disimpan opsional di kolom `surel` dan tidak pernah dipakai untuk login.
"""
    import hashlib
    import hmac
    import re
    import secrets
    import unicodedata

    DOMAIN_INTERNAL = "akun.ecoledger.lokal"
    PANJANG_PIN = 6
    _RE_WA_TEKS = re.compile(r"^\+?[\d\s().-]+$")
    _RE_WA_SAH = re.compile(r"^628\d{8,11}$")
    _RE_SUREL = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
    _PIN_LEMAH = {"123123", "121212", "112233", "123321", "696969", "159753", "147258", "135790", "102030", "010203", "445566", "778899", "123456", "654321"}


    # ---------- nama ----------
    def norm_nama(s):
        """Bentuk pembanding nama: Unicode NFKC, karakter kontrol dan tak kasatmata dibuang, spasi dirapikan, huruf kecil.
    'Safina  Zahra ' dan 'SAFINA ZAHRA' menghasilkan nilai yang sama; 'Safina Zahraa' atau 'Safina Zara' tidak."""
        t = unicodedata.normalize("NFKC", str(s or ""))
        t = "".join(" " if c.isspace() else c for c in t if unicodedata.category(c) not in ("Cc", "Cf") or c.isspace())
        return " ".join(t.split()).casefold()


    def rapikan_nama(s):
        """Nama untuk disimpan/ditampilkan: huruf aslinya dipertahankan, hanya spasi berlebih dan karakter kontrol dibuang."""
        t = unicodedata.normalize("NFKC", str(s or ""))
        t = "".join(" " if c.isspace() else c for c in t if unicodedata.category(c) not in ("Cc", "Cf") or c.isspace())
        return " ".join(t.split())


    # ---------- nomor WhatsApp ----------
    def norm_wa(x):
        d = "".join(c for c in (x or "") if c.isdigit())
        d = "62" + d[1:] if d.startswith("0") else "62" + d if d.startswith("8") else d
        return d if d.startswith("62") and 10 <= len(d) <= 15 else ""


    def validasi_wa(teks):
        """-> (nomor 62..., pesan kesalahan). Pesan kosong berarti sah."""
        t = (teks or "").strip()
        if not t:
            return "", "Nomor WhatsApp belum diisi."
        if not _RE_WA_TEKS.match(t):
            return "", "Nomor WhatsApp hanya boleh berisi angka. Spasi, tanda hubung, dan awalan + boleh dipakai."
        n = norm_wa(t)
        if not _RE_WA_SAH.match(n):
            return "", "Format nomor WhatsApp tidak sesuai. Gunakan nomor seluler Indonesia, misalnya 0812xxxxxxxx atau +62 812xxxxxxxx."
        return n, ""


    def tampil_wa(hp):
        n = norm_wa(hp)
        return "0" + n[2:] if n else ""


    def topeng_wa(hp):
        """Nomor disamarkan untuk riwayat login: hanya 3 angka terakhir yang tampak."""
        n = norm_wa(hp)
        return "•••• " + n[-3:] if n else "(nomor tidak sah)"


    # ---------- email opsional ----------
    def validasi_surel(teks):
        """-> (email huruf kecil, pesan). Kosong dianggap sah (email opsional)."""
        t = (teks or "").strip().lower()
        if not t:
            return "", ""
        if len(t) > 120 or not _RE_SUREL.match(t):
            return "", "Format email tidak valid. Email boleh dikosongkan."
        return t, ""


    # ---------- PIN ----------
    def validasi_pin(p):
        """-> (sah, pesan). PIN: tepat 6 angka, bukan pola mudah ditebak."""
        p = p or ""
        if not (len(p) == PANJANG_PIN and p.isascii() and p.isdigit()):
            return False, f"PIN harus {PANJANG_PIN} angka."
        if len(set(p)) == 1:
            return False, "PIN terlalu mudah ditebak (angka yang sama semua). Pilih PIN lain."
        deret = [int(c) for c in p]
        selisih = {b - a for a, b in zip(deret, deret[1:])}
        if selisih in ({1}, {-1}):
            return False, "PIN terlalu mudah ditebak (angka berurutan). Pilih PIN lain."
        if p in _PIN_LEMAH:
            return False, "PIN terlalu mudah ditebak. Pilih PIN lain."
        return True, ""


    def pin_acak():
        """PIN 6 angka acak yang lolos validasi_pin."""
        while True:
            p = "".join(secrets.choice("0123456789") for _ in range(PANJANG_PIN))
            if validasi_pin(p)[0]:
                return p


    def hash_pin(p):
        salt = secrets.token_bytes(16)
        return "scrypt$" + salt.hex() + "$" + hashlib.scrypt(p.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


    def cek_pin(p, simpan):
        try:
            _, salt, h = simpan.split("$")
            return hmac.compare_digest(hashlib.scrypt((p or "").encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex(), h)
        except Exception:
            return False


    _HASH_PALSU = hash_pin(pin_acak())  # dipakai agar waktu respons sama baik akun ada maupun tidak


    def cek_pin_palsu(p):
        """Hitung hash yang sama beratnya, hasilnya selalu salah. Menutup perbedaan waktu antara 'akun tidak ada' dan 'PIN salah'."""
        cek_pin(p, _HASH_PALSU)
        return False


    # ---------- kunci internal dan email ----------
    def kunci_internal(email):
        return str(email or "").endswith("@" + DOMAIN_INTERNAL)


    def kunci_baru(peran, ada):
        """Kunci internal unik untuk akun baru tanpa email. `ada` = himpunan kunci yang sudah dipakai."""
        awal = {"Pengurus": "pgr", "Nasabah": "nsb", "Pengepul": "pgp"}.get(peran, "akn")
        while True:
            k = f"{awal}-{secrets.token_hex(5)}@{DOMAIN_INTERNAL}"
            if k not in ada:
                return k


    def surel_tampil(u):
        """Email yang boleh ditampilkan: email opsional, atau email lama bila kunci akun itu memang email asli. Kosong jika tidak ada."""
        s = (u.get("surel") or "").strip()
        if s:
            return s
        e = u.get("email") or ""
        return "" if kunci_internal(e) else e


    # ---------- pencocokan login ----------
    def cocok(users, peran, nama, wa):
        """Akun dengan peran, nama (setelah dinormalisasi), dan nomor WhatsApp yang sama persis. Bisa lebih dari satu hanya bila data lama ganda."""
        n, w = norm_nama(nama), norm_wa(wa)
        if not n or not w:
            return []
        return [u for u in users if u.get("peran") == peran and norm_nama(u.get("nama")) == n and norm_wa(u.get("hp")) == w]


    def cocok_tanpa_wa(users, nama):
        """Nasabah bernama sama yang tidak punya nomor WhatsApp (dicatat hanya dengan nama). Dipakai untuk mencegah pendaftaran ganda orang yang sama."""
        n = norm_nama(nama)
        return [u for u in users if n and u.get("peran") == "Nasabah" and norm_nama(u.get("nama")) == n and not norm_wa(u.get("hp"))]


    def cari_nasabah(users, nama, wa):
        """Nasabah yang cocok: nama + WhatsApp bila WhatsApp diisi, atau nama saja untuk Nasabah tanpa WhatsApp."""
        return cocok(users, "Nasabah", nama, wa) if norm_wa(wa) else cocok_tanpa_wa(users, nama)


    def identitas_ganda(users, peran, nama, wa, kecuali=None):
        """Akun lain (peran sama) yang sudah memakai kombinasi nama + nomor WhatsApp ini. Dipakai saat membuat/mengubah akun."""
        return [u for u in cocok(users, peran, nama, wa) if u.get("email") != kecuali]


    def kunci_percobaan(peran, nama, wa):
        """Kunci pembatas percobaan login. Tidak memuat PIN, dan bentuknya sama untuk akun yang ada maupun tidak ada."""
        return "id:" + hashlib.sha256(f"{peran}|{norm_nama(nama)}|{norm_wa(wa)}".encode()).hexdigest()[:24]


    def kunci_percobaan_wa(wa):
        return "wa:" + hashlib.sha256(norm_wa(wa).encode()).hexdigest()[:24]


    def siap_login(u):
        """True bila akun aktif dan punya nomor WhatsApp sah serta PIN."""
        return bool(u.get("aktif") and norm_wa(u.get("hp")) and u.get("pin"))
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


akun = _modul_akun()


# ==========================================================================
# MODUL: izin  (dahulu berkas izin.py, kini digabung ke app.py; dipakai sebagai `izin.nama_fungsi`)
# ==========================================================================
def _modul_izin():
    """Hak akses Pengurus EcoLedger Darling.

Murni data dan fungsi kecil (tanpa Streamlit), supaya mudah diuji.

Prinsip:
  - Akun Pengurus lama (belum punya kolom "level") otomatis menjadi Pengurus Utama, jadi tidak ada
    fitur yang tiba-tiba terkunci setelah pembaruan.
  - Level hanya mengatur MENU/halaman mana yang terbuka. Aturan bisnis (saldo, persetujuan, dll.) tidak berubah.
  - Pembatasan dicek di server pada setiap proses halaman (menu yang tidak diizinkan tidak pernah dijalankan),
    bukan hanya disembunyikan di tampilan.
"""

    import os

    # Mode hak akses Pengurus. BAWAAN: sama rata (semua akun Pengurus berhak penuh, sesuai kesepakatan dengan pengurus bank sampah).
    # Untuk membedakan hak akses per level, isi Secrets/environment HAK_AKSES_PENGURUS = "bertingkat". Level yang sudah tersimpan
    # di akun tidak dihapus, jadi bisa kembali ke "bertingkat" kapan saja tanpa kehilangan pengaturan.
    SAMA_RATA = os.environ.get("HAK_AKSES_PENGURUS", "sama_rata").strip().lower() != "bertingkat"

    UTAMA = "Pengurus Utama"
    OPERASIONAL = "Pengurus Operasional"
    KEUANGAN = "Pengurus Keuangan"
    LEVEL = (UTAMA, OPERASIONAL, KEUANGAN)
    LEVEL_BAWAAN = UTAMA  # untuk akun Pengurus lama yang belum punya level

    KETERANGAN = {
        UTAMA: "Semua menu, termasuk pengelolaan akun Pengurus, pembaruan informasi, import data, dan pembersihan data.",
        OPERASIONAL: "Setoran, data nasabah dan pengepul (tanpa akun Pengurus), stok, serta jenis dan harga sampah.",
        KEUANGAN: "Saldo dan penarikan, penjualan ke pengepul, pengeluaran, dana sedekah dan penyalurannya, import saldo awal, dan laporan keuangan.",
    }

    SEMUA = set(LEVEL)
    _U, _O, _K = {UTAMA}, {UTAMA, OPERASIONAL}, {UTAMA, KEUANGAN}

    # menu -> level yang boleh membukanya
    HALAMAN = {
        "Beranda": SEMUA, "Notifikasi": SEMUA, "Panduan Penggunaan": SEMUA, "Nasabah": SEMUA, "Stok Sampah": SEMUA, "Pengaturan": SEMUA,
        "Input Setoran": _O, "Kelola Setoran": _O, "Jenis Sampah & Harga": _O, "Data Pengguna": _O,
        "Penarikan Saldo": _K, "Penjualan Pengepul": _K, "Pengeluaran Operasional": _K, "Dana Sedekah": _K, "Laporan": _K, "Import Data Nasabah": _K,
        "Riwayat Aktivitas": _U, "Update & Pengumuman": _U,
    }

    # kartu keuangan di Beranda (angka kas) hanya untuk level ini
    LIHAT_KEUANGAN = _K
    # mengelola akun Pengurus (tambah, ubah level, aktif/nonaktif)
    KELOLA_PENGURUS = _U
    # mengatur nomor WhatsApp pengurus, cadangan data, pembersihan data percobaan
    KELOLA_SISTEM = _U


    def level_pengurus(u):
        """Level akun Pengurus. Nilai kosong atau tidak dikenal dianggap Pengurus Utama (akun lama)."""
        if not u or u.get("peran") != "Pengurus":
            return None
        if SAMA_RATA:
            return UTAMA  # mode sama rata: semua Pengurus setara
        lv = u.get("level")
        return lv if lv in LEVEL else LEVEL_BAWAAN


    def boleh_halaman(u, halaman):
        lv = level_pengurus(u)
        return lv is not None and lv in HALAMAN.get(halaman, set())


    def boleh_keuangan(u): return level_pengurus(u) in LIHAT_KEUANGAN
    def boleh_kelola_pengurus(u): return level_pengurus(u) in KELOLA_PENGURUS
    def boleh_sistem(u): return level_pengurus(u) in KELOLA_SISTEM


    def menu_untuk(u, semua_menu):
        """Saring kamus menu Pengurus sesuai level akun. Urutan asli dipertahankan."""
        return {k: v for k, v in semua_menu.items() if boleh_halaman(u, k)}


    def utama_aktif(users, kecuali=None):
        """Akun Pengurus Utama yang masih aktif (opsional: tanpa akun dengan email `kecuali`)."""
        return [x for x in users if x.get("peran") == "Pengurus" and x.get("aktif") and level_pengurus(x) == UTAMA and x["email"] != kecuali]
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


izin = _modul_izin()


# ==========================================================================
# MODUL: versi  (dahulu berkas versi.py, kini digabung ke app.py; dipakai sebagai `versi.nama_fungsi`)
# ==========================================================================
def _modul_versi():
    """Nomor versi dan riwayat pembaruan EcoLedger Darling.

Daftar ini ditulis oleh tim pembuat dan hanya memuat perubahan yang benar-benar ada di kode.
Dipakai oleh halaman Pemantauan. Tambahkan entri baru di paling atas setiap kali aplikasi diperbarui
dan naikkan VERSI.
"""

    VERSI = "2.4.0"

    RIWAYAT = [
        ("2.4.0", "2026-12-18", "Navigasi lebih ringkas, scroll ke atas, dan penguatan akses Pemantau",
         ["Header halaman awal hanya menampilkan identitas aplikasi; tombol Masuk ke Aplikasi dan Baca Panduan hanya ada di bagian hero.",
          "Halaman login menampilkan identitas jenis akun yang dipilih dengan kontras tulisan yang lebih jelas; pemilihan jenis akun tetap satu kali.",
          "Setiap perpindahan halaman (menu samping maupun tombol di dalam halaman) selalu terbuka dari posisi paling atas.",
          "Sidebar menutup otomatis setelah menu dipilih hanya pada HP dan tablet; di laptop/desktop tetap terbuka.",
          "Pemantau: pemeriksaan konfigurasi Secrets yang menunjukkan bagian mana yang belum terbaca (tanpa menampilkan nilainya), daftar akun pada Tampilan Pengurus/Nasabah/Pengepul.",
          "Pemantau: penyimpanan data ke database diblokir di lapisan backend selama sesi sedang melihat tampilan baca-saja."]),
        ("2.2.0", "2026-12-09", "Metode Tabungan, Tunai, dan Sedekah; desain kartu hijau",
         ["Input Setoran punya tiga metode: Tabungan (masuk saldo), Tunai (dibayar langsung, saldo tidak bertambah), dan Sedekah (dana untuk masjid).",
          "Pembayaran Tunai dicatat dengan tanggal dan status Belum dibayar / Sudah dibayar; dapat dibatalkan bila salah catat.",
          "Menu baru Dana Sedekah: status Menunggu penyaluran / Sudah disalurkan, pencatatan penyaluran ke masjid, dan riwayatnya. Dana sedekah terpisah dari kas operasional.",
          "Net Kas diaudit ulang: dana sedekah dikurangkan, bukan dianggap keuntungan. Dashboard menambah kartu metode transaksi dan dana sedekah, semua bisa diklik.",
          "Filter periode ditambah Hari ini, Minggu ini, dan Tahun ini; laporan baru: Pembayaran tunai, Dana sedekah, Penyaluran sedekah.",
          "Nasabah boleh hanya bernama (tanpa WhatsApp, PIN, saldo awal), termasuk lewat import.",
          "Seluruh kartu memakai gradasi hijau; sidebar menutup otomatis setelah menu dipilih dan dibuka lagi dengan tombol hamburger."]),
        ("2.1.0", "2026-12-06", "Sistem login baru dan persiapan data asli",
         ["Semua akun (Pengurus, Nasabah, Pengepul) masuk dengan Nama Lengkap + Nomor WhatsApp + PIN; email tidak lagi diperlukan.",
          "Nama login tidak membedakan huruf besar/kecil dan spasi berlebih; nama asli di profil tidak berubah.",
          "Pendaftaran Nasabah dan Pengepul hanya oleh Pengurus; PIN disimpan sebagai hash, ada pembatasan percobaan masuk.",
          "Mode Demo dan data contoh dihapus; dashboard Pengurus, Nasabah, dan Pengepul tetap ada.",
          "Halaman Monitoring Aplikasi untuk tim pembuat, dengan tampilan baca-saja Pengurus, Nasabah, dan Pengepul.",
          "Alat pembersihan data percobaan dari baris perintah (dengan cadangan dan uji coba tanpa mengubah data)."]),
        ("2.0.0", "2026-12-05", "Pengembangan lanjutan",
         ["Tampilan baru yang lebih rapi dan konsisten; landing page beranimasi dengan bagian Update Terbaru.",
          "Menu Pengurus dikelompokkan; kartu dashboard dapat diklik untuk melihat rincian dengan filter periode.",
          "Panduan Penggunaan tersedia sebelum dan sesudah login.",
          "Import data Nasabah dan saldo awal dari Excel/CSV; saldo awal dicatat sebagai saldo pembuka (bukan setoran).",
          "Banyak akun Pengurus dengan tiga level hak akses dan Riwayat Aktivitas.",
          "Alat pembersihan data percobaan dengan cadangan otomatis.",
          "Halaman Pemantauan untuk tim pembuat (akun terpisah, hanya baca).",
          "Cadangan harian otomatis, pencatatan error, dan peringatan jika data belum tersimpan."]),
        ("1.x", "2026-11", "Versi sebelumnya",
         ["Nomor Nasabah otomatis, Mode Demo, Panduan Penggunaan, Notifikasi, Nomor WhatsApp, Landing page awal."]),
    ]
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


versi = _modul_versi()


# ==========================================================================
# MODUL: tema  (dahulu berkas tema.py, kini digabung ke app.py; dipakai sebagai `tema.nama_fungsi`)
# ==========================================================================
def _modul_tema():
    """Tema tampilan EcoLedger Darling (satu sumber CSS untuk seluruh aplikasi).

Sebelumnya gaya tersebar di beberapa blok <style> yang saling menimpa. Berkas ini menggabungkannya
menjadi satu sistem desain yang konsisten. Tidak ada logika bisnis di sini, hanya tampilan.

Prinsip:
  - hijau tua untuk identitas dan hal terpenting, hijau sedang untuk tombol, hijau muda untuk latar lembut,
    lime hanya sebagai aksen kecil di atas hijau tua, krem hangat mengikuti warna latar logo.
  - kartu putih bersih dengan bayangan lembut; hanya satu kartu utama per halaman yang berlatar hijau tua.
  - tulisan dasar 16 px, kontras tinggi, tombol dan kolom isian minimal 44 px (nyaman untuk pengguna lanjut usia).
  - animasi hanya fade/slide singkat; seluruhnya dimatikan bila perangkat meminta gerak dikurangi.
"""
    import re

    FONT = "@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');"

    CSS = "<style>" + FONT + """
:root{
 --forest:#123F2C;--pine:#14543B;--emerald:#21834F;--sage:#6FAE86;--mint:#E3EFE3;--mist:#F0F5EC;
 --lime:#B8E64B;--cream:#FDF9EB;--page:#F6F6EE;--card:#FFFFFF;--ink:#1D3226;--mute:#58695E;--line:#DCE4D7;
 --warn-bg:#FFF6DB;--warn-bd:#EBD790;--warn-tx:#5B4500;--bad:#A63B2B;
 --sh:0 1px 2px rgba(18,63,44,.06),0 6px 18px rgba(18,63,44,.06);--sh2:0 2px 4px rgba(18,63,44,.08),0 12px 28px rgba(18,63,44,.12);
 /* nama lama dipertahankan agar kode lama tetap bekerja */
 --g9:var(--forest);--g7:var(--emerald);--g1:var(--mint);--bg:var(--page);--bd:var(--line);--ttl:var(--forest);--sec:var(--mute);--cd:#fff;--ac:var(--emerald);--sh1:var(--sh);
}
html,body,.stApp,button,input,textarea,select{font-family:'Plus Jakarta Sans','Segoe UI',system-ui,sans-serif!important}
html{font-size:16px;-webkit-text-size-adjust:100%}
html,body{margin:0;padding:0}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:var(--page);color:var(--ink)}
[data-testid="stApp"],[data-testid="stAppViewContainer"]{margin:0;padding:0;border:0;top:0}
#MainMenu,footer,[data-testid="stDecoration"],[data-testid="stAppDeployButton"]{display:none}
header[data-testid="stHeader"]{background:transparent;border:0;box-shadow:none}
[data-testid="stExpandSidebarButton"],[data-testid="stExpandSidebarButton"] *{color:var(--forest)!important}
.block-container{max-width:1180px;padding:3.2rem 2rem 4rem}
html,body,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{max-width:100vw;overflow-x:hidden}
[data-testid="stMain"] [data-testid="stMarkdownContainer"],[data-testid="stMain"] [data-testid="stElementContainer"]{min-width:0;max-width:100%}
h1,h2,h3{color:var(--forest);letter-spacing:-.01em}
h2,h3{font-weight:700;font-size:1.1rem}
[data-testid="stMain"] p,[data-testid="stMain"] li{line-height:1.6}
a{color:var(--emerald)}
:focus-visible{outline:3px solid rgba(33,131,79,.45);outline-offset:2px}

/* ---------- judul halaman ---------- */
.hd{display:flex;justify-content:space-between;align-items:center;gap:.8rem;flex-wrap:wrap;margin-bottom:1.5rem;padding-bottom:1.1rem;border-bottom:1px solid var(--line)}
.hd h1{font-size:1.65rem;font-weight:800;color:var(--forest);margin:0;padding:0;letter-spacing:-.02em;line-height:1.2}
.hd p{margin:.35rem 0 0;color:var(--mute);font-size:.95rem;line-height:1.55}
.bc{font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;font-weight:600;color:var(--mute);margin-bottom:.4rem}
.bc b{color:var(--emerald);font-weight:700}
.hd .rt{display:inline-flex;align-items:center;gap:.45rem;font-size:.82rem;font-weight:600;color:var(--forest);background:#fff;border:1px solid var(--line);border-radius:99px;padding:.4rem .95rem}
.hd .rt::before{content:"";width:14px;height:14px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23123F2C' stroke-width='2' stroke-linecap='round'%3E%3Crect x='3' y='5' width='18' height='16' rx='3'/%3E%3Cpath d='M3 10h18M8 3v4M16 3v4'/%3E%3C/svg%3E") center/contain no-repeat}
.sec{margin:2rem 0 .8rem;display:flex;align-items:baseline;flex-wrap:wrap;gap:.4rem .7rem}
.sec b{font-size:1.08rem;font-weight:700;color:var(--forest);letter-spacing:-.005em}
.sec span{font-size:.82rem;color:var(--mute)}

/* ---------- kartu ---------- */
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.9rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:1rem 1.15rem;box-shadow:var(--sh);position:relative;overflow:hidden}
.card::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--emerald)}
.grid .card:nth-child(4n+2)::before{background:var(--sage)}
.grid .card:nth-child(4n+3)::before{background:var(--lime)}
.grid .card:nth-child(4n+4)::before{background:var(--pine)}
.card small{display:block;color:var(--mute);font-size:.82rem;font-weight:600;margin-bottom:.2rem}
.card b{display:block;font-size:1.45rem;font-weight:800;color:var(--forest);font-variant-numeric:tabular-nums;letter-spacing:-.015em;overflow-wrap:anywhere}
.card i{display:block;font-style:normal;font-size:.78rem;color:var(--mute);margin-top:.15rem}
.net{background:var(--forest);border-radius:18px;padding:1.4rem 1.7rem;color:#cfe3d6;box-shadow:var(--sh2);position:relative;overflow:hidden}
.net::after{content:"";position:absolute;right:-40px;top:-40px;width:160px;height:160px;border-radius:50%;background:radial-gradient(circle,rgba(184,230,75,.18),transparent 70%)}
.net .nt{display:flex;justify-content:space-between;align-items:center}
.net span{font-size:.9rem;font-weight:600}
.net b{display:block;font-size:2.5rem;font-weight:800;color:var(--lime);line-height:1.15;font-variant-numeric:tabular-nums;letter-spacing:-.02em;overflow-wrap:anywhere}
.net small{display:block;color:#a9cbb6;font-size:.84rem;margin-top:.3rem}
.ic{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:10px;background:var(--mint);color:var(--forest)}
.ic svg{width:18px;height:18px}

/* kartu dashboard yang bisa diklik: kartu HTML + tombol transparan yang menutupi seluruh kartu */
.st-key-kcg1,.st-key-kcg2,[class*="st-key-kcg3"],.st-key-kcg4{display:grid!important;gap:.95rem!important;margin-bottom:.2rem}
.st-key-kcg1{grid-template-columns:minmax(0,24rem)}
.st-key-kcg2{grid-template-columns:repeat(2,minmax(0,1fr))}
[class*="st-key-kcg3"]{grid-template-columns:repeat(3,minmax(0,1fr))}
.st-key-kcg4{grid-template-columns:repeat(4,minmax(0,1fr))}
[class*="st-key-kc_"]{position:relative;gap:0!important;min-width:0}
[class*="st-key-kc_"] [data-testid="stMarkdownContainer"]{margin-bottom:0!important}
[class*="st-key-kc_"]>[data-testid="stElementContainer"]:first-child{flex-shrink:0!important;height:auto!important}
[class*="st-key-kc_"]>[data-testid="stElementContainer"]:last-child{position:absolute;inset:0;z-index:3;margin:0!important}
[class*="st-key-kc_"] .stButton,[class*="st-key-kc_"] .stButton>button{width:100%!important;height:100%!important;min-height:0!important}
[class*="st-key-kc_"] .stButton>button{background:transparent!important;border:0!important;border-radius:16px;color:transparent!important;box-shadow:none!important;cursor:pointer;padding:0}
[class*="st-key-kc_"] .stButton>button *{color:transparent!important}
[class*="st-key-kc_"] .stButton>button:focus-visible{outline:3px solid var(--emerald)!important;outline-offset:3px}
.kc{display:flex;flex-direction:column;gap:.3rem;box-sizing:border-box;min-height:8.2rem;padding:1.05rem 1.15rem;border-radius:16px;background:var(--card);border:1px solid var(--line);box-shadow:var(--sh);transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
[class*="st-key-kc_"]:hover .kc{transform:translateY(-2px);box-shadow:var(--sh2);border-color:var(--sage)}
.kc .kt{display:flex;align-items:center;gap:.6rem;font-size:.86rem;font-weight:700;color:var(--mute);line-height:1.3}
.kc b{display:block;font-size:clamp(1.3rem,2vw,1.7rem);font-weight:800;color:var(--forest);font-variant-numeric:tabular-nums;letter-spacing:-.02em;line-height:1.15;overflow-wrap:anywhere;margin-top:.25rem}
.kc .ks{font-size:.78rem;color:var(--mute);line-height:1.45}
.kc .kgo{margin-top:auto;padding-top:.45rem;font-size:.78rem;font-weight:700;color:var(--emerald)}
.kc.hero{background:var(--forest);border-color:var(--forest);box-shadow:var(--sh2)}
.kc.hero .kt,.kc.hero .ks{color:#a9cbb6}.kc.hero b{color:var(--lime)}.kc.hero .kgo{color:var(--lime)}
.kc.hero .ic{background:rgba(255,255,255,.12);color:var(--lime)}
.kc.flat .kgo{display:none}
.kc.tone-w{border-color:var(--warn-bd);background:#FFFBEB}
.kc .ic{width:32px;height:32px}.kc .ic svg{width:17px;height:17px}

/* ---------- label status, tabel, keadaan kosong ---------- */
.pill{display:inline-block;padding:.14rem .7rem;border-radius:99px;font-size:.76rem;font-weight:700;white-space:nowrap}
.p-w{background:#FFF1C4;color:#6D5000}.p-o{background:#DDF0D2;color:#1B5E2A}.p-x{background:#ECEFEA;color:#4B5A50}
.tw{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
.tbl{width:100%;border-collapse:separate;border-spacing:0;background:#fff;border:1px solid var(--line);border-radius:14px;font-size:.88rem;box-shadow:var(--sh);overflow:hidden}
.tbl th{text-align:left;color:var(--mute);font-weight:700;font-size:.74rem;letter-spacing:.03em;padding:.65rem .9rem;border-bottom:1px solid var(--line);background:#F7FAF4}
.tbl td{padding:.65rem .9rem;border-bottom:1px solid #E9EFE5}.tbl tr:last-child td{border-bottom:0}.tbl .r{text-align:right;font-variant-numeric:tabular-nums}
.tbl tr:hover td{background:#FAFCF8}
.empty{background:#fff;border:1px dashed #BFCFBB;border-radius:14px;padding:1.4rem;text-align:center;color:var(--mute);font-size:.92rem}
.es{display:flex;flex-direction:column;align-items:center;text-align:center;padding:2.2rem 1.4rem;margin-top:.5rem;background:#fff;border:1px dashed #BFCFBB;border-radius:16px}
.es .ic{width:52px;height:52px;border-radius:14px;margin-bottom:.9rem}.es .ic svg{width:25px;height:25px}
.es b{font-size:1.02rem;font-weight:700;color:var(--forest)}
.es p{margin:.35rem 0 0;max-width:30rem;font-size:.9rem;line-height:1.6;color:var(--mute)}
.notice{background:var(--warn-bg);border:1px solid var(--warn-bd);border-radius:14px;padding:.8rem 1.05rem;margin:.6rem 0;font-size:.92rem;color:var(--warn-tx)}
.notice b{color:var(--warn-tx)}.notice .tw{margin-top:.55rem}
.ro{background:var(--warn-bg);color:var(--warn-tx);border-radius:12px;padding:.45rem .95rem;font-size:.84rem;margin-bottom:.8rem}
.ro.ro-bar{display:flex;flex-wrap:wrap;align-items:baseline;gap:.25rem .6rem;border:1px solid var(--warn-bd);padding:.6rem 1rem;line-height:1.45;margin:0 0 .7rem}
.ro.ro-bar b{font-size:.72rem;letter-spacing:.06em;background:#7a5600;color:#fff3cf;border-radius:99px;padding:.1rem .6rem}
.bar{height:6px;background:var(--mint);border-radius:9px;margin-top:.55rem}.bar i{display:block;height:100%;background:var(--emerald);border-radius:9px}
.brand{font-weight:800;font-size:1.25rem;color:var(--forest)}.brand span{display:block;font-weight:500;font-size:.75rem;color:var(--mute)}
.chip{display:inline-block;background:rgba(184,230,75,.18);color:var(--lime)!important;border-radius:99px;font-size:.72rem;font-weight:700;padding:.15rem .7rem;margin:.1rem 0 .7rem}

/* ---------- komponen bawaan Streamlit ---------- */
[data-testid="stWidgetLabel"] p{font-size:.92rem;font-weight:600;color:var(--ink)}
[data-testid="stMain"] [data-baseweb="input"],[data-testid="stMain"] [data-baseweb="base-input"],[data-testid="stMain"] [data-baseweb="select"]>div,[data-testid="stMain"] [data-baseweb="textarea"]{background:#fff;border-color:#C9D6C5;border-radius:10px}
[data-testid="stMain"] [data-baseweb="input"] input,[data-testid="stMain"] [data-baseweb="select"] input{min-height:2.6rem}
[data-testid="stMain"] [data-baseweb="input"]:focus-within,[data-testid="stMain"] [data-baseweb="select"]>div:focus-within{border-color:var(--emerald);box-shadow:0 0 0 3px rgba(33,131,79,.15)}
.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button,.stLinkButton>a{border-radius:10px;font-weight:700;min-height:2.8rem;transition:background-color .15s ease,box-shadow .15s ease,transform .15s ease}
[data-testid="stMain"] [data-testid="stBaseButton-primary"],[data-testid="stMain"] [data-testid="stBaseButton-primaryFormSubmit"]{background:var(--emerald);color:#fff;border:0}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover,[data-testid="stMain"] [data-testid="stBaseButton-primaryFormSubmit"]:hover{background:var(--forest);color:#fff;box-shadow:0 4px 12px rgba(18,63,44,.22)}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:disabled{background:#CFD9CC;color:#fff;box-shadow:none}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"],[data-testid="stMain"] [data-testid="stBaseButton-secondaryFormSubmit"]{background:#fff;color:var(--forest);border:1px solid #B7CBB4}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover{background:var(--mist);color:var(--forest);border-color:var(--emerald)}
[data-testid="stMain"] [data-testid="stBaseButton-tertiary"]{color:var(--forest)}
[data-testid="stMain"] [data-testid="stPlotlyChart"],[data-testid="stMain"] [data-testid="stDataFrame"]{background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden;box-shadow:var(--sh)}
[data-testid="stMain"] [data-testid="stPlotlyChart"]{padding:.5rem .4rem .2rem}
[data-testid="stMain"] [data-testid="stExpander"],[class*="st-key-trx"],[class*="st-key-wrq"],[class*="st-key-opsi"],[class*="st-key-jbox"],[class*="st-key-rolebox"],[class*="st-key-loginbox"],[class*="st-key-kartu"]{background:#fff!important;border:1px solid var(--line)!important;border-radius:14px;box-shadow:var(--sh);color:var(--ink)}
[data-testid="stMain"] [data-testid="stExpander"] summary{font-weight:600}
[class*="st-key-rolebox"]{background:var(--mist)!important}
[data-testid="stCaptionContainer"]{color:var(--mute)!important}
[data-testid="stMain"] [data-testid="stTabs"] [data-baseweb="tab-list"]{gap:.25rem;border-bottom:1px solid var(--line)}
[data-testid="stMain"] [data-testid="stTabs"] button[role="tab"]{font-weight:600;color:var(--mute);min-height:2.8rem;padding:.4rem 1rem}
[data-testid="stMain"] [data-testid="stTabs"] button[role="tab"][aria-selected="true"]{color:var(--forest)}
[data-testid="stMain"] [data-testid="stTabs"] [data-baseweb="tab-highlight"]{background:var(--emerald);height:3px}
[data-testid="stMain"] [data-testid="stButtonGroup"]{display:inline-flex;background:var(--mint);border:1px solid var(--line);border-radius:12px;padding:3px;gap:2px;width:auto;max-width:100%;flex-wrap:wrap}
[data-testid="stMain"] [data-testid="stButtonGroup"] button{background:transparent!important;border:0!important;border-radius:9px;color:var(--forest)!important;font-weight:600;min-height:2.2rem;padding:.2rem 1rem;box-shadow:none}
[data-testid="stMain"] [data-testid="stButtonGroup"] button:hover{background:rgba(255,255,255,.6)!important}
[data-testid="stMain"] [data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"],[data-testid="stMain"] [data-testid="stButtonGroup"] button[kind="segmented_controlActive"],[data-testid="stMain"] [data-testid="stButtonGroup"] button[aria-pressed="true"],[data-testid="stMain"] [data-testid="stButtonGroup"] button[aria-checked="true"]{background:var(--forest)!important;color:#fff!important;box-shadow:0 1px 3px rgba(18,63,44,.25)}
[data-testid="stMain"] [data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"] *,[data-testid="stMain"] [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] *,[data-testid="stMain"] [data-testid="stButtonGroup"] button[aria-pressed="true"] *,[data-testid="stMain"] [data-testid="stButtonGroup"] button[aria-checked="true"] *{color:#fff!important}
[class*="st-key-srow"]{border-bottom:1px solid var(--line)}
[class*="st-key-ntfu"],[class*="st-key-ntfr"]{border-radius:14px;box-shadow:var(--sh);margin-bottom:.2rem;overflow-wrap:anywhere}
[class*="st-key-ntfu"]{background:#fff!important;border:1px solid var(--line)!important;border-left:5px solid var(--emerald)!important;color:var(--ink)}
[class*="st-key-ntfr"]{background:#F7FAF5!important;border:1px solid var(--line)!important;color:var(--mute)}
.lg{text-align:center;margin:.2rem 0 1.1rem}
.lg img{display:block;width:150px;max-width:52%;height:auto;aspect-ratio:1/1;object-fit:contain;border-radius:20px;margin:0 auto .5rem}
.lg b{display:block;font-size:1.3rem;font-weight:800;color:var(--forest);line-height:1.25}
.lg span{display:block;margin-top:.2rem;font-size:.92rem;color:var(--mute)}
.lg em{display:block;margin-top:.45rem;font-style:normal;font-size:.82rem;color:var(--mute)}
.lg i{display:block;margin-top:.55rem;font-style:normal;font-size:.8rem;color:var(--mute)}
.lgt{font-size:.82rem;font-weight:700;color:var(--mute);margin:.2rem 0 .4rem}
[class*="st-key-barx"]{margin-bottom:.5rem}
[class*="st-key-barx"] [data-testid="stButtonGroup"]{max-width:100%;flex-wrap:wrap}
.st-key-barx_bantu{height:0;margin:0 0 -1rem;position:relative;z-index:5;overflow:visible}
.st-key-barx_bantu>.stElementContainer{position:absolute;right:0;top:.1rem;width:auto}
.st-key-barx_bantu .stButton>button,.st-key-pnd_hal .stButton>button{min-height:1.9rem;padding:.1rem .55rem;color:var(--forest)}
[data-testid="stMain"] .stElementContainer:has(style:only-child){margin-bottom:-1rem}
@media(min-width:641px){[data-testid="stMainBlockContainer"].block-container{padding-top:3.5rem!important}}
.st-key-detailbar{margin-bottom:.3rem}
.ringkas{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:.8rem;margin:.4rem 0 1rem}
.rumus{background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:var(--sh);padding:1rem 1.2rem;margin:.4rem 0 1rem}
.rumus .rw{display:flex;justify-content:space-between;gap:1rem;padding:.5rem 0;border-bottom:1px dashed var(--line);font-size:.95rem}
.rumus .rw:last-child{border-bottom:0}.rumus .rw b{font-variant-numeric:tabular-nums}
.rumus .rw.tot{font-size:1.1rem;font-weight:800;color:var(--forest);border-top:2px solid var(--forest);margin-top:.3rem;padding-top:.7rem}
.rumus .rw.min b{color:var(--bad)}.rumus .rw.plus b{color:var(--emerald)}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"]{background:var(--forest);top:0!important;margin:0!important;border:0!important;min-height:100vh;min-height:100dvh;--sb-pad:1rem;--sb-btn:36px;--sb-row:2.75rem;--sb-line:rgba(255,255,255,.12)}
[data-testid="stSidebar"] *{color:#e4efe8}
[data-testid="stSidebarContent"]{min-height:100vh;min-height:100dvh}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding:0;scrollbar-gutter:auto;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.28) transparent}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{box-sizing:border-box;width:100%;padding:1.1rem var(--sb-pad) .75rem}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.2rem}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"]{margin-bottom:0}
.bx{display:flex;align-items:center;gap:.75rem;box-sizing:border-box;width:100%;margin:0;padding:0 calc(var(--sb-btn) + .5rem) 1rem 0;border-bottom:1px solid var(--sb-line, rgba(255,255,255,.12))}
.bx img{flex:0 0 44px;width:44px;height:44px;object-fit:contain;background:var(--cream);border-radius:12px}
.bx div{flex:1 1 auto;min-width:0}
.bx b{display:block;color:#fff;font-size:1rem;font-weight:700;line-height:1.25}
.bx span{display:block;margin-top:.2rem;color:#a9cbb6;font-size:.7rem;line-height:1.3}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"]{position:absolute;top:calc(1.1rem + (44px - var(--sb-btn)) / 2);right:var(--sb-pad);left:auto;width:auto;height:auto;min-height:0;padding:0;margin:0;background:transparent;z-index:5}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button{display:inline-flex;align-items:center;justify-content:center;width:var(--sb-btn);height:var(--sb-btn);min-width:0;min-height:0;padding:0;margin:0;gap:0;border:0;border-radius:8px;background:transparent}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button:hover{background:rgba(255,255,255,.08)}
.me{box-sizing:border-box;width:100%;margin:0 0 .6rem;padding:1rem 0 .9rem;border-bottom:1px solid rgba(255,255,255,.12)}
.me b{display:block;color:#fff;font-size:.95rem;font-weight:700;line-height:1.35;overflow-wrap:anywhere}
.me span{display:block;margin-top:.15rem;color:#a9cbb6;font-size:.74rem;line-height:1.4}
[data-testid="stSidebar"] [data-testid="stRadio"],[data-testid="stSidebar"] [data-testid="stRadioGroup"],[data-testid="stSidebar"] [data-testid="stRadioGroup"]>div{width:100%}
[data-testid="stSidebar"] [data-testid="stRadioGroup"]{display:flex;flex-direction:column;align-items:stretch;gap:.15rem}
[data-testid="stSidebar"] [data-testid="stRadioOption"]{position:relative;overflow:hidden;display:flex;align-items:center;box-sizing:border-box;width:100%;min-height:var(--sb-row);margin:0;padding:.55rem .9rem;border-radius:10px;cursor:pointer;font-size:.95rem;font-weight:500;line-height:1.3;text-align:left;transition:background-color .2s ease}
[data-testid="stSidebar"] [data-testid="stRadioOption"]>div{display:flex;align-items:center;justify-content:flex-start;flex:1 1 auto;min-width:0}
[data-testid="stSidebar"] [data-testid="stRadioOption"]>div>div:first-child{display:none}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover{background:rgba(255,255,255,.08)}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected]{background:rgba(184,230,75,.16);font-weight:700}
[data-testid="stSidebar"] [data-testid="stRadioOption"]::before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--lime);opacity:0;transform:scaleY(.4);transition:opacity .2s ease,transform .2s ease}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected]::before{opacity:1;transform:scaleY(1)}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:focus-within{outline:none}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-focus-visible]{outline:2px solid var(--lime);outline-offset:-2px}
[data-testid="stSidebar"] [data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p{display:flex;align-items:center;gap:.75rem;margin:0;line-height:1.3;text-align:left}
[data-testid="stSidebar"] [data-testid="stRadioOption"] [role="img"],[data-testid="stSidebar"] .stButton>button [data-testid="stIconMaterial"]{flex:0 0 1.2rem;width:1.2rem!important;height:1.2rem!important;font-size:1.2rem!important;line-height:1.2rem!important;text-align:center;overflow:visible}
[data-testid="stSidebar"] .stButton>button{justify-content:flex-start;align-items:center;gap:.75rem;width:100%;min-height:var(--sb-row);padding:.55rem .9rem;border:0;border-radius:10px;background:transparent;font-size:.95rem;font-weight:500;text-align:left}
[data-testid="stSidebar"] .stButton>button,[data-testid="stSidebar"] .stButton>button *{justify-content:flex-start!important;text-align:left!important}
[data-testid="stSidebar"] .stButton>button [data-has-shortcut]{gap:.75rem}
[data-testid="stSidebar"] .stButton>button [data-has-shortcut]>span:first-child{flex:0 0 1.2rem;width:1.2rem}
[data-testid="stSidebar"] .stButton>button [data-testid="stMarkdownContainer"]{flex:1 1 auto;width:auto}
[data-testid="stSidebar"] .stButton>button p{margin:0}
[data-testid="stSidebar"] .stButton>button:hover{background:rgba(255,255,255,.08)}

/* ---------- responsif: tablet (<=1024px) dan HP (<=640px) ---------- */
@media(max-width:1024px){
 .block-container{max-width:100%;padding:3.4rem 1.2rem 3rem}
 [data-testid="stSidebar"][aria-expanded="true"]{width:min(18rem,88vw)!important;min-width:0!important;max-width:88vw!important}
 [data-testid="stExpandSidebarButton"]{background:#fff;border:1px solid var(--line);border-radius:10px;min-width:44px;min-height:44px;box-shadow:var(--sh)}
 [data-testid="stSidebar"]{--sb-btn:44px;--sb-row:2.9rem}
 [class*="st-key-kcg3"],.st-key-kcg4{grid-template-columns:repeat(2,minmax(0,1fr))}
 [class*="st-key-kcg3"] [class*="st-key-kc_"]:first-child,.st-key-kcg4 [class*="st-key-kc_"]:first-child{grid-column:1/-1}
 [data-testid="stMain"] [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.7rem!important}
 [data-testid="stMain"] [data-testid="stColumn"]{flex:1 1 calc(50% - .7rem)!important;min-width:calc(50% - .7rem)!important;width:auto!important}
 [data-testid="stMain"] .stButton>button,[data-testid="stMain"] .stDownloadButton>button,[data-testid="stMain"] .stFormSubmitButton>button{min-height:2.9rem}
 [data-testid="stMain"] [data-baseweb="input"] input,[data-testid="stMain"] [data-baseweb="select"] input,[data-testid="stMain"] textarea{font-size:16px}
}
@media(max-width:640px){
 .block-container{padding:3.4rem .8rem 2.5rem}
 .hd{align-items:flex-start;margin-bottom:1rem}.hd .rt{align-self:flex-start}.hd h1{font-size:1.4rem}.hd p{font-size:.9rem}
 .grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem}
 .card{padding:.8rem .9rem}.card b{font-size:1.1rem}.card small{font-size:.76rem}
 .net{padding:1.15rem 1.15rem}.net b{font-size:2.1rem}
 .st-key-kcg1,.st-key-kcg2,[class*="st-key-kcg3"],.st-key-kcg4{gap:.6rem!important}
 .st-key-kcg1,[class*="st-key-kcg3"],.st-key-kcg4{grid-template-columns:minmax(0,1fr)}  /* HP: satu kartu per baris agar angka besar dan mudah dibaca */
 [class*="st-key-kcg3"],.st-key-kcg4{row-gap:.8rem!important}
 .kc{padding:.85rem .9rem;min-height:7.4rem}.kc b{font-size:1.15rem}.kc .kt{font-size:.78rem}.kc .ic{width:28px;height:28px}
 .tbl{font-size:.82rem;min-width:30rem}.tbl th,.tbl td{white-space:nowrap;padding:.55rem .7rem}
 [data-testid="stMain"] [data-testid="stColumn"]{flex:1 1 100%!important;min-width:100%!important}
 [class*="st-key-srow"]{background:#fff;border:1px solid var(--line);border-radius:14px;padding:.7rem .75rem .5rem;margin-bottom:.6rem;box-shadow:var(--sh)}
 [class*="st-key-srow"] [data-testid="stHorizontalBlock"]{gap:.5rem!important}
 [data-testid="stMain"] .stButton>button,[data-testid="stMain"] .stDownloadButton>button{width:100%}
 [class*="st-key-loginbox"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:.4rem!important}
 [class*="st-key-loginbox"] [data-testid="stColumn"]{flex:1 1 0!important;min-width:0!important}
 [class*="st-key-loginbox"] .stButton>button{padding:.3rem .25rem;font-size:.78rem;gap:.2rem}
 [class*="st-key-loginbox"] [data-testid="stColumn"] .stButton>button p{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
 .lg img{width:130px;max-width:46%}.lg b{font-size:1.15rem}
 .es{padding:1.6rem 1rem}
 .ro.ro-bar{font-size:.8rem}
 [class*="st-key-barx"] [data-testid="stHorizontalBlock"]{gap:.4rem!important}
 .st-key-barx_bantu>.stElementContainer{top:-2.3rem}
 [data-testid="stMain"] [data-testid="stPlotlyChart"]{max-width:100%}
 [data-testid="stMain"] [data-testid="stTabs"] button[role="tab"]{padding:.4rem .7rem;font-size:.88rem}
}
@media(max-width:380px){.block-container{padding:3.4rem .6rem 2.5rem}.kc b{font-size:1.02rem}.hd h1{font-size:1.25rem}}

/* ======================================================================
   v2.2: SEMUA kartu memakai gradasi hijau (tua, emerald, lembut). Tulisan putih/hijau muda berkontras tinggi di kartu tua;
   kartu yang memuat formulir (expander, wadah berbingkai) memakai gradasi hijau lembut dengan tulisan gelap agar isian tetap terbaca.
   Ujung gradasi terang sengaja dibatasi (#26835A) supaya tulisan putih tetap kontras >= 4,5:1.
   ====================================================================== */
:root{
 --gr-a:linear-gradient(135deg,#0F4A33 0%,#1A6B47 58%,#26835A 100%);
 --gr-b:linear-gradient(135deg,#14543B 0%,#1E7A4E 60%,#278558 100%);
 --gr-c:linear-gradient(135deg,#0B3D2B 0%,#13603F 55%,#24805A 100%);
 --gr-hero:linear-gradient(135deg,#08301F 0%,#0F4A33 50%,#1A6B47 100%);
 --gr-soft:linear-gradient(145deg,#E3F0E4 0%,#EEF6EA 55%,#F7FAF3 100%);
 --gr-soft2:linear-gradient(145deg,#D6EBDB 0%,#E6F2E3 100%);
 --on-g:#FFFFFF;--on-g2:#D6EDDF;--on-g3:#C3E3D0;
 --kilau:radial-gradient(circle at 100% 0%,rgba(184,230,75,.20),transparent 55%);
}
/* kartu tua */
.card,.kc,.net,.rumus,.es,.empty,.lp-mf,.lp-user,.lp-nw,.lp-kosong,[class*="st-key-lp_k_"],[data-testid="stMetric"]{
 background:var(--kilau),var(--gr-a)!important;border:1px solid rgba(255,255,255,.10)!important;border-radius:18px!important;
 box-shadow:0 2px 4px rgba(11,61,43,.12),0 10px 24px rgba(11,61,43,.16)!important;color:var(--on-g)!important;
 transition:transform .2s ease,box-shadow .2s ease,filter .2s ease}
.grid .card:nth-child(3n+2),.lp-manfaat>:nth-child(3n+2),.lp-berita>:nth-child(3n+2),[class*="st-key-kcg"]>:nth-child(3n+2) .kc{background:var(--kilau),var(--gr-b)!important}
.grid .card:nth-child(3n+3),.lp-manfaat>:nth-child(3n+3),.lp-berita>:nth-child(3n+3),[class*="st-key-kcg"]>:nth-child(3n+3) .kc{background:var(--kilau),var(--gr-c)!important}
.kc.hero,.net{background:var(--kilau),var(--gr-hero)!important}
.card:hover,.lp-mf:hover,.lp-user:hover,.lp-nw:hover,[data-testid="stMetric"]:hover{transform:translateY(-3px);box-shadow:0 4px 8px rgba(11,61,43,.14),0 16px 32px rgba(11,61,43,.22)!important;filter:brightness(1.05)}
[class*="st-key-kc_"]:hover .kc{filter:brightness(1.06);border-color:rgba(184,230,75,.45)!important}
.card::before,.lp-user::before{background:var(--lime)!important;opacity:.85}
/* tulisan pada kartu tua */
.card small,.kc .kt,.kc .ks,.net span,.net small,.es p,.empty,.lp-mf div div,.lp-user div,.lp-nw p,.lp-nw .nm,.lp-kosong,[data-testid="stMetricLabel"],[data-testid="stMetricLabel"] *{color:var(--on-g2)!important}
.card b,.kc b,.es b,.lp-mf b,.lp-user b,.lp-nw b,.lp-kosong b,[data-testid="stMetricValue"],[data-testid="stMetricValue"] *{color:var(--on-g)!important}
.card i,.kc .kgo{color:var(--on-g3)!important}.kc .kgo,.net b,.kc.hero b{color:var(--lime)!important}
.kc .ic,.es .ic,.lp-ic,.lp-mf .lp-ic{background:rgba(255,255,255,.16)!important;color:#fff!important;box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)}
.kc .ic svg,.es .ic svg,.lp-ic svg{stroke:#fff}
.kc.hero .ic{color:var(--lime)!important}.kc.hero .ic svg{stroke:var(--lime)}
.kc.tone-w{background:linear-gradient(135deg,#6B4F00,#8A6A0A)!important}
.lp-nw .nk{background:rgba(255,255,255,.16)!important;color:#fff!important}
.es,.empty{border-style:solid!important}
.rumus .rw{border-bottom-color:rgba(255,255,255,.22)!important;color:var(--on-g2)}.rumus .rw b{color:#fff}
.rumus .rw.plus b{color:var(--lime)!important}.rumus .rw.min b{color:#FFC7BB!important}
.rumus .rw.tot{color:#fff!important;border-top-color:rgba(255,255,255,.55)!important}.rumus .rw.tot b{color:var(--lime)!important}
.lp-foot{background:var(--kilau),var(--gr-hero)!important;box-shadow:0 12px 28px rgba(11,61,43,.22)}
/* tabel: kepala bergradasi hijau */
.tbl{border-radius:16px!important}
.tbl th{background:var(--gr-b)!important;color:#fff!important;border-bottom:0!important}
.tbl tr:hover td{background:#F0F7EE!important}
/* kartu yang memuat formulir/isian: gradasi hijau lembut, tulisan gelap */
[data-testid="stMain"] [data-testid="stExpander"],[class*="st-key-trx"],[class*="st-key-wrq"],[class*="st-key-opsi"],[class*="st-key-jbox"],[class*="st-key-loginbox"],[class*="st-key-kartu"],[class*="st-key-srow"],[class*="st-key-jrow"]{
 background:var(--gr-soft)!important;border:1px solid #BFD6C0!important;border-radius:18px!important;box-shadow:0 1px 3px rgba(18,63,44,.08),0 8px 20px rgba(18,63,44,.08)!important;transition:box-shadow .2s ease,transform .2s ease}
[data-testid="stMain"] [data-testid="stExpander"]:hover,[class*="st-key-trx"]:hover,[class*="st-key-wrq"]:hover,[class*="st-key-opsi"]:hover,[class*="st-key-kartu"]:hover{box-shadow:0 3px 6px rgba(18,63,44,.10),0 14px 28px rgba(18,63,44,.14)!important;transform:translateY(-1px)}
[data-testid="stMain"] [data-testid="stExpander"] details>summary{background:var(--gr-b);color:#fff!important;border-radius:17px 17px 0 0;padding:.7rem 1rem}
[data-testid="stMain"] [data-testid="stExpander"] details:not([open])>summary{border-radius:17px}
[data-testid="stMain"] [data-testid="stExpander"] details>summary *{color:#fff!important}
[data-testid="stMain"] [data-testid="stExpander"] details>summary:hover{filter:brightness(1.08)}
[class*="st-key-rolebox"]{background:var(--gr-soft2)!important}
[class*="st-key-ntfu"]{background:var(--gr-soft2)!important;border:1px solid #A9CDB2!important;border-left:6px solid var(--emerald)!important;border-radius:16px!important}
[class*="st-key-ntfr"]{background:var(--gr-soft)!important;border:1px solid #CFE0D0!important;border-radius:16px!important}
[data-testid="stMain"] [data-testid="stPlotlyChart"],[data-testid="stMain"] [data-testid="stDataFrame"]{background:var(--gr-soft)!important;border:1px solid #BFD6C0!important;border-radius:18px!important}
/* tombol hamburger untuk membuka kembali sidebar */
[data-testid="stExpandSidebarButton"]{position:fixed!important;top:.7rem;left:.7rem;z-index:1000002;width:46px;height:46px;min-width:46px;min-height:46px;border-radius:14px!important;background:var(--gr-hero)!important;border:1px solid rgba(255,255,255,.18)!important;box-shadow:0 4px 14px rgba(11,61,43,.35)!important;display:flex!important;align-items:center;justify-content:center;padding:0!important;transition:transform .15s ease}
[data-testid="stExpandSidebarButton"]:hover{transform:scale(1.06)}
[data-testid="stExpandSidebarButton"] *{display:none!important}
[data-testid="stExpandSidebarButton"]::before{content:"";display:block;width:22px;height:16px;background:linear-gradient(#fff 0 0) 0 0/100% 2.5px no-repeat,linear-gradient(#fff 0 0) 0 50%/100% 2.5px no-repeat,linear-gradient(#fff 0 0) 0 100%/100% 2.5px no-repeat}
[data-testid="stExpandSidebarButton"]:focus-visible{outline:3px solid var(--lime)!important;outline-offset:2px}
@media(max-width:1024px){.block-container{padding-top:4.4rem!important}}
@media(max-width:640px){.card b{font-size:1.1rem}.kc{min-height:7.4rem}}
/* ======================================================================
   v2.5: Rincian Sampah (Input Setoran dan Kelola Setoran). Tiap baris = satu wadah (kunci srow...) berisi 4 elemen BERURUTAN:
   (1) pilihan jenis, (2) jumlah, (3) info harga, (4) tombol Hapus. Ditata dengan CSS grid (bukan kolom Streamlit) supaya
   sejajar, tinggi kontrol sama (2,75 rem), dan tidak bertumpuk. HP: jenis penuh / jumlah + Hapus / info harga.
   ====================================================================== */
:root{--ctl:2.75rem}
.sr-head{display:none}
.stElementContainer:has(.sr-head){display:none}
[class*="st-key-srow"]{display:grid!important;align-items:center;gap:.6rem .8rem!important;padding:.8rem .95rem!important;margin-bottom:.1rem;
 grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"jenis jenis" "qty hapus" "info info"}
[class*="st-key-srow"]>.stElementContainer{min-width:0;width:auto!important;margin:0!important}
[class*="st-key-srow"]>.stElementContainer:nth-child(1){grid-area:jenis}
[class*="st-key-srow"]>.stElementContainer:nth-child(2){grid-area:qty}
[class*="st-key-srow"]>.stElementContainer:nth-child(3){grid-area:info}
[class*="st-key-srow"]>.stElementContainer:nth-child(4){grid-area:hapus;justify-self:end}
[class*="st-key-srow"] [data-testid="stSelectbox"]>div:not([data-testid]),[class*="st-key-srow"] [data-testid="stSelectbox"] [role="group"],[class*="st-key-srow"] [data-testid="stNumberInputContainer"]{min-height:var(--ctl);height:var(--ctl);box-sizing:border-box}
[class*="st-key-srow"] [data-testid="stNumberInputField"]{height:100%;min-height:0;font-variant-numeric:tabular-nums;font-weight:600;padding-right:.4rem}
[class*="st-key-srow"] [data-testid="stSelectbox"] input{min-height:0;height:100%}
[class*="st-key-srow"] [data-testid="InputInstructions"]{display:none!important}
[class*="st-key-srow"] [data-testid="stMarkdownContainer"]{margin-bottom:0!important}
[class*="st-key-srow"] [data-testid="stNumberInputStepDown"],[class*="st-key-srow"] [data-testid="stNumberInputStepUp"]{
 width:2.6rem;height:100%;min-height:0;border-left:1px solid #C9D6C5;background:#F1F6EE;color:var(--forest);cursor:pointer}
[class*="st-key-srow"] [data-testid="stNumberInputStepDown"]:hover:not(:disabled),[class*="st-key-srow"] [data-testid="stNumberInputStepUp"]:hover:not(:disabled){background:var(--mint)}
[class*="st-key-srow"] [data-testid="stNumberInputStepDown"] svg,[class*="st-key-srow"] [data-testid="stNumberInputStepUp"] svg{width:.8rem;height:.8rem}
[class*="st-key-srow"] [data-testid="stNumberInputStepDown"]:disabled{opacity:.45;cursor:not-allowed}
.sr-info{display:flex;flex-direction:row;justify-content:space-between;align-items:baseline;gap:.2rem .8rem;flex-wrap:wrap;margin:0;padding:.05rem .15rem;line-height:1.3}
.sr-info .sr-h{font-weight:700;font-size:.95rem;color:var(--forest);font-variant-numeric:tabular-nums}
.sr-info .sr-h em{font-style:normal;font-weight:500;color:var(--mute)}
.sr-info .sr-s{font-size:.85rem;color:var(--mute);font-variant-numeric:tabular-nums}
.sr-info .sr-s b{color:#1B6B3F;font-weight:800;font-size:.95rem}
.sr-info.sr-kosong .sr-h{color:var(--mute);font-weight:600}
[class*="st-key-srow"] .stButton>button{width:auto!important;min-height:var(--ctl);padding:0 1rem;gap:.35rem;font-weight:700;color:#8E3326;background:#fff;border:1px solid #E3C5BE}
[class*="st-key-srow"] .stButton>button p{color:#8E3326;white-space:nowrap}
[class*="st-key-srow"] .stButton>button:hover{background:#FCEEEB;border-color:#C9786B;color:#8E3326}
[class*="st-key-srow"] .stButton>button [data-testid="stIconMaterial"]{font-size:1.15rem;width:1.15rem;height:1.15rem}
/* tombol Tambah Item (sekunder tegas) dan Jenis baru (tersier, garis putus-putus), berjajar rapi, seukuran */
[class*="st-key-barisbtn"]{display:flex!important;flex-direction:row!important;flex-wrap:wrap;align-items:center;gap:.6rem!important;margin:.3rem 0 .5rem}
[class*="st-key-barisbtn"]>.stElementContainer{width:auto!important;flex:0 0 auto;margin:0!important}
[class*="st-key-barisbtn"] .stButton>button{width:auto!important;min-height:var(--ctl);padding:0 1.2rem;gap:.4rem}
[data-testid="stMain"] [class*="st-key-barisbtn_add"] [data-testid="stBaseButton-secondary"]{background:var(--mint);border:1px solid var(--emerald);color:var(--forest);font-weight:800}
[data-testid="stMain"] [class*="st-key-barisbtn_add"] [data-testid="stBaseButton-secondary"]:hover{background:#D3E8D5;border-color:var(--forest)}
[data-testid="stMain"] [class*="st-key-barisbtn_add"] [data-testid="stBaseButton-tertiary"]{background:transparent;border:1px dashed #86A98D;color:#1B6B3F;font-weight:700}
[data-testid="stMain"] [class*="st-key-barisbtn_add"] [data-testid="stBaseButton-tertiary"]:hover{background:var(--mist);border-color:var(--emerald);color:var(--forest)}
[class*="st-key-jbox"]{padding:1rem 1.1rem!important}
@media(min-width:641px) and (max-width:779px){
 [class*="st-key-srow"]{grid-template-columns:minmax(0,1fr) minmax(10rem,12rem) auto;grid-template-areas:"jenis qty hapus" "info info info"}
}
@media(min-width:780px) and (max-width:1024px),(min-width:1100px){
 [class*="st-key-srow"]{grid-template-columns:minmax(0,2.3fr) 11.5rem minmax(9.5rem,1.2fr) 6.75rem;grid-template-areas:"jenis qty info hapus"}
 [class*="st-key-srow"]>.stElementContainer:nth-child(4){justify-self:stretch}
 [class*="st-key-srow"] .stButton>button{width:100%!important;padding:0 .6rem}
 .sr-info{flex-direction:column;justify-content:center;align-items:flex-start;gap:.1rem;flex-wrap:nowrap;padding:0 .1rem}
 .stElementContainer:has(.sr-head){display:block}
 .sr-head{display:grid;grid-template-columns:minmax(0,2.3fr) 11.5rem minmax(9.5rem,1.2fr) 6.75rem;gap:.8rem;padding:0 calc(.95rem + 1px) 0;margin:0 0 -.45rem;
  font-size:.72rem;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--mute)}
 .sr-head span{min-width:0;padding-left:.1rem}
}
/* v2.5: daftar Jenis Sampah & Harga (kunci jrow): nama | satuan | harga | tombol; HP: nama + satuan, lalu harga + tombol */
[class*="st-key-jrow"]{display:grid!important;align-items:center;gap:.5rem .8rem!important;padding:.7rem .95rem!important;margin-bottom:.1rem;
 grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"nama satuan" "harga tombol"}
[class*="st-key-jrow"]>.stElementContainer{min-width:0;width:auto!important;margin:0!important}
[class*="st-key-jrow"]>.stElementContainer:nth-child(1){grid-area:nama}
[class*="st-key-jrow"]>.stElementContainer:nth-child(2){grid-area:satuan;justify-self:end;color:var(--mute)}
[class*="st-key-jrow"]>.stElementContainer:nth-child(3){grid-area:harga}
[class*="st-key-jrow"]>.stElementContainer:nth-child(4){grid-area:tombol;justify-self:end}
[class*="st-key-jrow"] [data-testid="stMarkdownContainer"]{margin-bottom:0!important}
[class*="st-key-jrow"] p{margin:0}
[class*="st-key-jrow"] [data-testid="stNumberInputContainer"]{min-height:var(--ctl);height:var(--ctl);box-sizing:border-box}
[class*="st-key-jrow"] [data-testid="stNumberInputField"]{height:100%;min-height:0;font-weight:600;font-variant-numeric:tabular-nums}
[class*="st-key-jrow"] [data-testid="InputInstructions"]{display:none!important}
[class*="st-key-jrow"] .stButton>button{width:auto!important;min-height:var(--ctl);padding:0 1rem}
@media(min-width:641px){
 [class*="st-key-jrow"]{grid-template-columns:minmax(0,2fr) 9rem minmax(10rem,1.4fr) 9rem;grid-template-areas:"nama satuan harga tombol"}
 [class*="st-key-jrow"]>.stElementContainer:nth-child(2){justify-self:start}
 [class*="st-key-jrow"]>.stElementContainer:nth-child(4){justify-self:stretch}
 [class*="st-key-jrow"] .stButton>button{width:100%!important}
}
.grid{margin-bottom:.9rem}
/* judul bagian seragam (sebelumnya st.header/st.subheader lebih besar daripada judul bagian lain) dan keterangan berkontras cukup */
[data-testid="stMain"] h2,[data-testid="stMain"] h3{font-size:1.15rem!important;font-weight:700!important;line-height:1.3!important;color:var(--forest)!important;padding:.4rem 0 .2rem!important}
[data-testid="stMain"] [data-testid="stCaptionContainer"],[data-testid="stMain"] [data-testid="stCaptionContainer"] *{color:#4A5B50!important;opacity:1!important}
@media(max-width:640px){.grid .card:last-child:nth-child(odd){grid-column:1/-1}}
@media(max-width:640px){
 [class*="st-key-srow"]{padding:.75rem .75rem!important}
 [class*="st-key-barisbtn"]>.stElementContainer{flex:1 1 0}
 [class*="st-key-barisbtn"] .stButton>button{width:100%!important;padding:0 .6rem}
}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>"""


    # ---------- judul kelompok pada menu samping ----------
    # Streamlit hanya punya satu widget radio untuk menu, jadi judul kelompok dibuat dengan CSS: setiap
    # item pertama dalam kelompok diberi judul kecil (::before) di atasnya. Teks dicetak lewat konten CSS
    # dan sudah dibersihkan dari karakter selain huruf, angka, spasi, &, dan tanda hubung.
    def css_kelompok_menu(nama_menu, kelompok):
        """nama_menu: daftar nama menu sesuai urutan tampil. kelompok: {nama menu pertama kelompok: judul kelompok}."""
        aturan = []
        for i, nama in enumerate(nama_menu, 1):
            judul = kelompok.get(nama)
            if not judul:
                continue
            j = re.sub(r"[^A-Za-z0-9 &\-]", "", judul).upper()
            margin = "0" if i == 1 else ".7rem"
            aturan.append(f'[data-testid="stSidebar"] [data-testid="stRadioGroup"]>div:nth-child({i})::before'
                          f'{{content:"{j}";display:block;margin:{margin} 0 .25rem .9rem;font-size:.66rem;font-weight:700;letter-spacing:.09em;color:#8db79c}}')
        return "<style>" + "".join(aturan) + "</style>"


    # ---------- halaman awal (landing) ----------
    CSS_LANDING = """<style>
@keyframes naik{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
@keyframes mengambang{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-10px) rotate(3deg)}}
@keyframes berputar{to{transform:rotate(360deg)}}
@keyframes muncul{from{opacity:0}to{opacity:1}}
.lp-brand{display:flex;align-items:center;gap:.75rem;min-width:0}
.lp-brand img{flex:0 0 auto;width:48px;height:48px;object-fit:contain;background:var(--cream);border-radius:13px;border:1px solid var(--line)}
.lp-brand b{display:block;font-size:1.08rem;font-weight:800;color:var(--forest);line-height:1.2;letter-spacing:-.01em}
.lp-brand span{display:block;margin-top:.15rem;font-size:.78rem;color:var(--mute);line-height:1.3}
.st-key-lp_head{display:flex!important;flex-direction:row!important;align-items:center!important;justify-content:space-between;gap:.8rem!important;margin-bottom:1.2rem}
.st-key-lp_head>div:first-child{flex:1 1 auto;min-width:0;width:auto!important}
.st-key-lp_head>div:not(:first-child){flex:0 0 auto;width:auto!important}
.st-key-lp_head .stButton>button{width:auto}
.st-key-lp_hero{position:relative;overflow:hidden;border-radius:24px;padding:3.2rem 3.2rem 3rem!important;gap:0!important;background:var(--forest);isolation:isolate}
.st-key-lp_hero::before{content:"";position:absolute;inset:0;z-index:-1;background:radial-gradient(60% 80% at 100% 0%,rgba(184,230,75,.20),transparent 60%),radial-gradient(50% 70% at 0% 100%,rgba(111,174,134,.22),transparent 65%)}
.lp-daun{position:absolute;z-index:-1;color:rgba(184,230,75,.16);pointer-events:none}
.lp-daun svg{width:100%;height:100%}
.lp-d1{width:150px;height:150px;right:34%;top:-26px;animation:mengambang 9s ease-in-out infinite}
.lp-d2{width:90px;height:90px;left:46%;bottom:18px;color:rgba(255,255,255,.10);animation:mengambang 11s ease-in-out -3s infinite}
.lp-d3{width:210px;height:210px;right:-48px;bottom:-60px;color:rgba(255,255,255,.07);animation:berputar 90s linear infinite}
.lp-hero-in{display:flex;align-items:center;justify-content:space-between;gap:2.4rem;margin-bottom:1.9rem}
.lp-hero-tx{flex:1 1 auto;min-width:0;max-width:40rem}
.lp-kicker{display:inline-block;margin-bottom:1rem;padding:.25rem .8rem;border-radius:99px;background:rgba(184,230,75,.16);color:var(--lime);font-size:.78rem;font-weight:700;letter-spacing:.04em;animation:naik .7s ease both}
.lp-h1{font-size:clamp(2rem,4.6vw,3.1rem);font-weight:800;line-height:1.12;letter-spacing:-.03em;color:#fff;margin:0 0 1.1rem;animation:naik .8s .08s ease both}
.lp-lead{font-size:1.08rem;line-height:1.75;color:#d7eadf;margin:0;animation:naik .8s .2s ease both}
.lp-hero-logo{flex:0 0 auto;animation:naik .9s .25s ease both}
.lp-hero-logo img{display:block;width:clamp(150px,20vw,230px);aspect-ratio:1/1;object-fit:contain;background:var(--cream);border-radius:26px;box-shadow:0 14px 36px rgba(0,0,0,.30);animation:mengambang 8s ease-in-out infinite}
.st-key-lp_cta{display:flex!important;flex-direction:row!important;flex-wrap:wrap;gap:.8rem!important;animation:naik .8s .35s ease both}
.st-key-lp_cta>div{width:auto!important;flex:0 0 auto}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"]{background:var(--lime);color:var(--forest);font-weight:800;border-radius:12px;min-height:3.2rem;padding:.6rem 1.8rem;font-size:1.02rem;box-shadow:0 6px 18px rgba(0,0,0,.2)}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"] p{color:var(--forest);font-weight:800}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"]:hover{background:#CBF26A;color:var(--forest);transform:translateY(-2px)}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"]{background:transparent;color:#fff;border:1px solid rgba(255,255,255,.45);min-height:3.2rem;padding:.6rem 1.5rem}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"] p{color:#fff}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"]:hover{background:rgba(255,255,255,.1);border-color:#fff;color:#fff}
.lp-sec{margin-top:4rem}
.lp-sec.lp-split{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.7fr);gap:1.4rem 3.2rem}
.lp-eyebrow{font-size:.76rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--emerald);margin-bottom:.5rem}
.lp-h2{font-size:clamp(1.45rem,3vw,1.9rem);font-weight:800;color:var(--forest);letter-spacing:-.02em;line-height:1.25}
.lp-note{margin-top:.6rem;font-size:1rem;line-height:1.65;color:var(--mute);max-width:38rem}
.lp-body{font-size:1.04rem;line-height:1.8;color:var(--ink);max-width:44rem}
.lp-body div+div{margin-top:1rem}
.lp-ic{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;width:46px;height:46px;border-radius:13px;background:var(--mint);color:var(--forest)}
.lp-ic svg{width:23px;height:23px}
.lp-manfaat{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;margin-top:1.4rem}
.lp-mf{display:flex;gap:1rem;align-items:flex-start;padding:1.2rem;background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:var(--sh);transition:transform .2s ease,box-shadow .2s ease}
.lp-mf:hover{transform:translateY(-3px);box-shadow:var(--sh2)}
.lp-mf b{display:block;font-size:1.03rem;font-weight:700;color:var(--forest);line-height:1.35}
.lp-mf div div{margin-top:.25rem;font-size:.95rem;line-height:1.6;color:var(--mute)}
.lp-users{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.1rem;margin-top:1.4rem}
.lp-user{display:flex;flex-direction:column;gap:.7rem;border-radius:20px;padding:1.6rem 1.5rem;background:#fff;border:1px solid var(--line);box-shadow:var(--sh);position:relative;overflow:hidden;transition:transform .2s ease,box-shadow .2s ease}
.lp-user:hover{transform:translateY(-4px);box-shadow:var(--sh2)}
.lp-user::before{content:"";position:absolute;left:0;right:0;top:0;height:5px;background:var(--emerald)}
.lp-user.lp-u2::before{background:var(--sage)}.lp-user.lp-u3::before{background:var(--lime)}
.lp-user b{font-size:1.2rem;font-weight:800;color:var(--forest)}
.lp-user div{font-size:.96rem;line-height:1.7;color:var(--ink)}
.lp-berita{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:1.1rem;margin-top:1.4rem}
.lp-nw{display:flex;flex-direction:column;gap:.55rem;padding:1.3rem;background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:var(--sh);transition:transform .2s ease,box-shadow .2s ease}
.lp-nw:hover{transform:translateY(-3px);box-shadow:var(--sh2)}
.lp-nw .nm{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem .7rem;font-size:.8rem;color:var(--mute)}
.lp-nw .nk{padding:.12rem .65rem;border-radius:99px;background:var(--mint);color:var(--forest);font-weight:700;font-size:.74rem}
.lp-nw b{font-size:1.08rem;font-weight:700;color:var(--forest);line-height:1.35}
.lp-nw p{margin:0;font-size:.94rem;line-height:1.65;color:var(--ink)}
.lp-kosong{display:flex;align-items:center;gap:1rem;margin-top:1.4rem;padding:1.4rem;background:#fff;border:1px dashed #BFCFBB;border-radius:18px;color:var(--mute);font-size:.96rem;line-height:1.6}
.lp-kosong b{display:block;color:var(--forest);font-size:1rem}
.lp-foot{margin-top:4rem;padding:1.8rem 2rem;border-radius:22px;background:var(--forest);color:#cfe3d6}
.lp-foot-in{display:flex;align-items:center;gap:1.1rem;flex-wrap:wrap}
.lp-foot img{flex:0 0 auto;width:56px;height:56px;object-fit:contain;background:var(--cream);border-radius:14px}
.lp-foot div.lf{flex:1 1 16rem;min-width:0}
.lp-foot b{display:block;color:#fff;font-size:1.05rem;font-weight:800;line-height:1.3}
.lp-foot span{display:block;margin-top:.25rem;font-size:.86rem;line-height:1.6}
.lp-copy{margin-top:1.1rem;padding-top:1rem;border-top:1px solid rgba(255,255,255,.14);font-size:.78rem;color:#9fc3ad}
.st-key-lp_pemeliharaan{margin-top:.6rem}
.st-key-lp_pemeliharaan .stButton>button{min-height:2rem;font-size:.8rem;color:var(--mute);background:transparent;border:0}
.lp-title{font-size:clamp(1.6rem,3.6vw,2.2rem);font-weight:800;color:var(--forest);letter-spacing:-.02em;line-height:1.2;margin:1.4rem 0 .6rem;animation:naik .6s ease both}
.lp-desc{font-size:1.02rem;line-height:1.7;color:var(--ink);max-width:40rem;margin-bottom:.4rem}
.st-key-lp_akun{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.1rem!important;margin-top:1.2rem}
[class*="st-key-lp_k_"]{background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:var(--sh);padding:1.5rem 1.4rem 1.4rem!important;gap:.9rem!important;transition:transform .2s ease,box-shadow .2s ease;animation:naik .6s ease both}
[class*="st-key-lp_k_"]:hover{transform:translateY(-3px);box-shadow:var(--sh2)}
[class*="st-key-lp_k_"] .stButton{margin-top:.7rem}
.lp-kt{margin-top:.8rem;font-size:1.22rem;font-weight:800;color:var(--forest);line-height:1.3}
.lp-kd{margin-top:.35rem;font-size:.95rem;line-height:1.65;color:var(--ink)}
.lp-kd i{display:block;margin-top:.45rem;font-style:normal;color:var(--mute)}
.lp-pd{max-width:46rem}
.lp-pd h4{margin:1.6rem 0 .4rem;font-size:1.1rem;color:var(--forest)}
@supports (animation-timeline:view()){
 .lp-sec,.lp-foot{animation:naik linear both;animation-timeline:view();animation-range:entry 0% entry 35%}
}
@media(max-width:900px){
 .lp-sec{margin-top:3rem}.lp-sec.lp-split{grid-template-columns:minmax(0,1fr)}
 .lp-users,.st-key-lp_akun,.lp-manfaat{grid-template-columns:minmax(0,1fr)}
 .st-key-lp_hero{padding:2.3rem 1.5rem 2.1rem!important}
 .lp-hero-logo{display:none}
}
@media(max-width:640px){
 .lp-brand img{width:42px;height:42px}.lp-brand b{font-size:1rem}
 .st-key-lp_hero{border-radius:20px;padding:1.9rem 1.2rem 1.7rem!important}
 .lp-lead{font-size:1rem}
 .lp-foot{padding:1.4rem 1.2rem;border-radius:18px}
 .st-key-lp_cta>div{width:100%!important;flex:1 1 100%}
 .st-key-lp_cta .stButton>button{width:100%}
}
@media(prefers-reduced-motion:reduce){.lp-daun,.lp-hero-logo img{animation:none!important}}
/* v2.4: penanda halaman untuk skrip navigasi tidak boleh memakan tempat */
.stElementContainer:has([data-eco-view]){display:none!important}
/* v2.4: dua tombol hero: tinggi, bentuk, ikon, dan transisi sama; hijau lime (utama) dan transparan beraksen putih (sekunder) */
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"],[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"]{
  min-height:3.2rem;padding:.6rem 1.7rem;border-radius:12px;font-size:1.02rem;font-weight:800;
  transition:background-color .22s ease,border-color .22s ease,transform .22s ease,box-shadow .22s ease}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"]{background:#B8E64B;border:1px solid #B8E64B;color:#0B3D2B}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"] p,[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"] span{color:#0B3D2B;font-weight:700}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"]{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.42);color:#fff}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"] p,[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"] span{color:#fff;font-weight:700}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"]:hover{background:rgba(255,255,255,.18);border-color:rgba(255,255,255,.75);color:#fff;transform:translateY(-2px)}
[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-primary"]:focus-visible,[data-testid="stMain"] .st-key-lp_hero [data-testid="stBaseButton-secondary"]:focus-visible{outline:3px solid #fff;outline-offset:2px}
/* v2.3: kontras tulisan pada tiga card pilihan akun (gradasi hijau tetap). Putih untuk judul, putih lembut untuk deskripsi,
   hijau sangat muda untuk keterangan, tombol lime dengan tulisan hijau tua. */
[class*="st-key-lp_k_"] .lp-kt{color:#FFFFFF!important;text-shadow:0 1px 2px rgba(5,30,20,.28)}
[class*="st-key-lp_k_"] .lp-kd{color:#EEF9F1!important}
[class*="st-key-lp_k_"] .lp-kd i{color:#F2FBF5!important;font-weight:600;opacity:1}
[class*="st-key-lp_k_"] .lp-ic{background:rgba(255,255,255,.18)!important;color:#FFFFFF!important;box-shadow:inset 0 0 0 1px rgba(255,255,255,.22)}
[class*="st-key-lp_k_"] .lp-ic svg{stroke:#FFFFFF!important}
[class*="st-key-lp_k_"] .stButton>button{background:#B8E64B!important;border:1px solid #B8E64B!important;color:#0B3D2B!important;font-weight:800;box-shadow:0 2px 6px rgba(5,30,20,.22)}
[class*="st-key-lp_k_"] .stButton>button p,[class*="st-key-lp_k_"] .stButton>button span{color:#0B3D2B!important}
[class*="st-key-lp_k_"] .stButton>button:hover{background:#CBF26A!important;border-color:#CBF26A!important}
[class*="st-key-lp_k_"] .stButton>button:focus-visible{outline:3px solid #FFFFFF;outline-offset:2px}
</style>"""


    # ---------- sidebar menutup otomatis setelah menu dipilih (v2.2) ----------
    # Dijalankan lewat st.html(unsafe_allow_javascript=True). Satu pendengar klik dipasang sekali per halaman peramban. Ia hanya menekan
    # tombol tutup bawaan Streamlit setelah pengguna memilih salah satu menu (jeda singkat supaya perpindahan halaman berjalan dulu),
    # sehingga state dan isian formulir tidak disentuh sama sekali. Tombol hamburger (stExpandSidebarButton) membuka sidebar kembali.
    JS_SIDEBAR = """<script>
(function(){
  // v2.4: (1) setiap perpindahan halaman dimulai dari posisi paling atas; (2) sidebar menutup otomatis setelah menu dipilih HANYA di HP/tablet.
  // Tidak memicu rerun Streamlit dan tidak menyentuh state atau isian formulir. Pendengar dipasang sekali per halaman peramban.
  if (window.__ecoNav) return;
  window.__ecoNav = true;
  var layarKecil = window.matchMedia('(max-width: 1024px)');
  var terakhir = null, pengguna = false, antre = [], tutupTerakhir = 0;
  function sidebar(){ return document.querySelector('[data-testid="stSidebar"]'); }
  function terbuka(sb){
    if (!sb) return false;
    if (sb.getAttribute('aria-expanded') === 'false' || sb.getAttribute('data-collapsed') === 'true') return false;
    var r = sb.getBoundingClientRect();
    return r.width > 50 && r.right > 20;
  }
  function tutupSidebar(){
    if (!layarKecil.matches) return;                 // laptop/desktop: sidebar dibiarkan terbuka
    var sb = sidebar();
    if (!terbuka(sb) || 700 > Date.now() - tutupTerakhir) return;
    var b = sb.querySelector('[data-testid="stSidebarCollapseButton"] button') || sb.querySelector('[data-testid="stSidebarHeader"] button');
    if (b) { tutupTerakhir = Date.now(); b.click(); }
  }
  function keAtas(){
    [document.querySelector('[data-testid="stMain"]'), document.querySelector('[data-testid="stAppViewContainer"]'),
     document.querySelector('section.main'), document.scrollingElement].forEach(function(e){
      if (e && e.scrollTop > 0) { try { e.scrollTo({top: 0, left: 0, behavior: 'instant'}); } catch (x) { e.scrollTop = 0; } }
    });
    if (window.scrollY > 0) window.scrollTo(0, 0);
  }
  function mulaiKeAtas(){
    pengguna = false;
    antre.forEach(clearTimeout); antre = [];
    // beberapa kali dalam ~1,6 detik: halaman baru dirender bertahap. Berhenti bila pengguna mulai menggulir sendiri.
    [0, 80, 200, 400, 700, 1100, 1600].forEach(function(t){ antre.push(setTimeout(function(){ if (!pengguna) keAtas(); }, t)); });
  }
  ['wheel', 'touchmove', 'keydown'].forEach(function(ev){ document.addEventListener(ev, function(){ pengguna = true; }, {passive: true, capture: true}); });
  // Python menaruh penanda tersembunyi (atribut data-eco-view) untuk halaman yang sedang tampil. Berubah = berpindah halaman (menu, tombol, atau akun lain).
  // CATATAN: jangan menulis karakter kurang-dari di skrip ini; sanitizer HTML Streamlit membuang seluruh skrip bila teksnya mirip tag.
  setInterval(function(){
    var m = document.querySelector('[data-eco-view]');
    var v = m ? m.getAttribute('data-eco-view') : null;
    if (v === null || v === terakhir) return;
    var pertama = terakhir === null;
    terakhir = v;
    mulaiKeAtas();
    if (!pertama) tutupSidebar();
  }, 120);
  document.addEventListener('click', function(e){
    var t = e.target;
    if (t && t.closest && t.closest('[data-testid="stSidebar"] [data-testid="stRadioOption"]')) setTimeout(tutupSidebar, 220);
  }, true);
})();
</script>"""
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


tema = _modul_tema()


# ==========================================================================
# MODUL: impor  (dahulu berkas impor.py, kini digabung ke app.py; dipakai sebagai `impor.nama_fungsi`)
# ==========================================================================
def _modul_impor():
    """Import data Nasabah dan saldo awal (Excel atau CSV).

Modul ini murni: membaca berkas, memeriksa setiap baris, dan menghasilkan hasil periksa. Ia TIDAK menulis
ke database. Penyimpanan dilakukan oleh app.py hanya setelah Pengurus melihat pratinjau dan menekan konfirmasi.

Kolom wajib: nama, nomor_whatsapp, saldo_awal. Kolom opsional: pin (6 angka), email (tidak dipakai untuk masuk).
Nomor Nasabah dibuat otomatis oleh aplikasi. Nasabah masuk dengan Nama Lengkap + Nomor WhatsApp + PIN.
"""
    import csv
    import io
    import re

    WAJIB = ["nama", "nomor_whatsapp", "saldo_awal"]
    OPSIONAL = ["pin", "email"]
    KOLOM = WAJIB + OPSIONAL
    ALIAS = {"nomor_whatsapp": {"nomor_whatsapp", "nomor_wa", "no_whatsapp", "no_wa", "whatsapp", "wa", "no_hp", "nomor_hp"},
             "saldo_awal": {"saldo_awal", "saldo", "saldo_pembuka"},
             "nama": {"nama", "nama_nasabah", "nama_lengkap"}, "email": {"email", "e_mail", "surel"}, "pin": {"pin", "pin_awal"}}
    MAKS_BYTE = 2 * 1024 * 1024
    MAKS_BARIS = 2000
    MAKS_SALDO = 1_000_000_000
    _RE_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
    _RE_THOUSAND = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")
    _RE_PLAIN = re.compile(r"^\d+([.,]\d+)?$")
    _RE_KONTROL = re.compile(r"[\x00-\x1f\x7f]")


    class ImporError(Exception):
        """Berkas tidak dapat dibaca; pesan aman ditampilkan ke Pengurus."""


    def _kunci(h):
        k = re.sub(r"[^a-z0-9]+", "_", str(h or "").strip().lower()).strip("_")
        for baku, alias in ALIAS.items():
            if k in alias:
                return baku
        return k


    def _teks(v):
        if v is None:
            return ""
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        return str(v).strip()


    def baca_berkas(nama_berkas, isi):
        """-> daftar kamus {'baris': nomor baris di berkas, 'nama','email','nomor_whatsapp','saldo_awal': teks mentah}."""
        if not isi:
            raise ImporError("Berkas kosong.")
        if len(isi) > MAKS_BYTE:
            raise ImporError("Berkas terlalu besar (maksimal 2 MB).")
        n = (nama_berkas or "").lower()
        if n.endswith(".xlsx"):
            tabel = _baca_xlsx(isi)
        elif n.endswith(".csv") or n.endswith(".txt"):
            tabel = _baca_csv(isi)
        else:
            raise ImporError("Format berkas tidak didukung. Gunakan .xlsx (Excel) atau .csv.")
        if not tabel:
            raise ImporError("Berkas tidak berisi data.")
        kepala = [_kunci(h) for h in tabel[0]]
        kurang = [k for k in WAJIB if k not in kepala]
        if kurang:
            raise ImporError("Kolom wajib belum ada: " + ", ".join(kurang) + ". Gunakan template yang disediakan.")
        idx = {k: kepala.index(k) for k in KOLOM if k in kepala}
        hasil = []
        for no, baris in enumerate(tabel[1:], start=2):
            sel = {k: (_teks(baris[idx[k]]) if k in idx and idx[k] < len(baris) else "") for k in KOLOM}
            if not any(sel.values()):
                continue  # baris kosong dilewati
            hasil.append(dict(baris=no, **sel))
        if not hasil:
            raise ImporError("Berkas hanya berisi judul kolom, belum ada data Nasabah.")
        if len(hasil) > MAKS_BARIS:
            raise ImporError(f"Terlalu banyak baris ({len(hasil)}). Maksimal {MAKS_BARIS} baris per berkas; bagi menjadi beberapa berkas.")
        return hasil


    def _baca_xlsx(isi):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(isi), read_only=True, data_only=True)
            ws = wb["Data"] if "Data" in wb.sheetnames else wb[wb.sheetnames[0]]
            return [list(r) for r in ws.iter_rows(values_only=True)]
        except ImporError:
            raise
        except Exception:
            raise ImporError("Berkas Excel tidak dapat dibaca. Pastikan berkas .xlsx tidak rusak dan tidak diberi kata sandi.")


    def _baca_csv(isi):
        for enc in ("utf-8-sig", "cp1252"):
            try:
                teks = isi.decode(enc)
                break
            except UnicodeDecodeError:
                teks = None
        if teks is None:
            raise ImporError("Teks berkas tidak dapat dibaca. Simpan sebagai CSV UTF-8.")
        baris1 = teks.splitlines()[0] if teks.strip() else ""
        delim = ";" if baris1.count(";") > baris1.count(",") else ","
        try:
            return [r for r in csv.reader(io.StringIO(teks), delimiter=delim)]
        except csv.Error:
            raise ImporError("Berkas CSV tidak dapat dibaca.")


    def baca_saldo(teks):
        """-> (bilangan bulat rupiah, pesan kesalahan). Menerima 150000, 150.000, Rp150.000, 150000,00; menolak negatif dan pecahan."""
        t = _teks(teks).replace("Rp", "").replace("rp", "").replace(" ", "").replace(" ", "")
        if t == "":
            return None, "Saldo awal belum diisi (isi 0 jika tidak ada saldo)."
        if t.startswith("-"):
            return None, "Saldo awal tidak boleh negatif."
        if _RE_THOUSAND.match(t):
            ang = t.replace(".", "").replace(",", ".")
        elif _RE_PLAIN.match(t):
            ang = t.replace(",", ".")
        else:
            return None, "Saldo awal harus berupa angka, misalnya 150000 atau 150.000."
        try:
            v = float(ang)
        except ValueError:
            return None, "Saldo awal harus berupa angka."
        if abs(v - round(v)) > 1e-9:
            return None, "Saldo awal harus bilangan bulat Rupiah (tanpa sen)."
        v = int(round(v))
        if v > MAKS_SALDO:
            return None, f"Saldo awal terlalu besar (maksimal Rp{MAKS_SALDO:,}). Periksa kemungkinan salah ketik.".replace(",", ".")
        return v, ""


    def periksa(baris, pengguna, email_pembuka):
        """Periksa setiap baris tanpa mengubah data apa pun.

    baris          hasil baca_berkas
    pengguna       daftar akun yang sudah ada (kamus dengan 'email' (kunci internal), 'nama', 'hp', 'peran')
    email_pembuka  himpunan kunci akun yang sudah punya saldo awal

    Akun dianggap sama bila jenis akun Nasabah, nama (tanpa membedakan huruf besar/kecil), dan nomor WhatsApp sama.
    status: 'baru' (akan dibuat), 'ada' (akun sudah terdaftar), 'salah' (ada kesalahan, tidak diproses)
    Hasil memuat 'pin' (teks, bila diisi di berkas) hanya untuk diteruskan ke penyimpanan; jangan ditampilkan.
    """
        terlihat = {}
        hasil = []
        for b in baris:
            cat, salah = [], []
            nama = akun.rapikan_nama(_RE_KONTROL.sub("", b["nama"]))
            if not nama:
                salah.append("Nama kosong.")
            elif len(nama) > 100:
                salah.append("Nama terlalu panjang (maksimal 100 huruf).")
            hp, hp_salah = ("", "") if not b["nomor_whatsapp"].strip() else akun.validasi_wa(b["nomor_whatsapp"])  # WhatsApp opsional: Nasabah boleh hanya bernama
            if hp_salah:
                salah.append(hp_salah)
            kunci = (akun.norm_nama(nama), hp)
            if nama:
                if kunci in terlihat:
                    salah.append(f"Nama (dan nomor WhatsApp) sama dengan baris {terlihat[kunci]} di berkas ini.")
                else:
                    terlihat[kunci] = b["baris"]
            surel, surel_salah = akun.validasi_surel(b.get("email", ""))
            if surel_salah:
                salah.append(surel_salah)
            pin = (b.get("pin") or "").strip()
            if pin:
                ok_pin, pin_salah = akun.validasi_pin(pin)
                if not ok_pin:
                    salah.append("PIN pada berkas: " + pin_salah)
            saldo, s_salah = (0, "") if not _teks(b["saldo_awal"]).strip() else baca_saldo(b["saldo_awal"])  # saldo awal opsional: kosong berarti tanpa saldo awal
            if s_salah:
                salah.append(s_salah)
            status, ada_kunci = ("salah" if salah else "baru"), ""
            if not salah and nama:
                ada = akun.cari_nasabah(pengguna, nama, hp)
                if ada:
                    status, ada_kunci = "ada", ada[0]["email"]
                    if ada_kunci in email_pembuka:
                        cat.append("Sudah punya saldo awal; saldo awal tidak diubah.")
                    else:
                        cat.append("Akun sudah terdaftar. Saldo awal baru dicatat hanya jika Anda mengaktifkan pembaruan akun lama.")
            hasil.append(dict(baris=b["baris"], nama=nama, hp=hp, surel=surel, pin=pin if not salah else "", saldo=saldo if saldo is not None else 0,
                              status=status, catatan=" ".join(salah + cat), salah=bool(salah), kunci_ada=ada_kunci))
        return hasil


    def ringkas(hasil):
        r = dict(total=len(hasil), baru=0, ada=0, salah=0, saldo_baru=0)
        for h in hasil:
            r[h["status"]] += 1
            if h["status"] == "baru":
                r["saldo_baru"] += h["saldo"]
        return r


    def template_csv():
        return (";".join(KOLOM) + "\r\n").encode("utf-8-sig")


    def template_xlsx():
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        wb = Workbook()
        ws = wb.active
        ws.title = "Data"
        ws.append(KOLOM)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="14543B")
            c.alignment = Alignment(horizontal="center")
        for kol, lebar in zip("ABCDE", (30, 20, 16, 12, 34)):
            ws.column_dimensions[kol].width = lebar
        for r in range(2, 502):  # nomor, PIN sebagai teks agar angka 0 di depan tidak hilang; saldo sebagai angka
            ws.cell(row=r, column=2).number_format = "@"
            ws.cell(row=r, column=3).number_format = "#,##0"
            ws.cell(row=r, column=4).number_format = "@"
        ws.freeze_panes = "A2"
        p = wb.create_sheet("Petunjuk")
        for baris in [
            ["Petunjuk pengisian (lembar ini tidak ikut diimpor)"],
            [""],
            ["Isi data pada lembar 'Data', mulai dari baris ke-2. Jangan mengubah judul kolom."],
            ["nama", "Nama lengkap Nasabah. Wajib. Nasabah masuk dengan nama ini (huruf besar/kecil tidak berpengaruh)."],
            ["nomor_whatsapp", "Nomor seluler Indonesia, misalnya 0812xxxxxxxx atau +62 812xxxxxxxx. Wajib: dipakai untuk masuk."],
            ["saldo_awal", "Saldo tabungan dalam Rupiah, angka bulat (150000 atau 150.000). Isi 0 jika tidak ada saldo."],
            ["pin", "Opsional. PIN 6 angka. Jika dikosongkan, aplikasi membuat PIN acak yang bisa diunduh sekali setelah import."],
            ["email", "Opsional. Tidak dipakai untuk masuk."],
            [""],
            ["Nomor ID Nasabah (NSB-0001, dst.) dibuat otomatis oleh aplikasi."],
            ["Saldo awal dicatat sebagai saldo pembuka, bukan sebagai setoran sampah."]]:
            p.append(baris)
        p["A1"].font = Font(bold=True, size=13)
        p.column_dimensions["A"].width = 22
        p.column_dimensions["B"].width = 90
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()


    def aman_csv(df):
        """Netralkan sel teks yang diawali = + - @ agar tidak dijalankan sebagai rumus saat CSV dibuka di Excel."""
        d = df.copy()
        for c in d.columns:
            if d[c].dtype == object or str(d[c].dtype).startswith("str"):
                d[c] = d[c].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v)
        return d
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


impor = _modul_impor()


# ==========================================================================
# MODUL: penjaga  (dahulu berkas penjaga.py, kini digabung ke app.py; dipakai sebagai `penjaga.nama_fungsi`)
# ==========================================================================
def _modul_penjaga():
    """Penjaga baca-saja untuk tampilan Pemantau.

Saat sesi Pemantau melihat dashboard Pengurus/Nasabah/Pengepul, session_state["_baca_saja"] bernilai True.
Selama itu, tombol aksi, tombol kirim formulir, editor tabel, dan unggah berkas dinonaktifkan. Pengecualian:
tombol 'Lihat rincian' pada kartu dashboard dan tombol kembali, yang hanya membuka atau menutup rincian.

Pembacaan nilai bendera memakai st.session_state milik sesi yang sedang berjalan, jadi sesi pengguna lain tidak terpengaruh.
Pemasangan dilakukan sekali per proses (aman dipanggil berulang).
Ini lapisan kedua. Lapisan pertama: tampilan Pemantau selalu memakai SALINAN data, yang tidak pernah disimpan ke database.
"""
    import functools
    import types

    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator

    NAMA_WIDGET = ("button", "form_submit_button", "data_editor", "file_uploader")
    BOLEH_AWALAN = ("kcb_", "detail_kembali")


    def _bungkus(asli):
        @functools.wraps(asli)
        def pembungkus(self, *a, **k):
            if st.session_state.get("_baca_saja") and not str(k.get("key") or "").startswith(BOLEH_AWALAN):
                k["disabled"] = True
            return asli(self, *a, **k)
        pembungkus._ecoledger_asli = asli
        return pembungkus


    def pasang():
        if getattr(DeltaGenerator, "_ecoledger_penjaga", False):
            return
        for nama in NAMA_WIDGET:
            baru = _bungkus(getattr(DeltaGenerator, nama))
            setattr(DeltaGenerator, nama, baru)
            if hasattr(st, nama) and hasattr(st, "_main"):
                setattr(st, nama, types.MethodType(baru, st._main))
        DeltaGenerator._ecoledger_penjaga = True
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


penjaga = _modul_penjaga()


# ==========================================================================
# MODUL: pembersihan  (dahulu berkas pembersihan.py, kini digabung ke app.py; dipakai sebagai `pembersihan.nama_fungsi`)
# ==========================================================================
def _modul_pembersihan():
    """Logika pembersihan data percobaan, dipakai bersama oleh aplikasi (menu Pengaturan) dan tools/bersihkan_data_percobaan.py.

Murni (tanpa Streamlit/database): menerima kamus data `db` dan mengubahnya di tempat. Pembuatan cadangan SEBELUM memanggil
fungsi ini adalah tanggung jawab pemanggil.

Yang dikosongkan : setoran, penarikan, pengajuan penarikan, penjualan, pengeluaran, notifikasi, saldo awal (pembuka),
                   sisa data contoh bertanda demo, dan (opsional) akun Nasabah/Pengepul, riwayat harga, riwayat aktivitas/login/error.
Yang TIDAK disentuh: struktur data (semua kunci tetap ada), akun Pengurus, jenis sampah dan harga saat ini, pengaturan (nomor WhatsApp
                   pengurus), penghitung ID (seq), pengumuman, riwayat versi. Akun Pemantau tidak ada di data (ada di Secrets).
"""

    KATA_PERCOBAAN = ("demo", "contoh", "test", "tes.", "coba", "dummy", "percobaan")
    KUNCI_OPERASIONAL = ("dep", "wd", "wr", "sales", "exp", "pembuka")


    def diduga_percobaan(u):
        s = (u.get("email", "") + " " + (u.get("surel") or "") + " " + u.get("nama", "")).lower()
        return bool(u.get("demo")) or any(k in s for k in KATA_PERCOBAAN)


    def ringkasan(db):
        us = db.get("users", [])
        return dict(setoran=len(db.get("dep", [])), penarikan=len(db.get("wd", [])), pengajuan=len(db.get("wr", [])), penjualan=len(db.get("sales", [])),
                    pengeluaran=len(db.get("exp", [])), nasabah=sum(u["peran"] == "Nasabah" for u in us), pengepul=sum(u["peran"] == "Pengepul" for u in us),
                    pengurus=sum(u["peran"] == "Pengurus" for u in us), saldo_awal=len(db.get("pembuka", [])), notifikasi=len(db.get("notif", [])),
                    harga=len(db.get("hist", [])), aktivitas=len(db.get("audit", [])))


    def bersihkan(db, hapus_akun=(), kosongkan_harga=False, kosongkan_log=False, ulang_nomor=True):
        """Ubah `db` di tempat. hapus_akun = kunci akun (kolom 'email') Nasabah/Pengepul yang dihapus; akun Pengurus tidak pernah dihapus."""
        for k in KUNCI_OPERASIONAL:
            db[k] = []
        db["notif"], db["notif_state"] = [], None  # keadaan diamati ulang dari data bersih, tanpa membanjiri notifikasi
        ems = set(hapus_akun)
        db["users"] = [u for u in db["users"] if not (u["email"] in ems and u["peran"] != "Pengurus") and not u.get("demo")]
        if kosongkan_harga:
            db["hist"] = []
        if kosongkan_log:
            db["audit"], db["login_log"], db["error_log"] = [], [], []
        db["demo_loaded"] = False
        if ulang_nomor and not any(u["peran"] == "Nasabah" for u in db["users"]):
            db["nomor_seq"] = 0
        return db
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


pembersihan = _modul_pembersihan()


# ==========================================================================
# MODUL: panduan  (dahulu berkas panduan.py, kini digabung ke app.py; dipakai sebagai `panduan.nama_fungsi`)
# ==========================================================================
def _modul_panduan():
    """Isi Panduan Penggunaan EcoLedger Darling.

Satu sumber isi dipakai di dua tempat:
  1. menu "Panduan Penggunaan" (lengkap, per peran), dan
  2. ikon tanda tanya (?) "Panduan Halaman Ini" (hanya halaman yang sedang dibuka).

Nama menu, tombol, dan status di sini mengikuti tulisan yang tampil di aplikasi.
Panduan Pengepul sengaja tidak menyebut harga beli dari nasabah, saldo nasabah,
ataupun kas Pengurus, karena Pengepul tidak punya akses ke informasi tersebut.
"""


    def G(fungsi, siapa, siapkan, elemen, langkah, setelah, berhasil, kendala, catatan=""):
        return dict(fungsi=fungsi, siapa=siapa, siapkan=siapkan, elemen=elemen, langkah=langkah,
                    setelah=setelah, berhasil=berhasil, kendala=kendala, catatan=catatan)


    # =====================================================================
    # PANDUAN PENGURUS
    # =====================================================================
    PENGURUS = {
        "Notifikasi": G(
            "Menerima pemberitahuan aktivitas yang perlu diketahui Pengurus: pengajuan penarikan saldo dari nasabah, setoran yang disetujui nasabah, dan penjualan ke pengepul.",
            "Pengurus. Setiap Pengurus mendapat notifikasinya sendiri-sendiri.",
            ["Tidak ada yang perlu disiapkan. Notifikasi dibuat otomatis saat aktivitasnya berhasil tersimpan."],
            [("Ikon lonceng dan angka", "Menu Notifikasi di panel samping menampilkan angka jumlah notifikasi yang belum dibaca, misalnya Notifikasi (2). Angka muncul dengan warna oranye dan ikon lonceng menjadi aktif. Angka hilang jika semua sudah dibaca."),
             ("Pilihan Belum dibaca / Semua riwayat", "Belum dibaca hanya menampilkan yang baru. Semua riwayat menampilkan juga yang sudah dibaca, jadi aktivitas sebelumnya tetap bisa dilihat."),
             ("Tandai Semua Dibaca", "Menandai seluruh notifikasi Anda sebagai sudah dibaca sekaligus."),
             ("Kartu notifikasi", "Berisi ikon, judul, label tingkat kepentingan (Perlu tindakan, Informasi, atau Selesai), label Baru jika belum dibaca, ringkasan aktivitas, serta waktu kejadian. Yang terbaru ada paling atas."),
             ("Buka halaman", "Membuka halaman yang berkaitan dengan aktivitas itu dan sekaligus menandai notifikasi sebagai dibaca."),
             ("Tandai dibaca", "Menandai satu notifikasi sebagai dibaca tanpa membuka halamannya."),
             ("Tampilkan lebih banyak", "Muncul jika notifikasi lebih dari 20, untuk memuat yang lebih lama.")],
            ["Lihat angka di menu Notifikasi (di bawah Beranda, pada panel menu). Saat ada notifikasi baru, muncul juga pemberitahuan singkat di layar.", "Klik Notifikasi.", "Baca kartu yang berlabel Baru, mulai dari yang paling atas.", "Klik Buka halaman untuk langsung menuju halaman yang berkaitan, atau Tandai dibaca jika cukup membaca saja.", "Klik Tandai Semua Dibaca bila semua sudah selesai Anda baca."],
            ["Notifikasi berubah menjadi sudah dibaca dan angka pada menu berkurang.", "Notifikasi tetap tersimpan sehingga tidak hilang saat halaman dimuat ulang atau Anda berpindah halaman.", "Jumlah angka diperiksa otomatis setiap 15 detik, jadi notifikasi dari aktivitas pengguna lain akan muncul sendiri tanpa perlu muat ulang."],
            ["Angka pada menu berkurang dan label Baru hilang dari kartu."],
            [("Tidak ada notifikasi padahal ada aktivitas", "Notifikasi hanya dibuat setelah aktivitasnya berhasil tersimpan. Pastikan prosesnya sudah selesai dan tidak muncul pesan kesalahan."),
             ("Tombol Buka halaman tidak ada", "Halaman tujuannya tidak tersedia untuk akun Anda. Cukup tandai dibaca."),
             ("Notifikasi tentang setoran yang Anda input sendiri tidak muncul", "Memang tidak dibuat, karena Anda sudah mengetahuinya. Yang diberi tahu adalah nasabah yang bersangkutan.")],
            "Jenis notifikasi Pengurus: Pengajuan penarikan saldo (Perlu tindakan, menuju Penarikan Saldo); Setoran disetujui nasabah (Selesai, menuju Kelola Setoran); Penjualan ke pengepul tercatat atau dibatalkan (menuju Penjualan Pengepul). Nasabah belum memiliki tombol menolak setoran di aplikasi, jadi hanya persetujuan yang diberitahukan."),

        "Beranda": G(
            "Menampilkan ringkasan kas dan aktivitas Bank Sampah untuk bulan berjalan. Halaman ini diberi judul Ringkasan Dashboard.",
            "Pengurus.",
            ["Tidak ada yang perlu disiapkan. Angka muncul otomatis setelah ada setoran yang disetujui, penjualan ke pengepul, atau pengeluaran."],
            [("Pengajuan penarikan saldo (kotak kuning)", "Muncul hanya jika ada pengajuan dari nasabah. Berisi nama, nominal, waktu pengajuan, saldo, dan status. Diperbarui sendiri setiap 15 detik. Tombol Buka pengajuan penarikan membawa Anda ke menu Penarikan Saldo."),
             ("Net Kas Bulan Ini", "Penjualan ke pengepul dikurangi pembelian dari nasabah (Tabungan dan Tunai), dana sedekah, dan pengeluaran operasional, khusus bulan ini. Dana sedekah dikurangkan karena itu dana titipan untuk masjid, bukan keuntungan. Bisa negatif jika belum ada penjualan."),
             ("Pembelian dari Nasabah", "Total nilai setoran Tabungan dan Tunai yang sudah disetujui bulan ini. Setoran Sedekah tidak dihitung di sini."),
             ("Metode Transaksi Bulan Ini", "Tiga kartu: Pembelian Tabungan, Pembelian Tunai, dan Saldo Tabungan Nasabah (total saldo seluruh Nasabah aktif)."),
             ("Dana Sedekah untuk Masjid", "Tiga kartu terpisah dari kas operasional: Nilai Sampah Disedekahkan bulan ini, Belum Disalurkan (semua waktu), dan Sudah Disalurkan bulan ini. Hanya tampil untuk Pengurus yang berhak mengelola keuangan."),
             ("Klik kartu", "Setiap kartu bisa diklik untuk melihat transaksi yang membentuk angkanya, dengan pilihan periode Hari ini, Minggu ini, Bulan ini, Bulan lalu, Tahun ini, 30 hari terakhir, Semua, atau Pilih tanggal."),
             ("Penjualan ke Pengepul", "Total penjualan yang masih berstatus Aktif bulan ini."),
             ("Pengeluaran Operasional", "Total biaya yang dicatat bulan ini."),
             ("Keterangan Bulan lalu", "Perbandingan dengan bulan lalu. Hanya tampil jika bulan lalu ada data."),
             ("Operasional", "Tiga kotak: jumlah setoran bulan ini, jumlah setoran Menunggu persetujuan (ada label perlu tindakan bila tidak nol), dan jumlah nasabah terdaftar."),
             ("Analitik Setoran", "Pilih periode Bulan ini, 30 hari, atau Semua. Grafik kiri: berat setoran per hari. Grafik kanan: komposisi berat per jenis sampah. Barang berasatuan pcs tidak ikut grafik berat."),
             ("Aktivitas Terbaru", "Enam kegiatan terakhir (setoran, penarikan, penjualan, pengeluaran) beserta nilai dan statusnya."),
             ("Menunggu Persetujuan", "Setoran yang belum disetujui nasabah. Tombol Kelola setoran membuka menu Kelola Setoran.")],
            ["Buka Beranda setiap kali mulai bertugas.",
             "Lihat kotak kuning di atas. Jika ada pengajuan penarikan, klik Buka pengajuan penarikan.",
             "Baca empat kartu kas untuk mengetahui kondisi bulan ini.",
             "Periksa kotak Menunggu persetujuan. Jika ada, klik Kelola setoran dan ingatkan nasabah untuk menyetujui.",
             "Pilih periode pada Analitik Setoran untuk melihat grafik yang Anda perlukan."],
            ["Memilih periode grafik langsung memperbarui kedua grafik.", "Tombol pada halaman ini hanya berpindah halaman; tidak ada data yang diubah."],
            ["Angka kartu sama dengan hasil menu Laporan untuk periode yang sama.", "Grafik tampil dengan judul Berat setoran per hari dan Komposisi per jenis."],
            [("Grafik kosong dengan tulisan Belum ada transaksi pada periode ini", "Belum ada setoran yang disetujui pada periode itu. Coba pilih Semua."),
             ("Net Kas bernilai negatif", "Pembelian dan pengeluaran bulan ini lebih besar dari penjualan. Ini wajar jika stok belum dijual ke pengepul."),
             ("Angka belum berubah setelah transaksi baru", "Muat ulang halaman atau pindah menu lalu kembali ke Beranda.")]),

        "Input Setoran": G(
            "Mencatat sampah yang baru ditimbang dari seorang nasabah. Nilai setoran dihitung otomatis dari jenis, berat, dan harga.",
            "Pengurus.",
            ["Nasabah sudah punya akun Nasabah yang aktif (dibuat di menu Data Pengguna).",
             "Jenis sampah dan harga sudah benar di menu Jenis Sampah & Harga.",
             "Sampah sudah ditimbang dan beratnya dicatat."],
            [("Nasabah yang dilayani", "Pilih nasabah pemilik setoran. Setiap nama diikuti Nomor Nasabah (mis. NSB-0002) agar nasabah bernama sama tidak tertukar."),
             ("Metode transaksi", "Tabungan: nilai masuk ke saldo tabungan nasabah setelah disetujui. Tunai: nilai dibayar langsung ke nasabah dan tidak menambah saldo. Sedekah: nilai dicatat sebagai dana sedekah untuk masjid; nasabah tidak menerima uang dan saldo tidak bertambah. Ketiganya menambah stok sampah."),
             ("Pembayaran tunai", "Hanya muncul untuk metode Tunai dengan persetujuan di lokasi. Centang bahwa uang sudah diserahkan lalu pilih tanggal pembayaran. Bila belum dibayar, biarkan kosong dan catat nanti di Kelola Setoran."),
             ("Baris Rincian sampah", "Setiap baris berisi Jenis (pilih dari daftar), Jumlah (kg atau pcs, boleh desimal), keterangan harga dan subtotal otomatis, dan tombol Hapus."),
             ("Tambah Item", "Menambah satu baris rincian jenis sampah lagi."),
             ("Jenis baru", "Membuka kotak kecil untuk menambah jenis yang belum ada: isi Nama jenis sampah, pilih Satuan, isi Harga beli dari nasabah, lalu Simpan atau Batal."),
             ("Total setoran", "Jumlah semua subtotal, dihitung otomatis."),
             ("Persetujuan nasabah", "Nasabah setuju di lokasi: nasabah menyetujui di depan Anda, wajib mencentang kotak Rincian sudah ditunjukkan dan nasabah menyatakan setuju. Nasabah setuju lewat akunnya: nasabah menyetujui nanti dari akunnya sendiri."),
             ("Simpan & Setujui / Simpan & Kirim ke Nasabah", "Tombol simpan. Namanya mengikuti cara persetujuan yang dipilih.")],
            ["Buka menu Input Setoran.",
             "Pilih nama nasabah pada Nasabah yang dilayani.",
             "Pilih Metode transaksi: Tabungan, Tunai, atau Sedekah. Satu nasabah boleh memakai metode berbeda pada kesempatan berbeda.",
             "Pada baris pertama, pilih Jenis lalu isi Jumlah sesuai timbangan.",
             "Klik Tambah Item untuk jenis berikutnya. Ulangi sampai semua sampah tercatat. Gunakan Hapus untuk membuang baris yang salah.",
             "Periksa angka Total setoran bersama nasabah.",
             "Pilih cara persetujuan. Jika di lokasi, tunjukkan rincian lalu centang pernyataan setuju.",
             "Klik Simpan & Setujui atau Simpan & Kirim ke Nasabah."],
            ["Setuju di lokasi: setoran langsung berstatus Disetujui. Stok bertambah, dan saldo nasabah bertambah hanya jika metodenya Tabungan. Metode Sedekah langsung tercatat sebagai dana menunggu penyaluran.",
             "Setuju lewat akun: setoran berstatus Menunggu. Saldo dan stok belum bertambah sampai nasabah menyetujui.",
             "Muncul ringkasan transaksi. Klik Selesaikan & Input Nasabah Berikutnya untuk mulai setoran baru."],
            ["Muncul pesan hijau Transaksi # tersimpan, lengkap dengan nama, total, metode, dan status.", "Transaksi terlihat di menu Kelola Setoran."],
            [("Tombol simpan abu-abu dan tidak bisa diklik", "Pastikan ada minimal satu baris berjumlah lebih dari nol, tidak ada jenis yang dipilih dua kali, dan (untuk setuju di lokasi) kotak pernyataan sudah dicentang."),
             ("Peringatan jenis sampah dipilih dua kali", "Gabungkan jumlahnya menjadi satu baris, lalu Hapus baris yang lain."),
             ("Tulisan Belum ada nasabah", "Buat akun Nasabah dulu di menu Data Pengguna."),
             ("Jenis sampah tidak ada di daftar", "Klik Jenis baru, atau aktifkan kembali jenis yang nonaktif di menu Jenis Sampah & Harga."),
             ("Sudah terlanjur salah input", "Buka Kelola Setoran lalu Edit atau Batalkan transaksi itu.")],
            "Jenis sampah yang dinonaktifkan tidak muncul di daftar pilihan."),

        "Kelola Setoran": G(
            "Memeriksa seluruh setoran, mengubah rinciannya, atau membatalkannya.",
            "Pengurus.",
            ["Setoran sudah pernah diinput di menu Input Setoran."],
            [("Status dan Metode (filter)", "Pilih status (Semua, Menunggu, Disetujui, Dibatalkan) dan metode (Semua, Tabungan, Tunai, Sedekah) untuk menyaring daftar."),
             ("Catat sudah dibayar / Batalkan catatan pembayaran", "Pada setoran Tunai yang disetujui: pilih tanggal lalu klik Catat sudah dibayar. Nominalnya otomatis sama dengan total setoran. Salah catat? Batalkan catatan pembayaran, status kembali Belum dibayar."),
             ("Baris setoran (dapat dibuka)", "Judulnya berisi tanggal, nama nasabah, total, metode, dan status. Setelah dibuka tampil label status, nomor versi, tabel rincian, dan catatan riwayat berisi waktu kejadian."),
             ("Edit", "Membuka formulir rincian untuk mengubah jenis dan jumlah. Ada pada setoran yang belum dibatalkan dan belum terjual."),
             ("Batalkan", "Membatalkan setoran. Ada pada setoran yang belum dibatalkan dan belum terjual."),
             ("Simpan perubahan / Batal (saat Edit)", "Simpan perubahan menerapkan hasil edit. Batal kembali ke daftar tanpa perubahan.")],
            ["Buka menu Kelola Setoran.",
             "Pilih Status jika ingin menyaring, misalnya Menunggu.",
             "Klik baris setoran yang ingin diperiksa.",
             "Untuk mengubah: klik Edit, ubah jenis atau jumlah, periksa Total baru, lalu klik Simpan perubahan.",
             "Untuk membatalkan: klik Batalkan."],
            ["Setelah Simpan perubahan, status kembali menjadi Menunggu dan nomor versi naik satu. Nasabah harus menyetujui ulang lewat akunnya, dan selama itu saldo serta stok dari setoran tersebut tidak dihitung.",
             "Setelah Batalkan, status menjadi Dibatalkan. Setoran tidak lagi dihitung pada saldo, stok, maupun kas."],
            ["Status dan versi pada baris setoran ikut berubah.", "Catatan riwayat bertambah satu entri dengan nama Anda."],
            [("Tidak ada tombol Edit dan Batalkan, hanya tulisan Sudah masuk penjualan", "Setoran itu sudah dihitung dalam penjualan ke pengepul. Batalkan penjualannya dulu di menu Penjualan Pengepul."),
             ("Tombol Simpan perubahan abu-abu", "Pastikan ada baris berjumlah lebih dari nol dan tidak ada jenis ganda."),
             ("Daftar kosong dengan tulisan Belum ada setoran", "Belum ada setoran, atau tidak ada yang cocok dengan filter Status.")],
            "Mengedit setoran yang sudah Disetujui akan mengurangi saldo dan stok sementara sampai nasabah menyetujui ulang. Metode juga bisa dikoreksi saat Edit. Setoran Tunai yang sudah tercatat dibayar, atau Sedekah yang sudah tercatat disalurkan, tidak bisa diedit atau dibatalkan sebelum catatan pembayaran/penyalurannya dibatalkan dulu, supaya tidak ada pencatatan ganda."),

        "Nasabah": G(
            "Melihat daftar nasabah beserta saldonya dan riwayat transaksi tiap nasabah.",
            "Pengurus. Halaman ini hanya untuk melihat, tidak ada data yang diubah.",
            ["Sudah ada akun Nasabah aktif di menu Data Pengguna."],
            [("Tabel daftar nasabah", "Kolom Nomor ID, Nama, Nomor WhatsApp, dan Saldo."),
             ("Cari nasabah", "Ketik sebagian nama atau Nomor Nasabah untuk menyaring daftar."),
             ("Lihat riwayat", "Pilih seorang nasabah (nama dan Nomor Nasabah) untuk melihat rinciannya."),
             ("Kartu Saldo", "Saldo tabungan nasabah yang dipilih."),
             ("Tabel riwayat", "Gabungan setoran (semua status) dan penarikan nasabah itu, dengan kolom Tanggal, Jenis, Rp, dan Status.")],
            ["Buka menu Nasabah.", "Baca tabel daftar untuk melihat saldo semua nasabah.", "Pilih nama pada Lihat riwayat.", "Baca kartu saldo dan tabel riwayat di bawahnya."],
            ["Tidak ada perubahan data; halaman hanya menampilkan informasi."],
            ["Kartu saldo dan tabel riwayat berganti mengikuti nasabah yang dipilih."],
            [("Tulisan Belum ada nasabah", "Daftarkan nasabah di menu Data Pengguna."),
             ("Saldo tidak bertambah setelah setoran", "Saldo hanya bertambah dari setoran Tabungan yang sudah Disetujui. Setoran Tunai dan Sedekah tidak menambah saldo.")]),

        "Penarikan Saldo": G(
            "Memproses pengajuan penarikan saldo dari nasabah, dan mencatat penarikan yang dilakukan langsung di bank sampah.",
            "Pengurus.",
            ["Nasabah memiliki saldo.", "Untuk pengajuan: nasabah sudah mengajukan dari menu Saldo Saya di akunnya.", "Untuk menghubungi nasabah lewat WhatsApp: nomor WhatsApp nasabah sudah diisi (oleh Pengurus di Data Pengguna, atau oleh nasabah sendiri di Profil Saya)."],
            [("Pengajuan dari nasabah", "Satu kartu untuk tiap pengajuan yang masih berjalan, berisi nama, nominal, status, waktu pengajuan, dan saldo nasabah saat ini."),
             ("Setujui pengajuan", "Tampil pada status Menunggu Konfirmasi. Mengubah status menjadi Disetujui."),
             ("Jadwal pengambilan dan Simpan jadwal", "Tampil setelah disetujui. Isi hari dan jam pengambilan, lalu simpan. Status menjadi Menunggu Pengambilan."),
             ("Konfirmasi Pembayaran Selesai", "Klik hanya setelah uang benar-benar diserahkan ke nasabah. Saldo nasabah berkurang dan penarikan tercatat."),
             ("Alasan jika ditolak dan Tolak pengajuan", "Isi alasan lalu klik Tolak pengajuan. Alasan akan dilihat nasabah."),
             ("Hubungi nasabah via WhatsApp", "Membuka WhatsApp dengan pesan yang sudah terisi, memakai nomor WhatsApp nasabah terbaru dari profilnya. Hanya aktif jika nomor nasabah sudah diisi dan valid."),
             ("Catat penarikan langsung", "Untuk nasabah yang mengambil uang di tempat tanpa mengajukan lewat aplikasi: pilih Nasabah, lihat kartu Saldo saat ini dan Saldo tersedia, isi Jumlah diambil (Rp), lalu klik Proses penarikan."),
             ("Riwayat pengajuan dan Riwayat penarikan", "Dua tabel catatan lengkap. Riwayat penarikan menunjukkan sumbernya: Pengajuan atau Langsung.")],
            ["Buka menu Penarikan Saldo (angka di sebelah nama menu menunjukkan jumlah pengajuan berjalan).",
             "Pada kartu pengajuan berstatus Menunggu Konfirmasi, periksa nominal terhadap saldo, lalu klik Setujui pengajuan.",
             "Isi Jadwal pengambilan, misalnya Sabtu 10.00 di bank sampah, lalu klik Simpan jadwal.",
             "Saat nasabah datang dan uang sudah diserahkan, klik Konfirmasi Pembayaran Selesai.",
             "Jika pengajuan tidak bisa dipenuhi, isi Alasan jika ditolak lalu klik Tolak pengajuan.",
             "Untuk penarikan langsung: gulir ke Catat penarikan langsung, pilih nasabah, isi jumlah, klik Proses penarikan."],
            ["Setujui pengajuan: status Disetujui, saldo belum berkurang.",
             "Simpan jadwal: status Menunggu Pengambilan dan nasabah melihat jadwalnya.",
             "Konfirmasi Pembayaran Selesai: status Selesai, saldo berkurang, dan penarikan masuk Riwayat penarikan.",
             "Tolak pengajuan: status Ditolak dan saldo tidak berubah.",
             "Proses penarikan: saldo langsung berkurang."],
            ["Muncul pesan hijau, misalnya Pembayaran tercatat. Saldo nasabah sudah berkurang.", "Baris baru muncul pada tabel Riwayat penarikan."],
            [("Pesan Isi jadwal pengambilan dulu", "Kolom jadwal masih kosong."),
             ("Pesan Isi alasan penolakan", "Isi kolom Alasan jika ditolak sebelum menolak."),
             ("Pesan Saldo nasabah tidak cukup lagi", "Saldo nasabah sudah berubah sejak pengajuan dibuat. Tolak pengajuan dengan alasan, atau minta pengajuan baru."),
             ("Pesan Jumlah melebihi saldo tersedia", "Saldo tersedia sudah dikurangi pengajuan yang sedang berjalan. Kecilkan jumlah."),
             ("Tombol WhatsApp tidak ada", "Isi nomor WhatsApp nasabah di menu Data Pengguna, atau minta nasabah mengisinya di Profil Saya.")],
            "Konfirmasi Pembayaran Selesai tidak bisa dibatalkan dari aplikasi. Pastikan uang sudah diserahkan sebelum menekannya."),

        "Penjualan Pengepul": G(
            "Mencatat penjualan sampah kepada pengepul saat pengepul datang mengangkut, berdasarkan hasil timbangan pengepul.",
            "Pengurus. Pengepul hanya dapat melihat catatannya di akun Pengepul, tidak dapat mencatat sendiri.",
            ["Sudah ada akun Pengepul yang aktif (menu Data Pengguna).", "Ada stok sampah dari setoran yang sudah Disetujui.", "Hasil timbangan dan harga jual per satuan dari pengepul sudah diketahui."],
            [("Pengepul yang datang", "Pilih nama pengepul."),
             ("Tanggal penjualan", "Tanggal pengangkutan. Bawaannya hari ini."),
             ("Tabel penjualan", "Kolom Jenis, Satuan, dan Perkiraan (stok menurut aplikasi) terkunci. Isi kolom Berat dari timbangan pengepul, dan kolom Harga dengan harga jual per satuan. Harga bawaan mengikuti penjualan terakhir untuk jenis itu."),
             ("Total dibayar pengepul", "Jumlah Berat kali Harga untuk semua baris."),
             ("Peringatan berat melebihi perkiraan", "Muncul jika timbangan lebih besar dari stok. Centang kotak lanjutkan bila memang benar."),
             ("Saya konfirmasi seluruh stok ini sudah diangkut pengepul", "Kotak yang wajib dicentang."),
             ("Simpan penjualan", "Menyimpan penjualan."),
             ("Riwayat penjualan", "Daftar penjualan. Tiap penjualan bisa dibuka untuk melihat rincian dan memiliki tombol Batalkan penjualan (stok dikembalikan).")],
            ["Buka menu Penjualan Pengepul.",
             "Pilih Pengepul yang datang dan periksa Tanggal penjualan.",
             "Isi kolom Berat dan Harga pada tabel untuk setiap jenis yang diangkut. Klik sel lalu ketik angkanya.",
             "Periksa Total dibayar pengepul.",
             "Jika muncul peringatan berat, pastikan timbangan benar lalu centang kotak lanjutkan.",
             "Centang Saya konfirmasi seluruh stok ini sudah diangkut pengepul.",
             "Klik Simpan penjualan."],
            ["Penjualan tercatat dan seluruh stok yang ada dianggap sudah terangkut, sehingga stok kembali nol. Hal ini berlaku untuk semua jenis, termasuk yang Beratnya Anda isi nol.",
             "Penjualan masuk ke Net Kas di Beranda dan muncul di akun Pengepul pada Riwayat Penjualan.",
             "Jika dibatalkan, status menjadi Dibatalkan dan stok dikembalikan."],
            ["Muncul pesan hijau Penjualan tercatat dan stok kembali nol.", "Penjualan baru muncul di bagian Riwayat penjualan."],
            [("Tulisan Belum ada pengepul", "Buat akun Pengepul di menu Data Pengguna."),
             ("Tulisan Belum ada stok yang disetujui untuk dijual", "Belum ada setoran Disetujui yang belum terjual. Periksa menu Kelola Setoran."),
             ("Tombol Simpan penjualan abu-abu", "Pastikan kotak konfirmasi dicentang, total lebih dari nol, dan (bila ada peringatan) kotak lanjutkan dicentang."),
             ("Salah mencatat penjualan", "Klik Batalkan penjualan pada Riwayat penjualan, lalu catat ulang.")],
            "Perhatian: aplikasi saat ini menganggap seluruh stok terjual setiap kali penjualan disimpan. Jika pengepul hanya mengangkut sebagian, pertimbangkan dulu cara pencatatannya bersama pengelola aplikasi."),

        "Pengeluaran Operasional": G(
            "Mencatat biaya operasional seperti bensin dan perlengkapan. Biaya ini mengurangi Net Kas.",
            "Pengurus.",
            ["Tanggal, jenis biaya, dan jumlah uangnya sudah diketahui."],
            [("Tanggal", "Tanggal biaya dikeluarkan."), ("Kategori", "Bensin, Transportasi, Perlengkapan, atau Lainnya."),
             ("Deskripsi", "Keterangan singkat."), ("Jumlah (Rp)", "Nominal pengeluaran."),
             ("Simpan pengeluaran", "Aktif setelah jumlah lebih dari nol."), ("Tabel riwayat", "Semua pengeluaran yang pernah dicatat.")],
            ["Buka menu Pengeluaran Operasional.", "Pilih Tanggal dan Kategori.", "Isi Deskripsi.", "Isi Jumlah (Rp).", "Klik Simpan pengeluaran."],
            ["Pengeluaran masuk ke tabel riwayat dan dihitung pada Pengeluaran Operasional serta Net Kas di Beranda."],
            ["Baris baru muncul di tabel paling atas."],
            [("Tombol Simpan pengeluaran abu-abu", "Isi Jumlah dengan angka lebih dari nol."),
             ("Salah catat", "Saat ini catatan pengeluaran tidak bisa diedit atau dihapus dari aplikasi, jadi periksa dulu sebelum menyimpan.")]),

        "Stok Sampah": G(
            "Menampilkan perkiraan sampah yang sudah terkumpul tetapi belum dijual ke pengepul.",
            "Pengurus. Halaman ini hanya untuk melihat.",
            ["Ada setoran yang sudah Disetujui."],
            [("Kartu per jenis sampah", "Nama jenis dan jumlahnya dalam kg atau pcs.")],
            ["Buka menu Stok Sampah.", "Baca kartu stok tiap jenis."],
            ["Tidak ada data yang berubah."],
            ["Jumlah stok sama dengan total setoran Disetujui yang belum terjual."],
            [("Tulisan Stok kosong", "Stok bertambah setelah nasabah menyetujui setoran. Setoran berstatus Menunggu atau Dibatalkan tidak dihitung."),
             ("Stok tiba-tiba nol", "Biasanya karena penjualan ke pengepul baru saja disimpan. Lihat menu Penjualan Pengepul.")],
            "Stok adalah perkiraan berdasarkan pencatatan. Berat akhir mengikuti timbangan saat pengangkutan."),

        "Jenis Sampah & Harga": G(
            "Mengatur jenis sampah yang diterima dan harga beli dari nasabah, serta melihat riwayat perubahan harga.",
            "Pengurus.",
            ["Harga terbaru dari bank sampah sudah diketahui."],
            [("Baris tiap jenis", "Nama jenis, satuan (per kg atau per pcs), kolom harga yang bisa diubah, dan tombol Nonaktifkan atau Aktifkan. Tulisan terkunci muncul pada jenis yang sudah pernah dipakai pada setoran."),
             ("Kolom harga", "Ketik harga baru lalu tekan Enter. Perubahan langsung tersimpan dan dicatat."),
             ("Nonaktifkan / Aktifkan", "Jenis nonaktif tidak muncul di pilihan Input Setoran."),
             ("Tambah jenis baru", "Isi Nama jenis, pilih Satuan, isi Harga beli (Rp), lalu klik Simpan jenis."),
             ("Riwayat perubahan harga", "Tabel Waktu, Jenis, Lama, Baru, dan Oleh.")],
            ["Buka menu Jenis Sampah & Harga.", "Ubah angka pada kolom harga jenis yang berubah, lalu tekan Enter.", "Untuk jenis yang sudah tidak diterima, klik Nonaktifkan.", "Untuk jenis baru, buka Tambah jenis baru lalu isi dan simpan."],
            ["Harga baru hanya berlaku untuk setoran berikutnya. Setoran lama tetap memakai harga saat dibuat.", "Setiap perubahan harga masuk ke Riwayat perubahan harga."],
            ["Perubahan tampil sebagai baris baru di Riwayat perubahan harga."],
            [("Pesan Nama kosong atau sudah ada", "Isi nama jenis yang belum dipakai."),
             ("Harga tidak berubah", "Pastikan menekan Enter atau berpindah dari kolom setelah mengetik.")]),

        "Laporan": G(
            "Menyusun rekap transaksi per periode dan mengunduhnya sebagai berkas CSV yang bisa dibuka di Excel.",
            "Pengurus.",
            ["Transaksi sudah tercatat pada periode yang ingin dilihat."],
            [("Jenis laporan", "Pembelian dari nasabah, Penjualan ke pengepul, Pengeluaran, Net kas, Penarikan saldo, Saldo nasabah, atau Stok sampah."),
             ("Periode", "Hari ini, Bulan ini, atau Rentang bebas. Rentang bebas menampilkan pilihan Dari tanggal sampai tanggal."),
             ("Tabel laporan", "Isi laporan sesuai pilihan."),
             ("Unduh CSV (dibuka di Excel)", "Mengunduh isi tabel sebagai berkas CSV.")],
            ["Buka menu Laporan.", "Pilih Jenis laporan.", "Pilih Periode. Untuk Rentang bebas, klik tanggal awal lalu tanggal akhir.", "Baca tabel yang tampil.", "Klik Unduh CSV (dibuka di Excel) jika perlu berkasnya."],
            ["Tabel menyesuaikan pilihan. Unduhan menghasilkan berkas CSV dengan nama sesuai jenis laporan dan periode."],
            ["Tabel muncul dan berkas CSV terunduh."],
            [("Tulisan Tidak ada data pada periode ini", "Coba periode yang lebih luas."),
             ("Halaman tidak menampilkan tabel pada Rentang bebas", "Pilih dua tanggal, awal dan akhir. Satu tanggal saja belum cukup."),
             ("Kolom CSV tampak menyatu di Excel", "Pakai Data lalu From Text/CSV dan pilih pemisah titik koma.")],
            "Laporan Saldo nasabah dan Stok sampah menunjukkan kondisi saat ini, jadi tidak terpengaruh oleh pilihan periode. Aplikasi menyediakan unduh CSV, belum ada tombol cetak."),

        "Pengaturan": G(
            "Melihat status penyimpanan data, mengunduh cadangan, mengatur nomor WhatsApp Pengurus, membersihkan data percobaan (Pengurus Utama), dan mengganti PIN sendiri.",
            "Pengurus.",
            ["Untuk ganti PIN: PIN yang sekarang."],
            [("Penyimpanan data", "Keterangan apakah data disimpan di Postgres (Neon) atau berkas SQLite."),
             ("Unduh cadangan data (JSON, tanpa PIN)", "Menyimpan salinan seluruh data ke komputer Anda. Disarankan dilakukan berkala."),
             ("Nomor WhatsApp pengurus", "Dipakai tombol Hubungi Pengurus via WhatsApp di akun nasabah. Klik Simpan nomor WhatsApp pengurus setelah mengisi."),
             ("Ganti PIN saya", "Isi PIN sekarang, PIN baru (6 angka), dan ulangi, lalu klik Simpan PIN baru."),
             ("Pembersihan data percobaan", "Khusus Pengurus Utama. Membuat cadangan otomatis lalu menghapus setoran, penarikan, penjualan, pengeluaran, notifikasi, dan saldo awal percobaan. Akun Pengurus, jenis sampah, harga, dan pengaturan tetap ada.")],
            ["Buka menu Pengaturan.", "Isi nomor WhatsApp Pengurus lalu simpan agar nasabah bisa menghubungi Anda.", "Unduh cadangan data secara berkala.", "Ganti PIN jika perlu."],
            ["Nomor WhatsApp tersimpan dan dipakai pada akun nasabah.", "PIN baru berlaku pada login berikutnya."],
            ["Muncul pesan hijau, misalnya Nomor WhatsApp pengurus disimpan atau PIN berhasil diganti."],
            [("Pesan Nomor tidak valid", "Gunakan format 08... atau 628... (10 sampai 15 digit)."),
             ("Pesan PIN sekarang salah", "Ketik ulang PIN lama dengan teliti."),
             ("Pesan PIN harus 6 angka", "PIN baru terdiri dari tepat 6 angka dan tidak boleh pola mudah ditebak, misalnya 123456 atau 111111.")],
            "Jalankan Pembersihan data percobaan hanya sekali, sebelum data asli dimasukkan."),

        "Panduan Penggunaan": G(
            "Berisi tutorial lengkap setiap menu aplikasi.",
            "Semua pengguna. Pengurus melihat panduan ketiga peran.",
            ["Tidak ada."],
            [("Tab", "Pilih tab sesuai kebutuhan. Klik judul halaman di dalam tab untuk membukanya."),
             ("Panduan Halaman Ini", "Ikon tanda tanya kecil di bagian atas setiap halaman untuk membuka penjelasan halaman yang sedang dibuka.")],
            ["Pilih tab.", "Klik halaman yang ingin dipelajari.", "Baca bagian Fungsi, Langkah, dan Kendala."],
            ["Tidak ada data yang berubah."], ["Penjelasan halaman terbuka."],
            [("Ingin panduan halaman lain", "Buka menu Panduan Penggunaan dan pilih halamannya.")]),
    }

    # =====================================================================
    # PANDUAN NASABAH
    # =====================================================================
    NASABAH = {
        "Notifikasi": G(
            "Menerima pemberitahuan tentang akun dan transaksi Anda sendiri: setoran baru yang perlu diperiksa, perubahan saldo, dan perkembangan pengajuan penarikan.",
            "Nasabah. Anda hanya menerima notifikasi milik Anda sendiri.",
            ["Tidak ada yang perlu disiapkan. Notifikasi dibuat otomatis saat aktivitasnya berhasil tersimpan."],
            [("Ikon lonceng dan angka", "Menu Notifikasi di panel samping menampilkan angka jumlah notifikasi yang belum dibaca, misalnya Notifikasi (2). Angka muncul dengan warna oranye dan ikon lonceng menjadi aktif. Angka hilang jika semua sudah dibaca."),
             ("Pilihan Belum dibaca / Semua riwayat", "Belum dibaca hanya menampilkan yang baru. Semua riwayat menampilkan juga yang sudah dibaca, jadi aktivitas sebelumnya tetap bisa dilihat."),
             ("Tandai Semua Dibaca", "Menandai seluruh notifikasi Anda sebagai sudah dibaca sekaligus."),
             ("Kartu notifikasi", "Berisi ikon, judul, label tingkat kepentingan (Perlu tindakan, Informasi, atau Selesai), label Baru jika belum dibaca, ringkasan aktivitas, serta waktu kejadian. Yang terbaru ada paling atas."),
             ("Buka halaman", "Membuka halaman yang berkaitan dengan aktivitas itu dan sekaligus menandai notifikasi sebagai dibaca."),
             ("Tandai dibaca", "Menandai satu notifikasi sebagai dibaca tanpa membuka halamannya."),
             ("Tampilkan lebih banyak", "Muncul jika notifikasi lebih dari 20, untuk memuat yang lebih lama.")],
            ["Lihat angka di menu Notifikasi (di bawah Beranda, pada panel menu). Saat ada notifikasi baru, muncul juga pemberitahuan singkat di layar.", "Klik Notifikasi.", "Baca kartu yang berlabel Baru, mulai dari yang paling atas.", "Klik Buka halaman untuk langsung menuju halaman yang berkaitan, atau Tandai dibaca jika cukup membaca saja.", "Klik Tandai Semua Dibaca bila semua sudah selesai Anda baca."],
            ["Notifikasi berubah menjadi sudah dibaca dan angka pada menu berkurang.", "Notifikasi tetap tersimpan sehingga tidak hilang saat halaman dimuat ulang atau Anda berpindah halaman.", "Jumlah angka diperiksa otomatis setiap 15 detik, jadi notifikasi dari aktivitas pengguna lain akan muncul sendiri tanpa perlu muat ulang."],
            ["Angka pada menu berkurang dan label Baru hilang dari kartu."],
            [("Tidak ada notifikasi padahal Pengurus sudah mencatat setoran", "Muat ulang halaman atau tunggu beberapa detik. Notifikasi baru muncul otomatis. Hubungi Pengurus jika tetap tidak ada."),
             ("Notifikasi setoran perlu diperiksa", "Klik Buka halaman untuk menuju Persetujuan Setoran, cocokkan dengan hasil timbangan, lalu setujui.")],
            "Notifikasi Nasabah: Setoran baru perlu diperiksa (Perlu tindakan); Setoran dicatat dan disetujui, Penarikan selesai (Selesai); Saldo diperbarui, Pengajuan penarikan terkirim atau disetujui atau ditolak, Setoran diubah atau dibatalkan (Informasi). Saat penarikan siap diambil, notifikasi Perlu tindakan memuat jadwal pengambilan."),

        "Beranda": G(
            "Menampilkan saldo tabungan dan ringkasan aktivitas Anda.",
            "Nasabah.",
            ["Tidak ada yang perlu disiapkan."],
            [("Saldo Tabungan Saya", "Saldo dari setoran Tabungan yang sudah Anda setujui dikurangi penarikan. Di bawahnya ada keterangan jumlah setoran yang menunggu persetujuan. Tulisan Dapat ditarik menunjukkan saldo tabungan. Saldo yang benar-benar bisa diajukan (setelah dikurangi pengajuan yang sedang berjalan) ada di menu Saldo Saya."),
             ("Periksa setoran sekarang", "Tombol yang muncul bila ada setoran menunggu persetujuan. Membuka menu Persetujuan Setoran."),
             ("Kotak status penarikan", "Muncul jika Anda punya pengajuan penarikan yang sedang berjalan, lengkap dengan statusnya. Diperbarui sendiri tiap 15 detik."),
             ("Kartu ringkasan", "Sampah disetorkan (kg dan pcs), Transaksi disetujui, Total pernah ditarik, Dibayar tunai, dan Disedekahkan untuk masjid. Dua yang terakhir bukan saldo: uang tunai sudah Anda terima, dan sedekah diteruskan ke masjid."),
             ("Aktivitas terbaru", "Lima kegiatan terakhir Anda.")],
            ["Masuk ke akun Nasabah.", "Lihat saldo di kartu hijau.", "Jika ada tombol Periksa setoran sekarang, klik untuk menyetujui setoran.", "Baca Aktivitas terbaru."],
            ["Tombol hanya berpindah halaman, tidak mengubah data."],
            ["Saldo dan kartu sesuai dengan menu Saldo Saya dan Riwayat Setoran."],
            [("Setoran belum menambah saldo", "Setoran harus Anda setujui dulu, dan saldo hanya bertambah dari setoran Tabungan. Setoran Tunai (dibayar langsung) dan Sedekah (untuk masjid) tidak menambah saldo."),
             ("Tulisan Belum ada aktivitas", "Setoran pertama Anda akan muncul setelah dicatat Pengurus.")]),

        "Persetujuan Setoran": G(
            "Memeriksa setoran yang dimasukkan Pengurus dan menyetujuinya jika cocok dengan hasil penimbangan.",
            "Nasabah.",
            ["Pengurus sudah memasukkan setoran dengan pilihan persetujuan lewat akun Anda.", "Anda ingat hasil penimbangan sampah Anda."],
            [("Kartu transaksi", "Berisi nomor transaksi, tanggal, metode (Tabungan, Tunai, atau Sedekah), status, dan Total."),
             ("Lihat Rincian", "Membuka tabel Jenis, Jumlah, Harga, dan Subtotal."),
             ("Kotak centang Saya sudah mencocokkan dengan hasil penimbangan", "Harus dicentang agar tombol setuju aktif."),
             ("Setujui Setoran", "Menyetujui transaksi.")],
            ["Buka menu Persetujuan Setoran (atau klik Periksa setoran sekarang di Beranda).", "Klik Lihat Rincian.", "Cocokkan jenis dan berat dengan hasil timbangan.", "Jika sudah cocok, centang kotak pencocokan.", "Klik Setujui Setoran."],
            ["Status menjadi Disetujui. Stok bank sampah bertambah, dan jika metodenya Tabungan, saldo Anda ikut bertambah. Metode Tunai dan Sedekah tidak menambah saldo."],
            ["Transaksi hilang dari halaman ini dan muncul di Riwayat Setoran berstatus Disetujui."],
            [("Tombol Setujui Setoran abu-abu", "Centang kotak pencocokan dulu."),
             ("Ada yang tidak sesuai", "Jangan disetujui. Hubungi Pengurus untuk dikoreksi. Rincian tidak bisa diubah dari akun Anda."),
             ("Tulisan Tidak ada setoran yang perlu diperiksa", "Tidak ada setoran yang menunggu persetujuan. Jika Pengurus baru memasukkan data, muat ulang halaman.")]),

        "Riwayat Setoran": G(
            "Melihat semua setoran Anda beserta statusnya.",
            "Nasabah.",
            ["Tidak ada."],
            [("Periode", "Pilih Semua, Bulan ini, atau 30 hari terakhir."),
             ("Daftar setoran", "Tiap baris berisi nomor, tanggal, total, metode, dan status. Klik untuk membuka tabel rincian.")],
            ["Buka menu Riwayat Setoran.", "Pilih Periode.", "Klik setoran untuk melihat rinciannya."],
            ["Tidak ada data yang berubah."], ["Daftar menyesuaikan periode yang dipilih."],
            [("Tulisan Belum ada setoran pada periode ini", "Pilih periode Semua."),
             ("Status Menunggu", "Setoran belum Anda setujui. Buka Persetujuan Setoran."),
             ("Status Dibatalkan", "Setoran dibatalkan Pengurus dan tidak dihitung. Tanyakan alasannya kepada Pengurus.")]),

        "Saldo Saya": G(
            "Melihat saldo dan mutasi tabungan, serta mengajukan penarikan saldo.",
            "Nasabah.",
            ["Memiliki saldo dari setoran Tabung yang sudah disetujui.", "Tidak sedang memiliki pengajuan penarikan yang belum selesai."],
            [("Saldo Tabungan Saya", "Saldo saat ini."),
             ("Saldo tabungan dan Saldo tersedia untuk ditarik", "Saldo tersedia sudah dikurangi pengajuan yang sedang berjalan."),
             ("Nominal yang ingin ditarik (Rp)", "Isi jumlah yang ingin diambil. Muncul peringatan bila melebihi saldo tersedia."),
             ("Pilihan A, Kirim pengajuan", "Mengirim pengajuan ke Pengurus lewat aplikasi. Tombol nonaktif jika nominal nol, melebihi saldo, atau masih ada pengajuan berjalan."),
             ("Pilihan B, Hubungi Pengurus via WhatsApp", "Membuka WhatsApp dengan pesan berisi nama dan nominal. Aktif jika nomor WhatsApp Pengurus sudah diatur dan nominal diisi. Pesan ini tidak tercatat otomatis di aplikasi."),
             ("Mutasi tabungan", "Daftar tanggal, keterangan, dan jumlah. Tanda plus untuk setoran, tanda minus untuk penarikan.")],
            ["Buka menu Saldo Saya.", "Isi Nominal yang ingin ditarik (Rp).", "Pilih Pilihan A lalu klik Kirim pengajuan, atau Pilihan B untuk menghubungi Pengurus.", "Pantau status pada kotak kuning di halaman ini, Beranda, atau menu Riwayat Penarikan.", "Ikuti jadwal pengambilan dari Pengurus."],
            ["Pengajuan terkirim dengan status Menunggu Konfirmasi dan saldo belum berkurang.",
             "Alur selanjutnya: Disetujui, lalu Menunggu Pengambilan (jadwal ditentukan Pengurus), lalu Selesai setelah uang Anda terima dan Pengurus mengonfirmasi. Saldo baru berkurang pada tahap Selesai.",
             "Jika ditolak, statusnya Ditolak dan alasannya bisa dibaca di menu Riwayat Penarikan."],
            ["Muncul pesan hijau Pengajuan penarikan terkirim.", "Kotak status berwarna kuning menampilkan pengajuan Anda."],
            [("Tombol Kirim pengajuan abu-abu", "Isi nominal lebih dari nol, jangan melebihi saldo tersedia, dan pastikan tidak ada pengajuan lain yang berjalan."),
             ("Pesan Kamu masih punya pengajuan yang belum selesai", "Tunggu sampai pengajuan sebelumnya selesai atau ditolak."),
             ("Tulisan Nomor WhatsApp pengurus belum diatur", "Pakai Pilihan A, atau minta Pengurus mengisi nomornya.")]),

        "Riwayat Penarikan": G(
            "Melihat pengajuan penarikan dan penarikan yang sudah dibayarkan.",
            "Nasabah.",
            ["Tidak ada."],
            [("Tiga kartu", "Total pernah ditarik, Jumlah penarikan, dan Pengajuan berjalan."),
             ("Pengajuan penarikan", "Tabel Diajukan, Nominal, Status, Dibayar, dan Keterangan. Keterangan berisi jadwal pengambilan atau alasan penolakan."),
             ("Penarikan yang sudah dibayarkan", "Tabel Tanggal, Jumlah, dan Diproses oleh siapa.")],
            ["Buka menu Riwayat Penarikan.", "Baca status pengajuan dan kolom Keterangan."],
            ["Tidak ada data yang berubah."], ["Status pengajuan sesuai dengan yang dilakukan Pengurus."],
            [("Tulisan Belum ada pengajuan", "Ajukan dari menu Saldo Saya."),
             ("Status Ditolak", "Baca alasannya pada kolom Keterangan, lalu hubungi Pengurus bila perlu.")]),

        "Profil Saya": G(
            "Melihat data akun, memperbarui nomor WhatsApp sendiri, dan mengganti PIN.",
            "Nasabah.",
            ["PIN yang sekarang.", "Nomor WhatsApp aktif yang ingin didaftarkan (jika ingin mengubah nomor)."],
            [("Kartu Nama, Nomor Nasabah, Nomor WhatsApp, dan Peran", "Data akun Anda. Nomor Nasabah (mis. NSB-0002) dibuat otomatis, tetap, dan unik untuk Anda. Nama dan nomor WhatsApp dipakai untuk masuk. Hubungi Pengurus untuk mengubah nama."),
             ("Edit Nomor WhatsApp", "Klik untuk membuka isian Nomor WhatsApp baru, lalu klik Simpan (atau Batal untuk membatalkan). Nomor boleh diawali 08, 628, atau +62. Nomor ini dipakai Pengurus saat menghubungi Anda lewat WhatsApp terkait penarikan saldo."),
             ("Ganti PIN", "Isi PIN sekarang, PIN baru (6 angka), dan Ulangi PIN baru, lalu klik Simpan PIN baru."),
             ("Keluar", "Tombol Keluar ada di bagian bawah menu samping.")],
            ["Buka menu Profil Saya.", "Untuk mengubah nomor WhatsApp: klik Edit Nomor WhatsApp, isi nomor baru, lalu klik Simpan.", "Isi tiga kolom PIN.", "Klik Simpan PIN baru.", "Untuk mengakhiri sesi, klik Keluar di menu samping."],
            ["Nomor WhatsApp baru tersimpan di database dan tetap tampil setelah Anda keluar lalu masuk kembali.", "PIN baru berlaku pada login berikutnya.", "Setelah Keluar, Anda kembali ke halaman login."],
            ["Muncul pesan hijau Nomor WhatsApp berhasil diperbarui atau PIN berhasil diganti."],
            [("Pesan Format nomor WhatsApp tidak sesuai", "Gunakan nomor seluler Indonesia, misalnya 0812xxxxxxxx atau +62 812xxxxxxxx. Nomor tidak boleh berisi huruf."),
             ("Pesan PIN sekarang salah", "Ketik ulang dengan teliti."),
             ("Pesan PIN harus 6 angka atau kedua isian harus sama", "Ketik 6 angka dan samakan persis dengan kolom ulangi."),
             ("Lupa PIN", "Minta Pengurus mengatur ulang PIN lewat menu Data Pengguna.")]),

        "Panduan Penggunaan": G(
            "Berisi tutorial lengkap menu yang tersedia untuk Nasabah.",
            "Nasabah.", ["Tidak ada."],
            [("Tab dan judul halaman", "Klik judul halaman untuk membuka penjelasannya."),
             ("Panduan Halaman Ini", "Ikon tanda tanya kecil di bagian atas setiap halaman untuk membuka penjelasan halaman yang sedang dibuka.")],
            ["Pilih halaman yang ingin dipelajari.", "Baca langkah-langkahnya."],
            ["Tidak ada data yang berubah."], ["Penjelasan terbuka."],
            [("Ingin panduan halaman lain", "Buka menu Panduan Penggunaan dan pilih halamannya.")]),
    }

    # =====================================================================
    # PANDUAN PENGEPUL (tanpa harga beli nasabah, saldo, atau kas)
    # =====================================================================
    PENGEPUL = {
        "Notifikasi": G(
            "Menerima pemberitahuan tentang penjualan yang dicatat atas nama Anda dan perubahan perkiraan stok sampah.",
            "Pengepul. Anda hanya menerima notifikasi yang berkaitan dengan hak akses Pengepul.",
            ["Tidak ada yang perlu disiapkan. Notifikasi dibuat otomatis saat aktivitasnya berhasil tersimpan."],
            [("Ikon lonceng dan angka", "Menu Notifikasi di panel samping menampilkan angka jumlah notifikasi yang belum dibaca, misalnya Notifikasi (2). Angka muncul dengan warna oranye dan ikon lonceng menjadi aktif. Angka hilang jika semua sudah dibaca."),
             ("Pilihan Belum dibaca / Semua riwayat", "Belum dibaca hanya menampilkan yang baru. Semua riwayat menampilkan juga yang sudah dibaca, jadi aktivitas sebelumnya tetap bisa dilihat."),
             ("Tandai Semua Dibaca", "Menandai seluruh notifikasi Anda sebagai sudah dibaca sekaligus."),
             ("Kartu notifikasi", "Berisi ikon, judul, label tingkat kepentingan (Perlu tindakan, Informasi, atau Selesai), label Baru jika belum dibaca, ringkasan aktivitas, serta waktu kejadian. Yang terbaru ada paling atas."),
             ("Buka halaman", "Membuka halaman yang berkaitan dengan aktivitas itu dan sekaligus menandai notifikasi sebagai dibaca."),
             ("Tandai dibaca", "Menandai satu notifikasi sebagai dibaca tanpa membuka halamannya."),
             ("Tampilkan lebih banyak", "Muncul jika notifikasi lebih dari 20, untuk memuat yang lebih lama.")],
            ["Lihat angka di menu Notifikasi (di bawah Beranda, pada panel menu). Saat ada notifikasi baru, muncul juga pemberitahuan singkat di layar.", "Klik Notifikasi.", "Baca kartu yang berlabel Baru, mulai dari yang paling atas.", "Klik Buka halaman untuk langsung menuju halaman yang berkaitan, atau Tandai dibaca jika cukup membaca saja.", "Klik Tandai Semua Dibaca bila semua sudah selesai Anda baca."],
            ["Notifikasi berubah menjadi sudah dibaca dan angka pada menu berkurang.", "Notifikasi tetap tersimpan sehingga tidak hilang saat halaman dimuat ulang atau Anda berpindah halaman.", "Jumlah angka diperiksa otomatis setiap 15 detik, jadi notifikasi dari aktivitas pengguna lain akan muncul sendiri tanpa perlu muat ulang."],
            ["Angka pada menu berkurang dan label Baru hilang dari kartu."],
            [("Tidak ada notifikasi padahal sudah mengangkut sampah", "Penjualan dicatat oleh Pengurus. Notifikasi muncul setelah Pengurus menyimpannya."),
             ("Ada notifikasi penjualan dibatalkan", "Pengurus membatalkan catatan itu karena koreksi. Hubungi Pengurus untuk keterangan.")],
            "Notifikasi Pengepul: Penjualan tercatat (Selesai, menuju Riwayat Penjualan); Penjualan dibatalkan dan Stok sampah berubah (Informasi, menuju Riwayat Penjualan atau Perkiraan Stok). Notifikasi tidak memuat informasi internal Pengurus."),

        "Beranda": G(
            "Menampilkan ringkasan stok sampah yang tersedia untuk diangkut.",
            "Pengepul.",
            ["Tidak ada."],
            [("Empat kartu", "Jenis sampah tersedia, Perkiraan berat (kg), Perkiraan barang (pcs), dan Stok diperbarui (tanggal pencatatan terakhir)."),
             ("Stok per jenis", "Kartu tiap jenis berisi jumlah dan batang perbandingan antar jenis."),
             ("Catatan di bawah", "Stok adalah perkiraan. Berat akhir mengikuti hasil penimbangan saat pengangkutan.")],
            ["Masuk ke akun Pengepul.", "Baca kartu ringkasan.", "Lihat Stok per jenis untuk mempersiapkan pengangkutan."],
            ["Tidak ada data yang berubah."], ["Kartu menampilkan stok terbaru."],
            [("Tulisan Belum ada sampah terkumpul", "Stok kembali nol setelah pengangkutan dan terisi lagi saat ada setoran baru."),
             ("Angka berbeda dengan timbangan", "Angka di aplikasi hanya perkiraan. Pegangan akhirnya adalah timbangan saat pengangkutan.")]),

        "Perkiraan Stok": G(
            "Menampilkan daftar perkiraan sampah yang terkumpul dan belum diangkut.",
            "Pengepul.", ["Tidak ada."],
            [("Kartu stok", "Jenis, label Tersedia, jumlah, dan batang perbandingan."),
             ("Tabel", "Kolom Jenis, Satuan, dan Perkiraan.")],
            ["Buka menu Perkiraan Stok.", "Baca kartu dan tabel."],
            ["Tidak ada data yang berubah."], ["Daftar stok tampil."],
            [("Tulisan Belum ada sampah terkumpul", "Tunggu hingga ada setoran baru.")],
            "Stok merupakan perkiraan berdasarkan pencatatan internal."),

        "Riwayat Penjualan": G(
            "Melihat catatan pengangkutan dan penjualan yang atas nama Anda.",
            "Pengepul. Pencatatan dilakukan oleh Pengurus saat Anda datang mengangkut, jadi halaman ini hanya untuk melihat.",
            ["Pengurus sudah mencatat penjualan atas nama Anda."],
            [("Daftar penjualan", "Tiap baris berisi nomor, tanggal, total, dan status. Klik untuk membuka."),
             ("Isi penjualan", "Tabel Jenis, Satuan, Berat, Harga, dan Jumlah, serta Total penjualan.")],
            ["Buka menu Riwayat Penjualan.", "Klik penjualan yang ingin diperiksa.", "Cocokkan berat dan harga dengan catatan Anda."],
            ["Tidak ada data yang berubah."], ["Rincian penjualan tampil lengkap."],
            [("Tulisan Belum ada laporan penjualan untukmu", "Belum ada penjualan yang dicatat atas nama Anda."),
             ("Catatan tidak sesuai", "Hubungi Pengurus untuk dikoreksi. Perubahan hanya bisa dilakukan Pengurus."),
             ("Status Dibatalkan", "Pengurus membatalkan catatan itu karena ada koreksi.")]),

        "Profil Saya": G(
            "Melihat data akun, memperbarui nomor WhatsApp sendiri, dan mengganti PIN.",
            "Pengepul.",
            ["PIN yang sekarang.", "Nomor WhatsApp aktif yang ingin didaftarkan (jika ingin mengubah nomor)."],
            [("Kartu Nama, Nomor WhatsApp, dan Peran", "Data akun Anda. Nama dikelola Pengurus; Nomor WhatsApp dapat Anda ubah sendiri. Keduanya dipakai untuk masuk."),
             ("Edit Nomor WhatsApp", "Klik untuk membuka isian Nomor WhatsApp baru, lalu klik Simpan (atau Batal untuk membatalkan). Nomor boleh diawali 08, 628, atau +62. Anda hanya dapat mengubah nomor milik akun Anda sendiri."),
             ("Ganti PIN", "Isi PIN sekarang, PIN baru (6 angka), dan Ulangi PIN baru, lalu klik Simpan PIN baru."),
             ("Keluar", "Tombol Keluar ada di bagian bawah menu samping.")],
            ["Buka menu Profil Saya.", "Untuk mengubah nomor WhatsApp: klik Edit Nomor WhatsApp, isi nomor baru, lalu klik Simpan.", "Isi tiga kolom PIN.", "Klik Simpan PIN baru.", "Untuk mengakhiri sesi, klik Keluar di menu samping."],
            ["Nomor WhatsApp baru tersimpan di database dan tetap tampil setelah Anda keluar lalu masuk kembali.", "PIN baru berlaku pada login berikutnya."],
            ["Muncul pesan hijau Nomor WhatsApp berhasil diperbarui atau PIN berhasil diganti."],
            [("Pesan Format nomor WhatsApp tidak sesuai", "Gunakan nomor seluler Indonesia, misalnya 0812xxxxxxxx atau +62 812xxxxxxxx. Nomor tidak boleh berisi huruf."),
             ("Pesan PIN sekarang salah", "Ketik ulang dengan teliti."),
             ("Lupa PIN", "Minta Pengurus mengatur ulang PIN lewat menu Data Pengguna.")]),

        "Panduan Penggunaan": G(
            "Berisi tutorial lengkap menu yang tersedia untuk Pengepul.",
            "Pengepul.", ["Tidak ada."],
            [("Tab dan judul halaman", "Klik judul halaman untuk membuka penjelasannya."),
             ("Panduan Halaman Ini", "Ikon tanda tanya kecil di bagian atas setiap halaman untuk membuka penjelasan halaman yang sedang dibuka.")],
            ["Pilih halaman yang ingin dipelajari.", "Baca langkah-langkahnya."],
            ["Tidak ada data yang berubah."], ["Penjelasan terbuka."],
            [("Ingin panduan halaman lain", "Buka menu Panduan Penggunaan dan pilih halamannya.")]),
    }




    # =====================================================================
    # PANDUAN UMUM (sebelum login) dan halaman baru versi 2.0
    # =====================================================================
    PANDUAN_UMUM = [
        ("1. Apa itu EcoLedger Darling", [
            ("p", "EcoLedger Darling adalah aplikasi untuk membantu kegiatan **Bank Sampah Darling Berseri**. Sampah yang disetorkan warga ditimbang dan dicatat, nilainya dihitung otomatis dari jenis, berat, dan harga, lalu masuk ke tabungan Nasabah."),
            ("p", "Aplikasi juga mencatat penjualan sampah kepada pengepul, stok sampah, pengeluaran, dan laporan, sehingga pencatatan lebih teratur dan mudah diperiksa.")]),
        ("2. Siapa saja yang menggunakan aplikasi", [
            ("u", ["**Pengurus**: petugas Bank Sampah yang mencatat dan mengelola kegiatan sehari-hari.",
                   "**Nasabah**: warga yang menabung sampah.",
                   "**Pengepul**: pembeli sampah yang datang mengangkut sampah dari Bank Sampah."]),
            ("p", "Akun dibuat oleh Pengurus. Pendaftaran tidak terbuka untuk umum.")]),
        ("3. Perbedaan Pengurus, Nasabah, dan Pengepul", [
            ("u", ["**Pengurus** dapat mencatat setoran, mengelola data Nasabah, memproses penarikan saldo, mencatat penjualan ke pengepul, mengatur stok dan harga, mencatat pengeluaran, dan melihat laporan. Hak akses Pengurus dapat berbeda-beda sesuai tugasnya.",
                   "**Nasabah** dapat melihat saldo tabungan dan riwayat setoran, menyetujui setoran, mengajukan penarikan saldo, serta memperbarui profil dan nomor WhatsApp. Nasabah hanya melihat datanya sendiri.",
                   "**Pengepul** dapat melihat perkiraan stok dan riwayat penjualan yang terkait dengannya. Pengepul tidak dapat melihat harga beli, saldo Nasabah, kas, atau pengeluaran."])]),
        ("4. Cara masuk ke aplikasi", [
            ("n", ["Klik **Masuk ke Aplikasi** di halaman awal.",
                   "Pilih jenis akun Anda: Pengurus, Nasabah, atau Pengepul.",
                   "Isi **Nama Lengkap**, **Nomor WhatsApp**, dan **PIN** (6 angka), lalu klik tombol Masuk. Huruf besar atau kecil pada nama tidak berpengaruh.",
                   "Jika PIN Anda masih sementara dari Pengurus, aplikasi meminta Anda membuat PIN baru terlebih dahulu.",
                   "Lupa PIN? Minta Pengurus mengatur ulang PIN Anda."]),
            ("p", "Tidak perlu email. Akun dibuat oleh Pengurus; jika belum punya akun, hubungi Pengurus Bank Sampah Darling Berseri.")]),
        ("5. Gambaran penggunaan aplikasi", [
            ("n", ["Nasabah membawa sampah ke Bank Sampah. Pengurus menimbang dan mencatat setoran di aplikasi.",
                   "Nasabah memeriksa dan menyetujui setoran (di lokasi atau lewat akunnya).",
                   "Ada tiga metode: **Tabungan** (nilai masuk saldo Nasabah dan dapat ditarik kapan saja), **Tunai** (nilai dibayar langsung, saldo tidak bertambah), dan **Sedekah** (nilai sampah disalurkan untuk masjid, Nasabah tidak menerima uang dan saldo tidak bertambah).",
                   "Saat pengepul datang, Pengurus mencatat penjualan. Stok sampah kembali nol dan kas diperbarui.",
                   "Pengurus melihat ringkasan dan laporan di dashboard."]),
            ("p", "Setelah masuk, menu **Panduan Penggunaan** di panel menu berisi tutorial lengkap sesuai jenis akun Anda, dan ikon **?** di atas setiap halaman menjelaskan halaman yang sedang dibuka.")]),
    ]

    PENGURUS["Dana Sedekah"] = G(
        "Mencatat dan memantau dana dari sampah yang disedekahkan untuk masjid. Dana ini terpisah dari kas operasional dan tidak dipakai untuk kebutuhan operasional.",
        "Pengurus yang berhak mengelola keuangan.",
        ["Ada setoran bermetode Sedekah yang sudah berstatus Disetujui (dibuat di Input Setoran)."],
        [("Tiga kartu", "Total dana sedekah masuk, Menunggu penyaluran, dan Sudah disalurkan."),
         ("Setoran sedekah yang disalurkan", "Pilih satu atau beberapa setoran yang dananya sudah diserahkan ke masjid. Tombol Pilih semua yang menunggu memilih semuanya."),
         ("Tanggal penyaluran dan Nama masjid penerima", "Isi tanggal sebenarnya dana diserahkan dan nama masjid. Catatan boleh dikosongkan."),
         ("Nominal yang disalurkan", "Otomatis sama dengan jumlah nilai setoran yang dipilih, supaya setiap rupiah dapat ditelusuri."),
         ("Riwayat penyaluran", "Daftar semua catatan penyaluran beserta setoran yang tercakup, pencatat, dan waktunya. Catatan yang salah dapat dibatalkan; dananya kembali berstatus Menunggu penyaluran."),
         ("Semua setoran sedekah", "Tabel seluruh setoran sedekah dengan status Menunggu penyaluran atau Sudah disalurkan.")],
        ["Buka menu Dana Sedekah.", "Lihat kartu Menunggu penyaluran.", "Setelah dana diserahkan ke masjid, pilih setoran yang bersangkutan.", "Isi tanggal dan nama masjid, periksa Nominal.", "Klik Catat penyaluran lalu Ya, catat penyaluran."],
        ["Setoran terpilih berubah menjadi Sudah disalurkan dan muncul di Riwayat penyaluran.", "Nasabah yang bersangkutan mendapat notifikasi, dan kartu Dana Sedekah di Beranda ikut berubah."],
        ["Kartu Sudah disalurkan bertambah sebesar nominal, Menunggu penyaluran berkurang dengan nominal yang sama."],
        [("Tidak ada setoran yang bisa dipilih", "Semua dana sudah disalurkan, atau belum ada setoran Sedekah yang disetujui nasabah."),
         ("Salah mencatat penyaluran", "Buka Riwayat penyaluran, klik catatan yang salah, lalu Batalkan catatan ini.")],
        "Dana sedekah tidak termasuk saldo tabungan Nasabah dan tidak masuk keuntungan. Net Kas sudah mengurangkannya, jadi dana ini tidak ikut tampak sebagai kas yang bebas dipakai."
    )

    PENGURUS["Import Data Nasabah"] = G(
        "Memasukkan banyak Nasabah beserta saldo awalnya sekaligus dari berkas Excel atau CSV, tanpa mengisi rincian jenis sampah.",
        "Pengurus Utama dan Pengurus Keuangan.",
        ["Template dari tombol Unduh template Excel atau Unduh template CSV, diisi dengan kolom nama, nomor_whatsapp, dan saldo_awal (kolom pin dan email boleh dikosongkan).",
         "Nomor ID Nasabah tidak perlu diisi; dibuat otomatis (NSB-0001, dst.)."],
        [("Unduh template", "Berkas kosong berisi judul kolom dan petunjuk pengisian. Lembar Petunjuk di berkas Excel tidak ikut diimpor."),
         ("Unggah berkas", "Pilih berkas .xlsx atau .csv (maksimal 2 MB dan 2000 baris)."),
         ("Pratinjau", "Setiap baris diberi status: Akan dibuat, Sudah terdaftar, atau Bermasalah, lengkap dengan keterangan. Belum ada data yang disimpan pada tahap ini."),
         ("Perbarui juga akun yang sudah terdaftar", "Tidak dicentang: akun lama dilewati. Dicentang: nomor WhatsApp hanya diisi jika masih kosong, dan saldo awal dicatat hanya jika akun itu belum punya saldo awal. Akun lama tidak pernah ditimpa."),
         ("Buat PIN acak", "Jika dicentang, tiap akun baru yang PIN-nya kosong di berkas mendapat PIN sementara 6 angka, dan Anda dapat mengunduh daftarnya satu kali. Nasabah diminta menggantinya saat masuk pertama kali."),
         ("Simpan data ke aplikasi", "Aktif setelah pratinjau dicentang diperiksa. Cadangan dibuat otomatis sebelum data disimpan.")],
        ["Buka menu Import Data Nasabah.", "Unduh template dan isi data Nasabah.", "Unggah berkas.", "Periksa pratinjau. Perbaiki baris Bermasalah di berkas jika perlu, lalu unggah ulang.",
         "Centang pernyataan sudah memeriksa, lalu klik Simpan data ke aplikasi.", "Baca hasil import, unduh daftar PIN bila dibuat, lalu klik Selesai."],
        ["Nasabah baru dibuat dengan Nomor ID otomatis. Saldo awal langsung masuk ke saldo tabungan sebagai Saldo awal, bukan setoran sampah, sehingga tidak muncul di riwayat setoran dan tidak mengubah pembelian, stok, atau net kas."],
        ["Muncul ringkasan jumlah berhasil, diperbarui, dilewati, dan bermasalah.", "Nasabah tampil di menu Nasabah beserta saldonya."],
        [("Baris bermasalah", "Baca kolom Keterangan: biasanya nomor WhatsApp kosong atau tidak valid, kombinasi nama + nomor ganda, PIN terlalu mudah ditebak, atau saldo bukan angka bulat."),
         ("Mengunggah berkas yang sama dua kali", "Aman: akun yang sudah terdaftar dilewati, sehingga tidak ada data ganda.")],
        "Saldo awal dicatat sekali per Nasabah. Untuk menambah saldo setelahnya, gunakan setoran biasa.")

    PENGURUS["Riwayat Aktivitas"] = G(
        "Melihat siapa melakukan apa dan kapan, serta riwayat login.",
        "Pengurus Utama.",
        ["Tidak ada yang perlu disiapkan."],
        [("Pelaku, Jenis aktivitas, Cari kata", "Menyaring catatan."), ("Tabel aktivitas", "Waktu, nama Pengurus, level, jenis aktivitas, dan rincian."), ("Riwayat login", "Waktu, nama dan nomor WhatsApp (sebagian disamarkan), hasil masuk atau gagal masuk. PIN tidak pernah disimpan atau dicatat.")],
        ["Buka menu Riwayat Aktivitas.", "Pilih pelaku atau jenis aktivitas bila ingin menyaring.", "Buka tab Riwayat login untuk melihat percobaan masuk."],
        ["Tidak ada perubahan data."], ["Catatan terbaru ada paling atas."],
        [("Aktivitas lama tidak ada", "Riwayat menyimpan 3000 catatan terbaru.")])

    PENGURUS["Update & Pengumuman"] = G(
        "Menulis informasi yang tampil di bagian Update Terbaru pada halaman awal aplikasi.",
        "Pengurus Utama.",
        ["Informasi yang benar-benar sudah resmi untuk diumumkan."],
        [("Judul, Kategori, Tanggal publikasi, Deskripsi", "Isi informasi yang akan tampil."), ("Status Terbit atau Draf", "Hanya Terbit yang tampil untuk pengunjung. Draf tersimpan tanpa tampil."),
         ("Ubah, Tarik ke draf, Terbitkan, Hapus", "Mengelola update yang sudah ada. Hapus meminta konfirmasi.")],
        ["Buka menu Update & Pengumuman.", "Isi judul, pilih kategori dan tanggal, tulis deskripsi.", "Pilih status Terbit lalu klik Simpan update."],
        ["Update berstatus Terbit langsung tampil di halaman awal, urut dari yang terbaru."], ["Muncul pesan Update disimpan."],
        [("Update tidak tampil di halaman awal", "Pastikan statusnya Terbit dan tanggal publikasinya sudah tiba.")],
        "Jika belum ada update yang diterbitkan, halaman awal menampilkan keadaan kosong yang rapi.")

    # halaman yang sudah ada: penyesuaian isi untuk versi 2.0
    PENGURUS["Data Pengguna"] = G(
        "Mendaftarkan Nasabah dan Pengepul, serta (untuk Pengurus Utama) mengelola akun Pengurus lengkap dengan level hak akses. Pendaftaran hanya dilakukan di sini.",
        "Pengurus Utama (semua akun) dan Pengurus Operasional (hanya Nasabah dan Pengepul).",
        ["Nama lengkap dan Nomor WhatsApp orang yang akan didaftarkan. Untuk akun Pengurus, tentukan levelnya.", "Email tidak wajib dan tidak dipakai untuk masuk."],
        [("Tabel akun", "Nomor ID, nama, nomor WhatsApp, peran, level, status, kesiapan masuk, email (opsional), dan terakhir masuk. PIN tidak pernah ditampilkan."),
         ("Buat akun baru", "Isi Nama lengkap, Nomor WhatsApp, Peran. Untuk Pengurus pilih Level: Pengurus Utama (semua menu), Pengurus Operasional (setoran, nasabah, stok, harga), atau Pengurus Keuangan (penarikan, penjualan, pengeluaran, laporan, import saldo). Saldo awal bersifat opsional untuk Nasabah. Pilih PIN otomatis (disarankan) atau tentukan sendiri."),
         ("PIN sementara", "Ditampilkan satu kali setelah akun dibuat atau PIN diatur ulang. Sampaikan secara pribadi. Secara bawaan pengguna diminta menggantinya saat masuk pertama kali."),
         ("Kelola akun", "Atur ulang PIN, aktifkan atau nonaktifkan akun, ubah data akun (nama, nomor WhatsApp, email), catat saldo awal bila belum ada, serta ubah peran dan level (Pengurus Utama). Tindakan penting meminta konfirmasi Ya atau Batal.")],
        ["Buka menu Data Pengguna.", "Isi data pada Buat akun baru lalu klik Buat akun.", "Catat PIN yang tampil dan sampaikan ke pemilik akun.",
         "Untuk mengubah akun lain, pilih akunnya di Kelola akun lalu pilih tindakan dan konfirmasi."],
        ["Semua akun Pengurus berhak penuh (sama rata), jadi tidak ada pilihan level. Akun baru bisa langsung masuk dengan Nama + Nomor WhatsApp + PIN. Akun nonaktif tidak bisa masuk. Setiap Pengurus tercatat dengan namanya sendiri di Riwayat Aktivitas."],
        ["Akun muncul di tabel dan tercatat di Riwayat Aktivitas."],
        [("Tidak dapat menonaktifkan akun", "Pengurus Utama terakhir yang aktif tidak dapat dinonaktifkan atau diturunkan levelnya."),
         ("Nama dan nomor WhatsApp sudah terdaftar", "Dalam satu jenis akun, kombinasi nama + nomor WhatsApp harus unik agar tidak tertukar saat masuk. Pastikan orangnya belum terdaftar, atau bedakan nama."),
         ("PIN ditolak", "PIN terdiri dari tepat 6 angka dan tidak boleh pola mudah ditebak seperti 123456 atau 111111.")])


    def _notif_setelah_beranda(d):
        """Urutkan agar halaman Notifikasi tepat di bawah Beranda, seperti urutan menu di aplikasi."""
        hasil = {}
        for k, v in d.items():
            if k in ("Notifikasi", "Panduan Penggunaan"):
                continue
            hasil[k] = v
            if k == "Beranda":
                hasil["Notifikasi"] = d["Notifikasi"]
                if "Panduan Penggunaan" in d:
                    hasil["Panduan Penggunaan"] = d["Panduan Penggunaan"]
        return hasil


    PENGURUS, NASABAH, PENGEPUL = (_notif_setelah_beranda(x) for x in (PENGURUS, NASABAH, PENGEPUL))
    PANDUAN = {"Pengurus": PENGURUS, "Nasabah": NASABAH, "Pengepul": PENGEPUL}

    # judul tampilan untuk halaman yang namanya di menu berbeda dengan judul halaman
    JUDUL = {("Pengurus", "Beranda"): "Beranda (Ringkasan Dashboard)"}

    # =====================================================================
    # MULAI CEPAT
    # =====================================================================
    MULAI_CEPAT = [
        ("Masuk ke aplikasi", ["Buka alamat aplikasi.", "Pilih jenis akun: Pengurus, Nasabah, atau Pengepul.", "Isi Nama Lengkap, Nomor WhatsApp, dan PIN (6 angka), lalu klik Masuk. Huruf besar atau kecil pada nama tidak berpengaruh.",
                               "Jika PIN Anda masih sementara dari Pengurus, aplikasi meminta Anda membuat PIN baru terlebih dahulu.",
                               "Jenis akun yang dipilih harus sama dengan jenis akun Anda. Jika ada isian yang tidak sesuai, muncul pesan Nama, nomor WhatsApp, atau PIN tidak sesuai. Setelah beberapa kali gagal, masuk ditahan sementara."]),
        ("Memakai menu", ["Menu ada di panel hijau di sisi kiri. Klik nama menu untuk membuka halamannya.",
                          "Setelah Anda memilih satu menu, panel menu menutup sendiri supaya layar lebih luas. Klik tombol hijau bergaris tiga (☰) di pojok kiri atas untuk membukanya kembali.",
                          "Untuk keluar, klik Keluar di bagian bawah panel menu."]),
        ("Meminta bantuan", ["Klik ikon tanda tanya (?) di bagian atas halaman untuk penjelasan halaman yang sedang dibuka.",
                             "Buka menu Panduan Penggunaan di panel menu untuk tutorial lengkap seluruh halaman.",
                             "Menu Panduan Penggunaan juga bisa dibuka lewat tombol di halaman Profil Saya (Nasabah dan Pengepul) atau Pengaturan (Pengurus)."]),
        ("Notifikasi", ["Menu Notifikasi (di bawah Beranda) menampilkan angka jumlah yang belum dibaca.",
                        "Klik salah satunya untuk membaca pemberitahuan, lalu klik Buka halaman untuk langsung menuju halaman yang berkaitan.",
                        "Gunakan Tandai Semua Dibaca untuk membersihkan angka. Riwayat tetap bisa dilihat lewat pilihan Semua riwayat."]),
        ("Lupa PIN", ["Minta Pengurus mengatur ulang PIN Anda lewat menu Data Pengguna."]),
    ]


    # =====================================================================
    # PENYAJI
    # =====================================================================
    def _daftar(st, items):
        st.markdown("\n".join(f"- {t}" for t in items))


    def _urut(st, items):
        st.markdown("\n".join(f"{i}. {t}" for i, t in enumerate(items, 1)))


    def sajikan(st, g):
        """Tampilkan satu panduan halaman, dengan urutan bagian yang sama untuk semua halaman."""
        st.markdown("**1. Fungsi halaman**")
        st.markdown(g["fungsi"])
        st.markdown("**2. Siapa yang dapat menggunakan**")
        st.markdown(g["siapa"])
        st.markdown("**3. Yang perlu disiapkan**")
        _daftar(st, g["siapkan"])
        st.markdown("**4. Penjelasan tombol, kolom, dan informasi**")
        _daftar(st, [f"**{a}**: {b}" for a, b in g["elemen"]])
        st.markdown("**5. Langkah-langkah**")
        _urut(st, g["langkah"])
        st.markdown("**6. Yang terjadi setelah tombol ditekan**")
        _daftar(st, g["setelah"])
        st.markdown("**7. Tanda proses berhasil**")
        _daftar(st, g["berhasil"])
        st.markdown("**8. Jika terjadi kendala**")
        _daftar(st, [f"**{a}**: {b}" for a, b in g["kendala"]])
        if g.get("catatan"):
            st.info(g["catatan"])


    def sajikan_langkah(st, bagian):
        """Tampilkan daftar (judul, langkah). Judul berawalan angka dibuat berurutan, selain itu berbutir."""
        for judul, langkah in bagian:
            st.markdown(f"**{judul}**")
            (_urut if judul[:1].isdigit() else _daftar)(st, langkah)
    return types.SimpleNamespace(**{k: v for k, v in locals().items() if not k.startswith('__')})


panduan = _modul_panduan()


SAMA_RATA = getattr(izin, "SAMA_RATA", True)  # tahan terhadap izin.py versi lama: bawaan sama rata
st.markdown(tema.CSS, unsafe_allow_html=True)
st.html(tema.JS_SIDEBAR, unsafe_allow_javascript=True)  # sidebar menutup otomatis setelah menu dipilih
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
                pembuka=[], audit=[], login_log=[], error_log=[], updates=[], update_seq=0, versi_log=[], wr=[], salur=[], pengaturan={"wa": ""})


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
    def _bersih(v):
        return v.strip().strip('"').strip("'").strip() if isinstance(v, str) else v
    v = os.environ.get(nama)
    if v and v.strip():
        return _bersih(v)
    try:
        sec = st.secrets
        v = sec.get(nama)
        if v is None:  # toleran: huruf besar/kecil tidak dibedakan, dan baris yang tertempel di bawah judul bagian [xxx] tetap terbaca
            for k in list(sec.keys()):
                isi = sec[k]
                if str(k).upper() == nama.upper():
                    v = isi
                    break
                if hasattr(isi, "keys") and not isinstance(isi, str):
                    for k2 in list(isi.keys()):
                        if str(k2).upper() == nama.upper():
                            v = isi[k2]
                            break
                    if v is not None:
                        break
        return _bersih(v) if isinstance(v, str) else v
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
D.setdefault("salur", [])        # penyaluran dana sedekah untuk masjid (v2.2): id, tgl, jumlah, penerima, dep_ids, status
with ST["lock"]:
    pastikan_nomor(D)  # Nasabah lama otomatis mendapat Nomor Nasabah; yang sudah punya tidak diubah
    if not D["versi_log"] or D["versi_log"][-1]["versi"] != versi.VERSI:
        D["versi_log"].append(dict(versi=versi.VERSI, waktu=now()))


def _tulis_dilarang():
    """True bila sesi ini sedang menampilkan tampilan baca-saja milik Pemantau. Dicek di SEMUA jalur tulis ke database
    (simpan data, cadangan), jadi walaupun ada kode halaman yang lolos dari tombol yang dinonaktifkan, data produksi tidak bisa tertulis."""
    try:
        return bool(st.session_state.get("_baca_saja"))
    except Exception:
        return False


def _pg_simpan(txt):
    """Simpan ke Postgres; sambung ulang sekali bila koneksi sudah diputus server (Neon tidur saat idle)."""
    if _tulis_dilarang():
        raise PermissionError("Penulisan ke database diblokir pada tampilan baca-saja Pemantau.")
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
    if _tulis_dilarang():
        raise PermissionError("Pembuatan cadangan diblokir pada tampilan baca-saja Pemantau.")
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
    if _tulis_dilarang():  # tampilan baca-saja Pemantau: tidak pernah menyimpan apa pun
        return
    try:
        txt = json.dumps(ST["db"], ensure_ascii=False, sort_keys=True)
        h = hashlib.sha256(txt.encode()).hexdigest()
        if h != ST["hash"]:
            with ST["lock"]:
                if ST["url"]:
                    _pg_simpan(txt)
                else:
                    if _tulis_dilarang():
                        raise PermissionError("Penulisan ke database diblokir pada tampilan baca-saja Pemantau.")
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


# ---------- metode transaksi (v2.2): Tabung (nilai masuk saldo), Tunai (dibayar langsung), Sedekah (dana untuk masjid) ----------
METODE = ("Tabung", "Tunai", "Sedekah")
METODE_LABEL = {"Tabung": "Tabungan", "Tunai": "Tunai", "Sedekah": "Sedekah"}
def mlabel(m): return METODE_LABEL.get(m, m)
def nilai_metode(m, a=None, b=None): return sum(total(d["items"]) for d in ok_dep() if d["metode"] == m and (a is None or inr(d["tgl"], a, b)))
def salur_aktif(): return [x for x in D["salur"] if x.get("status", "Tercatat") == "Tercatat"]
def ids_disalurkan(): return {i for x in salur_aktif() for i in x["dep_ids"]}
def sedekah_semua(a=None, b=None): return [d for d in ok_dep() if d["metode"] == "Sedekah" and (a is None or inr(d["tgl"], a, b))]
def sedekah_menunggu():
    ids = ids_disalurkan()
    return [d for d in sedekah_semua() if d["id"] not in ids]
def status_sedekah(d): return "Sudah disalurkan" if d["id"] in ids_disalurkan() else "Menunggu penyaluran"
def status_bayar(d): return "Sudah dibayar" if d.get("bayar") else "Belum dibayar"
def sedekah_masuk(a=None, b=None): return sum(total(d["items"]) for d in sedekah_semua(a, b))
def sedekah_tunggu(): return sum(total(d["items"]) for d in sedekah_menunggu())
def sedekah_disalurkan(a=None, b=None): return sum(x["jumlah"] for x in salur_aktif() if a is None or inr(x["tgl"], a, b))
def tunai_belum_bayar(a=None, b=None): return [d for d in ok_dep() if d["metode"] == "Tunai" and not d.get("bayar") and (a is None or inr(d["tgl"], a, b))]
def keterangan_metode(d):
    if d["metode"] == "Tunai":
        by = d.get("bayar")
        return "Sudah dibayar " + tgl(by["tgl"]) if by else "Belum dibayar"
    if d["metode"] == "Sedekah":
        return status_sedekah(d) if d["status"] == "Disetujui" else "Dana sedekah (setelah disetujui)"
    return "Masuk saldo tabungan" if d["status"] == "Disetujui" else "Masuk saldo setelah disetujui"
def terkunci(d):
    """Alasan sebuah setoran tidak boleh diedit/dibatalkan sebelum pencatatan terkait dibalik (supaya tidak ada pencatatan ganda/menggantung)."""
    if d["metode"] == "Tunai" and d.get("bayar"):
        return "Pembayaran tunai sudah dicatat. Batalkan pencatatan pembayarannya dulu untuk mengubah atau membatalkan setoran ini."
    if d["metode"] == "Sedekah" and d["id"] in ids_disalurkan():
        return "Dana sedekah dari setoran ini sudah dicatat disalurkan. Batalkan catatan penyalurannya di menu Dana Sedekah dulu."
    return None


def netkas(a, b):
    """(pembelian, penjualan, pengeluaran, net kas). Pembelian = setoran Tabungan + Tunai yang disetujui.
    Nilai setoran Sedekah BUKAN pembelian milik bank sampah: dana itu dititipkan untuk masjid, jadi dikurangkan dari net kas
    (net = penjualan - pembelian - dana sedekah - pengeluaran) dan tidak pernah dianggap keuntungan. Angkanya dipisah lewat sedekah_masuk()."""
    beli = nilai_metode("Tabung", a, b) + nilai_metode("Tunai", a, b)
    jual = sum(total(s["items"]) for s in aktif_sales() if inr(s["tgl"], a, b))
    out = sum(e["jumlah"] for e in D["exp"] if inr(e["tgl"], a, b))
    return beli, jual, out, jual - beli - sedekah_masuk(a, b) - out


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
        "Penjualan Pengepul": "Catat hasil timbangan dan harga jual saat pengepul datang.", "Pengeluaran Operasional": "Biaya seperti bensin dan perlengkapan.", "Dana Sedekah": "Dana sedekah untuk masjid dan riwayat penyalurannya.",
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
    # judul kolom (hanya tampil di layar lebar; di HP susunan baris sudah jelas dari isiannya)
    st.markdown('<div class="sr-head"><span>Jenis sampah</span><span>Berat / jumlah</span><span>Harga per satuan</span><span></span></div>', unsafe_allow_html=True)
    for rid in list(S[key]):
        # Satu baris = satu wadah. Urutan elemen TETAP (pilihan jenis, jumlah, info harga, tombol Hapus) karena CSS menata
        # keempatnya dengan grid berdasarkan urutan ini. Info harga selalu dirender (meski jenis belum dipilih) agar susunan tidak bergeser.
        with st.container(key=f"srow{ctx}_{rid}"):
            kj, kq = f"j{rid}", f"q{rid}"
            j = st.selectbox("Jenis", names, key=kj, label_visibility="collapsed", placeholder="Pilih jenis sampah", **({} if kj in S else {"index": None}))
            q = st.number_input("Jumlah", min_value=0.0, step=0.5, format="%.2f", key=kq, label_visibility="collapsed", **({} if kq in S else {"value": 0.0}))
            if j:
                t = tipe(j)
                h = pre.get(j, t["harga"])
                sat = html.escape(str(t["satuan"]))
                sub = f'Subtotal <b>{rp(q * h)}</b>' if q > 0 else "Subtotal Rp0"
                st.markdown(f'<div class="sr-info"><span class="sr-h">{rp(h)} <em>/ {sat}</em></span><span class="sr-s">{sub}</span></div>', unsafe_allow_html=True)
                if q > 0:
                    dup = dup or j in seen
                    seen.add(j)
                    items.append(dict(jenis=j, satuan=t["satuan"], jml=q, harga=h))
            else:
                st.markdown('<div class="sr-info sr-kosong"><span class="sr-h">Pilih jenis sampah</span><span class="sr-s">Harga muncul di sini</span></div>', unsafe_allow_html=True)
            if st.button("Hapus", key=f"x{rid}", icon=":material/delete:"):
                S[key].remove(rid)
                for k in (kj, kq):
                    S.pop(k, None)
                if not S[key]:
                    add_row(key, None)
                st.rerun()
    if dup:
        st.warning("Ada jenis sampah yang dipilih dua kali. Gabungkan jumlahnya jadi satu baris.")
    with st.container(key=f"barisbtn_add{ctx}"):
        if st.button("Tambah Item", icon=":material/add:", key=f"add{ctx}"):
            add_row(key, None)
            st.rerun()
        if st.button("Jenis baru", icon=":material/add_circle:", key=f"jb{ctx}", type="tertiary"):
            S.jb = not S.get("jb", False)
    if S.get("jb"):
        with st.container(border=True, key=f"jbox{ctx}"):
            n = st.text_input("Nama jenis sampah", key=f"jn{ctx}")
            u = st.radio("Satuan", ["kg", "pcs"], horizontal=True, key=f"ju{ctx}")
            h = st.number_input("Harga beli dari nasabah (Rp)", min_value=0, step=100, key=f"jh{ctx}")
            with st.container(key=f"barisbtn_jb{ctx}"):
                simpan_jb = st.button("Simpan", type="primary", key=f"js{ctx}")
                batal_jb = st.button("Batal", key=f"jx{ctx}")
            if simpan_jb:
                if not n.strip() or any(t["nama"].lower() == n.strip().lower() for t in D["types"]):
                    st.error("Nama kosong atau sudah ada.")
                else:
                    D["types"].append(dict(nama=n.strip(), satuan=u, harga=int(h), aktif=True))
                    D["hist"].append(dict(waktu=now(), jenis=n.strip(), lama=0, baru=int(h), oleh=CU["nama"]))
                    audit("Tambah jenis sampah", f"{n.strip()} · {rp(h)} per {u}")
                    S.jb = False
                    st.rerun()
            if batal_jb:
                S.jb = False
                st.rerun()
    return items, bool(items) and not dup


def reset_rows(ctx):
    for rid in S.pop(f"rows_{ctx}", []):
        for k in (f"j{rid}", f"q{rid}"):
            S.pop(k, None)


# ---------- halaman pengurus ----------
PERIODE = ["Hari ini", "Minggu ini", "Bulan ini", "Bulan lalu", "Tahun ini", "30 hari terakhir", "Semua", "Pilih tanggal"]


def rentang_periode(nama, kunci):
    """Rentang tanggal (awal, akhir, label) untuk filter periode di halaman rincian."""
    t = hari_ini()
    if nama == "Hari ini":
        return t, t, tgl_panjang(t)
    if nama == "Minggu ini":
        s0 = t - timedelta(days=t.weekday())
        return s0, t, f"Minggu ini ({tgl(s0.isoformat())} sampai {tgl(t.isoformat())})"
    if nama == "Tahun ini":
        return t.replace(month=1, day=1), t, f"Tahun {t.year}"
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


def kartu_klik(kunci, ikon, judul, nilai, sub, hero=False, ket="", tujuan=None):
    """Kartu dashboard yang bisa diklik: tampilan kartu (HTML) ditutupi satu tombol transparan di atasnya."""
    with st.container(key=f"kc_{kunci}"):
        st.markdown(f'<div class="kc{" hero" if hero else ""}"><div class="kt">{ico(ikon)}<span>{judul}</span></div><b>{nilai}</b>'
                    f'<div class="ks">{sub}</div>{f"<div class=ks>{ket}</div>" if ket else ""}<div class="kgo">Lihat rincian &rarr;</div></div>', unsafe_allow_html=True)
        st.button(f"Lihat rincian: {judul}", key=f"kcb_{kunci}", on_click=buka_detail, args=(tujuan or kunci,))


def baris_setoran(rows):
    return pd.DataFrame([{"Tanggal": tgl(d["tgl"]), "Nomor ID": no_nsb(d["email"]) or "-", "Nama Nasabah": d["nama"], "Metode": mlabel(d["metode"]),
                          "Nilai": rp(total(d["items"])), "Keterangan": keterangan_metode(d), "No. setoran": f"#{d['id']}"} for d in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)])


def jenis_ringkas(items):
    return ", ".join(f'{i["jenis"]} {fmt(i["jml"])} {i["satuan"]}' for i in items)


def pg_detail(k):
    pengurus_keu = izin.boleh_keuangan(CU)
    if k in ("net", "jual", "keluar", "sedekah", "tunai_belum") and not pengurus_keu:
        return tutup_detail()
    judul = {"beli_tab": "Pembelian Tabungan", "beli_tunai": "Pembelian Tunai", "sedekah": "Dana Sedekah untuk Masjid", "tunai_belum": "Pembayaran Tunai Belum Dibayar",
             "net": "Net Kas", "beli": "Pembelian dari Nasabah", "jual": "Penjualan ke Pengepul", "keluar": "Pengeluaran Operasional",
             "setoran": "Setoran yang Disetujui", "menunggu": "Setoran Menunggu Persetujuan", "nasabah": "Nasabah Terdaftar"}[k]
    ket = {"beli_tab": "Setoran metode Tabungan yang sudah disetujui. Nilainya masuk ke saldo tabungan Nasabah.",
           "beli_tunai": "Setoran metode Tunai yang sudah disetujui. Dibayar langsung ke Nasabah dan tidak menambah saldo tabungan.",
           "sedekah": "Nilai sampah yang disedekahkan untuk masjid. Dicatat terpisah dan bukan bagian dari kas operasional.",
           "tunai_belum": "Setoran Tunai yang sudah disetujui tetapi pembayarannya ke Nasabah belum dicatat.",
           "net": "Penjualan dikurangi pembelian, dana sedekah, dan pengeluaran, beserta transaksi yang membentuknya.",
           "beli": "Setoran Nasabah yang sudah disetujui. Setoran yang masih menunggu persetujuan tidak dihitung.",
           "jual": "Penjualan sampah kepada Pengepul yang masih berstatus Aktif.",
           "keluar": "Biaya operasional yang dicatat Pengurus.",
           "setoran": "Daftar setoran yang sudah disetujui pada periode yang dipilih.",
           "menunggu": "Setoran yang belum disetujui Nasabah. Saldo dan stok belum bertambah untuk setoran ini.",
           "nasabah": "Daftar Nasabah yang aktif beserta Nomor ID dan saldonya."}[k]
    with st.container(key="detailbar"):
        st.button("Kembali ke Beranda", icon=":material/arrow_back:", key="detail_kembali", on_click=tutup_detail)
    if k in ("menunggu", "nasabah", "tunai_belum"):
        head(judul, ket, "Data saat ini")
        a = b = None
    else:
        a, b, label = pilih_periode(k)
        head(judul, ket, label)
    if k == "net":
        beli, jual, out, net = netkas(a, b)
        st.markdown('<div class="rumus">'
                    f'<div class="rw plus"><span>Total penjualan ke Pengepul</span><b>{rp(jual)}</b></div>'
                    f'<div class="rw min"><span>Total pembelian dari Nasabah (Tabungan + Tunai)</span><b>&minus; {rp(beli)}</b></div>'
                    f'<div class="rw min"><span>Dana sedekah untuk masjid (dititipkan, bukan kas operasional)</span><b>&minus; {rp(sedekah_masuk(a, b))}</b></div>'
                    f'<div class="rw min"><span>Total pengeluaran operasional</span><b>&minus; {rp(out)}</b></div>'
                    f'<div class="rw tot"><span>Net kas</span><b>{rp(net)}</b></div></div>', unsafe_allow_html=True)
        st.caption("Perhitungan: Net kas = Penjualan − Pembelian (Tabungan + Tunai) − Dana sedekah − Pengeluaran. Dana sedekah tidak dianggap keuntungan dan tidak bisa dipakai untuk operasional. Saldo awal Nasabah bukan pembelian sehingga tidak masuk perhitungan ini.")
        ev = [(d["tgl"], d["id"], "Pembelian dari Nasabah", f'{no_nsb(d["email"]) or "-"} · {d["nama"]} ({mlabel(d["metode"])})', -total(d["items"])) for d in ok_dep() if inr(d["tgl"], a, b) and d["metode"] != "Sedekah"]
        ev += [(d["tgl"], d["id"], "Dana sedekah (masjid)", f'{no_nsb(d["email"]) or "-"} · {d["nama"]} · {status_sedekah(d)}', -total(d["items"])) for d in sedekah_semua(a, b)]
        ev += [(s["tgl"], s["id"], "Penjualan ke Pengepul", f'{s["pengepul"]} · {jenis_ringkas(s["items"])}', total(s["items"])) for s in aktif_sales() if inr(s["tgl"], a, b)]
        ev += [(e["tgl"], e["id"], "Pengeluaran", f'{e["kategori"]} · {e["deskripsi"] or "-"}', -e["jumlah"]) for e in D["exp"] if inr(e["tgl"], a, b)]
        st.markdown('<div class="sec"><b>Transaksi yang membentuk angka ini</b></div>', unsafe_allow_html=True)
        if ev:
            st.dataframe(pd.DataFrame([{"Tanggal": tgl(x[0]), "Jenis": x[2], "Keterangan": x[3], "Nilai": ("+" if x[4] > 0 else "−") + rp(abs(x[4]))} for x in sorted(ev, key=lambda x: (x[0], x[1]), reverse=True)]), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("receipt")}<b>Belum ada transaksi pada periode ini</b><p>Net kas Rp0 karena belum ada pembelian, penjualan, atau pengeluaran yang tercatat.</p></div>', unsafe_allow_html=True)
    elif k == "sedekah":
        rows = sedekah_semua(a, b)
        sl = [x for x in salur_aktif() if inr(x["tgl"], a, b)]
        st.markdown(grid([("Dana sedekah masuk (periode ini)", rp(sedekah_masuk(a, b))), ("Sudah disalurkan (periode ini)", rp(sedekah_disalurkan(a, b))),
                          ("Belum disalurkan (semua waktu)", rp(sedekah_tunggu()))]), unsafe_allow_html=True)
        if izin.boleh_halaman(CU, "Dana Sedekah"):
            st.button("Buka Dana Sedekah", icon=":material/volunteer_activism:", key="dt_sedekah", type="primary", on_click=go, args=("Dana Sedekah",))
        st.markdown('<div class="sec"><b>Setoran sedekah pada periode ini</b></div>', unsafe_allow_html=True)
        if rows:
            df = baris_setoran(rows)
            df["Status"] = [status_sedekah(d) for d in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)]
            st.dataframe(df, hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("receipt")}<b>Belum ada dana sedekah pada periode ini</b><p>Dana muncul di sini setelah setoran bermetode Sedekah disetujui.</p></div>', unsafe_allow_html=True)
        st.markdown('<div class="sec"><b>Penyaluran kepada masjid pada periode ini</b></div>', unsafe_allow_html=True)
        if sl:
            st.dataframe(pd.DataFrame([{"Tanggal": tgl(x["tgl"]), "Penerima": x["penerima"], "Nominal": rp(x["jumlah"]), "Jumlah setoran": len(x["dep_ids"]), "Dicatat oleh": x["oleh"]} for x in sorted(sl, key=lambda x: (x["tgl"], x["id"]), reverse=True)]), hide_index=True, width="stretch")
        else:
            st.caption("Belum ada penyaluran pada periode ini.")
    elif k == "tunai_belum":
        rows = tunai_belum_bayar()
        st.markdown(grid([("Setoran belum dibayar", len(rows)), ("Nilai belum dibayar", rp(sum(total(d["items"]) for d in rows)))]), unsafe_allow_html=True)
        if rows and izin.boleh_halaman(CU, "Kelola Setoran"):
            st.button("Buka Kelola Setoran", icon=":material/receipt_long:", key="dt_kelola_tunai", type="primary", on_click=go, args=("Kelola Setoran",))
        if rows:
            st.dataframe(baris_setoran(rows), hide_index=True, width="stretch")
        else:
            st.markdown(f'<div class="es">{ico("check")}<b>Semua pembayaran tunai sudah dicatat</b><p>Tidak ada setoran Tunai yang menunggu pembayaran.</p></div>', unsafe_allow_html=True)
    elif k in ("beli", "beli_tab", "beli_tunai", "setoran"):
        mf = {"beli_tab": ("Tabung",), "beli_tunai": ("Tunai",), "beli": ("Tabung", "Tunai")}.get(k, METODE)
        rows = [d for d in ok_dep() if inr(d["tgl"], a, b) and d["metode"] in mf]
        menunggu = len([d for d in D["dep"] if d["status"] == "Menunggu" and inr(d["tgl"], a, b)])
        st.markdown(grid([("Total nilai" if k == "setoran" else "Total pembelian dari Nasabah", rp(sum(total(d["items"]) for d in rows))), ("Jumlah setoran disetujui", len(rows)), ("Jumlah Nasabah", len({d["email"] for d in rows}))]
                          + ([("Tabungan / Tunai / Sedekah", " / ".join(rp(sum(total(d["items"]) for d in rows if d["metode"] == m)) for m in METODE))] if k == "setoran" else [])), unsafe_allow_html=True)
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
        kartu_kas.append(("net", "wallet", "Net Kas Bulan Ini", rp(net), "Penjualan − Pembelian − Sedekah − Pengeluaran", True, lalu(pnet)))
    kartu_kas.append(("beli", "bag", "Pembelian dari Nasabah", rp(beli), f"{len([x for x in ok_b if x['metode'] != 'Sedekah'])} setoran Tabungan dan Tunai", False, lalu(pbeli)))
    if keu:
        kartu_kas.append(("jual", "truck", "Penjualan ke Pengepul", rp(jual), f"{nj} penjualan", False, lalu(pjual)))
        kartu_kas.append(("keluar", "receipt", "Pengeluaran Operasional", rp(out), f"{nk} catatan", False, lalu(pout)))
    with st.container(key=f"kcg{len(kartu_kas)}"):
        for kk, ik, jd, nl, sb, hr, kt in kartu_kas:
            kartu_klik(kk, ik, jd, nl, sb, hr, kt)
    st.caption("Klik salah satu kartu untuk melihat rincian transaksinya.")
    st.markdown('<div class="sec"><b>Metode Transaksi Bulan Ini</b></div>', unsafe_allow_html=True)
    tb, tt = [x for x in ok_b if x["metode"] == "Tabung"], [x for x in ok_b if x["metode"] == "Tunai"]
    bb = tunai_belum_bayar()
    with st.container(key="kcg3m"):
        kartu_klik("beli_tab", "bag", "Pembelian Tabungan", rp(nilai_metode("Tabung", a, t)), f"{len(tb)} setoran masuk saldo tabungan")
        kartu_klik("beli_tunai", "wallet", "Pembelian Tunai", rp(nilai_metode("Tunai", a, t)), f"{len(tt)} setoran dibayar langsung")
        kartu_klik("saldo_nsb", "users", "Saldo Tabungan Nasabah", rp(sum(saldo(u["email"]) for u in nasabah_aktif())), "total saldo seluruh Nasabah aktif", tujuan="nasabah")
    if keu:
        st.markdown('<div class="sec"><b>Dana Sedekah untuk Masjid</b> <small>(terpisah dari kas operasional)</small></div>', unsafe_allow_html=True)
        with st.container(key="kcg3s"):
            kartu_klik("sed_masuk", "receipt", "Nilai Sampah Disedekahkan", rp(sedekah_masuk(a, t)), f"{len(sedekah_semua(a, t))} setoran bulan ini", tujuan="sedekah")
            kartu_klik("sed_tunggu", "clock", "Belum Disalurkan", rp(sedekah_tunggu()), f"{len(sedekah_menunggu())} setoran, semua waktu", False, "Berstatus Menunggu penyaluran", tujuan="sedekah")
            kartu_klik("sed_salur", "check", "Sudah Disalurkan", rp(sedekah_disalurkan(a, t)), "penyaluran bulan ini", tujuan="sedekah")
        if bb:
            st.caption(f"Ada {len(bb)} setoran Tunai senilai {rp(sum(total(x['items']) for x in bb))} yang pembayarannya belum dicatat.")
            st.button("Lihat pembayaran tunai yang belum dicatat", key="lihat_tunai_belum", on_click=buka_detail, args=("tunai_belum",))
    wait = [x for x in D["dep"] if x["status"] == "Menunggu"]
    st.markdown('<div class="sec"><b>Operasional</b></div>', unsafe_allow_html=True)
    with st.container(key="kcg3o"):
        kartu_klik("setoran", "check", "Setoran bulan ini", len(ok_b), "disetujui bulan ini")
        kartu_klik("menunggu", "clock", "Menunggu persetujuan", len(wait), "perlu tindakan" if wait else "tidak ada yang menunggu")
        kartu_klik("nasabah", "users", "Nasabah terdaftar", len(nasabah_aktif()), "akun Nasabah aktif")
    st.markdown('<div class="sec"><b>Analitik Setoran</b></div>', unsafe_allow_html=True)
    per = st.segmented_control("Periode grafik", ["Bulan ini", "30 hari", "Semua"], default="Bulan ini", key="per_graf", label_visibility="collapsed") or "Bulan ini"
    d1 = {"Bulan ini": a, "30 hari": t - timedelta(days=29), "Semua": date.min}[per]
    rows = [x for x in ok_dep() if inr(x["tgl"], d1, t)]
    kg = [(x["tgl"], i["jenis"], i["jml"]) for x in rows for i in x["items"] if i["satuan"] == "kg"]
    if kg:
        LAY = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=300, margin=dict(t=44, b=10, l=10, r=10), showlegend=False,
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


def catat_bayar(d, tanggal):
    """Catat pembayaran tunai kepada nasabah. Nominal selalu sama dengan total setoran. Tidak menyentuh saldo tabungan."""
    d["bayar"] = dict(tgl=tanggal.isoformat(), jumlah=total(d["items"]), oleh=CU["nama"], waktu=now())
    catat(d, f"Pembayaran tunai {rp(d['bayar']['jumlah'])} kepada nasabah dicatat oleh {CU['nama']} (tanggal {tgl(d['bayar']['tgl'])})")


def simpan_setoran(u, items, metode, langsung, tgl_bayar=None):
    d = dict(id=nid(), tgl=hari_ini().isoformat(), email=u["email"], nama=u["nama"], metode=metode, items=items,
             status="Disetujui" if langsung else "Menunggu", sold=None, ver=1, log=[], oleh=CU["nama"], tok=S.tok)
    catat(d, f"Dibuat oleh {CU['nama']}")
    if langsung:
        d["disetujui_oleh"] = f"{CU['nama']} (konfirmasi langsung nasabah di lokasi)"
        d["disetujui_pada"] = now()
        catat(d, "Disetujui: nasabah menyetujui di lokasi, dicatat pengurus")
        if metode == "Tunai" and tgl_bayar:
            catat_bayar(d, tgl_bayar)
    D["dep"].append(d)
    audit("Input setoran", f"#{d['id']} · {nm_no(u['email'], u['nama'])} · {rp(total(items))} · {mlabel(metode)} · " + ("disetujui di lokasi" if langsung else "menunggu persetujuan nasabah"))
    return d


def pg_input():
    head("Input Setoran")
    S.setdefault("tok", secrets.token_hex(8))
    d = next((x for x in D["dep"] if x["id"] == S.get("terakhir")), None)
    if d:
        st.success(f"Transaksi #{d['id']} tersimpan: {nm_no(d['email'], d['nama'])} · {rp(total(d['items']))} · {mlabel(d['metode'])} · {d['status']}")
        st.dataframe(tabel_items(d["items"]), hide_index=True, width="stretch")
        if d["status"] == "Menunggu":
            st.info("Menunggu persetujuan nasabah lewat akunnya. Saldo dan stok belum bertambah.")
        else:
            st.caption(f"Disetujui oleh {d['disetujui_oleh']} pada {wkt(d['disetujui_pada'])}.")
        st.caption("Pencatatan: " + keterangan_metode(d) + ". " + {"Tabung": "Saldo tabungan nasabah bertambah.", "Tunai": "Saldo tabungan tidak bertambah.",
                                                                   "Sedekah": "Dicatat sebagai dana sedekah untuk masjid. Saldo tabungan tidak bertambah."}[d["metode"]])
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
    metode = st.radio("Metode transaksi", list(METODE), horizontal=True, format_func=mlabel, key="metode_input")
    st.info({"Tabung": "**Tabungan**: nilai sampah masuk ke saldo tabungan nasabah setelah setoran disetujui.",
             "Tunai": "**Tunai**: nilai sampah dibayar langsung kepada nasabah. Saldo tabungan tidak bertambah.",
             "Sedekah": "**Sedekah**: nilai sampah dicatat sebagai dana sedekah untuk masjid. Nasabah tidak menerima uang dan saldo tabungan tidak bertambah. Dana ini dicatat terpisah dari kas operasional."}[metode])
    st.markdown("**Rincian sampah**")
    items, ok = form_rows("new")
    st.markdown(f'<div class="net"><span>Total setoran</span><b>{rp(total(items))}</b></div>', unsafe_allow_html=True)
    st.write("")
    cara = st.radio("Persetujuan nasabah", ["Nasabah setuju di lokasi", "Nasabah setuju lewat akunnya"], horizontal=True)
    langsung = cara == "Nasabah setuju di lokasi"
    setuju = st.checkbox("Rincian sudah ditunjukkan dan nasabah menyatakan setuju") if langsung else True
    bayar_sekarang, tgl_bayar = False, hari_ini()
    if metode == "Tunai":
        if langsung:
            bayar_sekarang = st.checkbox(f"Uang {rp(total(items))} sudah diserahkan kepada nasabah", key="bayar_sekarang")
            if bayar_sekarang:
                tgl_bayar = st.date_input("Tanggal pembayaran", hari_ini(), max_value=hari_ini(), format="DD/MM/YYYY", key="tgl_bayar_input")
            else:
                st.caption("Status pembayaran: Belum dibayar. Dapat dicatat kemudian di menu Kelola Setoran.")
        else:
            st.caption("Pembayaran tunai dicatat di menu Kelola Setoran setelah nasabah menyetujui setoran.")
    if st.button("Simpan & Setujui" if langsung else "Simpan & Kirim ke Nasabah", type="primary", disabled=not ok or not setuju or total(items) <= 0):
        dup = next((x for x in D["dep"] if x.get("tok") == S.tok), None)
        S.terakhir = dup["id"] if dup else simpan_setoran(next(u for u in nas if u["email"] == em_pilih), items, metode, langsung, tgl_bayar if bayar_sekarang else None)["id"]
        st.rerun()


def pg_kelola():
    head("Kelola Setoran")
    eid = S.get("edit_id")
    if eid:
        d = next(x for x in D["dep"] if x["id"] == eid)
        st.subheader(f"Edit setoran {nm_no(d['email'], d['nama'])} · {tgl(d['tgl'])}")
        metode_baru = st.radio("Metode transaksi", list(METODE), horizontal=True, format_func=mlabel, index=METODE.index(d["metode"]) if d["metode"] in METODE else 0, key=f"em{eid}")
        items, ok = form_rows(f"e{eid}", d)
        st.markdown(f'<div class="net"><span>Total baru</span><b>{rp(total(items))}</b></div>', unsafe_allow_html=True)
        a, b, _ = st.columns([2, 1, 3])
        if a.button("Simpan perubahan", type="primary", disabled=not ok):
            if metode_baru != d["metode"]:
                catat(d, f"Metode diubah dari {mlabel(d['metode'])} ke {mlabel(metode_baru)} oleh {CU['nama']}")
            d["items"], d["status"], d["ver"], d["metode"] = items, "Menunggu", d["ver"] + 1, metode_baru
            catat(d, f"Diedit oleh {CU['nama']}, menunggu persetujuan ulang")
            audit("Edit setoran", f"#{d['id']} · {nm_no(d['email'], d['nama'])} · {mlabel(d['metode'])} · total baru {rp(total(items))}, menunggu persetujuan ulang")
            reset_rows(f"e{eid}")
            S.edit_id = None
            st.rerun()
        if b.button("Batal"):
            reset_rows(f"e{eid}")
            S.edit_id = None
            st.rerun()
        return
    c1, c2 = st.columns(2)
    f = c1.selectbox("Status", ["Semua", "Menunggu", "Disetujui", "Dibatalkan"])
    fm = c2.selectbox("Metode", ["Semua"] + list(METODE), format_func=lambda m: "Semua" if m == "Semua" else mlabel(m))
    data = [d for d in reversed(D["dep"]) if (f == "Semua" or d["status"] == f) and (fm == "Semua" or d["metode"] == fm)]
    if not data:
        st.info("Belum ada setoran.")
    for d in data:
        with st.expander(f'{tgl(d["tgl"])} · {nm_no(d["email"], d["nama"])} · {rp(total(d["items"]))} · {mlabel(d["metode"])} · {d["status"]}'):
            st.markdown(pill(d["status"]) + f' versi {d["ver"]} · {keterangan_metode(d)}', unsafe_allow_html=True)
            st.dataframe(tabel_items(d["items"]), hide_index=True, width="stretch")
            if d["status"] == "Disetujui" and d["metode"] == "Tunai":
                if d.get("bayar"):
                    st.caption(f"Dibayar {rp(d['bayar']['jumlah'])} pada {tgl(d['bayar']['tgl'])} (dicatat {d['bayar']['oleh']}).")
                    if tombol_konfirmasi("Batalkan catatan pembayaran", f"bbayar{d['id']}", f"Catatan pembayaran {rp(d['bayar']['jumlah'])} akan dihapus dan status kembali Belum dibayar. Lakukan ini hanya jika uangnya belum benar-benar diserahkan atau salah catat.", "Ya, batalkan catatan"):
                        catat(d, f"Catatan pembayaran tunai dibatalkan oleh {CU['nama']}")
                        audit("Batalkan catatan pembayaran tunai", f"#{d['id']} · {nm_no(d['email'], d['nama'])} · {rp(d['bayar']['jumlah'])}")
                        d["bayar"] = None
                        st.rerun()
                else:
                    tb = st.date_input("Tanggal pembayaran", hari_ini(), max_value=hari_ini(), format="DD/MM/YYYY", key=f"tb{d['id']}")
                    if st.button(f"Catat sudah dibayar {rp(total(d['items']))}", key=f"cb{d['id']}", type="primary"):
                        catat_bayar(d, tb)
                        audit("Pembayaran tunai ke nasabah", f"#{d['id']} · {nm_no(d['email'], d['nama'])} · {rp(total(d['items']))} · tanggal {tgl(tb.isoformat())}")
                        st.rerun()
            if d["sold"]:
                st.caption("Sudah masuk penjualan, batalkan penjualannya dulu untuk mengubah setoran ini.")
            elif d["status"] != "Dibatalkan" and terkunci(d):
                st.caption(terkunci(d))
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
    ok_n = [d for d in ok_dep() if d["email"] == em]
    st.markdown(grid([(f"Saldo tabungan {nm} ({no_nsb(em) or '-'})", rp(saldo(em))), ("Setoran Tunai dibayar", rp(sum(total(d["items"]) for d in ok_n if d["metode"] == "Tunai" and d.get("bayar")))),
                      ("Sampah disedekahkan", rp(sum(total(d["items"]) for d in ok_n if d["metode"] == "Sedekah")))]), unsafe_allow_html=True)
    rows = [dict(Tanggal=tgl(d["tgl"]), Jenis="Setoran " + mlabel(d["metode"]), Rp=rp(total(d["items"])), Status=d["status"], Keterangan=keterangan_metode(d)) for d in D["dep"] if d["email"] == em]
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

def _pilih_semua_sedekah():
    S["salur_pilih"] = [d["id"] for d in sedekah_menunggu()]


def pg_sedekah():
    head("Dana Sedekah", "Dana dari sampah yang disedekahkan untuk masjid. Dicatat terpisah dari kas operasional dan tidak bisa dipakai untuk kebutuhan operasional.")
    masuk, tunggu, salur = sedekah_masuk(), sedekah_tunggu(), sedekah_disalurkan()
    st.markdown(grid([("Total dana sedekah masuk", rp(masuk)), ("Menunggu penyaluran", rp(tunggu)), ("Sudah disalurkan", rp(salur))]), unsafe_allow_html=True)
    st.caption("Angka dihitung dari setoran bermetode Sedekah yang sudah disetujui dan dari catatan penyaluran. Tidak ikut dalam saldo tabungan Nasabah maupun kas operasional.")
    st.markdown('<div class="sec"><b>Catat penyaluran kepada masjid</b></div>', unsafe_allow_html=True)
    pend = sedekah_menunggu()
    if not pend:
        st.markdown(f'<div class="es">{ico("check")}<b>Tidak ada dana yang menunggu penyaluran</b><p>Dana muncul di sini setelah setoran bermetode Sedekah disetujui.</p></div>', unsafe_allow_html=True)
    else:
        st.session_state.setdefault("salur_pilih", [])
        S["salur_pilih"] = [i for i in S["salur_pilih"] if i in {d["id"] for d in pend}]
        st.multiselect("Setoran sedekah yang disalurkan", [d["id"] for d in pend], key="salur_pilih", placeholder="Pilih satu atau beberapa setoran",
                       format_func=lambda i: next(f'#{d["id"]} · {tgl(d["tgl"])} · {nm_no(d["email"], d["nama"])} · {rp(total(d["items"]))}' for d in pend if d["id"] == i))
        st.button("Pilih semua yang menunggu", key="salur_semua", on_click=_pilih_semua_sedekah)
        pilih = [d for d in pend if d["id"] in S["salur_pilih"]]
        nominal = sum(total(d["items"]) for d in pilih)
        c1, c2 = st.columns(2)
        tg = c1.date_input("Tanggal penyaluran", hari_ini(), max_value=hari_ini(), format="DD/MM/YYYY", key="salur_tgl")
        pen = c2.text_input("Nama masjid penerima", value="Masjid", key="salur_penerima").strip()
        cat = st.text_input("Catatan (opsional)", key="salur_catatan", max_chars=200).strip()
        st.markdown(f'<div class="net"><span>Nominal yang disalurkan</span><b>{rp(nominal)}</b></div>', unsafe_allow_html=True)
        st.caption("Nominal sama dengan jumlah nilai setoran yang dipilih, agar setiap rupiah dana sedekah dapat ditelusuri.")
        st.write("")
        if tombol_konfirmasi("Catat penyaluran", "salur", f"Dana {rp(nominal)} dari {len(pilih)} setoran akan dicatat sudah disalurkan kepada {pen or 'masjid'} pada {tgl(tg.isoformat())}.", "Ya, catat penyaluran", tipe="primary",
                             disabled=not pilih or not pen):
            ids = {d["id"] for d in sedekah_menunggu()}
            if not pilih or not {d["id"] for d in pilih} <= ids:  # cegah pencatatan ganda (mis. dobel klik atau sesi lain sudah mencatat)
                st.error("Sebagian setoran yang dipilih sudah tercatat disalurkan. Muat ulang halaman ini.")
            else:
                sid = nid()
                D["salur"].append(dict(id=sid, tgl=tg.isoformat(), jumlah=nominal, penerima=pen, catatan=cat, dep_ids=[d["id"] for d in pilih], oleh=CU["nama"], waktu=now(), status="Tercatat"))
                audit("Penyaluran dana sedekah", f"#{sid} · {rp(nominal)} kepada {pen} · {len(pilih)} setoran · tanggal {tgl(tg.isoformat())}")
                st.rerun()  # pilihan dikosongkan otomatis karena setoran tadi tidak lagi berstatus menunggu
    st.markdown('<div class="sec"><b>Riwayat penyaluran</b></div>', unsafe_allow_html=True)
    riw = sorted(D["salur"], key=lambda x: x["id"], reverse=True)
    if not riw:
        st.caption("Belum ada penyaluran yang dicatat.")
    for x in riw:
        batal = x.get("status") == "Dibatalkan"
        with st.expander(f'#{x["id"]} · {tgl(x["tgl"])} · {rp(x["jumlah"])} · {x["penerima"]}' + (" · DIBATALKAN" if batal else "")):
            st.markdown(pill("Dibatalkan" if batal else "Sudah disalurkan") + f' dicatat oleh {html.escape(x["oleh"])} pada {wkt(x["waktu"])}', unsafe_allow_html=True)
            if x.get("catatan"):
                st.caption("Catatan: " + x["catatan"])
            dd = {d["id"]: d for d in D["dep"]}
            st.dataframe(pd.DataFrame([{"No. setoran": f"#{i}", "Tanggal": tgl(dd[i]["tgl"]), "Nasabah": nm_no(dd[i]["email"], dd[i]["nama"]), "Nilai": rp(total(dd[i]["items"]))} for i in x["dep_ids"] if i in dd]), hide_index=True, width="stretch")
            if batal:
                st.caption(f'Dibatalkan oleh {x.get("batal_oleh", "-")} pada {wkt(x.get("batal_waktu", x["waktu"]))}. Dana kembali berstatus Menunggu penyaluran.')
            elif tombol_konfirmasi("Batalkan catatan ini", f"bsalur{x['id']}", f"Catatan penyaluran {rp(x['jumlah'])} dibatalkan dan dananya kembali berstatus Menunggu penyaluran. Gunakan hanya jika salah catat.", "Ya, batalkan catatan"):
                x["status"], x["batal_oleh"], x["batal_waktu"] = "Dibatalkan", CU["nama"], now()
                audit("Batalkan penyaluran dana sedekah", f"#{x['id']} · {rp(x['jumlah'])}")
                st.rerun()
    st.markdown('<div class="sec"><b>Semua setoran sedekah</b></div>', unsafe_allow_html=True)
    rows = sedekah_semua()
    if rows:
        df = baris_setoran(rows)
        df["Status"] = [status_sedekah(d) for d in sorted(rows, key=lambda x: (x["tgl"], x["id"]), reverse=True)]
        st.dataframe(df, hide_index=True, width="stretch")
    else:
        st.caption("Belum ada setoran sedekah yang disetujui.")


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
    for ti, t in enumerate(D["types"]):
        # satu wadah per jenis; urutan elemen tetap (nama, satuan, harga, tombol) karena CSS (kunci jrow) menatanya dengan grid
        with st.container(key=f"jrow{ti}"):
            st.markdown(f'**{t["nama"]}** ' + ("" if t["aktif"] else pill("Nonaktif")), unsafe_allow_html=True)
            st.write(f'per {t["satuan"]}' + (" (terkunci)" if t["nama"] in used else ""))
            h = st.number_input("Harga", min_value=0, step=100, value=int(t["harga"]), key=f'h{t["nama"]}', label_visibility="collapsed")
            if h != t["harga"]:
                D["hist"].append(dict(waktu=now(), jenis=t["nama"], lama=t["harga"], baru=int(h), oleh=CU["nama"]))
                audit("Ubah harga sampah", f"{t['nama']}: {rp(t['harga'])} menjadi {rp(h)}")
                t["harga"] = int(h)
            if st.button("Nonaktifkan" if t["aktif"] else "Aktifkan", key=f'n{t["nama"]}'):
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
        return "Hanya tercatat (tanpa akses masuk)" if u.get("peran") == "Nasabah" and not u.get("pin") else "Belum bisa masuk: WhatsApp belum diisi"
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
    if S.get("akun_tercatat"):
        nama_t, no_t = S.pop("akun_tercatat")
        st.success(f"{nama_t} tercatat sebagai Nasabah dengan Nomor ID {no_t}. Tanpa nomor WhatsApp dan PIN, Nasabah ini tetap bisa ditimbang dan dicatat transaksinya, tetapi belum bisa masuk ke aplikasi. WhatsApp dan PIN dapat ditambahkan kapan saja lewat Kelola akun.")
    if S.get("pin_tampil"):
        nama_t, wa_t, pin_t, wajib_t = S.pop("pin_tampil")
        st.success(f"PIN untuk {nama_t} ({wa_t}):")
        st.code(pin_t)
        st.caption("Catat dan sampaikan secara pribadi sekarang. PIN ini tidak ditampilkan lagi." + (" Pengguna diminta mengganti PIN saat masuk pertama kali." if wajib_t else ""))
    with st.expander("Buat akun baru", expanded=not tampil):
        n = st.text_input("Nama lengkap", max_chars=100, key="ak_nama")
        hp_in = st.text_input("Nomor WhatsApp (wajib untuk Pengurus dan Pengepul; boleh dikosongkan untuk Nasabah)", placeholder="mis. 0812xxxxxxxx", max_chars=20, key="ak_hp")
        opsi_peran = ["Nasabah", "Pengepul"] + (["Pengurus"] if utama else [])
        p = st.radio("Peran", opsi_peran, horizontal=True, key="ak_peran")
        lv = None
        if p == "Pengurus" and not SAMA_RATA:
            lv = st.selectbox("Level hak akses Pengurus", izin.LEVEL, format_func=lambda x: f"{x}: {izin.KETERANGAN[x]}", key="ak_level")
        sr_in = st.text_input("Email (opsional, tidak dipakai untuk masuk)", max_chars=120, key="ak_surel")
        saldo_in = 0
        if p == "Nasabah" and izin.boleh_keuangan(CU):
            saldo_in = st.number_input("Saldo awal (Rp, opsional)", min_value=0, step=1000, key="ak_saldo", help="Dicatat sebagai saldo pembuka, bukan setoran sampah. Kosongkan jika Nasabah baru mulai menabung.")
        tanpa_wa = p == "Nasabah" and not hp_in.strip()
        mirip = akun.cocok_tanpa_wa(D["users"], n) if tanpa_wa and akun.rapikan_nama(n) else []
        if tanpa_wa:
            st.info("Tanpa nomor WhatsApp, Nasabah hanya dicatat sebagai penerima layanan penimbangan (belum bisa masuk ke aplikasi). Tidak perlu PIN.")
        pin_ok, pin_salah = ("", "") if tanpa_wa else _pin_dari_form("ak")
        wajib = st.checkbox("Minta pengguna mengganti PIN saat masuk pertama kali", value=True, key="ak_wajib") if not tanpa_wa else False
        orang_lain = True
        if mirip:
            st.warning("Sudah ada Nasabah tanpa WhatsApp bernama sama: " + ", ".join(u.get("nomor") or "-" for u in mirip) + ". Jika ini orang yang sama, jangan dibuat lagi.")
            orang_lain = st.checkbox("Ini orang yang berbeda, tetap buat Nasabah baru", key="ak_orang_lain")
        if st.button("Buat akun", type="primary", key="ak_buat"):
            nama_r = akun.rapikan_nama(n)
            hp, hp_salah = ("", "") if tanpa_wa else akun.validasi_wa(hp_in)
            surel, surel_salah = akun.validasi_surel(sr_in)
            if not nama_r:
                st.error("Nama lengkap wajib diisi.")
            elif hp_salah:
                st.error(hp_salah)
            elif surel_salah:
                st.error(surel_salah)
            elif p == "Pengurus" and not utama:
                st.error("Hanya Pengurus Utama yang dapat membuat akun Pengurus.")
            elif mirip and not orang_lain:
                st.error("Centang pernyataan bahwa ini orang yang berbeda, atau gunakan Nasabah yang sudah ada.")
            elif akun.identitas_ganda(D["users"], p, nama_r, hp):
                st.error(f"{p} dengan nama dan nomor WhatsApp yang sama sudah terdaftar. Akun dibedakan oleh kombinasi nama + nomor WhatsApp.")
            elif pin_ok is None:
                st.error(pin_salah)
            else:
                pin = "" if tanpa_wa else (pin_ok or akun.pin_acak())
                em = akun.kunci_baru(p, {u["email"] for u in D["users"]})
                baru = dict(email=em, nama=nama_r, peran=p, aktif=True, pin=akun.hash_pin(pin) if pin else "", wajib_ganti=bool(wajib and pin), hp=hp, **({"surel": surel} if surel else {}),
                            **({"nomor": nomor_baru(D)} if p == "Nasabah" else {}), **({"level": lv or izin.UTAMA} if p == "Pengurus" else {}))
                D["users"].append(baru)
                if saldo_in > 0:
                    catat_pembuka(em, int(saldo_in), "input manual")
                audit("Buat akun " + p, f"{nama_r} ({tampil_wa(hp)})" + (f" · {baru['nomor']}" if baru.get("nomor") else "") + (f" · {lv}" if lv else "") + (f" · saldo awal {rp(saldo_in)}" if saldo_in else ""))
                if pin:
                    S.pin_tampil = (nama_r, tampil_wa(hp), pin, wajib)
                else:
                    S.akun_tercatat = (nama_r, baru["nomor"])
                for k in ("ak_nama", "ak_hp", "ak_surel", "ak_saldo", "ak_p1", "ak_p2", "ak_orang_lain"):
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
            hp, hp_salah = ("", "") if ur["peran"] == "Nasabah" and not hp_b.strip() else akun.validasi_wa(hp_b)  # Nasabah boleh tanpa WhatsApp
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
        r = [dict(Tanggal=d["tgl"], Nasabah=d["nama"], Nomor_Nasabah=no_nsb(d["email"]), Metode=mlabel(d["metode"]), Keterangan=keterangan_metode(d), Jenis=i["jenis"], Satuan=i["satuan"], Jumlah=i["jml"], Harga=i["harga"], Total=i["jml"] * i["harga"]) for d in ok_dep() if inr(d["tgl"], a, b) for i in d["items"]]
    elif kind == "Penjualan ke pengepul":
        r = [dict(Tanggal=s["tgl"], Pengepul=s["pengepul"], Jenis=i["jenis"], Satuan=i["satuan"], Berat=i["jml"], Harga=i["harga"], Jumlah=i["jml"] * i["harga"]) for s in aktif_sales() if inr(s["tgl"], a, b) for i in s["items"]]
    elif kind == "Pengeluaran":
        r = [dict(Tanggal=e["tgl"], Kategori=e["kategori"], Deskripsi=e["deskripsi"], Jumlah=e["jumlah"], Dicatat_oleh=e["oleh"]) for e in D["exp"] if inr(e["tgl"], a, b)]
    elif kind == "Net kas":
        be, ju, ou, ne = netkas(a, b)
        r = [dict(Komponen="Penjualan ke pengepul", Rupiah=ju), dict(Komponen="Pembelian dari nasabah (Tabungan + Tunai)", Rupiah=be), dict(Komponen="Dana sedekah untuk masjid (bukan kas operasional)", Rupiah=sedekah_masuk(a, b)),
             dict(Komponen="Pengeluaran operasional", Rupiah=ou), dict(Komponen="Net kas", Rupiah=ne)]
    elif kind == "Pembayaran tunai":
        r = [dict(Tanggal=d["tgl"], Nasabah=d["nama"], Nomor_Nasabah=no_nsb(d["email"]), No_setoran=f"#{d['id']}", Nilai=total(d["items"]), Status=status_bayar(d), Tanggal_bayar=(d["bayar"]["tgl"] if d.get("bayar") else ""),
                  Dibayar=(d["bayar"]["jumlah"] if d.get("bayar") else 0), Dicatat_oleh=(d["bayar"]["oleh"] if d.get("bayar") else "")) for d in ok_dep() if d["metode"] == "Tunai" and inr(d["tgl"], a, b)]
    elif kind == "Dana sedekah":
        r = [dict(Tanggal=d["tgl"], Nasabah=d["nama"], Nomor_Nasabah=no_nsb(d["email"]), No_setoran=f"#{d['id']}", Nilai=total(d["items"]), Status=status_sedekah(d)) for d in sedekah_semua(a, b)]
    elif kind == "Penyaluran sedekah":
        r = [dict(Tanggal=x["tgl"], No_penyaluran=f"#{x['id']}", Penerima=x["penerima"], Nominal=x["jumlah"], Jumlah_setoran=len(x["dep_ids"]), Status=x.get("status", "Tercatat"), Dicatat_oleh=x["oleh"], Catatan=x.get("catatan", "")) for x in D["salur"] if inr(x["tgl"], a, b)]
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
    kind = st.selectbox("Jenis laporan", ["Pembelian dari nasabah", "Penjualan ke pengepul", "Pengeluaran", "Net kas", "Pembayaran tunai", "Dana sedekah", "Penyaluran sedekah", "Penarikan saldo", "Saldo nasabah", "Saldo awal nasabah", "Stok sampah"])
    p = st.radio("Periode", ["Hari ini", "Minggu ini", "Bulan ini", "Tahun ini", "Rentang bebas"], horizontal=True)
    t = hari_ini()
    a, b = {"Hari ini": (t, t), "Minggu ini": (t - timedelta(days=t.weekday()), t), "Bulan ini": (t.replace(day=1), t), "Tahun ini": (t.replace(month=1, day=1), t)}.get(p, (None, None))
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
        ada = akun.cari_nasabah(D["users"], h["nama"], h["hp"])  # periksa ulang terhadap data terbaru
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


AKIBAT_METODE = {"Tabung": "Nilai ini masuk ke saldo tabungan Anda setelah setoran disetujui.",
                 "Tunai": "Dibayar langsung kepada Anda. Tidak menambah saldo tabungan.",
                 "Sedekah": "Disedekahkan untuk masjid. Anda tidak menerima uang dan saldo tabungan tidak bertambah."}


def kartu_trx(d):
    with st.expander(f'#{d["id"]} · {tgl(d["tgl"])} · {rp(total(d["items"]))} · {mlabel(d["metode"])} · {d["status"]}'):
        st.markdown(pill(d["status"]) + f" · {keterangan_metode(d)}", unsafe_allow_html=True)
        st.caption(AKIBAT_METODE.get(d["metode"], ""))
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
                      ("Total pernah ditarik", rp(sum(w["jumlah"] for w in mine_wd())))] + ([("Saldo awal", rp(sa))] if sa else [])
                     + [("Dibayar tunai", rp(sum(total(d["items"]) for d in ok if d["metode"] == "Tunai" and d.get("bayar")))), ("Disedekahkan untuk masjid", rp(sum(total(d["items"]) for d in ok if d["metode"] == "Sedekah")))]), unsafe_allow_html=True)
    st.subheader("Aktivitas terbaru")
    ev = [(d["tgl"], f"Setoran {mlabel(d['metode'])} {rp(total(d['items']))} · {d['status']}") for d in mine() if d["status"] != "Dibatalkan"]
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
            st.markdown(f'**Transaksi #{d["id"]}** · {tgl(d["tgl"])} · {mlabel(d["metode"])} ' + pill(d["status"]), unsafe_allow_html=True)
            st.markdown(f'Total **{rp(total(d["items"]))}**')
            st.caption(AKIBAT_METODE.get(d["metode"], ""))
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
            sel = S.get("login_role")
            if sel not in PERAN_LOGIN:  # tidak ada role terpilih: kembali ke satu-satunya halaman pemilihan akun
                S["awal"] = "akun"
                st.rerun()
            ik, nama, ket = PERAN_LOGIN[sel]
            with st.container(border=True, key="rolebox"):
                st.markdown(f'<span class="lg-info">Jenis akun: {html.escape(sel)}</span>', unsafe_allow_html=True)
                st.markdown(f"#### :material/{ik}: Login {nama}")
                st.markdown(f'<div class="lg-ket">{html.escape(ket)}</div>', unsafe_allow_html=True)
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
pnd = panduan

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
                bayar={str(d["id"]): d["bayar"]["tgl"] for d in D["dep"] if d.get("bayar")},
                salur={str(x["id"]): x.get("status", "Tercatat") for x in D["salur"]},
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

    # --- pembayaran tunai dan penyaluran sedekah (v2.2) ---
    for did, tg in baru.get("bayar", {}).items():
        if did not in lama.get("bayar", {}) and did in dep:
            d = dep[did]
            tambah(d["email"], "selesai", "payments", "Pembayaran tunai dicatat", f"Pembayaran tunai {rp(total(d['items']))} untuk setoran #{did} sudah dicatat pada {tgl(tg)}. Saldo tabungan tidak berubah karena metodenya Tunai.", "Riwayat Setoran", f"bayar:{did}:{tg}")
    sals = {str(x["id"]): x for x in D["salur"]}
    for sid, stt in baru.get("salur", {}).items():
        if stt == "Tercatat" and lama.get("salur", {}).get(sid) != "Tercatat" and sid in sals:
            x = sals[sid]
            for i in x["dep_ids"]:
                d = dep.get(str(i))
                if d:
                    tambah(d["email"], "selesai", "volunteer_activism", "Sedekah Anda sudah disalurkan", f"Dana sedekah dari setoran #{i} ({rp(total(d['items']))}) sudah disalurkan kepada {x['penerima']} pada {tgl(x['tgl'])}. Terima kasih.", "Riwayat Setoran", f"salur:{sid}:{i}")
            for e in pengurus_keu:
                tambah(e, "selesai", "volunteer_activism", "Riwayat penyaluran sedekah diperbarui", f"Penyaluran {rp(x['jumlah'])} kepada {x['penerima']} tercatat oleh {x['oleh']}.", "Dana Sedekah", f"salur:{sid}:peng:{e}")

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


_CSS_LOGIN = """<style>
/* v2.4: halaman login. Identitas jenis akun ada di panel hijau (putih di atas hijau tua), label formulir tegas, tombol hijau konsisten. */
.lg{margin:.1rem 0 .8rem!important}
.lg img{width:92px!important;max-width:30%!important;border-radius:18px!important;margin:0 auto .35rem!important}
.lg b{font-size:1.2rem!important}
.lg span{color:#33503F!important;font-weight:600;margin-top:.1rem!important}
.lg em,.lg i{color:#3F5A49!important}
[class*="st-key-rolebox"]{background:linear-gradient(135deg,#0B3D2B 0%,#14573C 55%,#21834F 100%)!important;border:0!important;border-radius:16px!important;box-shadow:0 8px 20px rgba(11,61,43,.20)!important;padding:.8rem .85rem .95rem!important;gap:.25rem!important;overflow:visible!important}
[class*="st-key-rolebox"] h4,[class*="st-key-rolebox"] h4 *{font-size:1.28rem!important;font-weight:800!important;color:#FFFFFF!important;line-height:1.3;margin:0 0 .2rem!important;padding:.1rem 0 0!important}
.lg-ket{font-size:.97rem;color:#EAF7EF;line-height:1.55;padding:.1rem 0 .25rem}
.lg-info{display:inline-block;margin:0 0 .45rem;padding:.14rem .7rem;border-radius:99px;background:#B8E64B;color:#0B3D2B;font-size:.74rem;font-weight:800;letter-spacing:.03em}
[class*="st-key-loginbox"] [data-testid="stForm"]{border:1px solid #CFE0D4!important;background:#FFFFFF!important;border-radius:16px!important;padding:1.1rem 1.1rem .9rem!important}
[class*="st-key-loginbox"] [data-testid="stWidgetLabel"] p,[class*="st-key-loginbox"] label p{color:#0F2A1D!important;font-weight:700!important}
[class*="st-key-loginbox"] input{color:#0F2A1D!important}
[class*="st-key-loginbox"] input::placeholder{color:#5C6E63!important;opacity:1!important}
[class*="st-key-loginbox"] [data-testid="stCaptionContainer"],[class*="st-key-loginbox"] [data-testid="stCaptionContainer"] *{color:#3F5A49!important;opacity:1!important}
[class*="st-key-loginbox"] [data-testid="stFormSubmitButton"] button{background:#1A6B47!important;border:1px solid #1A6B47!important;color:#FFFFFF!important;font-weight:700;min-width:7.5rem;min-height:2.8rem;transition:background-color .2s ease}
[class*="st-key-loginbox"] [data-testid="stFormSubmitButton"] button p{color:#FFFFFF!important}
[class*="st-key-loginbox"] [data-testid="stFormSubmitButton"] button:hover{background:#14543B!important;border-color:#14543B!important}
[class*="st-key-lp_kembali_akun"] button{background:#FFFFFF!important;border:1.5px solid #1A6B47!important;color:#0F4A33!important;font-weight:700}
[class*="st-key-lp_kembali_akun"] button p,[class*="st-key-lp_kembali_akun"] button span{color:#0F4A33!important}
@media(max-width:640px){.lg img{width:78px!important}[class*="st-key-loginbox"] [data-testid="stForm"]{padding:.9rem .8rem .7rem!important}}
</style>"""


def tandai_tampilan(kunci):
    """Penanda halaman yang sedang tampil. Skrip navigasi (tema.JS_SIDEBAR) membacanya: kalau berubah, halaman baru digulirkan ke paling atas
    dan, di HP/tablet, sidebar ditutup. Hanya <span> tersembunyi; tidak memicu rerun."""
    st.html(f'<span data-eco-view="{html.escape(str(kunci), quote=True)}" hidden></span>')


def _ke(hal):
    S["awal"] = hal
    if hal != "login":  # kembali ke pemilihan akun / beranda: role yang lama dilepas, jadi tidak ada role "tersisa" yang bisa tertukar
        S.pop("login_role", None)
        _param_akun(None)


_ROLE_PARAM = {"pengurus": "Pengurus", "nasabah": "Nasabah", "pengepul": "Pengepul", "pemantau": "Pemantau"}


def _param_akun(p):
    """Simpan/hapus pilihan akun di alamat halaman (?akun=...), supaya pilihan tidak hilang saat halaman dimuat ulang. Tidak berisi data pribadi."""
    try:
        if p:
            if st.query_params.get("akun") != p.lower():
                st.query_params["akun"] = p.lower()
        elif "akun" in st.query_params:
            del st.query_params["akun"]
    except Exception:
        pass


def _pilih_akun(p):
    S["login_role"], S["awal"] = p, "login"  # login_role dibaca login_page(); pilihan dilakukan SEKALI, di halaman card
    _param_akun(p)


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
    tandai_tampilan("awal-intro")
    _lp_kepala([])  # v2.4: header hanya identitas aplikasi; Masuk ke Aplikasi dan Baca Panduan ada di hero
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
    tandai_tampilan("awal-panduan")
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
    tandai_tampilan("awal-akun")
    _lp_kepala([("Kembali", ":material/arrow_back:", "intro", "lp_kembali_awal", "secondary")])  # v2.4: tombol Panduan yang berulang dihapus
    st.markdown('<div class="lp-title" role="heading" aria-level="1">Masuk ke EcoLedger Darling</div>'
                '<div class="lp-desc">Pilih jenis akun sesuai peran Anda. Setiap jenis akun masuk ke halaman login dan dashboard yang berbeda. '
                'Akun dibuat oleh Pengurus Bank Sampah Darling Berseri; jika belum memiliki akun, silakan hubungi pengurus.</div>', unsafe_allow_html=True)
    with st.container(key="lp_akun"):
        for p, info in _AKUN_INFO.items():
            with st.container(key=f"lp_k_{p.lower()}"):
                st.markdown(f'<div>{_lp_ik(p.lower())}<div class="lp-kt">{p}</div><div class="lp-kd">{PERAN_LOGIN[p][2]}<i>{info}</i></div></div>', unsafe_allow_html=True)
                st.button(f"Masuk sebagai {p}", key=f"lp_pilih_{p}", type="primary", width="stretch", on_click=_pilih_akun, args=(p,))


def halaman_login():
    tandai_tampilan(f"awal-login-{S.get('login_role')}")
    st.markdown(_CSS_LOGIN, unsafe_allow_html=True)
    _, c, _ = st.columns([1, 1.7, 1])
    with c:
        st.button("Kembali", icon=":material/arrow_back:", key="lp_kembali_akun", type="secondary", on_click=_ke, args=("akun",), help="Kembali ke pilihan jenis akun")
    if S.get("login_role") == "Pemantau":
        return login_pemantau()
    login_page()  # formulir Nama Lengkap + Nomor WhatsApp + PIN untuk jenis akun yang sudah dipilih


def halaman_awal():
    """Pintu masuk untuk pengunjung yang belum login."""
    hal = S.get("awal")
    if hal is None:  # sesi baru / halaman dimuat ulang: pulihkan pilihan akun dari alamat halaman (?akun=...)
        dari_url = _ROLE_PARAM.get(str(st.query_params.get("akun", "")).lower())
        if dari_url:
            S["login_role"], S["awal"] = dari_url, "login"
            hal = "login"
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
def _hash_pemantau_valid(h):
    try:
        algo, salt, hx = str(h).split("$")
        # PENTING: jangan jadikan ekspresi berdiri sendiri; fitur 'magic' Streamlit akan menampilkan nilainya (salt/hash) di layar.
        _salt_ok, _hash_ok = bytes.fromhex(salt), bytes.fromhex(hx)
        return algo == "scrypt" and len(_salt_ok) >= 8 and len(_hash_ok) >= 16
    except Exception:
        return False


def pemantau_status():
    """'ok' | 'belum' (tidak ada kata sandi di Secrets) | 'hash_salah' (ada, tetapi bentuknya bukan hasil buat_hash_pemantau.py). Tidak pernah menampilkan nilainya."""
    h = _rahasia("PEMANTAU_PASSWORD_HASH")
    if h:
        return "ok" if _hash_pemantau_valid(h) else "hash_salah"
    return "belum"  # kata sandi teks biasa tidak diterima: hanya hash scrypt dari tools/buat_hash_pemantau.py


def pemantau_terkonfigurasi():
    return pemantau_status() == "ok"


def pemantau_diagnosa():
    """Pemeriksaan konfigurasi akun Pemantau untuk ditampilkan saat belum aktif. -> daftar (nama kunci, lulus, keterangan).
    Hanya menyatakan terbaca / belum; TIDAK PERNAH memuat nilai email, nama, kata sandi, maupun hash."""
    h = _rahasia("PEMANTAU_PASSWORD_HASH")
    e, n = _rahasia("PEMANTAU_EMAIL"), _rahasia("PEMANTAU_NAMA")
    return [("PEMANTAU_EMAIL", bool(e), "terbaca dari Secrets" if e else "belum ada di Secrets (sementara memakai alamat bawaan aplikasi)"),
            ("PEMANTAU_NAMA", bool(n), "terbaca dari Secrets" if n else "belum ada di Secrets (sementara memakai nama bawaan aplikasi)"),
            ("PEMANTAU_PASSWORD_HASH", bool(h) and _hash_pemantau_valid(h),
             "terbaca dan bentuknya valid" if h and _hash_pemantau_valid(h) else ("ada, tetapi bentuknya tidak valid (teks contoh atau terpotong)" if h else "belum ada di Secrets"))]


def _petunjuk_pemantau(status):
    if status == "hash_salah":
        st.warning("PEMANTAU_PASSWORD_HASH sudah ada di Secrets, tetapi isinya bukan hash yang valid (mungkin masih teks contoh atau terpotong). Buat ulang dengan tools/buat_hash_pemantau.py lalu tempel utuh.")
    else:
        st.info("Akses pemantauan belum diaktifkan di server ini. Ikuti langkah di bawah (hanya perlu sekali).")
    with st.expander("Cara mengaktifkan akun Pemantau", expanded=True):
        st.markdown(
            "**1. Buat hash kata sandi** (di komputer Anda, bukan di server):  \n"
            "`python tools/buat_hash_pemantau.py` → masukkan kata sandi (minimal 10 karakter) → salin baris `PEMANTAU_PASSWORD_HASH = \"scrypt$...\"`.\n\n"
            "**2a. Streamlit Community Cloud:** buka aplikasi → *Manage app* → *Settings* → *Secrets*, tempel tiga baris ini di **paling atas** (sebelum judul bagian `[...]` apa pun):\n"
            "```toml\nPEMANTAU_EMAIL = \"safinaznah@gmail.com\"\nPEMANTAU_NAMA = \"Safina Zahra\"\nPEMANTAU_PASSWORD_HASH = \"scrypt$...hasil langkah 1...\"\n```\n"
            "Simpan, lalu *Reboot app*.\n\n"
            "**2b. Lokal:** buat berkas `.streamlit/secrets.toml` dengan isi yang sama (berkas ini tidak boleh diunggah ke GitHub), lalu jalankan `streamlit run app.py`.\n\n"
            "Kata sandi asli tidak disimpan di mana pun, dan hash tidak pernah ditampilkan di aplikasi.")
    st.markdown("**Status konfigurasi di server ini** (hanya menyatakan terbaca atau belum; nilainya tidak ditampilkan):\n\n" +
                "\n".join(f"- {'✅' if ok else '❌'} `{k}`: {ket}" for k, ok, ket in pemantau_diagnosa()))


def pemantau_user():
    return dict(email=pemantau_email(), nama=_rahasia("PEMANTAU_NAMA") or "Safina Zahra", peran="Pemantau", aktif=True)


def cek_sandi_pemantau(pw):
    h = _rahasia("PEMANTAU_PASSWORD_HASH")
    return bool(h) and _hash_pemantau_valid(h) and bool(cek_pw(pw, h))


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
                st.markdown('<span class="lg-info">PEMANTAU APLIKASI · HANYA-BACA</span>', unsafe_allow_html=True)
                st.markdown("#### :material/monitor_heart: Login Tim Pemeliharaan Aplikasi")
                st.markdown('<div class="lg-ket">Khusus tim pembuat EcoLedger Darling. Akses hanya-baca untuk memantau kondisi aplikasi; tidak dapat mengubah transaksi atau saldo.</div>', unsafe_allow_html=True)
            stt = pemantau_status()
            if stt != "ok":
                _petunjuk_pemantau(stt)
                return
            with st.form("login_pemantau"):
                e, pw = st.text_input("Email", placeholder="Email akun Pemantau"), st.text_input("Kata sandi", type="password", placeholder="Kata sandi Pemantau")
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
    belum = [u for u in D["users"] if u.get("aktif") and not akun.siap_login(u) and not (u.get("peran") == "Nasabah" and not akun.norm_wa(u.get("hp")) and not u.get("pin"))]  # Nasabah yang hanya tercatat (tanpa WA dan PIN) memang tidak untuk login
    r.append(("Akun aktif siap masuk (WhatsApp dan PIN ada; Nasabah yang hanya tercatat dikecualikan)", not belum, "Semua siap" if not belum else f"{len(belum)} akun aktif belum bisa masuk (WhatsApp atau PIN belum diatur)"))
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


def _pm_banner(judul, ket):
    st.markdown(f'<div class="pm-hero"><span>PEMANTAU APLIKASI</span><b>{html.escape(judul)}</b><p>{html.escape(ket)}</p><i>Akses hanya-baca: tidak ada data operasional yang dapat diubah dari sini.</i></div>'
                '<style>.pm-hero{background:linear-gradient(135deg,#08301F 0%,#0F4A33 50%,#1A6B47 100%);border-radius:18px;padding:1.1rem 1.3rem;margin:0 0 1rem;box-shadow:0 8px 22px rgba(11,61,43,.18)}'
                '.pm-hero span{display:inline-block;background:#B8E64B;color:#0B3D2B;font-weight:800;font-size:.72rem;letter-spacing:.07em;border-radius:99px;padding:.12rem .7rem}'
                '.pm-hero b{display:block;color:#fff!important;font-size:1.25rem;margin-top:.45rem}.pm-hero p{color:#E9F7EE!important;margin:.2rem 0 0;font-size:.95rem}'
                '.pm-hero i{display:block;color:#DFF3E6;font-style:normal;font-size:.82rem;margin-top:.4rem}</style>', unsafe_allow_html=True)


def _pm_periode(kunci):
    """Filter periode untuk halaman Pemantau -> (tanggal_awal, tanggal_akhir, label)."""
    opsi = ["Hari ini", "7 hari terakhir", "30 hari terakhir", "Bulan ini", "Tahun ini", "Semua waktu", "Pilih tanggal"]
    pilih = st.selectbox("Periode", opsi, index=2, key=kunci)
    h = hari_ini()
    if pilih == "Hari ini":
        return h, h, pilih
    if pilih == "7 hari terakhir":
        return h - timedelta(days=6), h, pilih
    if pilih == "30 hari terakhir":
        return h - timedelta(days=29), h, pilih
    if pilih == "Bulan ini":
        return h.replace(day=1), h, pilih
    if pilih == "Tahun ini":
        return h.replace(month=1, day=1), h, pilih
    if pilih == "Semua waktu":
        return date(2000, 1, 1), date(2100, 12, 31), pilih
    c1, c2 = st.columns(2)
    x = c1.date_input("Dari tanggal", h - timedelta(days=29), key=kunci + "_a")
    y = c2.date_input("Sampai tanggal", h, key=kunci + "_b")
    return (x, y, pilih) if x <= y else (y, x, pilih)


def _di(waktu, a, b):
    return a.isoformat() <= str(waktu)[:10] <= b.isoformat()


def pm_ringkasan():
    head("Monitoring Aplikasi", "Kondisi dan penggunaan aplikasi untuk tim pembuat. Halaman ini hanya-baca.", f"Diperbarui {wkt(now())}")
    _pm_banner("Pusat pemantauan EcoLedger Darling", "Semua angka dihitung langsung dari database aktual, tanpa data contoh.")
    a, b, label = _pm_periode("pm_periode")
    st.caption(f"Periode: {label} ({tgl(a.isoformat())} s.d. {tgl(b.isoformat())}). Angka transaksi mengikuti periode; jumlah akun dan dana sedekah yang belum disalurkan selalu keadaan saat ini.")

    # ---- kondisi sistem ----
    ok, ms, ket = uji_koneksi_db()
    gagal = ST.get("gagal_simpan")
    cad = []
    try:
        cad = cadangan_daftar()
    except Exception:
        pass
    kb = len(json.dumps(D, ensure_ascii=False)) / 1024
    hasil = periksa_integritas()
    lulus = sum(1 for _, l, _ in hasil if l)
    st.markdown('<div class="sec"><b>Kondisi sistem</b></div>', unsafe_allow_html=True)
    st.markdown(grid([("Status koneksi database", "Terhubung" if ok else "GAGAL"), ("Latensi koneksi", f"{ms} ms"),
                      ("Jenis penyimpanan", "Postgres (Neon)" if ST["url"] else "SQLite"), ("Pemeriksaan terakhir", f"{now_dt().strftime('%d/%m/%Y %H.%M')} WIB"),
                      ("Error tercatat", len(D["error_log"])), ("Integritas data", f"{lulus}/{len(hasil)} lulus" + ("" if lulus == len(hasil) else " (perlu dicek)")),
                      ("Versi aplikasi", versi.VERSI), ("Ukuran data", f"{kb:,.0f} KB".replace(",", "."))]), unsafe_allow_html=True)
    st.caption(ket)
    if gagal:
        st.error(f"Data belum tersimpan ke database sejak {wkt(ST.get('gagal_sejak') or '')}. Penyebab: {gagal}. Aplikasi mencoba lagi pada setiap aksi pengguna.")
    if ST.get("cad_gagal"):
        st.warning("Cadangan otomatis terakhir gagal: " + ST["cad_gagal"])
    if kb > 5000:
        st.warning("Ukuran data di atas 5 MB. Pertimbangkan memindahkan penyimpanan ke tabel terpisah (lihat README bagian skalabilitas).")
    if not ST["url"]:
        st.warning("Memakai SQLite lokal. Di hosting dengan disk sementara (Streamlit Community Cloud) data dapat hilang. Gunakan DATABASE_URL (Postgres) untuk penggunaan nyata.")

    # ---- ringkasan pengguna ----
    st.markdown('<div class="sec"><b>Ringkasan pengguna</b></div>', unsafe_allow_html=True)
    pe = [u for u in D["users"] if u["peran"] == "Pengurus"]
    ns = [u for u in D["users"] if u["peran"] == "Nasabah"]
    pg = [u for u in D["users"] if u["peran"] == "Pengepul"]
    akt = len([u for u in D["users"] if u.get("aktif")])
    st.markdown(grid([("Total akun Pengurus", len(pe)), ("Total akun Nasabah", len(ns)), ("Total akun Pengepul", len(pg)),
                      ("Akun aktif", akt), ("Akun nonaktif", len(D["users"]) - akt)]), unsafe_allow_html=True)
    if not D["users"]:
        st.caption("Belum ada akun terdaftar.")

    # ---- ringkasan transaksi (periode) ----
    st.markdown('<div class="sec"><b>Ringkasan transaksi</b></div>', unsafe_allow_html=True)
    dep_p = [d for d in ok_dep() if inr(d["tgl"], a, b)]
    jual = sum(total(x["items"]) for x in aktif_sales() if inr(x["tgl"], a, b))
    tarik = sum(w["jumlah"] for w in D["wd"] if inr(w["tgl"], a, b))
    keluar = sum(e["jumlah"] for e in D["exp"] if inr(e["tgl"], a, b))
    st.markdown(grid([("Total setoran (disetujui)", rp(sum(total(d["items"]) for d in dep_p))), ("Setoran Tabungan", rp(nilai_metode("Tabung", a, b))),
                      ("Setoran Tunai", rp(nilai_metode("Tunai", a, b))), ("Setoran Sedekah", rp(nilai_metode("Sedekah", a, b))),
                      ("Penjualan ke Pengepul", rp(jual)), ("Total penarikan", rp(tarik)), ("Pengeluaran operasional", rp(keluar)),
                      ("Sedekah belum disalurkan", rp(sedekah_tunggu())), ("Sedekah sudah disalurkan", rp(sedekah_disalurkan(a, b)))]), unsafe_allow_html=True)
    st.caption(f"{len(dep_p)} setoran disetujui pada periode ini. Sedekah belum disalurkan dihitung dari semua waktu; sedekah sudah disalurkan mengikuti periode.")
    st.markdown('<div class="sec"><b>Transaksi terbaru</b></div>', unsafe_allow_html=True)
    tr = transaksi_terbaru(10)
    if tr:
        st.dataframe(pd.DataFrame(tr), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada transaksi tercatat.")

    # ---- aktivitas aplikasi ----
    st.markdown('<div class="sec"><b>Aktivitas pengguna terakhir</b></div>', unsafe_allow_html=True)
    audit_akhir = {}
    for x in D["audit"]:
        audit_akhir[x["email"]] = x
    baris = []
    for peran_, daftar in (("Pengurus", pe), ("Nasabah", ns), ("Pengepul", pg)):
        for u in sorted([u for u in daftar if u.get("terakhir_masuk")], key=lambda u: u["terakhir_masuk"], reverse=True)[:3]:
            ak = audit_akhir.get(u["email"])
            baris.append({"Jenis akun": peran_, "Nama": u["nama"], "Terakhir masuk": wkt(u["terakhir_masuk"]), "Aktivitas terakhir": (ak["aksi"] + " · " + wkt(ak["waktu"])) if ak else "-"})
    if baris:
        st.dataframe(pd.DataFrame(baris), hide_index=True, width="stretch")
        st.caption("Tiga akun terakhir yang masuk untuk setiap jenis akun.")
    else:
        st.caption("Belum ada pengguna yang tercatat masuk.")
    lg = [x for x in D["login_log"] if _di(x["waktu"], a, b)]
    ad = [x for x in D["audit"] if _di(x["waktu"], a, b)]
    er = [x for x in D["error_log"] if _di(x["waktu"], a, b)]
    st.markdown(grid([("Login berhasil", len([x for x in lg if x["hasil"] == "Berhasil"])), ("Login gagal / diblokir", len([x for x in lg if x["hasil"] != "Berhasil"])),
                      ("Perubahan data tercatat", len(ad)), ("Error aplikasi", len(er))]), unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="sec"><b>Riwayat login</b></div>', unsafe_allow_html=True)
        if lg:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pengguna": x["email"], "Jenis": x["peran"], "Hasil": x["hasil"]} for x in reversed(lg)][:10]), hide_index=True, width="stretch")
        else:
            st.caption("Tidak ada login pada periode ini.")
    with c2:
        st.markdown('<div class="sec"><b>Aktivitas perubahan data</b></div>', unsafe_allow_html=True)
        if ad:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pelaku": x["nama"], "Aktivitas": x["aksi"]} for x in reversed(ad)][:10]), hide_index=True, width="stretch")
        else:
            st.caption("Tidak ada aktivitas pada periode ini.")
    st.markdown('<div class="sec"><b>Riwayat error aplikasi</b></div>', unsafe_allow_html=True)
    if er:
        st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Jenis": x["jenis"], "Halaman": x["halaman"], "Lokasi": x["lokasi"]} for x in reversed(er)][:10]), hide_index=True, width="stretch")
    else:
        st.caption("Tidak ada error pada periode ini.")
    st.caption("Riwayat lengkap ada di menu Aktivitas & Error.")

    st.markdown('<div class="sec"><b>Pemeriksaan data</b></div>', unsafe_allow_html=True)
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
    _pm_banner("Aktivitas dan error aplikasi", "Riwayat login berhasil/gagal, perubahan data, dan error.")
    pa, pb, _ = _pm_periode("pm_periode_akt")
    t1, t2, t3 = st.tabs(["Aktivitas login", "Aktivitas sistem", "Riwayat error"])
    with t1:
        lg = [x for x in reversed(D["login_log"]) if _di(x["waktu"], pa, pb)]
        if lg:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pengguna": x["email"], "Jenis akun": x["peran"], "Hasil": x["hasil"], "Keterangan": x.get("ket", "")} for x in lg[:300]]), hide_index=True, width="stretch")
        else:
            st.info("Belum ada riwayat login.")
    with t2:
        st.caption("Jenis dan waktu aktivitas saja. Rincian transaksi tidak ditampilkan di halaman ini.")
        ad = [x for x in reversed(D["audit"]) if _di(x["waktu"], pa, pb)]
        if ad:
            st.dataframe(pd.DataFrame([{"Waktu": wkt(x["waktu"]), "Pelaku": x["nama"], "Level": x["level"], "Aktivitas": x["aksi"]} for x in ad[:300]]), hide_index=True, width="stretch")
        else:
            st.info("Belum ada aktivitas tercatat.")
    with t3:
        er = [x for x in reversed(D["error_log"]) if _di(x["waktu"], pa, pb)]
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
    """Tampilan baca-saja untuk Pemantau. Memakai SALINAN data (tidak pernah disimpan) dan menonaktifkan semua tombol aksi.
    Pemantau memilih salah satu akun (Pengurus, Nasabah, atau Pengepul) tanpa PIN: tidak ada autentikasi yang dilewati karena tidak ada sesi login pengguna itu."""
    global D, CU, NOTIF_BELUM
    asli = ST["db"]
    cu_asli = CU
    kunci = f"nav_lihat_{peran}"
    daftar = sorted([u for u in asli["users"] if u["peran"] == peran], key=lambda u: (not u.get("aktif"), u["nama"].lower()))
    _pm_banner(f"Tampilan {peran}", f"Lihat aplikasi dari sudut pandang akun {peran} yang dipilih.")
    if not daftar:
        head(f"Tampilan {peran}", f"Belum ada akun {peran} yang terdaftar.", "Hanya-baca")
        st.info(f"Belum ada akun {peran} terdaftar, sehingga belum ada tampilan yang bisa dibuka. Tampilan tersedia setelah Pengurus menambahkan akun {peran}.")
        return

    def _fmt(e):
        u = next(x for x in daftar if x["email"] == e)
        return _kartu_pilih(u) + (f" · {izin.level_pengurus(u)}" if peran == "Pengurus" else "")
    if peran != "Nasabah":  # Nasabah: cukup kotak pilih yang bisa dicari (nama + nomor), supaya nama Nasabah lain tidak ikut terpampang di layar
        with st.expander(f"Daftar akun {peran} terdaftar ({len(daftar)})", expanded=False):
            kol = ["Nama"] + (["Level"] if peran == "Pengurus" else []) + ["Status", "Terakhir masuk"]
            baris = [[html.escape(u["nama"])] + ([izin.level_pengurus(u)] if peran == "Pengurus" else []) + ["Aktif" if u.get("aktif") else "Nonaktif", wkt(u["terakhir_masuk"]) if u.get("terakhir_masuk") else "-"] for u in daftar]
            st.markdown("| " + " | ".join(kol) + " |\n|" + "---|" * len(kol) + "\n" + "\n".join("| " + " | ".join(b) + " |" for b in baris))
    pilih = st.selectbox(f"Pilih akun {peran}" + (" (ketik nama atau nomor untuk mencari)" if peran == "Nasabah" else ""), [u["email"] for u in daftar], key=f"lihat_pilih_{peran}", format_func=_fmt)
    if peran == "Pengurus" and SAMA_RATA:
        st.caption("Mode hak akses saat ini: sama rata, jadi semua akun Pengurus memiliki menu yang sama. Level Operasional/Keuangan baru membatasi menu jika HAK_AKSES_PENGURUS diatur ke \"bertingkat\".")
    target = pilih
    audit_pemantau(f"Pemantau membuka Tampilan {peran}", _kartu_pilih(next(u for u in asli["users"] if u["email"] == target)))
    D = copy.deepcopy(asli)  # salinan sesi: apa pun yang terjadi di sini tidak pernah sampai ke database
    try:
        CU = next(u for u in D["users"] if u["email"] == target)
        NOTIF_BELUM = sum(1 for n in D.get("notif", []) if n["to"] == CU["email"] and not n["baca"])
        menu = izin.menu_untuk(CU, PENGURUS) if peran == "Pengurus" else PAGES[peran]
        with st.sidebar:
            st.markdown(f'<div class="sec"><b>Menu {peran}</b></div>', unsafe_allow_html=True)
            if S.get(kunci) not in menu:
                S[kunci] = "Beranda"
            st.radio(f"Menu {peran}", list(menu), key=kunci, format_func=lambda k: f":material/{menu[k][0]}: {k}" + badge_notif(k), label_visibility="collapsed", width="stretch")
        S.page = S[kunci]
        tandai_tampilan(f"lihat-{peran}-{target}-{S.page}")  # ganti akun atau halaman = mulai dari atas
        st.markdown(f'<div class="ro ro-bar"><b>TAMPILAN BACA-SAJA</b><span>Anda melihat tampilan {peran} atas nama {html.escape(CU["nama"])}. Tombol aksi dinonaktifkan dan tidak ada perubahan yang disimpan.</span></div>', unsafe_allow_html=True)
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
        CU = cu_asli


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
        st.markdown('<div class="pm-lbl"><b>PEMANTAU APLIKASI</b><span>Akses hanya-baca · tidak dapat mengubah data</span></div>'
                    '<style>.pm-lbl{background:linear-gradient(135deg,#0B3D2B,#1A6B47);border:1px solid rgba(184,230,75,.45);border-radius:12px;padding:.55rem .75rem;margin:.1rem 0 .7rem}'
                    '.pm-lbl b{display:block;color:#fff!important;font-size:.8rem;letter-spacing:.06em}.pm-lbl span{display:block;color:#E6F6EC!important;font-size:.74rem;margin-top:.1rem}</style>', unsafe_allow_html=True)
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
            tandai_tampilan(f"pemantau-{pilih}")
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
    for k in [k for k in S if str(k).startswith(("nav_", "lihat_pilih_"))]:
        S.pop(k)
    for k in ("uid", "pemantau", "login_role", "_pm_terakhir", "_baca_saja", "detail", "goto"):
        S.pop(k, None)
    S["awal"] = "akun"  # setelah keluar: kembali ke halaman pemilihan akun
    _param_akun(None)
    st.rerun()


CU = masuk()
if CU:
    S["awal"] = "intro"  # setelah masuk, alur pengunjung dimulai dari Intro; keluar_sesi() mengarahkan ke pemilihan akun
    _param_akun(None)
if not CU:
    halaman_awal()  # Intro -> Pilih jenis akun -> formulir login
    st.stop()
if CU.get("wajib_ganti"):
    tandai_tampilan("ganti-pin")
    st.caption("EcoLedger Darling · Bank Sampah Darling Berseri")
    st.title("Ganti PIN sementara")
    st.write(f"Halo, {CU['nama']}. PIN-mu masih sementara dari pengurus. Buat PIN baru (6 angka) untuk melanjutkan.")
    ganti_pin_form(True)
    if st.button("Keluar"):
        S.pop("uid", None)
        S.pop("login_role", None)
        S["awal"] = "akun"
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
            "Pengeluaran Operasional": ("account_balance_wallet", pg_keluar), "Dana Sedekah": ("volunteer_activism", pg_sedekah), "Laporan": ("bar_chart", pg_laporan),
            "Data Pengguna": ("manage_accounts", pg_pengguna), "Riwayat Aktivitas": ("history", pg_aktivitas),
            "Update & Pengumuman": ("campaign", pg_update), "Pengaturan": ("settings", pg_atur)}
# kelompok menu Pengurus (judul kecil di panel samping). Menu pertama kelompok yang tampil diberi judul.
KELOMPOK_PENGURUS = [("Setoran", ["Input Setoran", "Kelola Setoran"]), ("Nasabah dan Saldo", ["Nasabah", "Import Data Nasabah", "Penarikan Saldo"]),
                     ("Pengepul dan Stok", ["Penjualan Pengepul", "Stok Sampah", "Jenis Sampah & Harga"]),
                     ("Keuangan dan Laporan", ["Pengeluaran Operasional", "Dana Sedekah", "Laporan"]),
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
    tandai_tampilan(f"{CU['peran']}-{S.page}")  # skrip navigasi: halaman baru selalu mulai dari atas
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
