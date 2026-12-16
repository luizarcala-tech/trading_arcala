"""Pesquisa do Blue Dragon 0.12: as regras da 0.11 (e da 0.10) em cada tempo gráfico.

Na 0.12 o sinal segue o tempo do gráfico, como o RedDragon. Este script mede o que acontece
em M5, M15, M30, H1, H2, H4 e D1, com o mesmo simulador de tools/pesquisa_bluedragon_011.py
(velas M5, pior caso dentro da vela). Histórico Dukascopy 2011-2018 deslocado +2 h (perto do
fuso do servidor) e 2026 de data/mercado.json. Custo US$0,17 a US$3.700 (e o dobro).
Resultado com risco de 1% por operação, composto. Não inclui swap.

Uso: python3 tools/pesquisa_bluedragon_012.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pesquisa_bluedragon_011 import *   # noqa: F401,F403  (sim, preparar, carregar_hist, carregar_2026)


def medir(d, mult=1.0, **kw):
    p = dict(k=2.0, rr=3.0, be=1.0, trail=0.0, meta=0.0, part_r=0.0, part_f=0.5, filtro_ema=0, risco=0.01); p.update(kw)
    c = 0.17 / 3700 * np.mean(d['C']) * mult
    o = sim(d['O'], d['H'], d['L'], d['C'], d['nova'], d['sig'], d['atr'], d['hc'], d['ema'], d['dia'], p['k'], p['rr'], p['be'],
            p['trail'], c, p['meta'], p['part_r'], p['part_f'], p['filtro_ema'], p['risco'])
    R = o[:, 1]; B = np.r_[1.0, o[:, 2]]; dd = (1 - B / np.maximum.accumulate(B)).max()
    return f"n{len(R):5d} {R.mean() if len(R) else 0:+.2f}R {(B[-1]-1)*100:+6.0f}% queda{dd*100:4.0f}%"


if __name__ == '__main__':
    H = carregar_hist(range(2011, 2019)); Z = carregar_2026()
    for tf in ('5min', '15min', '30min', '1h', '2h', '4h', '1D'):
        dh = preparar(H, tf=tf, desloc_h=2); dz = preparar(Z, tf=tf)
        for nome, kw in (('0.11', dict(filtro_ema=1, trail=4.0)), ('0.10', {})):
            print(f"{tf:6s} {nome} | 2011-18 {medir(dh, **kw)} | 2026 {medir(dz, **kw)} | custo x2 2011-18 {medir(dh, mult=2, **kw)}")
