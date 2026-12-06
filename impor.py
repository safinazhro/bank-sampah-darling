"""Import data Nasabah dan saldo awal (Excel atau CSV).

Modul ini murni: membaca berkas, memeriksa setiap baris, dan menghasilkan hasil periksa. Ia TIDAK menulis
ke database. Penyimpanan dilakukan oleh app.py hanya setelah Pengurus melihat pratinjau dan menekan konfirmasi.

Kolom wajib: nama, nomor_whatsapp, saldo_awal. Kolom opsional: pin (6 angka), email (tidak dipakai untuk masuk).
Nomor Nasabah dibuat otomatis oleh aplikasi. Nasabah masuk dengan Nama Lengkap + Nomor WhatsApp + PIN.
"""
import csv
import io
import re

import akun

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
        hp, hp_salah = akun.validasi_wa(b["nomor_whatsapp"])
        if hp_salah:
            salah.append(hp_salah if b["nomor_whatsapp"].strip() else "Nomor WhatsApp wajib diisi (dipakai Nasabah untuk masuk).")
        kunci = (akun.norm_nama(nama), hp)
        if nama and hp:
            if kunci in terlihat:
                salah.append(f"Nama dan nomor WhatsApp sama dengan baris {terlihat[kunci]} di berkas ini.")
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
        saldo, s_salah = baca_saldo(b["saldo_awal"])
        if s_salah:
            salah.append(s_salah)
        status, ada_kunci = ("salah" if salah else "baru"), ""
        if not salah and nama and hp:
            ada = akun.cocok(pengguna, "Nasabah", nama, hp)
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
