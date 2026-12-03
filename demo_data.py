"""Data simulasi untuk Mode Demo EcoLedger Darling.

Modul ini hanya MEMBANGUN kamus data baru di memori. Ia tidak membaca dan tidak
menulis database produksi (Postgres/SQLite). Setiap sesi Mode Demo memegang
salinannya sendiri, jadi aktivitas di Mode Demo tidak pernah menyentuh data asli.

Seluruh nama, email, dan angka di sini fiktif.
"""
from datetime import timedelta

# Peran -> (email demo, nama tampilan). Email memakai domain fiktif ".demo" dan
# tidak punya kata sandi, jadi tidak bisa dipakai untuk login biasa.
DEMO_USERS = {
    "Pengurus": ("pengurus@akun.demo", "Pengurus Demo"),
    "Nasabah": ("nasabah@akun.demo", "Nasabah Demo"),
    "Pengepul": ("pengepul@akun.demo", "Pengepul Demo"),
}
DEMO_EMAILS = {e for e, _ in DEMO_USERS.values()}

# Nasabah tambahan agar daftar nasabah dan penarikan tidak sepi.
NASABAH_LAIN = [("budi@contoh.demo", "Budi Contoh"), ("siti@contoh.demo", "Siti Contoh"), ("rina@contoh.demo", "Rina Contoh")]


