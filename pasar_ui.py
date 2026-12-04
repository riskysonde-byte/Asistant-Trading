"""Tab Pasar: overview pasar IDX ala TradingView/BandarMetrics (IHSG, heatmap sektor, movers, bola sentimen) + briefing AI."""
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

import bola
import grafik
import pasar_data
import pasar_hitung
from fitur_web import get_pasar_dunia, halaman_briefing
from tema import angka, persen

SKALA = [[0.0, '#8F1D21'], [0.18, '#F23645'], [0.36, '#F77C80'], [0.5, '#3A3F4B'], [0.64, '#42BD7F'], [0.82, '#089950'], [1.0, '#056636']]
TICK = [-5.5, -3.5, -1.5, 0, 1.5, 3.5, 5.5]
MODE_IHSG = {'Hari ini': dict(period='1d', interval='5m'), '5 hari': dict(period='5d', interval='15m'), 'Harian': dict(period='1y', interval='1d')}


@st.cache_data(ttl=60, show_spinner=False)
def ihsg_bar(mode):
    """Bar IHSG (^JKSE) dari Yahoo. None jika gagal."""
    try:
        df = yf.download('^JKSE', auto_adjust=False, progress=False, **MODE_IHSG[mode])
    except Exception:
        return None
    if df is None or len(df) == 0:
        return None
    if isinstance(df.columns, pd.MultiIndex):          # susunan kolom berbeda antar versi yfinance
        tingkat = next(i for i in range(df.columns.nlevels) if 'Close' in df.columns.get_level_values(i))
        df = df.droplevel([i for i in range(df.columns.nlevels) if i != tingkat], axis=1)
    df = df.dropna(subset=['Close'])
    if len(df) and MODE_IHSG[mode]['interval'] != '1d':
        if df.index.tz is None:
            df.index = df.index.tz_localize('UTC')
        df.index = df.index.tz_convert('Asia/Jakarta')
    return df if len(df) else None


def _ihsg():
    st.markdown('#### IHSG · IDX Composite')
    mode = st.segmented_control('Rentang', list(MODE_IHSG), default='Hari ini', key='ihsg_mode', label_visibility='collapsed') or 'Hari ini'
    df = ihsg_bar(mode)
    if df is None:
        st.info('Data IHSG belum bisa diambil dari Yahoo. Coba lagi sebentar.')
        return
    prev = None
    for x in get_pasar_dunia() or []:
        if x['label'] == 'IHSG' and x['ubah_pct'] > -100:
            prev = x['terakhir'] / (1 + x['ubah_pct'] / 100)
    harian = mode == 'Harian'
    fig = grafik.candle(df, 'IHSG', prev_close=None if harian else prev, intraday=not harian, ma=(20, 50) if harian else (20,),
                        tampil_vwap=False, tinggi=360, kunci_ui='ihsg-' + mode, volume=False, tampil_n=130 if harian else None)
    st.plotly_chart(fig, width='stretch', config=grafik.CONFIG, key='ihsg_chart')


def _ringkasan(d):
    f = d['fitur']
    b = pasar_hitung.breadth(f)
    akum = len(pasar_hitung.jalankan_screen(f, 'akumulasi'))
    bs = len(pasar_hitung.jalankan_screen(f, 'bsjp'))
    brk = len(pasar_hitung.jalankan_screen(f, 'breakout'))
    total = b['naik'] + b['turun'] + b['tetap'] or 1
    st.markdown(
        f'<div class="breadth"><i class="up" style="width:{b["naik"] / total * 100:.1f}%"></i><i class="flat" style="width:{b["tetap"] / total * 100:.1f}%"></i>'
        f'<i class="dn" style="width:{b["turun"] / total * 100:.1f}%"></i></div>'
        f'<div class="sg"><div><small>Naik / Turun / Tetap</small><b><span class="up">{b["naik"]}</span> / <span class="dn">{b["turun"]}</span> / {b["tetap"]}</b></div>'
        f'<div><small>Di atas MA50</small><b>{b["atas_ma50_pct"]:.0f}%</b><br><small>di atas MA20 {b["atas_ma20_pct"]:.0f}%</small></div>'
        f'<div><small>Sentimen (bola)</small><b><span class="up">{b["bullish"]}</span> · {b["netral"]} · <span class="dn">{b["bearish"]}</span></b></div>'
        f'<div><small>Kandidat screener</small><b>{akum} akum · {bs} BSJP · {brk} brk</b></div></div>', unsafe_allow_html=True)


