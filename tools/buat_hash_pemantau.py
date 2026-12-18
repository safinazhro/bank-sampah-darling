"""Membuat konfigurasi akun Pemantau (tim pembuat) yang aman.

Jalankan di komputer Anda sendiri:   python tools/buat_hash_pemantau.py
Skrip meminta email, nama, dan kata sandi (kata sandi tidak tampil saat diketik), lalu mencetak TIGA BARIS siap tempel
untuk Streamlit Secrets (atau .streamlit/secrets.toml untuk penggunaan lokal).

Yang dicetak hanya hash scrypt bergaram. Kata sandi asli tidak disimpan di mana pun dan tidak ada di source code.
"""
import getpass
import hashlib
import os

EMAIL_BAWAAN, NAMA_BAWAAN = "safinaznah@gmail.com", "Safina Zahra"

email = input(f"Email Pemantau [{EMAIL_BAWAAN}]: ").strip() or EMAIL_BAWAAN
nama = input(f"Nama Pemantau [{NAMA_BAWAAN}]: ").strip() or NAMA_BAWAAN
pw = getpass.getpass("Kata sandi Pemantau (minimal 10 karakter): ")
if len(pw) < 10:
    raise SystemExit("Terlalu pendek. Gunakan minimal 10 karakter.")
if pw != getpass.getpass("Ulangi kata sandi: "):
    raise SystemExit("Kedua isian tidak sama.")
salt = os.urandom(16)
h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()
print("\nTempel TIGA baris ini di PALING ATAS Streamlit Secrets (sebelum judul bagian [..] apa pun), lalu Reboot app:\n")
print(f'PEMANTAU_EMAIL = "{email}"')
print(f'PEMANTAU_NAMA = "{nama}"')
print(f'PEMANTAU_PASSWORD_HASH = "scrypt${salt.hex()}${h}"')
