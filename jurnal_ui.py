"""Jurnal trading manual dan ulasan PELATIH."""
import pandas as pd
import streamlit as st

import live
from gemini import jalankan
from kantor import GAYA, KOLOM_JURNAL, stat_jurnal
from konfig import rupiah


def halaman_jurnal():
    if 'jurnal' not in st.session_state:
        st.session_state['jurnal'] = pd.DataFrame(columns=KOLOM_JURNAL)
    st.caption('Catat trade yang sudah selesai. Streamlit tidak menyimpan data permanen, jadi unduh CSV-nya '
               'dan muat lagi lain kali.')
    up = st.file_uploader('Muat jurnal (CSV)', type=['csv'], key='jurnal_csv')
    if up is not None and st.session_state.get('jurnal_token') != (up.name, up.size):
        try:
            muat = pd.read_csv(up)
            st.session_state['jurnal'] = muat.reindex(columns=KOLOM_JURNAL)
            st.session_state['jurnal_token'] = (up.name, up.size)
        except Exception as e:
            st.error('CSV tidak terbaca: ' + str(e)[:120])
    with st.form('jurnal_form', clear_on_submit=True):
        c = st.columns(5)
        kode = c[0].text_input('Kode')
        gaya = c[1].selectbox('Gaya', GAYA)
        beli = c[2].number_input('Harga beli', min_value=0, step=1)
        jual = c[3].number_input('Harga jual', min_value=0, step=1)
        lot = c[4].number_input('Lot', min_value=0, step=1)
        if st.form_submit_button('Tambah ke jurnal'):
            if kode.strip() and beli > 0 and lot > 0:
                baru = pd.DataFrame([{'tanggal': live.sekarang().strftime('%Y-%m-%d'), 'kode': kode.strip().upper(),
                                      'gaya': gaya, 'beli': beli, 'jual': jual, 'lot': lot}])
                st.session_state['jurnal'] = pd.concat([st.session_state['jurnal'], baru], ignore_index=True)
            else:
                st.warning('Isi kode, harga beli, dan lot.')
    jurnal = st.session_state['jurnal']
    stat = stat_jurnal(jurnal)
    if stat is None:
        st.info('Jurnal masih kosong.')
        return
    st.dataframe(jurnal, hide_index=True, width='stretch')
    st.download_button('Unduh jurnal (CSV)', jurnal.to_csv(index=False), 'jurnal_trading.csv', 'text/csv')
    t = stat['total']
    m1, m2, m3 = st.columns(3)
    m1.metric('Win rate', f'{t["win_rate_pct"]}%', f'{t["jumlah_trade"]} trade')
    m2.metric('Rata-rata hasil', f'{t["rata_hasil_pct"]}%')
    m3.metric('Total', 'Rp' + rupiah(t['total_rp']))
    st.dataframe(pd.DataFrame(stat['per_gaya']).T, width='stretch')
    if st.button('Minta PELATIH mengulas', key='btn_pelatih'):
        try:
            with st.spinner('PELATIH membaca jurnalmu...'):
                st.session_state['pelatih'] = jalankan('TIM_PELATIH', {
                    'statistik': stat, 'trade_terakhir': jurnal.tail(30).to_dict('records')}, 3000)
        except Exception as e:
            st.error('PELATIH gagal: ' + str(e)[:200])
    if st.session_state.get('pelatih'):
        st.markdown(st.session_state['pelatih'])
