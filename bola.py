"""Bola 3D peta kekuatan saham: saham bullish di tengah, bearish makin ke tepi."""
import json

import streamlit as st
import streamlit.components.v1 as components

from tema import angka

WARNA_BOLA = {'BULLISH': '#00FF9C', 'NETRAL': '#F5B342', 'BEARISH': '#FF4D4F'}

BOLA = """
<canvas id="c" style="width:100%;height:340px;display:block;cursor:crosshair"></canvas>
<script>
const D = __DATA__;
const WARNA = __WARNA__;
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
let W = 0, H = 0; const DPR = window.devicePixelRatio || 1;
function fit(){ W = cv.clientWidth; H = cv.clientHeight; cv.width = W*DPR; cv.height = H*DPR; ctx.setTransform(DPR,0,0,DPR,0,0); }
fit(); addEventListener('resize', () => { fit(); if (reduce) frame(0); });
const N = 800, P = [], GA = Math.PI*(3-Math.sqrt(5));
for (let i = 0; i < N; i++){ const y = 1-2*(i+.5)/N, r = Math.sqrt(1-y*y), th = GA*i; P.push([Math.cos(th)*r, y, Math.sin(th)*r, Math.random()*6.28]); }
// radius saham: skor +100 = pusat, 0 = tengah-tengah, -100 = tepi bola
const DS = D.slice().sort((a,b) => a.k < b.k ? -1 : 1);   // arah titik diacak dari skor agar tersebar merata
const ORD = D.slice().sort((a,b) => b.s-a.s);
const TAMPIL = new Set((D.length <= 40 ? D : ORD.slice(0,8).concat(ORD.slice(-8))).map(x => x.k));
const BASE = D.length > 300 ? 1.8 : D.length > 120 ? 2.6 : D.length > 40 ? 3.4 : 4.4;
const NODE = DS.map((d,i) => { const y = 1-2*(i+.5)/DS.length, r = Math.sqrt(1-y*y), th = GA*i*1.9;
  const rad = 0.09 + (1-(d.s+100)/200)*0.96; return {d, p:[Math.cos(th)*r*rad, y*rad, Math.sin(th)*r*rad]}; });
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
let ang = 0, hov = null, mx = -1, my = -1;
function rot(p, ay, ax){ const x = p[0]*Math.cos(ay)+p[2]*Math.sin(ay), z = -p[0]*Math.sin(ay)+p[2]*Math.cos(ay), y = p[1];
  return [x, y*Math.cos(ax)-z*Math.sin(ax), y*Math.sin(ax)+z*Math.cos(ax)]; }
function proj(q, R){ const s = 3.2/(3.2+q[2]*0.9); return [W/2+q[0]*R*s, H/2+q[1]*R*s, s]; }
function ring(rad, ay, ax, R){ ctx.beginPath(); for (let i = 0; i <= 72; i++){ const a = i/72*6.2832, s = proj(rot([Math.cos(a)*rad,0,Math.sin(a)*rad],ay,ax),R);
  i ? ctx.lineTo(s[0],s[1]) : ctx.moveTo(s[0],s[1]); } ctx.stroke(); }
function frame(t){
  ctx.clearRect(0,0,W,H); const R = Math.min(W,H)*0.38, ay = reduce ? 0.6 : ang, ax = 0.4;
  const g = ctx.createRadialGradient(W/2,H/2,0,W/2,H/2,R*1.3); g.addColorStop(0,'rgba(0,255,156,0.16)'); g.addColorStop(0.45,'rgba(0,255,156,0.04)'); g.addColorStop(1,'rgba(0,0,0,0)');
  ctx.fillStyle = g; ctx.fillRect(0,0,W,H);
  ctx.lineWidth = 0.6; ctx.strokeStyle = 'rgba(34,211,238,0.16)'; ring(0.36,ay,ax,R); ring(0.70,ay,ax,R); ring(1.0,ay,ax,R);
  for (const p of P){ const q = rot(p,ay,ax), s = proj(q,R), d = (q[2]+1)/2, tw = 0.6+0.4*Math.sin(t/700+p[3]);
    ctx.fillStyle = 'rgba(120,255,214,'+(0.08+0.4*d*tw).toFixed(3)+')'; const z = 1.1*s[2]+0.3; ctx.fillRect(s[0],s[1],z,z); }
  const c0 = proj([0,0,0],R), pc = 1+0.25*Math.sin(t/400);
  ctx.shadowColor = '#00FF9C'; ctx.shadowBlur = 22; ctx.fillStyle = 'rgba(0,255,156,0.9)'; ctx.beginPath(); ctx.arc(c0[0],c0[1],5*pc,0,6.283); ctx.fill(); ctx.shadowBlur = 0;
  const pts = NODE.map(n => ({n, q: rot(n.p,ay,ax)})).map(o => ({...o, s: proj(o.q,R)}));
  ctx.lineWidth = 0.7;
  for (const o of pts){ const col = WARNA[o.n.d.l]; ctx.strokeStyle = col; ctx.globalAlpha = 0.08+0.1*(o.q[2]+1)/2;
    ctx.beginPath(); ctx.moveTo(c0[0],c0[1]); ctx.lineTo(o.s[0],o.s[1]); ctx.stroke(); }
  ctx.globalAlpha = 1;
  pts.sort((a,b) => a.q[2]-b.q[2]);
  hov = null; let best = D.length > 120 ? 10 : 16;
  for (const o of pts){ const dd = Math.hypot(o.s[0]-mx, o.s[1]-my); if (dd < best){ best = dd; hov = o; } }
  const taken = [];
  for (const o of pts){
    const d = o.n.d, col = WARNA[d.l], front = o.q[2] > -0.2, strong = (d.s >= 60 && D.length <= 120) ? 1+0.3*Math.sin(t/260+o.n.p[1]*5) : 1;
    const size = (hov === o ? 6.5 : BASE)*o.s[2]*strong;
    ctx.globalAlpha = front ? 1 : 0.4; ctx.shadowColor = col; ctx.shadowBlur = D.length > 300 ? 0 : (d.l === 'BULLISH' ? 14 : 7); ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(o.s[0],o.s[1],size,0,6.283); ctx.fill(); ctx.shadowBlur = 0;
    if ((front && TAMPIL.has(d.k)) || hov === o){
      const lx = o.s[0]+(o.s[0] > W/2 ? 9 : -9), ly = o.s[1]+3;
      if (hov === o || !taken.some(t => Math.abs(t[0]-lx) < 50 && Math.abs(t[1]-ly) < 11)){
        taken.push([lx, ly]); ctx.font = '600 10px ui-monospace,Menlo,monospace'; ctx.textAlign = o.s[0] > W/2 ? 'left' : 'right';
        ctx.fillText(d.k+' '+(d.s>0?'+':'')+d.s, lx, ly); } }
    ctx.globalAlpha = 1; }
  if (hov){ const d = hov.n.d, x = 8, y = H-62;
    const l1 = d.k+'  '+d.l+'  skor '+(d.s>0?'+':'')+d.s, l2 = 'Rp'+d.h+'  '+(d.u>0?'+':'')+d.u+'%'+(d.n != null ? '  ·  Rp'+d.n+' M/hari' : ''), l3 = d.a;
    ctx.font = '700 11px ui-monospace,Menlo,monospace'; let w = ctx.measureText(l1).width;
    ctx.font = '10px ui-monospace,Menlo,monospace'; w = Math.min(W-16, Math.max(w, ctx.measureText(l2).width, ctx.measureText(l3).width)+16);
    ctx.fillStyle = 'rgba(8,20,24,0.92)'; ctx.fillRect(x,y,w,54); ctx.strokeStyle = WARNA[d.l]; ctx.lineWidth = 1; ctx.strokeRect(x,y,w,54);
    ctx.textAlign = 'left'; ctx.font = '700 11px ui-monospace,Menlo,monospace'; ctx.fillStyle = WARNA[d.l]; ctx.fillText(l1, x+8, y+16);
    ctx.font = '10px ui-monospace,Menlo,monospace'; ctx.fillStyle = '#C9D1D9'; ctx.fillText(l2, x+8, y+30);
    ctx.fillStyle = '#8B93A1'; ctx.fillText(l3, x+8, y+44); }
  if (!reduce){ ang += 0.003; requestAnimationFrame(frame); }
}
function pos(e){ const r = cv.getBoundingClientRect(), t = e.touches ? e.touches[0] : e; mx = t.clientX-r.left; my = t.clientY-r.top; if (reduce) frame(0); }
cv.addEventListener('mousemove', pos); cv.addEventListener('touchstart', pos, {passive:true});
cv.addEventListener('mouseleave', () => { mx = my = -1; if (reduce) frame(0); });
requestAnimationFrame(frame);
</script>
"""


