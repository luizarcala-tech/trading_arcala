"""Regras contra o swap no Blue Dragon 1.11 (19/12/2026, item 3 do plano de melhoria; dono pediu "análise do 3").
O swap do Testador (compra -US$74,8/lote/noite, venda +US$26,4, triplo quarta->quinta) leva ~50R em 2017-26
(compras -72R); sem swap o motor dá +172% x +85%. Variantes (motor tools/motor_bd11.py, 2011-2026, risco 1%):
  cobre 1/2     : zero a zero cobre o swap acumulado (1 = na hora do zero a zero, 2 = contínuo)
  tempo N       : fecha na virada do dia a compra com N dias que ainda não chegou no zero a zero (ou todas: 'todas')
  quarta        : fecha antes do swap triplo quem ainda corre risco (só compras ou os dois lados)
  virada compras: fecha na virada do dia toda compra que ainda corre risco
Também com swap 'proporcional' ao preço (o Testador usa valor fixo, que pesa demais em 2011-21 com ouro barato).
Resultado (swap do Testador; 2011-18 | 2019-26 | 2017-21 | 2022-26 | 2017-26):
  1.11 atual            +55 | +67 | +24 | +49 | +85 (queda 16%)
  compra sem zero a zero há N dias corridos fecha: N=6 +89|+82|+36|+57|+113; 8 +89|+76|+30|+54|+101; 10 +70|+71|+29|+50|+93
    (N de 6 a 11 melhora as 4 metades, nos dois modelos de swap; 5 piora 2019-26; >=12 quase não age). Virou a 1.12, REPROVADA no MT5 em 19/12/2026 (agiu 6 vezes em 10 anos, -1,8R; 3 dias pior) e apagada a pedido do dono.
  InpDiasMax que já existe (fecha qualquer posição): pior (N=10 +75%, queda 22%).
  cobre swap: pior. Quarta (compras em risco): +102% mas 2022-26 +44 e queda 22%. Virada compras: 2022-26 +20. Reprovados.
  Sem swap (teto): +172%, queda 11%.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from motor_bd11 import rodar, periodo, dados_completo
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
PER = {'2011-18': ('2011-05-01', '2019-01-01'), '2019-26': ('2019-01-01', '2027-01-01'),
       '2017-21': ('2017-01-01', '2022-01-01'), '2022-26': ('2022-01-01', '2027-01-01'), '2017-26': ('2017-01-01', '2027-01-01')}
VAR = {
    '1.11 atual': {},
    'cobre swap 1': dict(cobre=1), 'cobre swap 2': dict(cobre=2),
    'tempo 5d compras em risco': dict(lado_regra=1, dias_max=5, tempo_so_risco=1),
    'tempo 10d compras em risco': dict(lado_regra=1, dias_max=10, tempo_so_risco=1),
    'tempo 15d compras em risco': dict(lado_regra=1, dias_max=15, tempo_so_risco=1),
    'tempo 10d compras todas': dict(lado_regra=1, dias_max=10),
    'tempo 20d compras todas': dict(lado_regra=1, dias_max=20),
    'quarta compras em risco': dict(lado_regra=1, quarta=1),
    'quarta 2 lados em risco': dict(quarta=1),
    'virada compras em risco': dict(lado_regra=1, virada=1),
    'sem swap (teto)': dict(swap='nenhum'),
}
def main():
    D = dados_completo(20); rows = []
    for swap in ('testador', 'proporcional'):
        for nome, kw in VAR.items():
            if swap == 'proporcional' and nome == 'sem swap (teto)': continue
            v = {**V111, 'swap': swap, **kw}; df = rodar(D, **v)
            r = {'swap': swap, 'variante': nome, 'n 17-26': int((df.t_in >= '2017').sum()), 'swapR 17-26': round(df[df.t_in >= '2017'].Rsw.sum(), 1)}
            for p, (a, b) in PER.items():
                x = periodo(df, a, b); r[p] = f"{x['ret']*100:+.0f}% dd{x['dd']*100:.0f} pf{x['pf']:.2f}"
            rows.append(r); print(r, flush=True)
    pd.set_option('display.width', 400); pd.set_option('display.max_colwidth', 40)
    print(pd.DataFrame(rows).to_string())
if __name__ == '__main__':
    main()
