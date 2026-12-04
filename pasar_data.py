"""Data pasar bersama untuk tab Pasar dan Screener: unduh harian banyak saham, hitung fitur, sektor, dan skor."""
import datetime as dt

import streamlit as st
import yfinance as yf

import live
import persisten
import screener
import sektor
import universe
from jejak import catat
from kantor import potong, skor_bull

KUNCI = 'pasar_data'
OPSI_JUMLAH = [50, 100, 200, 400, 0]          # 0 = semua


@st.cache_data(ttl=86400, show_spinner=False)
def info_emiten():
    """Sektor, nama, dan kapitalisasi dari screener Yahoo, satu kueri per sektor. Gagal = kosong (jatuh ke peta statis)."""
    hasil = {}
    try:
        for sy, label in sektor.SEKTOR_YAHOO.items():
            q = yf.EquityQuery('and', [yf.EquityQuery('eq', ['exchange', 'JKT']), yf.EquityQuery('eq', ['sector', sy])])
            offset = 0
            while offset < 1500:
                r = yf.screen(q, offset=offset, size=250, sortField='intradaymarketcap', sortAsc=False)
                quotes = (r or {}).get('quotes') or []
                if not quotes:
                    break
                for x in quotes:
                    sim = str(x.get('symbol', ''))
                    k = universe._bersih(sim[:-3]) if sim.endswith('.JK') else None
                    if k:
                        hasil[k] = {'sektor': label, 'nama': x.get('shortName') or x.get('longName') or k, 'cap': x.get('marketCap')}
                offset += 250
                if offset >= int((r or {}).get('total') or 0):
                    break
    except Exception:
        pass
    return hasil


def _lengkapi(k, f, info):
    i = info.get(k, {})
    f['sektor'] = i.get('sektor') or sektor.sektor_statik(k)
    f['nama'] = i.get('nama') or k
    f['cap'] = i.get('cap')
    sk = skor_bull(f)
    f['skor'], f['label'], f['alasan_skor'] = (sk['skor'], sk['label'], ' · '.join(sk['alasan'][:3])) if sk else (None, None, '')
    return f


def muat(jumlah):
    """Unduh data harian (per 100 kode), hitung fitur tiap saham, simpan di sesi. jumlah 0 = semua."""
    kodes, sumber = universe.daftar()
    kodes = kodes[:jumlah] if jumlah else kodes
    info = info_emiten()
    kelompok = potong(kodes, 100)
    bar = st.progress(0.0, text=f'Mengambil data {len(kodes)} saham ({sumber})...')
    fitur = {}
    for i, grup in enumerate(kelompok):
        try:
            harian = live.get_harian_banyak(tuple(grup), '6mo')
        except Exception:
            harian = {}
        for k, df in harian.items():
            try:
                f = screener.fitur(df)
            except Exception:
                f = None
            if f:
                fitur[k] = _lengkapi(k, f, info)
        bar.progress((i + 1) / len(kelompok), text=f'{min((i + 1) * 100, len(kodes))}/{len(kodes)} saham diproses · {len(fitur)} berhasil')
    bar.empty()
    st.session_state[KUNCI] = {'t': live.sekarang().isoformat(timespec='seconds'), 'sumber': sumber, 'diminta': len(kodes),
                               'fitur': fitur, 'sektor_resmi': bool(info)}
    catat('PASAR', f'Data pasar dimuat: {len(fitur)} dari {len(kodes)} saham ({sumber}; sektor ' + ('Yahoo' if info else 'bawaan') + ')',
          'ok' if fitur else 'warn')
    if len(fitur) >= 50:
        persisten.catat_skor([{'k': k, 's': f['skor'], 'l': f['label'], 'hn': f['harga']} for k, f in fitur.items() if f.get('skor') is not None])


def data():
    """Dataset pasar di sesi, atau None."""
    d = st.session_state.get(KUNCI)
    return d if d and d.get('fitur') else None


def umur(d):
    """Teks umur data, misalnya '12 menit lalu'."""
    try:
        menit = int((live.sekarang() - dt.datetime.fromisoformat(d['t'])).total_seconds() // 60)
    except (KeyError, ValueError, TypeError):
        return 'waktu tidak diketahui'
    if menit < 1:
        return 'baru saja'
    if menit < 90:
        return f'{menit} menit lalu'
    return f'{menit // 60} jam lalu' if menit < 2880 else f'{menit // 1440} hari lalu'


def kontrol_muat(kunci):
    """Pilihan jumlah saham + tombol muat. Dipakai di tab Pasar dan Screener (kunci harus unik per tempat)."""
    c1, c2 = st.columns([1, 1])
    jumlah = c2.select_slider('Jumlah saham (terbesar dulu)', options=OPSI_JUMLAH, value=st.session_state.get('pasar_jumlah', 100),
                              format_func=lambda v: 'semua' if v == 0 else str(v), key='pasar_jumlah_' + kunci)
    if c1.button('Muat / perbarui data pasar', key='pasar_muat_' + kunci, type='primary'):
        st.session_state['pasar_jumlah'] = jumlah
        muat(jumlah)
        st.rerun()