def bangun(db_awal, hari_ini, sekarang, token):
    """Kembalikan kamus data demo lengkap.

    db_awal   : hasil new_db() dari aplikasi (jenis sampah dan harga bawaan)
    hari_ini  : objek date (WIB)
    sekarang  : teks waktu 'YYYY-MM-DD HH:MM'
    token     : penanda unik sesi demo
    """
    D = db_awal
    D.setdefault("wr", [])
    D["pengaturan"] = {"wa": ""}
    D["_token"] = token
    D["mode_demo"] = True

    harga = {t["nama"]: t for t in D["types"]}

    def nid():
        D["seq"] += 1
        return D["seq"]

    def tgl(hari):
        return (hari_ini - timedelta(days=hari)).isoformat()

    def waktu(hari):
        return f"{tgl(hari)} 09:00" if hari else sekarang

    def log(*teks):
        return [f"{sekarang} · {t}" for t in teks]

    pengurus = DEMO_USERS["Pengurus"][1]
    for peran, (email, nama) in DEMO_USERS.items():
        D["users"].append(dict(email=email, nama=nama, peran=peran, aktif=True, pw="", hp=""))
    for email, nama in NASABAH_LAIN:
        D["users"].append(dict(email=email, nama=nama, peran="Nasabah", aktif=True, pw="", hp=""))
    nd = DEMO_USERS["Nasabah"]
    budi, siti, rina = NASABAH_LAIN

    def dep(hari, pemilik, metode, rows, status="Disetujui", sold=None):
        d = dict(id=nid(), tgl=tgl(hari), email=pemilik[0], nama=pemilik[1], metode=metode,
                 items=[dict(jenis=j, satuan=harga[j]["satuan"], jml=q, harga=harga[j]["harga"]) for j, q in rows],
                 status=status, sold=sold, ver=1, log=log("Data simulasi"), oleh=pengurus)
        if status == "Disetujui":
            d["disetujui_oleh"] = f"{pengurus} (konfirmasi langsung nasabah di lokasi)"
            d["disetujui_pada"] = waktu(hari)
        D["dep"].append(d)
        return d

    # --- setoran yang sudah terjual ke pengepul ---
    lama = [
        dep(26, nd, "Tabung", [("Kardus", 12), ("Botol plastik", 4)]),
        dep(25, budi, "Tunai", [("Besi", 6), ("Kaleng", 3)]),
        dep(24, siti, "Tabung", [("Buku", 9), ("Duplek", 5), ("Emberan", 4)]),
        dep(22, nd, "Tabung", [("Kardus", 8.5), ("Buku", 5)]),
    ]
    sid = nid()
    jual = [("Kardus", 20.5, 2400), ("Botol plastik", 4, 1800), ("Besi", 6, 4500), ("Kaleng", 3, 2800),
            ("Buku", 14, 1300), ("Duplek", 5, 700), ("Emberan", 4, 2000)]
    D["sales"].append(dict(id=sid, tgl=tgl(20), email=DEMO_USERS["Pengepul"][0], pengepul=DEMO_USERS["Pengepul"][1],
                           items=[dict(jenis=j, satuan=harga[j]["satuan"], jml=float(q), harga=h) for j, q, h in jual],
                           status="Aktif", oleh=pengurus))
    for d in lama:
        d["sold"] = sid

    # --- setoran yang masih menjadi stok ---
    dep(12, budi, "Tabung", [("Kardus", 10), ("Gelas botol", 6)])
    dep(9, siti, "Tabung", [("Galon aqua", 4), ("Gelas botol", 7)])
    dep(6, nd, "Tabung", [("Emberan", 10), ("Duplek", 6)])
    dep(4, rina, "Tunai", [("Kardus", 7.5), ("Le Mineral", 3)])
    dep(2, nd, "Tabung", [("Aki", 2), ("Kaleng", 4.5)])
    dep(0, siti, "Tabung", [("Buku", 6), ("Kertas semen", 4)])
    # --- setoran menunggu persetujuan nasabah (untuk mencoba alur persetujuan) ---
    dep(1, nd, "Tabung", [("Kardus", 5.5), ("Botol plastik", 3)], status="Menunggu")

    # --- penarikan saldo ---
    D["wd"].append(dict(id=nid(), tgl=tgl(15), waktu=waktu(15), email=nd[0], nama=nd[1], jumlah=20000, oleh=pengurus))
    D["wd"].append(dict(id=nid(), tgl=tgl(10), waktu=waktu(10), email=siti[0], nama=siti[1], jumlah=15000, oleh=pengurus))
    # pengajuan dari Budi menunggu konfirmasi Pengurus; Nasabah Demo sengaja tanpa pengajuan agar bisa mencoba mengajukan
    D["wr"].append(dict(id=nid(), email=budi[0], nama=budi[1], jumlah=20000, status="Menunggu Konfirmasi", diajukan=sekarang,
                        jadwal="", alasan="", dibayar_pada="", wd=None, log=log("Diajukan oleh Budi Contoh lewat aplikasi")))

    # --- pengeluaran operasional ---
    for hari, kat, ket, jml in [(18, "Bensin", "Antar sampah ke pengepul", 25000), (5, "Perlengkapan", "Karung dan timbangan", 40000), (0, "Bensin", "Keliling jemput sampah", 20000)]:
        D["exp"].append(dict(id=nid(), tgl=tgl(hari), kategori=kat, deskripsi=ket, jumlah=jml, oleh=pengurus))

    # --- notifikasi contoh (agar lonceng tidak kosong di Mode Demo; notifikasi berikutnya dibuat otomatis oleh aplikasi) ---
    D["notif"], D["notif_seq"] = [], 0

    def notif(to, jenis, ikon, judul, isi, tujuan, hari, jam, baca):
        D["notif_seq"] += 1
        D["notif"].append(dict(id=D["notif_seq"], to=to, jenis=jenis, ikon=ikon, judul=judul, isi=isi, tujuan=tujuan,
                               waktu=f"{tgl(hari)} {jam}", baca=baca, kunci=f"contoh:{D['notif_seq']}"))

    def rp(n): return "Rp" + f"{int(round(n)):,}".replace(",", ".")
    def tot(items): return sum(x["jml"] * x["harga"] for x in items)
    pg = DEMO_USERS["Pengepul"][0]
    saldo_nd = sum(tot(d["items"]) for d in D["dep"] if d["email"] == nd[0] and d["status"] == "Disetujui" and d["metode"] == "Tabung") - sum(w["jumlah"] for w in D["wd"] if w["email"] == nd[0])
    tabung_terakhir = next(tot(d["items"]) for d in reversed(D["dep"]) if d["email"] == nd[0] and d["status"] == "Disetujui" and d["metode"] == "Tabung")
    menunggu = next(d for d in D["dep"] if d["email"] == nd[0] and d["status"] == "Menunggu")
    notif(pg, "selesai", "local_shipping", "Penjualan tercatat", f"Penjualan #{sid} dicatat atas nama Anda, total {rp(tot(D['sales'][0]['items']))}.", "Riwayat Penjualan", 20, "10:15", True)
    notif(nd[0], "info", "account_balance_wallet", "Saldo diperbarui", f"Saldo Anda bertambah {rp(tabung_terakhir)}. Saldo sekarang {rp(saldo_nd)}.", "Saldo Saya", 2, "11:20", True)
    notif(DEMO_USERS["Pengurus"][0], "selesai", "task_alt", "Setoran disetujui nasabah", f"Nasabah Demo menyetujui setoran senilai {rp(tabung_terakhir)} (Tabung).", "Kelola Setoran", 2, "11:20", True)
    notif(pg, "info", "inventory_2", "Stok sampah berubah", "Perubahan stok: Aki +2 kg, Kaleng +4,5 kg.", "Perkiraan Stok", 2, "11:20", False)
    notif(nd[0], "tindakan", "task_alt", "Setoran baru perlu diperiksa", f"Pengurus mencatat setoran #{menunggu['id']} senilai {rp(tot(menunggu['items']))} (Tabung). Periksa rinciannya dan setujui jika sudah sesuai timbangan.", "Persetujuan Setoran", 1, "15:40", False)
    notif(DEMO_USERS["Pengurus"][0], "tindakan", "payments", "Pengajuan penarikan saldo", f"Budi Contoh mengajukan penarikan {rp(D['wr'][0]['jumlah'])}.", "Penarikan Saldo", 0, "08:30", False)
    return D
