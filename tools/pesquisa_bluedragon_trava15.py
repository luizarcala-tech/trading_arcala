"""Trava mais cedo / stop móvel em degraus no Blue Dragon 1.11 (19/12/2026, ideia do dono):
"se o preço andar 1,5 ATR a favor, mudar o stop para 1 ATR de lucro, e repetir".
Risco da 1.11 = 2 ATR, então 1,5 ATR = 0,75R e 1 ATR = 0,5R. A trava só age depois do zero a zero, por isso as
variantes com gatilho em 0,75R também põem o zero a zero em 0,75R. escada = a cada X R a mais, a trava sobe X R.
Motor tools/motor_bd11.py, 2011-2026, swap do Testador, risco 1%.
Resultado: REPROVADO. Trava em 1,5 ATR (0,75R) piora tudo: 2017-26 +49% (stop entrada+1 ATR) ou +39% (preço-1 ATR) x +85%;
com degraus +33%. Degraus depois da trava atual: escada 0,75R dá +93% e melhora as 4 metades por pouco, mas os vizinhos
(0,5 / 0,6 / 0,9 / 1,0 / 1,25) dão +68% a +85%: ponto isolado, sem padrão (ruído). Não muda a versão.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from motor_bd11 import rodar, periodo, dados_completo
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
PER = {'2011-18': ('2011-05-01', '2019-01-01'), '2019-26': ('2019-01-01', '2027-01-01'),
       '2017-21': ('2017-01-01', '2022-01-01'), '2022-26': ('2022-01-01', '2027-01-01'),
       '2017-26': ('2017-01-01', '2027-01-01')}
VAR = {
    '1.11 atual (zero 2 ATR, trava 2,5 ATR -> +1 ATR)': {},
    'em 1,5 ATR stop entrada+1 ATR': dict(be=0.75, trava_r=0.75, trava_nv=0.5),
    'em 1,5 ATR stop preço-1 ATR (entrada+0,5 ATR)': dict(be=0.75, trava_r=0.75, trava_nv=0.25),
    'em 1,5 ATR +1 ATR e repete a cada 1,5 ATR': dict(be=0.75, trava_r=0.75, trava_nv=0.5, escada=0.75),
    '1.11 + repete a cada 1,5 ATR': dict(escada=0.75),
    '1.11 + repete a cada 1 ATR': dict(escada=0.5),
}
def main():
    D = dados_completo(20); rows = []; anos = {}
    for nome, kw in VAR.items():
        v = dict(V111); v.update(kw); df = rodar(D, **v)
        r = {'variante': nome}
        for p, (a, b) in PER.items():
            x = periodo(df, a, b)
            r[p + ' ret%'] = round(x['ret'] * 100); r[p + ' dd%'] = round(x['dd'] * 100); r[p + ' pf'] = round(x['pf'], 2)
        r['alvos'] = int((df.tipo == 1).sum()); r['n'] = len(df)
        rows.append(r)
        anos[nome[:22]] = {y: round(periodo(df, f'{y}-01-01', f'{y+1}-01-01')['ret'] * 100) for y in range(2011, 2027)}
    pd.set_option('display.width', 300); pd.set_option('display.max_colwidth', 50)
    print(pd.DataFrame(rows).to_string()); print(pd.DataFrame(anos).to_string())
if __name__ == '__main__':
    main()
