"""Filtro de volume no Blue Dragon 1.11 (19/12/2026, pergunta do dono: "analisar o volume para confirmar a entrada").
Ouro à vista/CFD não tem volume real centralizado: o MT5 mostra volume de ticks (quantas vezes o preço mudou na vela).
Usa o <TICKVOL> das velas H4 exportadas do MT5 do dono (desde fev/2016). Filtro: só entra se o volume de ticks da vela do
rompimento for >= X vezes a média das 20 velas anteriores (X = 1,0 / 1,2 / 1,5) ou, ao contrário, abaixo da média.
Motor tools/motor_bd11.py, swap do Testador, risco 1%, metades 2016-20 e 2021-26.
Resultado: REPROVADO. Sem filtro 2016-26 +109% (PF 1,24); volume >= média +81%; >= 1,2x +74%; >= 1,5x +46%; < média +48%.
~87% dos rompimentos já têm volume acima da média (o filtro quase só corta operações boas). 1,5x melhora o R/op em
2016-20 (+0,18 x +0,14) e piora em 2021-26 (+0,07 x +0,11): troca de sinal entre as metades.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from motor_bd11 import rodar, periodo, dados_completo, H4_CORRETORA, h4_corretora
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
PER = {'2016-20': ('2016-03-01', '2021-01-01'), '2021-26': ('2021-01-01', '2027-01-01'), '2016-26': ('2016-03-01', '2027-01-01')}
def main():
    v = pd.read_csv(H4_CORRETORA, sep='\t'); v.columns = [c.strip('<>').lower() for c in v.columns]
    v.index = pd.to_datetime(v.date + ' ' + v.time, format='%Y.%m.%d %H:%M:%S')
    v = v.loc[h4_corretora().index, 'tickvol'].astype(float)
    rel = (v / v.rolling(20).mean().shift(1)).shift(1)    # da vela do sinal, visto na abertura da seguinte
    D = dados_completo(20); idx = D['idx'].floor('4h'); rv = rel.reindex(idx).values
    rows = []
    for nome, f in (('sem filtro', None), ('volume >= média', lambda x: x >= 1.0), ('volume >= 1,2x média', lambda x: x >= 1.2),
                    ('volume >= 1,5x média', lambda x: x >= 1.5), ('volume < média', lambda x: x < 1.0)):
        d = dict(D); s = D['sig'].copy()
        if f is not None: s[~f(np.nan_to_num(rv, nan=1.0))] = 0
        d['sig'] = s; df = rodar(d, **V111)
        r = {'filtro': nome}
        for p, (a, b) in PER.items():
            x = periodo(df, a, b)
            r[p + ' n'] = x['n']; r[p + ' R/op'] = round(x['er'], 3); r[p + ' ret%'] = round(x['ret'] * 100); r[p + ' dd%'] = round(x['dd'] * 100); r[p + ' pf'] = round(x['pf'], 2)
        rows.append(r)
    pd.set_option('display.width', 300); print(pd.DataFrame(rows).to_string())
if __name__ == '__main__':
    main()
