"""Pemuat modul untuk tes dan alat bantu. Sejak 2.2 seluruh kode aplikasi ada di SATU berkas (app.py); modul lama
(akun, izin, impor, tema, panduan, dst.) kini berupa bagian di dalam app.py. Berkas ini mengambil bagian itu tanpa
menjalankan Streamlit, sehingga `from _modul import akun` tetap bisa dipakai di tes dan alat bantu."""
import ast, os, sys, types
_APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
_URUT = ["akun", "izin", "versi", "tema", "impor", "penjaga", "pembersihan", "panduan"]
_cache = {}

def muat(nama):
    if nama in _cache:
        return _cache[nama]
    pohon = ast.parse(open(_APP, encoding="utf-8").read())
    fungsi = next(n for n in pohon.body if isinstance(n, ast.FunctionDef) and n.name == f"_modul_{nama}")
    modul = ast.Module(body=fungsi.body[:-1], type_ignores=[])  # buang `return` terakhir
    ruang = {"__name__": nama, "types": types}
    for lain in _URUT[:_URUT.index(nama)]:
        if lain in ("akun",):
            ruang[lain] = muat(lain)
    exec(compile(modul, _APP, "exec"), ruang)
    m = types.SimpleNamespace(**{k: v for k, v in ruang.items() if not k.startswith("__")})
    _cache[nama] = m
    return m

akun, izin, versi, tema, impor, penjaga, pembersihan, panduan = (muat(n) for n in _URUT)
