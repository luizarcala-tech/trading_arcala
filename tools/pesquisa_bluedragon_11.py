"""Pesquisa da 1.1 do Blue Dragon (17/12/2026) com o motor_bd11 (hora do servidor com horário de verão, swap do Testador).
Calibração: em 2026 as operações simuladas batem 46 de 46 com o MT5 do dono (mesmas entradas, saídas e R a 0,001R);
em 2017-2018 batem 49 de 70 (diferença de feed Dukascopy x Pepperstone; nas iguais, R a 0,012R).
Escolha em 2011-2014, conferência em 2015-2018 e 2026. Swap: 'proporcional' (swap de hoje escalado pelo preço,
o mais perto da vida real daqui para frente), 'testador' (o que o Testador do MT5 vai mostrar) e 'nenhum'.
Uso: python3 tools/pesquisa_bluedragon_11.py
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, motor_bd11 as m

def partes(df):
    a = df[df.t_in < '2015-01-01']; b = df[(df.t_in >= '2015-01-01')]
    return a, b

def linha(D, lbl, swap='proporcional', **kw):
    h = m.rodar(D['hist'], swap=swap, **kw); z = m.rodar(D['2026'], swap=swap, **kw)
    a, b = partes(h)
    ma, mb, mz, mh = m.metricas(a), m.metricas(b), m.metricas(z), m.metricas(h)
    print(f"{lbl:44s} 11-14 {ma['er']:+.3f}R n{ma['n']:3d} | 15-18 {mb['er']:+.3f}R n{mb['n']:3d} | 2011-18 soma {mh['soma']:+6.1f}R ret {mh['ret']*100:+5.0f}% queda {mh['dd']*100:3.0f}% PF {mh['pf']:.2f} | 2026 {mz['er']:+.3f}R ret {mz['ret']*100:+4.0f}% queda {mz['dd']*100:3.0f}%")
    return h, z

if __name__ == '__main__':
    D = m.dados()
    for sw in ('proporcional', 'testador', 'nenhum'):
        print(f'===== swap {sw}')
        linha(D, '1.0 base', swap=sw)
        linha(D, 'zero a zero cobre swap (na hora)', swap=sw, cobre=1)
        linha(D, 'zero a zero cobre swap (contínuo)', swap=sw, cobre=2)
        for mp in (2, 3, 4): linha(D, f'piramidar até {mp} posições', swap=sw, maxpos=mp)
        linha(D, 'piramidar 3 + oposto livre', swap=sw, maxpos=3, oposto=1)
        for dm in (5, 10, 15): linha(D, f'saída por tempo {dm} dias', swap=sw, dias_max=dm)
        linha(D, 'fecha na virada quem corre risco', swap=sw, virada=1)
