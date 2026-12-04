"""Tab Saham: watchlist ala aplikasi saham + grafik candlestick."""
import pandas as pd
import streamlit as st

import grafik
import live
import tema
from konfig import EMITEN, rupiah


def tabel_live(data):
    baris = []
    for k, x in data.items():
        baris.append({
            'Kode': k, 'Nama': EMITEN.get(k, ''), 'Harga': x['harga'],
            'Ubah': x['ubah'], 'Ubah %': x['ubah_pct'], 'Open': x['open'],
            'High': x['high'], 'Low': x['low'], 'Volume (lot)': x['volume'] / 100,
            'Update': x['waktu'].strftime('%H:%M'),
        })
    df = pd.DataFrame(baris).sort_values('Ubah %', ascending=False)

    def warna(v):
        if v > 0:
            return 'color: #16a34a'
        if v < 0:
            return 'color: #dc2626'
        return ''

    return df.style.map(warna, subset=['Ubah', 'Ubah %']).format({
        'Harga': rupiah, 'Ubah': lambda v: f'{v:+,.0f}'.replace(',', '.'),
        'Ubah %': '{:+.2f}%', 'Open': rupiah, 'High': rupiah, 'Low': rupiah,
        'Volume (lot)': rupiah,
    })


def halaman_live():
    with st.expander('⚙️ Atur watchlist dan refresh'):
        awal = {} if 'watchlist' in st.session_state else {'value': ','.join(EMITEN)}   # sudah terisi dari penyimpanan = jangan beri default lagi
        daftar = st.text_area('Watchlist (pisahkan koma)', key='watchlist', **awal)
        c1, c2 = st.columns(2)
        otomatis = c1.toggle('Refresh otomatis', value=True)
        detik = c2.selectbox('Setiap', [15, 30, 60, 120], index=1, format_func=lambda s: f'{s} detik')
    kodes = tuple(dict.fromkeys(k.strip().upper() for k in daftar.split(',') if k.strip()))

    def panel():
        st.caption(f'Diperbarui {live.sekarang():%H:%M:%S} WIB')
        data = live.harga_live(kodes)
        if not data:
            st.warning('Data per menit belum bisa diambil. Coba lagi sebentar.')
            return
        gagal = [k for k in kodes if k not in data]
        if gagal:
            st.caption('Tidak ada data untuk: ' + ', '.join(gagal))
        pilih = st.session_state.get('live_pil') or next(iter(data))
        if pilih not in data:
            pilih = next(iter(data))
        tema.watchlist(data, EMITEN, pilih)
        with st.expander('Detail tabel (Open, High, Low, Volume)'):
            st.dataframe(tabel_live(data), hide_index=True, width='stretch')
        pilih = st.pills('Pilih saham untuk grafik', list(data), selection_mode='single', default=next(iter(data)), key='live_pil') or pilih
        x = data[pilih]
        tema.statistik(pilih, x)

        g1, g2, g3 = st.columns(3)
        mode = g1.segmented_control('Tampilan', ['Intraday', 'Harian'], default='Intraday', key='grafik_mode')
        if mode == 'Harian':
            try:
                df = live.sambung_live(live.get_harian_banyak((pilih,), '1y')[pilih], x)
                fig = grafik.candle(df, pilih, intraday=False, ma=(20, 50), kunci_ui=pilih + 'H', tampil_n=130)
            except Exception:
                st.info('Data harian belum bisa diambil.')
                return
        else:
            menit = g2.segmented_control('Interval', [1, 5, 15], default=5, format_func=lambda m: f'{m} mnt', key='grafik_tf') or 5
            rentang = g3.segmented_control('Rentang', ['Hari ini', '5 hari'], default='Hari ini', key='grafik_rentang') or 'Hari ini'
            bar = live.get_intraday(kodes).get(pilih)
            if bar is None:
                st.info('Data per menit belum tersedia.')
                return
            mulai = bar.index[bar.index.date == x['tanggal']][0].tz_localize(None) if rentang == 'Hari ini' else None
            fig = grafik.candle(grafik.resample_ohlcv(bar, menit), pilih, prev_close=x['prev'], mulai=mulai,
                                kunci_ui=f'{pilih}-{menit}-{rentang}')
        st.plotly_chart(fig, width='stretch', config=grafik.CONFIG, key='grafik_live')

    st.fragment(run_every=detik if otomatis else None)(panel)()
