"""Tab Screener: Akumulasi, BSJP (beli sore jual pagi), dan Breakout. Aturan tegas, tanpa AI, dari data harian."""
import datetime as dt

import pandas as pd
import streamlit as st

import grafik
import live
import pasar_data
import pasar_hitung
import persisten
from konfig import EMITEN
from tema import angka, persen

LAYAR = {
    'akumulasi': dict(
        judul='🧲 Akumulasi', gaya='Akumulasi', min_nilai=1.0,
        ringkas='Saham yang uangnya masuk pelan-pelan: harga masih mendatar, tetapi volume saat naik jauh lebih besar daripada saat turun.',
        syarat=['**CMF 20 hari** positif: penutupan cenderung di atas tengah range, disertai volume (bobot 30).',
                '**Volume naik vs turun**: total volume hari naik dibanding hari turun dalam 20 hari (25).',
                '**OBV naik** saat harga mendatar = akumulasi tersembunyi (20).',
                '**Base sempit**: range 20 hari kecil, penjualan mereda (15).',
                'Di atas MA20 dan MA50 (10). Dikurangi bila harga sudah turun >8% atau melonjak >8% hari ini.'],
        catatan='Ini **estimasi dari pola harga dan volume**, bukan data broker summary. Untuk konfirmasi, lihat broker summary '
                '(unggah screenshot-nya di Kantor Agen).'),
    'bsjp': dict(
        judul='🌙 BSJP', gaya='BSJP', min_nilai=5.0,
        ringkas='Beli Sore Jual Pagi: saham yang ditutup kuat di dekat high dengan volume besar, peluang lanjut naik di pagi berikutnya.',
        syarat=['Likuid: nilai transaksi rata-rata ≥ Rp5 miliar (supaya mudah dijual besok pagi).',
                'Naik **1% sampai 15%** hari ini (di atas itu rawan gorengan).',
                'Tutup di **≥65% bagian atas** range hari ini dan sumbu atas pendek.',
                'Volume ≥1,2× rata-rata 20 hari, di atas MA20, RSI 50-88.',
                'Skor tambahan: tutup di atas high kemarin, tembus high 20 hari, MA20 di atas MA50.'],
        catatan='BSJP berisiko **gap turun** di pagi hari. Pakai SL ketat, jangan masuk dengan seluruh modal. '
                'Rencana jual: TP ±2,5-6% atau saat momentum pagi melemah.'),
    'breakout': dict(
        judul='🚀 Breakout', gaya='Breakout', min_nilai=1.0,
        ringkas='Saham yang menembus high 20 hari dengan volume, atau tinggal sedikit lagi dari sana dengan base yang rapat.',
        syarat=['**Breakout**: harga tutup di atas high 20 hari terakhir (hari ini sampai 2 hari lalu).',
                '**Volume saat tembus** ≥1,5× rata-rata makin tinggi makin baik (30).',
                '**Base sempit** sebelum tembus (20) dan penutupan kuat (15).',
                'Tren naik: di atas MA50 dan MA20 di atas MA50 (15). Bonus bila juga tembus high 55 hari.',
                '**Rawan kejar**: bila harga sudah >8% di atas titik breakout. **Siap breakout**: ≤2% di bawah high 20 hari.'],
        catatan='Breakout palsu itu umum. Tunggu konfirmasi volume dan jangan mengejar harga yang sudah jauh dari titik tembus.'),
}
KOLOM = {
    'akumulasi': [('CMF', 'cmf20', '%.2f'), ('Vol naik/turun', 'updown', '%.1fx'), ('Range 20h', 'range20', '%.0f%%')],
    'bsjp': [('Tutup di', 'pos', '%.0f%%'), ('Volume', 'volx', '%.1fx'), ('Sumbu atas', 'sumbu_atas', '%.0f%%')],
    'breakout': [('Volume tembus', 'volx_brk', '%.1fx'), ('Base', 'base_brk', '%.0f%%'), ('Jarak ke high20', 'jarak', '%+.1f%%')],
}
PERSEN100 = {'range20', 'pos', 'sumbu_atas', 'base_brk'}


def _tambah_watch(kode, nama):
    s = st.session_state
    daftar = [k.strip().upper() for k in (s.get('watchlist') or ','.join(EMITEN)).split(',') if k.strip()]
    if kode not in daftar:
        daftar.append(kode)
        s['watchlist'] = ','.join(daftar)
    s['screener_info'] = (nama, f'{kode} masuk watchlist (lihat tab Saham).')


