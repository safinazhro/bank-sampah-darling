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
.st-key-kcg1,.st-key-kcg2,.st-key-kcg3,.st-key-kcg4{display:grid!important;gap:.95rem!important;margin-bottom:.2rem}
.st-key-kcg1{grid-template-columns:minmax(0,24rem)}
.st-key-kcg2{grid-template-columns:repeat(2,minmax(0,1fr))}
.st-key-kcg3{grid-template-columns:repeat(3,minmax(0,1fr))}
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
 .st-key-kcg3,.st-key-kcg4{grid-template-columns:repeat(2,minmax(0,1fr))}
 .st-key-kcg3 [class*="st-key-kc_"]:first-child,.st-key-kcg4 [class*="st-key-kc_"]:first-child{grid-column:1/-1}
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
 .st-key-kcg1,.st-key-kcg2,.st-key-kcg3,.st-key-kcg4{gap:.6rem!important}
 .st-key-kcg1,.st-key-kcg3,.st-key-kcg4{grid-template-columns:minmax(0,1fr)}  /* HP: satu kartu per baris agar angka besar dan mudah dibaca */
 .st-key-kcg3,.st-key-kcg4{row-gap:.8rem!important}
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
</style>"""