def skor_dari_fitur(fitur):
    """Ubah fitur pasar menjadi daftar titik bola, terurut dari paling bullish."""
    titik = []
    for k, f in fitur.items():
        if f.get('skor') is None:
            continue
        titik.append({'k': k, 's': f['skor'], 'l': f['label'], 'h': angka(f['harga']), 'hn': f['harga'], 'u': round(f['ubah_pct'] or 0, 2),
                      'n': f.get('nilai'), 'a': f.get('alasan_skor', '')})
    return sorted(titik, key=lambda x: -x['s'])


def bola_saham(skor):
    if not skor:
        st.caption('Skor belum bisa dihitung (data belum dimuat).')
        return
    isi = BOLA.replace('__DATA__', json.dumps(skor).replace('</', '<\\/')).replace('__WARNA__', json.dumps(WARNA_BOLA))
    if hasattr(st, 'iframe'):            # components.v1.html akan dihapus dari Streamlit
        st.iframe(isi, height=345)
    else:
        components.html(isi, height=345)
    n = {k: sum(1 for x in skor if x['l'] == k) for k in WARNA_BOLA}
    st.markdown('<div class="tm-lg">' + ''.join(f'<span><i style="background:{w}"></i>{k} {n[k]}</span>' for k, w in WARNA_BOLA.items())
                + '<span>tengah = paling bullish · makin ke tepi = makin bearish</span></div>', unsafe_allow_html=True)
    atas = ', '.join(f'<b class="up">{x["k"]} {x["s"]:+d}</b>' for x in skor[:3])
    bawah = ', '.join(f'<b class="dn">{x["k"]} {x["s"]:+d}</b>' for x in reversed(skor[-3:]) if x['s'] < 0)
    st.markdown(f'<div class="tm-lg" style="margin-top:.3rem"><span>TERKUAT: {atas}</span>'
                + (f'<span>TERLEMAH: {bawah}</span>' if bawah else '') + '</div>', unsafe_allow_html=True)
