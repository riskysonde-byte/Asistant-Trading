"""Pendeteksi saham: akumulasi, BSJP (beli sore jual pagi), dan breakout. Murni (tanpa Streamlit).

Semuanya dihitung dari data harian OHLCV, jadi ini ESTIMASI dari pola harga dan volume,
bukan data broker summary. Hasilnya daftar kandidat untuk dicek lebih lanjut, bukan sinyal pasti.
"""
import math

import numpy as np
import pandas as pd

from kantor import atr as _atr
from kantor import bulat_bawah

MIN_BAR = 60
SKOR_KUAT = 70
SKOR_MIN = 50


def _clip(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def _n(x, nd=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


# ---------- Fitur dari satu DataFrame harian ----------
def fitur(df):
    """Ringkasan angka dari data harian (kolom Open/High/Low/Close/Volume). None jika data kurang dari 60 bar."""
    if df is None or any(k not in df.columns for k in ('Open', 'High', 'Low', 'Close', 'Volume')):
        return None
    d = df.dropna(subset=['Close'])
    d = d[(d['Close'] > 0) & (d['High'] >= d['Low'])]
    if len(d) < MIN_BAR:
        return None
    o, h, l, c, v = (d[k].astype(float).reset_index(drop=True) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
    n = len(c)
    i = n - 1
    ma20, ma50 = c.rolling(20).mean(), c.rolling(50).mean()
    delta = c.diff()
    naik, turun = delta.clip(lower=0).rolling(14).mean(), (-delta.clip(upper=0)).rolling(14).mean()
    rsi = 100 - 100 / (1 + naik / turun.replace(0, np.nan))
    rsi = rsi.fillna(100.0).where(naik.notna())
    macd = c.ewm(span=12).mean() - c.ewm(span=26).mean()
    sinyal = macd.ewm(span=9).mean()
    rng = (h - l).replace(0, np.nan)
    clv = (((c - l) - (h - c)) / rng).fillna(0.0)
    pos = ((c - l) / rng).fillna(0.5)
    atr14 = _atr(pd.DataFrame({'High': h, 'Low': l, 'Close': c})).iloc[i]

    def rata_vol(akhir, panjang=20):
        s = v.iloc[max(0, akhir - panjang):akhir]
        return float(s.mean()) if len(s) else 0.0

    def volx_at(idx):
        m = rata_vol(idx)
        return float(v.iloc[idx] / m) if m > 0 else 0.0

    def brk_at(idx):
        return idx >= 21 and c.iloc[idx] > h.iloc[idx - 20:idx].max()

    hari_brk = next((k for k in (0, 1, 2) if brk_at(i - k) and not brk_at(i - k - 1)), None)
    idx_brk = i - hari_brk if hari_brk is not None else None
    level_brk = float(h.iloc[idx_brk - 20:idx_brk].max()) if idx_brk is not None else None
    base_brk = ((h.iloc[idx_brk - 20:idx_brk].max() - l.iloc[idx_brk - 20:idx_brk].min()) / h.iloc[idx_brk - 20:idx_brk].max()
                if idx_brk is not None else None)

    v20 = float(v.iloc[-20:].sum())
    up = v.iloc[-20:][(delta.iloc[-20:] > 0).values].sum()
    dn = v.iloc[-20:][(delta.iloc[-20:] < 0).values].sum()
    updown = float(up / dn) if dn > 0 else (5.0 if up > 0 else 1.0)
    obv = (np.sign(delta.fillna(0)) * v).cumsum()
    lebar = float(h.iloc[i] - l.iloc[i])
    close = float(c.iloc[i])
    return {
        'tanggal': f'{d.index[-1]:%Y-%m-%d}' if hasattr(d.index[-1], 'strftime') else '',
        'harga': close, 'open': float(o.iloc[i]), 'high': float(h.iloc[i]), 'low': float(l.iloc[i]), 'prev_close': float(c.iloc[i - 1]),
        'prev_high': float(h.iloc[i - 1]),
        'chg': _n(close / c.iloc[i - 1] - 1), 'gap': _n(o.iloc[i] / c.iloc[i - 1] - 1),
        'ret5': _n(close / c.iloc[i - 5] - 1), 'ret20': _n(close / c.iloc[i - 20] - 1),
        'ma20': _n(ma20.iloc[i], 2), 'ma50': _n(ma50.iloc[i], 2), 'rsi14': _n(rsi.iloc[i], 1),
        'macd': _n(macd.iloc[i]), 'macd_sinyal': _n(sinyal.iloc[i]), 'ubah_pct': _n((close / c.iloc[i - 1] - 1) * 100, 2),
        'atr': _n(atr14, 2), 'atr_pct': _n(atr14 / close),
        'volx': _n(volx_at(i), 2), 'volx3': _n(float(v.iloc[-3:].mean()) / rata_vol(n - 3) if rata_vol(n - 3) > 0 else 0, 2),
        'nilai': _n(float((c * v).iloc[-20:].mean()) / 1e9, 2), 'nilai_hari': _n(close * float(v.iloc[i]) / 1e9, 2),
        'pos': _n(pos.iloc[i], 3), 'sumbu_atas': _n((h.iloc[i] - max(o.iloc[i], close)) / lebar, 3) if lebar > 0 else 0.0,
        'cmf20': _n((clv.iloc[-20:] * v.iloc[-20:]).sum() / v20, 3) if v20 > 0 else 0.0,
        'obv_norm': _n((obv.iloc[i] - obv.iloc[i - 20]) / v20, 3) if v20 > 0 else 0.0,
        'updown': _n(updown, 2),
        'range20': _n((h.iloc[-20:].max() - l.iloc[-20:].min()) / close),
        'high20': _n(h.iloc[-21:-1].max(), 2), 'high55': _n(h.iloc[-56:-1].max(), 2), 'low20': _n(l.iloc[-20:].min(), 2),
        'hari_brk': hari_brk, 'level_brk': _n(level_brk, 2),
        'volx_brk': _n(volx_at(idx_brk), 2) if idx_brk is not None else None,
        'pos_brk': _n(pos.iloc[idx_brk], 3) if idx_brk is not None else None, 'base_brk': _n(base_brk),
        'base': _n((h.iloc[-21:-1].max() - l.iloc[-21:-1].min()) / h.iloc[-21:-1].max()),
    }


# ---------- Rencana (zona beli, TP, SL) ----------
def rencana(beli_dari, beli_sampai, sl, tp):
    """Bulatkan ke fraksi harga IDX dan pastikan urutannya masuk akal. None jika tidak valid."""
    try:
        dari, sampai, sl_, tp_ = (bulat_bawah(float(x)) for x in (beli_dari, beli_sampai, sl, tp))
    except (TypeError, ValueError):
        return None
    if dari > sampai:
        dari, sampai = sampai, dari
    if not (0 < sl_ < dari and tp_ > sampai):
        return None
    return {'beli_dari': dari, 'beli_sampai': sampai, 'sl': sl_, 'tp': tp_, 'rr': round((tp_ - sampai) / (sampai - sl_), 2)}


RR_RENDAH = 1.0


def _hasil(f, skor, alasan, plan, status=None):
    if plan and plan['rr'] < RR_RENDAH:          # potensi untung lebih kecil dari risiko: jangan tampil seolah menarik
        skor -= 15
        alasan = alasan + [f'Risk-reward rendah ({plan["rr"]:.2f})'.replace('.', ',')]
    skor = int(round(_clip(skor, 0, 100)))
    return {'skor': skor, 'label': 'Kuat' if skor >= SKOR_KUAT else 'Sedang' if skor >= SKOR_MIN else 'Lemah',
            'status': status, 'alasan': alasan, 'plan': plan}


# ---------- 1. Akumulasi ----------
def akumulasi(f):
    """Skor 0-100: uang masuk pelan-pelan. Bobot: CMF 30, volume naik vs turun 25, OBV 20, base sempit 15, tren 10."""
    s, alasan = 0.0, []
    cmf, ud, ob, rg = f['cmf20'], f['updown'], f['obv_norm'], f['range20']
    s += 30 * _clip(cmf / 0.25)
    if cmf >= 0.10:
        alasan.append(f'CMF {cmf:+.2f} (uang masuk)'.replace('.', ','))
    s += 25 * _clip((ud - 1) / 0.8)
    if ud >= 1.2:
        alasan.append(f'Volume saat naik {ud:.1f}x volume saat turun'.replace('.', ','))
    s += 20 * _clip(ob / 0.25)
    tersembunyi = ob > 0.05 and abs(f['ret20']) <= 0.06
    if tersembunyi:
        alasan.append('OBV naik tapi harga masih mendatar (akumulasi tersembunyi)')
    elif ob > 0.10:
        alasan.append('OBV naik')
    s += 15 * _clip((0.20 - rg) / 0.12)
    if rg <= 0.12:
        alasan.append(f'Range 20 hari sempit ({rg * 100:.0f}%)')
    if f['harga'] > f['ma50']:
        s += 5
        alasan.append('Di atas MA50')
    if f['harga'] > f['ma20']:
        s += 5
    if f['ret20'] < -0.08:
        s -= 15
        alasan.append('Harga turun lebih dari 8% dalam 20 hari (hati-hati distribusi)')
    if f['chg'] > 0.08:
        s -= 10
        alasan.append('Sudah melonjak hari ini, bukan akumulasi senyap')
    inti = (cmf >= 0.08) + (ud >= 1.2) + (ob >= 0.05)
    if inti < 2:           # akumulasi sungguhan butuh sedikitnya dua dari tiga sinyal uang masuk; satu saja bisa kebetulan
        s = min(s, 45)
    close, atr = f['harga'], f['atr'] or f['harga'] * 0.02
    dari = max(f['low20'], close - 1.0 * atr, close * 0.97)            # beli di dekat harga sekarang atau koreksi ringan
    # SL di bawah dukungan base, tapi risikonya dibatasi (maks 1,5 ATR di bawah zona) supaya risk-reward tetap masuk akal
    plan = rencana(dari, close, max(min(dari - 1.2 * atr, f['low20'] - 0.3 * atr), dari - 1.5 * atr), max(f['high20'], close + 3 * atr))
    return _hasil(f, s, alasan, plan, 'Tersembunyi' if tersembunyi else 'Sudah naik' if f['ret20'] > 0.06 else 'Mendatar')


# ---------- 2. BSJP ----------
def bsjp(f, min_nilai=5.0):
    """Beli Sore Jual Pagi. Saring keras dulu (likuid, naik 1-15%, tutup dekat high, volume naik, di atas MA20),
    lalu beri skor: posisi penutupan 25, volume 25, momentum 20, tembus high 20, tren 10. RSI 50-88: BSJP memang mencari momentum."""
    if (f['nilai'] or 0) < min_nilai:
        return None
    chg = f['chg'] * 100
    if not 1.0 <= chg <= 15.0 or f['pos'] < 0.65 or f['volx'] < 1.2 or f['harga'] <= f['ma20'] or not 50 <= f['rsi14'] <= 88:
        return None
    if f['sumbu_atas'] > 0.35:
        return None
    s, alasan = 0.0, []
    s += 25 * _clip((f['pos'] - 0.65) / 0.35)
    alasan.append(f'Tutup di {f["pos"] * 100:.0f}% dari range hari ini')
    s += 25 * _clip((f['volx'] - 1.2) / 1.8)
    alasan.append(f'Volume {f["volx"]:.1f}x rata-rata 20 hari'.replace('.', ','))
    mom = 20 * _clip((chg - 1) / 6)
    s += mom * (0.6 if chg > 12 else 1.0)
    alasan.append(f'Naik {chg:.1f}% hari ini'.replace('.', ',') + (' (tinggi, risiko gorengan)' if chg > 12 else ''))
    if f['harga'] > f['prev_high']:
        s += 10
        alasan.append('Tutup di atas high kemarin')
    if f['harga'] > f['high20']:
        s += 10
        alasan.append('Tembus high 20 hari')
    if f['ma20'] > f['ma50']:
        s += 10
        alasan.append('MA20 di atas MA50')
    close, atr_pct = f['harga'], f['atr_pct'] or 0.02
    plan = rencana(close * 0.995, close, max(f['low'], close * (1 - max(0.02, 0.8 * atr_pct))),
                   close * (1 + min(0.06, max(0.025, 0.8 * atr_pct))))
    return _hasil(f, s, alasan, plan, 'Layak BSJP' if s >= SKOR_KUAT else 'Pantau')


# ---------- 3. Breakout ----------
def breakout(f):
    """Tembus high 20 hari dengan volume (breakout), atau tepat di bawahnya dengan base rapat (siap breakout)."""
    close, atr = f['harga'], f['atr'] or f['harga'] * 0.02
    k, level = f['hari_brk'], f['level_brk']
    alasan = []
    if k is not None and close >= level * 0.985:
        if f['volx_brk'] < 1.3:        # tembus tanpa volume = rawan palsu, bukan breakout
            return None
        status = 'Breakout hari ini' if k == 0 else f'Breakout {k} hari lalu'
        s = 30 * _clip((f['volx_brk'] - 1) / 1.5) + 15 * _clip((f['pos_brk'] - 0.5) / 0.5) + 20 * _clip((0.20 - f['base_brk']) / 0.12)
        alasan.append(f'Tembus high 20 hari di {level:,.0f}'.replace(',', '.'))
        alasan.append(f'Volume saat tembus {f["volx_brk"]:.1f}x rata-rata'.replace('.', ','))
        if f['base_brk'] <= 0.15:
            alasan.append(f'Keluar dari konsolidasi sempit ({f["base_brk"] * 100:.0f}%)')
        if close > f['ma50']:
            s += 7
        if f['ma20'] > f['ma50']:
            s += 8
            alasan.append('MA20 di atas MA50')
        if close > f['high55']:
            s += 10
            alasan.append('Juga tembus high 55 hari')
        if 55 <= f['rsi14'] <= 75:
            s += 10
        elif f['rsi14'] > 80:
            s -= 5
            alasan.append('RSI sangat tinggi')
        if close / level - 1 > 0.08:
            s -= 20
            status += ' · Rawan kejar'
            alasan.append(f'Sudah {(close / level - 1) * 100:.0f}% di atas titik breakout')
    else:
        jarak = (f['high20'] - close) / f['high20']
        if not (0 <= jarak <= 0.02 and f['base'] <= 0.15 and f['volx3'] >= 0.9):
            return None
        status, level = 'Siap breakout', f['high20']
        s = 30 * _clip((0.20 - f['base']) / 0.12) + 20 * _clip(f['volx3'] - 0.9) + 20 * _clip(1 - jarak / 0.02)
        s += (10 if close > f['ma50'] else 0) + (10 if f['ma20'] > f['ma50'] else 0)
        s = min(s, 75)
        alasan.append(f'Tinggal {jarak * 100:.1f}% lagi ke high 20 hari'.replace('.', ','))
        alasan.append(f'Base 20 hari rapat ({f["base"] * 100:.0f}%)')
    entry_atas = level + 0.5 * atr
    plan = rencana(level, entry_atas, level - 1.2 * atr, entry_atas + 3 * atr)
    return _hasil(f, s, alasan, plan, status)


SCREENS = {'akumulasi': akumulasi, 'bsjp': bsjp, 'breakout': breakout}
