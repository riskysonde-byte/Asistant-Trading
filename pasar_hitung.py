"""Perhitungan pasar murni (tanpa Streamlit): breadth, agregat sektor, heatmap, movers, dan penjalan screener."""
import screener

AMBANG_TETAP = 0.05      # |perubahan| di bawah 0,05% dianggap tetap
TAMPIL_LAYAR = {
    'akumulasi': ('cmf20', 'updown', 'range20'),
    'bsjp': ('pos', 'volx', 'sumbu_atas'),
    'breakout': ('volx_brk', 'base_brk', 'hari_brk'),
}


def _ubah(f):
    return f.get('ubah_pct') or 0.0


def breadth(fitur):
    """Gambaran lebar pasar dari seluruh saham yang dimuat."""
    n = len(fitur)
    if not n:
        return None
    v = list(fitur.values())
    return {
        'n': n,
        'naik': sum(1 for f in v if _ubah(f) > AMBANG_TETAP),
        'turun': sum(1 for f in v if _ubah(f) < -AMBANG_TETAP),
        'tetap': sum(1 for f in v if abs(_ubah(f)) <= AMBANG_TETAP),
        'atas_ma20_pct': round(sum(1 for f in v if f['harga'] > (f.get('ma20') or 1e18)) / n * 100, 1),
        'atas_ma50_pct': round(sum(1 for f in v if f['harga'] > (f.get('ma50') or 1e18)) / n * 100, 1),
        'bullish': sum(1 for f in v if f.get('label') == 'BULLISH'),
        'netral': sum(1 for f in v if f.get('label') == 'NETRAL'),
        'bearish': sum(1 for f in v if f.get('label') == 'BEARISH'),
        'rata_ubah': round(sum(_ubah(f) for f in v) / n, 2),
    }


def baris_heatmap(fitur, ukuran='cap'):
    """Baris untuk treemap: ukuran 'cap' (kapitalisasi, jatuh ke nilai transaksi bila kosong) atau 'nilai' (nilai transaksi)."""
    baris = []
    for k, f in fitur.items():
        cap = f.get('cap') if ukuran == 'cap' else None
        besar = float(cap) / 1e12 if cap else float(f.get('nilai') or 0)      # triliun Rp atau miliar Rp, jangan dicampur
        baris.append({'kode': k, 'sektor': f.get('sektor') or 'Lainnya', 'ubah': _ubah(f), 'besar': besar,
                      'nama': f.get('nama') or k, 'cap': bool(cap)})
    if ukuran == 'cap' and baris and not all(b['cap'] for b in baris):
        # Campuran: sebagian punya kapitalisasi, sebagian tidak. Samakan satuan agar ukuran kotak tidak menyesatkan.
        for b, f in zip(baris, fitur.values()):
            b['besar'] = float(f.get('nilai') or 0)
            b['cap'] = False
    return [b for b in baris if b['besar'] > 0]


def ringkas_sektor(baris):
    """Rata-rata perubahan per sektor (berbobot ukuran), terurut dari yang terkuat."""
    grup = {}
    for b in baris:
        grup.setdefault(b['sektor'], []).append(b)
    hasil = []
    for s, g in grup.items():
        total = sum(b['besar'] for b in g)
        hasil.append({'sektor': s, 'n': len(g), 'besar': total,
                      'rata': round(sum(b['ubah'] * b['besar'] for b in g) / total, 2) if total else 0.0,
                      'naik': sum(1 for b in g if b['ubah'] > AMBANG_TETAP), 'turun': sum(1 for b in g if b['ubah'] < -AMBANG_TETAP)})
    return sorted(hasil, key=lambda x: -x['rata'])


def movers(fitur, n=10):
    def baris(daftar):
        return [{'kode': k, 'nama': f.get('nama') or k, 'harga': f['harga'], 'ubah': _ubah(f), 'nilai': f.get('nilai_hari') or 0.0}
                for k, f in daftar[:n]]
    items = list(fitur.items())
    likuid = [(k, f) for k, f in items if (f.get('nilai') or 0) >= 1.0]          # abaikan saham yang nyaris tidak diperdagangkan
    return {'naik': baris(sorted(likuid, key=lambda kv: -_ubah(kv[1]))),
            'turun': baris(sorted(likuid, key=lambda kv: _ubah(kv[1]))),
            'ramai': baris(sorted(items, key=lambda kv: -(kv[1].get('nilai_hari') or 0)))}


def jalankan_screen(fitur, nama, min_nilai=1.0, min_skor=screener.SKOR_MIN, sektor=None):
    """Jalankan satu screener atas semua saham. Hasil: daftar dict terurut skor tertinggi."""
    fn = screener.SCREENS[nama]
    hasil = []
    for k, f in fitur.items():
        if (f.get('nilai') or 0) < min_nilai or (sektor and f.get('sektor') != sektor):
            continue
        try:
            r = fn(f, min_nilai=min_nilai) if nama == 'bsjp' else fn(f)
        except (KeyError, TypeError, ZeroDivisionError):
            continue
        if not r or r['skor'] < min_skor:
            continue
        baris = {'kode': k, 'nama': f.get('nama') or k, 'sektor': f.get('sektor') or '-', 'harga': f['harga'], 'ubah_pct': _ubah(f),
                 'nilai': f.get('nilai') or 0.0, **r}
        baris.update({m: f.get(m) for m in TAMPIL_LAYAR[nama]})
        if nama == 'breakout':
            baris['jarak'] = round((f['high20'] - f['harga']) / f['high20'] * 100, 2) if f.get('high20') else None
        hasil.append(baris)
    return sorted(hasil, key=lambda x: (-x['skor'], -x['nilai']))


def ringkasan_screener(fitur, n=5):
    """Ringkasan kandidat teratas tiap screener, untuk konteks Tanya AI."""
    return {nama: [{'kode': x['kode'], 'skor': x['skor'], 'status': x['status'], 'alasan': x['alasan'][:2]}
                   for x in jalankan_screen(fitur, nama)[:n]] for nama in screener.SCREENS}