def treemap(baris, pakai_cap):
    sektor_ = pasar_hitung.ringkas_sektor(baris)
    ids, label, induk, nilai, warna, teks, hover = [], [], [], [], [], [], []
    for s in sektor_:
        ids.append('S|' + s['sektor']); label.append(s['sektor']); induk.append(''); nilai.append(0); warna.append(s['rata'])
        teks.append(persen(s['rata'])); hover.append(f'<b>{html.escape(s["sektor"])}</b><br>{s["n"]} saham · rata-rata {persen(s["rata"])}')
    for b in baris:
        ids.append(b['kode']); label.append(b['kode']); induk.append('S|' + b['sektor']); nilai.append(b['besar']); warna.append(b['ubah'])
        teks.append(persen(b['ubah']))
        hover.append(f'<b>{b["kode"]}</b> {html.escape(b["nama"])}<br>{persen(b["ubah"])} · '
                     + (f'kapitalisasi Rp{b["besar"]:,.1f} T' if pakai_cap else f'nilai transaksi Rp{b["besar"]:,.1f} M').replace(',', 'X').replace('.', ',').replace('X', '.'))
    fig = go.Figure(go.Treemap(
        ids=ids, labels=label, parents=induk, values=nilai, branchvalues='remainder', text=teks, textinfo='label+text', hovertext=hover,
        hovertemplate='%{hovertext}<extra></extra>', pathbar=dict(visible=False), tiling=dict(pad=2),
        marker=dict(colors=warna, colorscale=SKALA, cmin=-5.5, cmax=5.5, line=dict(width=1, color='#0F1115'), pad=dict(t=22, l=2, r=2, b=2),
                    colorbar=dict(orientation='h', x=0.5, xanchor='center', y=-0.04, yanchor='top', len=0.95, thickness=10, outlinewidth=0,
                                  tickvals=TICK, ticktext=[f'{t:+g}%'.replace('.', ',') if t else '0%' for t in TICK], tickfont=dict(size=10))),
        textfont=dict(size=12, color='white'), root_color='rgba(0,0,0,0)'))
    fig.update_layout(height=560, margin=dict(l=0, r=0, t=0, b=36), paper_bgcolor='rgba(0,0,0,0)')
    return fig


def _heatmap(d):
    st.markdown('#### Heatmap sektor · seluruh emiten yang dimuat')
    c1, c2 = st.columns([1, 1])
    ukuran = c1.segmented_control('Ukuran kotak', ['Kapitalisasi', 'Nilai transaksi'], default='Kapitalisasi', key='hm_ukuran') or 'Kapitalisasi'
    baris = pasar_hitung.baris_heatmap(d['fitur'], 'cap' if ukuran == 'Kapitalisasi' else 'nilai')
    pakai_cap = bool(baris) and baris[0]['cap']
    if ukuran == 'Kapitalisasi' and not pakai_cap:
        c2.caption('Kapitalisasi tidak tersedia, memakai nilai transaksi.')
    if not baris:
        st.info('Belum ada data untuk heatmap.')
        return
    st.plotly_chart(treemap(baris, pakai_cap), width='stretch', config={'displayModeBar': False}, key='hm_chart')
    st.caption('Ketuk sektor untuk memperbesar. Warna = perubahan harga hari ini. '
               + ('Sektor resmi dari Yahoo.' if d.get('sektor_resmi') else 'Sektor dari peta bawaan aplikasi (Yahoo belum bisa diakses).'))


def _tabel_mover(daftar):
    df = pd.DataFrame([{'Kode': x['kode'], 'Nama': x['nama'][:24], 'Harga': angka(x['harga']), '%': x['ubah'], 'Nilai (M)': angka(x['nilai'], 1)} for x in daftar])
    st.dataframe(df.style.map(lambda v: 'color:#00AB6B' if v > 0 else 'color:#E5484D' if v < 0 else '', subset=['%']).format({'%': '{:+.2f}%'}),
                 hide_index=True, width='stretch')


def _movers_sektor(d):
    m = pasar_hitung.movers(d['fitur'], 10)
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown('#### Movers')
        t1, t2, t3 = st.tabs(['📈 Top naik', '📉 Top turun', '🔥 Paling ramai'])
        with t1:
            _tabel_mover(m['naik'])
        with t2:
            _tabel_mover(m['turun'])
        with t3:
            _tabel_mover(m['ramai'])
    with c2:
        st.markdown('#### Kekuatan sektor')
        s = pasar_hitung.ringkas_sektor(pasar_hitung.baris_heatmap(d['fitur'], 'cap'))
        fig = go.Figure(go.Bar(x=[x['rata'] for x in reversed(s)], y=[x['sektor'] for x in reversed(s)], orientation='h',
                               marker=dict(color=['#00AB6B' if x['rata'] >= 0 else '#E5484D' for x in reversed(s)]),
                               text=[persen(x['rata']) for x in reversed(s)], textposition='outside', hoverinfo='skip'))
        nilai = [x['rata'] for x in s] or [0]
        batas = max(abs(min(nilai)), abs(max(nilai)), 0.5) * 1.6                 # ruang di kiri-kanan agar label angka tidak terpotong
        fig.update_layout(height=max(260, 26 * len(s) + 30), margin=dict(l=0, r=8, t=4, b=4), dragmode=False,
                          xaxis=dict(visible=False, range=[-batas, batas]), yaxis=dict(tickfont=dict(size=11)))
        st.plotly_chart(fig, width='stretch', config={'displayModeBar': False}, key='sektor_bar')


def halaman_pasar():
    d = pasar_data.data()
    pasar_data.kontrol_muat('pasar')
    if d:
        st.caption(f'Data harian {pasar_data.umur(d)} · {len(d["fitur"])} dari {d["diminta"]} saham terbaca ({d["sumber"]}). '
                   'Yahoo tertunda 10-15 menit. Naikkan jumlah saham untuk heatmap yang lebih lengkap.')
    _ihsg()
    if not d:
        st.info('Tekan **Muat / perbarui data pasar** di atas untuk melihat heatmap sektor, movers, sentimen, dan mengaktifkan Screener. '
                'Memuat 100 saham biasanya hanya sebentar.')
    else:
        _ringkasan(d)
        _heatmap(d)
        _movers_sektor(d)
        st.markdown('#### Sentimen pasar (bola)')
        bola.bola_saham(bola.skor_dari_fitur(d['fitur']))
    with st.expander('☀️ Briefing pasar pagi (AI)'):
        halaman_briefing()
