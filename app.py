"""Asisten Trading IDX (Streamlit): pasar, screener, saham, AI, arena, dan rekam jejak."""
import hmac

import streamlit as st

import live
import persisten
import tema
from arena import halaman_arena, halaman_tanya
from fitur_web import get_pasar_dunia, halaman_riset
from gemini import kunci, rahasia
from kantor_ui import halaman_kantor
from pasar_ui import halaman_pasar
from rekam_ui import halaman_rekam
from saham_ui import halaman_live
from screener_ui import halaman_screener

st.set_page_config(page_title='Asisten Trading IDX', page_icon='📈', layout='wide')

# ---------- Password ----------
sandi = rahasia('APP_PASSWORD')
if sandi and not st.session_state.get('_masuk'):
    st.markdown('### 🔒 Asisten Trading IDX')
    with st.form('login'):
        masukan = st.text_input('Password', type='password')
        kirim = st.form_submit_button('Masuk', type='primary')
    if kirim and hmac.compare_digest(str(masukan).encode(), str(sandi).encode()):
        st.session_state['_masuk'] = True
        st.rerun()
    if kirim:
        st.error('Password salah.')
    st.stop()

# ---------- Tampilan ----------
persisten.muat_awal()
tema.terapkan()
tema.header(*live.status_bursa())
tema.bar_pasar(get_pasar_dunia())
if not kunci():
    st.warning('GEMINI_API_KEY belum diisi di Secrets, jadi fitur AI (Kantor Agen, Riset, Tanya AI) belum bisa dipakai. '
               'Pasar, Screener, dan Saham tetap jalan tanpa AI.')

tab_pasar, tab_screener, tab_saham, tab_ai, tab_arena, tab_rekam = st.tabs(
    ['🏠 Pasar', '🎯 Screener', '📈 Saham', '🤖 AI', '⚔️ Arena', '📊 Rekam Jejak'])
with tab_pasar:
    halaman_pasar()
with tab_screener:
    halaman_screener()
with tab_saham:
    halaman_live()
with tab_ai:
    sub_kantor, sub_riset, sub_tanya = st.tabs(['🏢 Kantor Agen', '🌐 Riset Web', '💬 Tanya AI'])
    with sub_kantor:
        halaman_kantor()
    with sub_riset:
        halaman_riset()
    with sub_tanya:
        halaman_tanya()
with tab_arena:
    halaman_arena()
with tab_rekam:
    halaman_rekam()

st.caption('Alat bantu analisis, bukan nasihat keuangan. Keputusan akhir ada di kamu.')
persisten.sinkron()
