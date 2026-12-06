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
