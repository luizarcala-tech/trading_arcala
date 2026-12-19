"""Blue Dragon 1.11 na prata (XAGUSD), 19/12/2026, ideia do dono: mais operações pondo a mesma lógica H4 em outro ativo.
Dados: ticks Dukascopy de github.com/FX-Data/FX-Data-XAGUSD-DS (2011-2018), convertidos para M5 por
tools/pesquisa_blueeagle.py converter (pasta data/historico_fx_m5, fora do git), hora do servidor = Nova York + 7 h.
Motor tools/motor_bd11.py com as regras da 1.11; swap 'proporcional' (mesma fração do valor do contrato que o ouro no
Testador); spread em fração do preço (spr = 4000 x spread/preço). Dukascopy prata ~0,17% do preço (ouro no motor ~0,006%).
2019-2026 precisa do export H4/M5 do MT5 do dono.
Resultado preliminar 2011-2018 (65 ops/ano): sem custo +0,14R em 2011-14 mas -0,03R em 2015-18 (+21% no total, PF 1,10);
spread 0,06% -6% (PF 0,99); spread Dukascopy -21%. Ouro no mesmo motor +98% (PF 1,31). Correlação mensal ouro x prata 0,46.
Fraco: a vantagem não se repete em 2015-18 nem antes do custo. Falta conferir 2019-2026 com dados do MT5.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import pesquisa_blueeagle as be
from motor_bd11 import rodar, periodo, preparar, dados_completo
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5, swap='proporcional')
PER = {'2011-14': ('2011-01-01', '2015-01-01'), '2015-18': ('2015-01-01', '2019-01-01'), '2011-18': ('2011-01-01', '2019-01-01')}
def linha(nome, df):
    r = {'caso': nome, 'ops/ano': round(len(df[df.t_in < '2019-01-01']) / 8)}
    for p, (a, b) in PER.items():
        x = periodo(df, a, b)
        r[p + ' R/op'] = round(x['er'], 3); r[p + ' ret%'] = round(x['ret'] * 100); r[p + ' dd%'] = round(x['dd'] * 100); r[p + ' pf'] = round(x['pf'], 2)
    return r
def main():
    m = be.carregar('XAGUSD')[['open', 'high', 'low', 'close']] * 100
    D = preparar(m, 20, 14, '4h')
    rows = []; res = {}
    for nome, spr in (('prata sem custo', 0.0), ('prata spread 0,06%', 2.4), ('prata spread Dukascopy 0,17%', 6.8)):
        df = rodar(D, **V111, spr=spr); rows.append(linha(nome, df)); res[nome] = df
    G = dados_completo(20); g = rodar(G, **V111); rows.append(linha('ouro 1.11 (referência)', g))
    pd.set_option('display.width', 300); print(pd.DataFrame(rows).to_string())
    # correlação mensal ouro x prata (R somado por mês) e carteira (cada um com 1%)
    p = res['prata spread 0,06%']
    mp = p.groupby(p.t_in.dt.to_period('M')).R.sum(); mg = g[g.t_in < '2019-01-01'].groupby(g.t_in.dt.to_period('M')).R.sum()
    j = pd.concat([mg, mp], axis=1, keys=['ouro', 'prata']).fillna(0); j = j[j.index >= pd.Period('2011-05', 'M')]
    print('correlação mensal ouro x prata (R):', round(j.corr().iloc[0, 1], 2))
    print(pd.DataFrame({'ouro': g.groupby(g.t_in.dt.year).R.sum().round(1), 'prata': p.groupby(p.t_in.dt.year).R.sum().round(1)}).loc[2011:2018])
if __name__ == '__main__':
    main()
