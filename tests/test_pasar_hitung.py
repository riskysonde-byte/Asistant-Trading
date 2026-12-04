"""Tes perhitungan pasar murni."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pasar_hitung as ph  # noqa: E402
import screener  # noqa: E402
import test_screener as T  # noqa: E402


def f(df, kode, sektor, cap=None, label=None, nama=None):
    x = screener.fitur(df)
    x.update(sektor=sektor, cap=cap, nama=nama or kode, label=label)
    return x


def dunia():
    return {
        'AKUM': f(T.akum_pola(True), 'AKUM', 'Keuangan', 5e13, 'BULLISH'),
        'DIST': f(T.akum_pola(False), 'DIST', 'Keuangan', 2e13, 'BEARISH'),
        'LONJ': f(T.lonjakan(), 'LONJ', 'Energi', 8e13, 'BULLISH'),
        'BRK': f(T.pola_breakout(), 'BRK', 'Energi', 1e13, 'NETRAL'),
    }


def test_breadth():
    b = ph.breadth(dunia())
    assert b['n'] == 4 and b['naik'] + b['turun'] + b['tetap'] == 4
    assert b['bullish'] == 2 and b['netral'] == 1 and b['bearish'] == 1
    assert 0 <= b['atas_ma50_pct'] <= 100
    assert ph.breadth({}) is None


def test_heatmap_dan_sektor():
    d = dunia()
    baris = ph.baris_heatmap(d, 'cap')
    assert len(baris) == 4 and all(b['cap'] for b in baris)
    assert {b['kode']: b['besar'] for b in baris}['LONJ'] == 80.0           # 8e13 / 1e12 = 80 triliun
    s = ph.ringkas_sektor(baris)
    assert {x['sektor'] for x in s} == {'Keuangan', 'Energi'} and s[0]['rata'] >= s[-1]['rata']
    assert sum(x['n'] for x in s) == 4


def test_heatmap_campuran_cap_jatuh_ke_nilai_transaksi_seragam():
    d = dunia()
    d['DIST']['cap'] = None                                                  # satu saham tanpa kapitalisasi
    baris = ph.baris_heatmap(d, 'cap')
    assert not any(b['cap'] for b in baris)                                  # semua pakai nilai transaksi agar satuan sama
    assert all(abs(b['besar'] - (d[b['kode']]['nilai'] or 0)) < 1e-9 for b in baris)


def test_heatmap_mode_nilai_dan_buang_ukuran_nol():
    d = dunia()
    d['AKUM']['nilai'] = 0.0
    assert 'AKUM' not in {b['kode'] for b in ph.baris_heatmap(d, 'nilai')}


def test_movers_urutan():
    m = ph.movers(dunia(), 2)
    assert len(m['naik']) <= 2 and m['naik'][0]['ubah'] >= m['naik'][-1]['ubah']
    assert m['turun'][0]['ubah'] <= m['turun'][-1]['ubah']
    assert m['ramai'][0]['nilai'] >= m['ramai'][-1]['nilai']


def test_jalankan_screen_menemukan_pola_yang_benar():
    d = dunia()
    akum = ph.jalankan_screen(d, 'akumulasi', min_nilai=0.0)
    assert akum and akum[0]['kode'] == 'AKUM' and 'DIST' not in {x['kode'] for x in akum}
    bs = ph.jalankan_screen(d, 'bsjp', min_nilai=1.0)
    # hari breakout dengan penutupan kuat dan volume besar juga sah sebagai kandidat BSJP, jadi BRK boleh ikut; yang penting LONJ teratas
    assert bs[0]['kode'] == 'LONJ' and bs[0]['plan']['beli_sampai'] == 1160
    assert not {'AKUM', 'DIST'} & {x['kode'] for x in bs}
    br = ph.jalankan_screen(d, 'breakout', min_nilai=0.0)
    assert 'BRK' in {x['kode'] for x in br}
    assert all(x['skor'] >= screener.SKOR_MIN for x in akum + bs + br)
    assert akum == sorted(akum, key=lambda x: (-x['skor'], -x['nilai']))


def test_filter_likuiditas_dan_sektor():
    d = dunia()
    assert ph.jalankan_screen(d, 'akumulasi', min_nilai=1e9) == []
    assert ph.jalankan_screen(d, 'akumulasi', min_nilai=0.0, sektor='Energi') == [] or \
        all(x['sektor'] == 'Energi' for x in ph.jalankan_screen(d, 'akumulasi', min_nilai=0.0, sektor='Energi'))
    assert ph.jalankan_screen(d, 'akumulasi', min_nilai=0.0, sektor='Keuangan')[0]['kode'] == 'AKUM'


def test_data_rusak_tidak_menjatuhkan_penyaringan():
    d = dunia()
    d['RUSAK'] = {'harga': 100.0, 'nilai': 9.0, 'sektor': 'Energi'}           # kunci banyak yang hilang
    assert ph.jalankan_screen(d, 'akumulasi', min_nilai=0.0)
    r = ph.ringkasan_screener(dunia())
    assert set(r) == {'akumulasi', 'bsjp', 'breakout'} and all(len(v) <= 5 for v in r.values())
