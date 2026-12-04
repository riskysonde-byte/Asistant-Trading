"""Konfigurasi bersama."""

# Watchlist awal. Bisa diubah dari tab Saham.
EMITEN = {
    'BBCA': 'Bank Central Asia',
    'BBRI': 'Bank Rakyat Indonesia',
    'BMRI': 'Bank Mandiri',
    'TLKM': 'Telkom Indonesia',
    'ASII': 'Astra International',
    'ADRO': 'Alamtri Resources Indonesia',
    'ERAA': 'Erajaya Swasembada',
    'INET': 'Sinergi Inti Andalan Prima',
}


def rupiah(n):
    return f'{n:,.0f}'.replace(',', '.')
