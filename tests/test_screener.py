"""Tes pendeteksi akumulasi, BSJP, dan breakout dengan pola harga buatan."""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import screener  # noqa: E402


def frame(o, h, l, c, v):
    n = len(c)
    return pd.DataFrame({'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': v}, index=pd.bdate_range(end='2026-12-04', periods=n))


def akum_pola(naik_dekat_high=True, n=70):
    """Harga mendatar sempit. Hari naik: volume besar dan tutup dekat high. Hari turun: volume kecil (akumulasi),
    atau sebaliknya (distribusi)."""
    i = np.arange(n)
    c = 1000 + 8 * np.sin(i / 2.5) + i * 0.15
    prev = np.concatenate([[c[0]], c[:-1]])
    naik = c > prev
    if naik_dekat_high:
        h, l = c + 3, c - 9
        v = np.where(naik, 2.0e6, 0.7e6)
    else:
        h, l = c + 9, c - 3
        v = np.where(naik, 0.7e6, 2.0e6)
    return frame(prev, h, l, c, v)


def lonjakan(vol_terakhir=1.4e7, close=1160.0, pos_tinggi=True, base_vol=5e6, n=70):
    """Tren naik pelan lalu satu bar kuat di akhir."""
    c = np.linspace(1000, 1100, n) + 9 * np.sin(np.arange(n) * 1.3)      # naik pelan dengan hari turun sesekali (RSI wajar)
    o, h, l = c - 2, c + 6, c - 8
    v = np.full(n, base_vol)
    o[-1] = 1105
    c[-1] = close
    h[-1] = close + 2 if pos_tinggi else close + 40
    l[-1] = 1098
    v[-1] = vol_terakhir
    return frame(o, h, l, c, v)


def pola_breakout(vol=3.5e6, close=1045.0, n=60, siap=False):
    """30 bar naik, 29 bar konsolidasi sempit 985-1015, lalu bar terakhir."""
    c = np.concatenate([np.linspace(900, 990, 30), 1000 + 12 * np.sin(np.arange(n - 31) / 2.0)])
    c = np.concatenate([c, [close]])
    o = np.concatenate([[c[0]], c[:-1]])
    h, l = c + 4, c - 4
    v = np.full(len(c), 1e6)
    v[-1] = vol
    h[-1], l[-1] = close + 3, close - 25
    if siap:
        v[-3:] = 1.1e6
    return frame(o, h, l, c, v)


def test_fitur_data_kurang_atau_rusak():
    assert screener.fitur(None) is None
    assert screener.fitur(akum_pola(n=30)) is None
    assert screener.fitur(pd.DataFrame({'Close': [1.0] * 100})) is None
    f = screener.fitur(akum_pola())
    assert f and all(f[k] is not None for k in ('harga', 'cmf20', 'updown', 'obv_norm', 'range20', 'atr', 'rsi14', 'macd'))
    assert not any(isinstance(x, float) and math.isnan(x) for x in f.values())


def test_akumulasi_vs_distribusi():
    a = screener.akumulasi(screener.fitur(akum_pola(True)))
    d = screener.akumulasi(screener.fitur(akum_pola(False)))
    assert a['skor'] >= 70 and a['label'] == 'Kuat', a
    assert d['skor'] < 40, d
    assert a['skor'] > d['skor'] + 30
    assert any('CMF' in x for x in a['alasan']) and any('Volume saat naik' in x for x in a['alasan'])


def test_akumulasi_plan_valid():
    p = screener.akumulasi(screener.fitur(akum_pola(True)))['plan']
    assert p and p['sl'] < p['beli_dari'] <= p['beli_sampai'] < p['tp'] and p['rr'] > 0
    assert all(isinstance(p[k], int) for k in ('beli_dari', 'beli_sampai', 'sl', 'tp'))


def test_bsjp_lolos_dan_gagal():
    ok = screener.bsjp(screener.fitur(lonjakan()))
    assert ok and ok['status'] == 'Layak BSJP' and ok['skor'] >= 70, ok
    assert ok['plan'] and ok['plan']['beli_sampai'] == 1160 and ok['plan']['tp'] > 1160 > ok['plan']['sl']
    assert screener.bsjp(screener.fitur(lonjakan(pos_tinggi=False))) is None          # sumbu atas panjang, tutup jauh dari high
    assert screener.bsjp(screener.fitur(lonjakan(vol_terakhir=5.0e6))) is None        # volume tidak naik
    assert screener.bsjp(screener.fitur(lonjakan(base_vol=2e5, vol_terakhir=6e5))) is None   # tidak likuid
    assert screener.bsjp(screener.fitur(lonjakan(close=1400.0))) is None              # +27%: gorengan / ARA
    assert screener.bsjp(screener.fitur(lonjakan(close=1103.0))) is None              # naik < 1%


