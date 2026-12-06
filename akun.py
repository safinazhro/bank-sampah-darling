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