def _ke_kantor(kodes, nama):
    st.session_state['kantor_daftar'] = ','.join(kodes[:12])
    st.session_state['screener_info'] = (nama, f'{len(kodes[:12])} kode dikirim ke Kantor Agen (tab AI → Kantor Agen). Tekan "Jalankan kantor agen" di sana.')


def _catat(hasil, sumber, gaya, nama):
    n = persisten.catat_sinyal_screener(hasil, sumber, gaya)
    st.session_state['screener_info'] = (nama, 'Penyimpanan nonaktif: isi APP_PASSWORD dan Supabase dulu (lihat tab Rekam Jejak).' if n < 0
                                         else f'{n} kandidat dicatat ke Rekam Jejak. Hasilnya dinilai otomatis hari-hari berikutnya.')


def _banner_bsjp():
    now = live.sekarang()
    buka, _ = live.status_bursa(now)
    if now.weekday() < 5 and dt.time(15, 30) <= now.time() < dt.time(16, 0):
        st.success('⏰ **Waktu emas BSJP (15:30-16:00 WIB).** Bar hari ini hampir final. Data Yahoo tertunda 10-15 menit, jadi cek harga di aplikasi broker sebelum membeli.')
    elif buka:
        st.warning('Bursa masih buka, bar hari ini **belum final** dan hasil bisa berubah. Waktu terbaik mengecek: **15:30-15:50 WIB**.')
    else:
        st.info('Bursa tutup. Hasil memakai bar hari perdagangan terakhir yang sudah final, cocok untuk rencana besok pagi.')


def _tabel(nama, hasil):
    baris = []
    for x in hasil:
        r = {'Kode': x['kode'], 'Skor': x['skor'], 'Status': x['status'] or x['label'], 'Harga': x['harga'], '%': x['ubah_pct'], 'Nilai (M)': x['nilai']}
        for judul, kunci, _ in KOLOM[nama]:
            v = x.get(kunci)
            r[judul] = None if v is None else v * 100 if kunci in PERSEN100 else v
        p = x.get('plan') or {}
        r.update({'Zona beli': f'{angka(p["beli_dari"])}-{angka(p["beli_sampai"])}' if p else '-', 'TP': p.get('tp'), 'SL': p.get('sl'), 'RR': p.get('rr')})
        baris.append(r)
    cfg = {'Skor': st.column_config.ProgressColumn('Skor', min_value=0, max_value=100, format='%d'),
           'Harga': st.column_config.NumberColumn(format='%d'), '%': st.column_config.NumberColumn(format='%+.2f%%'),
           'Nilai (M)': st.column_config.NumberColumn(format='%.1f'), 'TP': st.column_config.NumberColumn(format='%d'),
           'SL': st.column_config.NumberColumn(format='%d'), 'RR': st.column_config.NumberColumn(format='%.2f')}
    cfg.update({judul: st.column_config.NumberColumn(judul, format=fmt) for judul, _, fmt in KOLOM[nama]})
    return pd.DataFrame(baris), cfg


def _detail(x, nama, indeks):
    p = x.get('plan')
    st.markdown(f'##### {x["kode"]} · {x["nama"]} · {x["sektor"]}')
    kartu = [('Harga', f'{angka(x["harga"])}<span class="pill {"up" if x["ubah_pct"] > 0 else "dn" if x["ubah_pct"] < 0 else "flat"}">{persen(x["ubah_pct"])}</span>'),
             ('Skor', f'{x["skor"]} · {x["status"] or x["label"]}')]
    if p:
        kartu += [('Zona beli', f'{angka(p["beli_dari"])}-{angka(p["beli_sampai"])}'), ('TP / SL', f'{angka(p["tp"])} / {angka(p["sl"])}'), ('Risk-reward', f'{p["rr"]:.2f}'.replace('.', ','))]
    st.markdown('<div class="sg">' + ''.join(f'<div><small>{a}</small><b>{b}</b></div>' for a, b in kartu) + '</div>', unsafe_allow_html=True)
    st.markdown('**Alasan:**\n' + '\n'.join('- ' + a for a in x['alasan']))
    try:
        df = live.get_harian_banyak((x['kode'],), '6mo')[x['kode']]
        st.plotly_chart(grafik.candle(df, x['kode'], intraday=False, ma=(20, 50), tampil_n=90, tinggi=400, kunci_ui=f'scr-{nama}-{x["kode"]}'),
                        width='stretch', config=grafik.CONFIG, key=f'scr_chart_{nama}')
    except Exception:
        st.caption('Grafik belum bisa dimuat.')
    c1, c2 = st.columns(2)
    c1.button('⭐ Tambah ke watchlist', key=f'scr_w_{nama}', on_click=_tambah_watch, args=(x['kode'], nama), width='stretch')
    c2.button('🏢 Analisis di Kantor Agen', key=f'scr_k1_{nama}', on_click=_ke_kantor, args=([x['kode']], nama), width='stretch')
    if p:
        persen_risiko = f'{(p["beli_sampai"] - p["sl"]) / p["beli_sampai"] * 100:.1f}'.replace('.', ',')
        st.caption(f'Rencana dihitung dari ATR dan level harga, bukan jaminan. Risiko per lembar {angka(p["beli_sampai"] - p["sl"])} '
                   f'({persen_risiko}% dari harga beli).')


