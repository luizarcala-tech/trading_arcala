"""Confirmação do rompimento no Blue Dragon 1.11 (19/12/2026, ideia do dono): depois da vela que rompe o canal,
esperar 1 ou 2 velas H4 confirmarem antes de entrar.
Modos de confirmação (k = 1 ou 2 velas depois do rompimento na vela t, nível rompido L = máxima/mínima do canal):
  nivel  : as k velas seguintes fecham além de L (o preço não voltou para dentro do canal)
  favor  : cada uma das k velas seguintes fecha a favor (acima do fechamento anterior na compra)
Entrada na abertura da vela depois da última confirmação; ATR e fechamento de referência dessa última vela.
Motor tools/motor_bd11.py, 2011-2026, swap do Testador, risco 1%, regras da 1.11.
Resultado: REPROVADO. Sem espera 2011-18 +55% / 2019-26 +67% (2017-26 +85%, queda 16%, PF 1,22).
1 vela no nível +12% / +3% (queda 47% em 2017-26); 2 velas no nível +19% / -2%; 1 vela a favor +2% / +32%; 2 a favor +2% / 0%.
Só 2022-26 com 1 vela a favor melhora (PF 1,38); todas pioram 2011-18 e 2017-21. Esperar entra mais caro e perde o começo do movimento.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from motor_bd11 import rodar, periodo, ohlc, M5_COMPLETO, h4_corretora, dados_completo
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
PER = {'2011-18': ('2011-05-01', '2019-01-01'), '2019-26': ('2019-01-01', '2027-01-01'),
       '2017-21': ('2017-01-01', '2022-01-01'), '2022-26': ('2022-01-01', '2027-01-01'),
       '2017-26': ('2017-01-01', '2027-01-01')}

def sinais(h, N, k, modo):
    hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1)
    c = h.close.values; base = np.where(c > hi, 1, np.where(c < lo, -1, 0))
    if k == 0: return base
    L = np.where(base == 1, hi, np.where(base == -1, lo, np.nan))
    out = np.zeros(len(c), dtype=np.int64)
    for t in np.nonzero(base)[0]:
        s = base[t]
        if t + k >= len(c): continue
        ok = True
        for j in range(1, k + 1):
            ref = L[t] if modo == 'nivel' else c[t + j - 1]
            if (c[t + j] - ref) * s <= 0: ok = False; break
        if ok: out[t + k] = s
    return out

def main():
    D = dados_completo(20)
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True)
    h = ohlc(m, '4h'); h4 = h4_corretora()
    h = pd.concat([h[h.index < h4.index[0]], h4[['open', 'high', 'low', 'close']]])
    idx = D['idx'].floor('4h')
    rows = []; anos = {}
    for k, modo in [(0, '-'), (1, 'nivel'), (2, 'nivel'), (1, 'favor'), (2, 'favor')]:
        s = pd.Series(sinais(h, 20, k, modo), index=h.index).shift(1)   # visto na abertura da vela seguinte
        d = dict(D); d['sig'] = np.nan_to_num(s.reindex(idx).values).astype(np.int64)
        df = rodar(d, **V111)
        r = {'espera': k, 'modo': modo}
        for nome, (a, b) in PER.items():
            p = periodo(df, a, b)
            r[nome + ' ret%'] = round(p['ret'] * 100); r[nome + ' dd%'] = round(p['dd'] * 100); r[nome + ' pf'] = round(p['pf'], 2)
            if nome in ('2011-18', '2019-26'): r[nome + ' n'] = p['n']; r[nome + ' R'] = round(p['er'], 3)
        rows.append(r)
        anos[f'{k}{modo}'] = {y: round(periodo(df, f'{y}-01-01', f'{y+1}-01-01')['ret'] * 100) for y in range(2011, 2027)}
    pd.set_option('display.width', 300)
    print(pd.DataFrame(rows).to_string())
    print(pd.DataFrame(anos).to_string())

if __name__ == '__main__':
    main()
