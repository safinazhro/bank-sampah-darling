"""Membuat hash kata sandi untuk akun Pemantau (tim pembuat).

Jalankan di komputer Anda sendiri:   python tools/buat_hash_pemantau.py
Salin hasilnya ke Streamlit Secrets sebagai PEMANTAU_PASSWORD_HASH. Kata sandi asli tidak disimpan di mana pun.
"""
import getpass
import hashlib
import os

pw = getpass.getpass("Kata sandi Pemantau (minimal 10 karakter): ")
if len(pw) < 10:
    raise SystemExit("Terlalu pendek. Gunakan minimal 10 karakter.")
if pw != getpass.getpass("Ulangi kata sandi: "):
    raise SystemExit("Kedua isian tidak sama.")
salt = os.urandom(16)
h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()
print("\nTempel baris ini di Streamlit Secrets:\n")
print(f'PEMANTAU_PASSWORD_HASH = "scrypt${salt.hex()}${h}"')