def _layar(nama, d):
    cfg = LAYAR[nama]
    st.markdown(f'**{cfg["ringkas"]}**')
    if nama == 'bsjp':
        _banner_bsjp()
    with st.expander('Cara kerja dan syaratnya'):
        st.markdown('\n'.join('- ' + s for s in cfg['syarat']))
        st.caption(cfg['catatan'])
    c1, c2, c3 = st.columns(3)
    min_nilai = c1.select_slider('Likuiditas minimal (per hari)', options=[0, 0.5, 1, 2, 5, 10, 25], value=cfg['min_nilai'], key=f'scr_n_{nama}',
                                 format_func=lambda v: 'semua' if v == 0 else f'≥ Rp{v} M')
    min_skor = c2.slider('Skor minimal', 30, 90, 50, 5, key=f'scr_s_{nama}')
    sektor_ = c3.selectbox('Sektor', ['Semua'] + sorted({f.get('sektor') or '-' for f in d['fitur'].values()}), key=f'scr_k_{nama}')
    c4, _ = st.columns([1, 2])
    maks = c4.select_slider('Tampilkan', options=[10, 20, 30, 50, 100], value=30, key=f'scr_m_{nama}', format_func=lambda v: f'{v} teratas')
    semua = pasar_hitung.jalankan_screen(d['fitur'], nama, min_nilai=min_nilai, min_skor=min_skor, sektor=None if sektor_ == 'Semua' else sektor_)
    hasil = semua[:maks]
    info = st.session_state.get('screener_info')
    if info and info[0] == nama:                       # pesan hanya tampil di sub-tab tempat tombol ditekan
        st.session_state.pop('screener_info')
        st.success(info[1])
    if not hasil:
        st.info(f'Tidak ada saham yang lolos dari {len(d["fitur"])} saham yang dimuat. Coba turunkan skor minimal atau muat lebih banyak saham.')
        return
    kuat = sum(1 for x in semua if x['skor'] >= 70)
    st.caption(f'{len(semua)} kandidat dari {len(d["fitur"])} saham ({kuat} skor ≥70), menampilkan {len(hasil)} teratas. '
               'Ketuk satu baris untuk melihat rencana dan grafiknya.')
    df, cfg_kolom = _tabel(nama, hasil)
    ev = st.dataframe(df, hide_index=True, width='stretch', column_config=cfg_kolom, on_select='rerun', selection_mode='single-row',
                      key=f'scr_tbl_{nama}', height=min(430, 38 + 35 * len(df)))
    pilih = ev.selection.rows[0] if ev.selection.rows else 0
    st.divider()
    _detail(hasil[min(pilih, len(hasil) - 1)], nama, pilih)
    st.divider()
    b1, b2 = st.columns(2)
    b1.button('🏢 Kirim 10 teratas ke Kantor Agen', key=f'scr_k10_{nama}', on_click=_ke_kantor, args=([x['kode'] for x in hasil[:10]], nama), width='stretch')
    b2.button('📊 Catat 10 teratas ke Rekam Jejak', key=f'scr_r_{nama}', on_click=_catat, args=(hasil, f'screener-{nama}', cfg['gaya'], nama), width='stretch')


def halaman_screener():
    d = pasar_data.data()
    if not d:
        st.info('Screener memakai data pasar yang sama dengan tab Pasar. Muat dulu datanya di bawah (100 saham biasanya hanya sebentar).')
        pasar_data.kontrol_muat('screener')
        return
    st.caption(f'Data harian {pasar_data.umur(d)} · {len(d["fitur"])} saham. Pembaruan: tombol di tab Pasar. '
               'Semua aturan tegas dan dihitung kode, tanpa AI. Hasilnya daftar kandidat untuk dicek lebih lanjut, bukan perintah beli.')
    tabs = st.tabs([LAYAR[k]['judul'] for k in LAYAR])
    for tab, nama in zip(tabs, LAYAR):
        with tab:
            _layar(nama, d)