def test_bsjp_ambang_likuiditas_bisa_diubah():
    f = screener.fitur(lonjakan(base_vol=2.5e6, vol_terakhir=7e6))
    assert screener.bsjp(f, min_nilai=5.0) is None
    assert screener.bsjp(f, min_nilai=1.0) is not None


def test_breakout_hari_ini_volume_menentukan_skor():
    kuat = screener.breakout(screener.fitur(pola_breakout(vol=3.5e6)))
    lemah = screener.breakout(screener.fitur(pola_breakout(vol=1.1e6)))
    assert kuat and kuat['status'] == 'Breakout hari ini' and kuat['skor'] >= 60, kuat
    assert lemah is None or lemah['skor'] < kuat['skor'] - 15
    p = kuat['plan']
    assert p and p['sl'] < p['beli_dari'] <= p['beli_sampai'] < p['tp'] and p['rr'] > 1


def test_breakout_terlalu_jauh_rawan_kejar():
    jauh = screener.breakout(screener.fitur(pola_breakout(close=1190.0)))
    dekat = screener.breakout(screener.fitur(pola_breakout(close=1045.0)))
    assert jauh and 'Rawan kejar' in jauh['status'] and jauh['skor'] < dekat['skor']


def test_siap_breakout_dan_bukan_breakout():
    siap = screener.breakout(screener.fitur(pola_breakout(close=1014.0, vol=1.1e6, siap=True)))
    assert siap and siap['status'] == 'Siap breakout' and siap['skor'] <= 75
    biasa = screener.breakout(screener.fitur(akum_pola(True)))
    assert biasa is None or biasa['status'] in ('Siap breakout',) or biasa['status'].startswith('Breakout')


def test_rencana_validasi():
    assert screener.rencana(100, 105, 95, 120)['rr'] == 1.5          # (120-105)/(105-95): masuk di batas atas zona
    assert screener.rencana(100, 105, 105, 120) is None        # SL tidak di bawah zona
    assert screener.rencana(100, 105, 95, 104) is None         # TP di bawah zona
    assert screener.rencana(None, 105, 95, 120) is None
    assert screener.rencana(105, 100, 95, 120)['beli_dari'] == 100   # urutan zona dibalik otomatis


def test_peta_sektor_tanpa_duplikat_dan_lengkap():
    import sektor
    semua = [k for teks in sektor._PETA.values() for k in teks.split()]
    dobel = {k for k in semua if semua.count(k) > 1}
    assert not dobel, dobel
    assert all(len(k) == 4 and k.isalpha() and k.isupper() for k in semua)
    assert sektor.sektor_statik('BBCA') == 'Keuangan' and sektor.sektor_statik('TLKM') == 'Komunikasi'
    assert sektor.sektor_statik('XXXX') == 'Lainnya'
    assert set(sektor.SEKTOR_YAHOO.values()) == set(sektor._PETA)


def test_akumulasi_butuh_dua_sinyal_inti():
    """CMF tinggi saja (tutup dekat high) tanpa volume naik > turun dan tanpa OBV tidak boleh lolos ambang."""
    n = 70
    c = 1000 + 5 * (np.arange(n) % 2)                   # naik-turun bergantian: volume naik = volume turun, OBV nol
    prev = np.concatenate([[c[0]], c[:-1]])
    f = screener.fitur(frame(prev, c + 1, c - 9, c, np.full(n, 1e6)))
    assert f['cmf20'] >= 0.08 and f['updown'] < 1.2 and f['obv_norm'] < 0.05
    assert screener.akumulasi(f)['skor'] <= 45


def test_breakout_tanpa_volume_bukan_breakout():
    assert screener.breakout(screener.fitur(pola_breakout(vol=1.1e6))) is None
    assert screener.breakout(screener.fitur(pola_breakout(vol=3.5e6)))['status'] == 'Breakout hari ini'


def test_rr_rendah_dipenalti():
    bagus = screener._hasil({}, 80, ['x'], {'rr': 1.5})
    buruk = screener._hasil({}, 80, ['x'], {'rr': 0.5})
    assert bagus['skor'] == 80 and buruk['skor'] == 65
    assert any('Risk-reward rendah' in a for a in buruk['alasan']) and not any('rendah' in a for a in bagus['alasan'])
    assert screener._hasil({}, 80, [], None)['skor'] == 80                # tanpa rencana: tidak dipenalti


def test_rencana_akumulasi_risikonya_dibatasi():
    f = screener.fitur(akum_pola(True))
    f2 = dict(f, low20=f['harga'] * 0.80)               # dasar base sangat jauh di bawah harga
    p = screener.akumulasi(f2)['plan']
    assert p and (p['beli_sampai'] - p['sl']) <= 3.0 * f['atr'] and p['rr'] >= 1.0, p
