"""Robustez da 1.1 do Blue Dragon (17/12/2026), motor_bd11 (regras da 1.0 = 0.10 quando maxpos=1).
Pergunta: piramidar (somar posição nova no mesmo sentido quando todas as abertas já estão no zero a zero)
continua melhor se o fuso das velas H4 mudar 1 hora, ano a ano, e combinado com as outras ideias?
Uso: python3 tools/pesquisa_bluedragon_11b.py
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, motor_bd11 as m

CEN = [
    ('1.0 base', dict()),
    ('piramidar 2', dict(maxpos=2)),
    ('piramidar 3', dict(maxpos=3)),
    ('piramidar 2 + cobre swap', dict(maxpos=2, cobre=2)),
    ('piramidar 3 + cobre swap', dict(maxpos=3, cobre=2)),
    ('piramidar 2 + junta stops', dict(maxpos=2, junta=1)),
    ('piramidar 3 + junta stops', dict(maxpos=3, junta=1)),
    ('piramidar 3 + oposto', dict(maxpos=3, oposto=1)),
    ('piramidar 3 + cobre + oposto', dict(maxpos=3, cobre=2, oposto=1)),
]

def resumo(h, z):
    a = h[h.t_in < '2015-01-01']; b = h[h.t_in >= '2015-01-01']
    ma, mb, mh, mz = m.metricas(a), m.metricas(b), m.metricas(h), m.metricas(z)
    return dict(r1114=ma['er'], r1518=mb['er'], n=mh['n'], soma=mh['soma'], ret=mh['ret'], dd=mh['dd'], pf=mh['pf'],
                r26=mz['er'], ret26=mz['ret'], dd26=mz['dd'])

if __name__ == '__main__':
    linhas = []
    for desloc in (0, -1, 1):
        D = m.dados(desloc=desloc)
        for sw in ('proporcional', 'testador'):
            for nome, kw in CEN:
                h = m.rodar(D['hist'], swap=sw, **kw); z = m.rodar(D['2026'], swap=sw, **kw)
                r = resumo(h, z); r.update(fuso=desloc, swap=sw, cen=nome); linhas.append(r)
                print(f"fuso{desloc:+d} {sw[:5]} {nome:30s} 11-14 {r['r1114']:+.3f} 15-18 {r['r1518']:+.3f} n{r['n']:4d} "
                      f"ret {r['ret']*100:+5.0f}% queda {r['dd']*100:3.0f}% PF {r['pf']:.2f} | 2026 {r['r26']:+.3f} {r['ret26']*100:+4.0f}% q{r['dd26']*100:3.0f}%", flush=True)
    T = pd.DataFrame(linhas)
    T.to_csv('/tmp/bd11b_robustez.csv', index=False)
    # ano a ano no fuso 0
    D = m.dados()
    print('\nAno a ano (fuso 0, swap proporcional / testador), retorno % com 1% por operação')
    for sw in ('proporcional', 'testador'):
        res = {}
        for nome, kw in CEN[:3] + [CEN[3]]:
            h = m.rodar(D['hist'], swap=sw, **kw)
            h['ano'] = h.t_out.dt.year
            res[nome] = h.groupby('ano').apply(lambda g: (g.R * 1).sum())
        print(sw); print(pd.DataFrame(res).round(1).to_string())
    # contribuição das camadas
    h = m.rodar(D['hist'], swap='proporcional', maxpos=3)
    h = h.sort_values('ib').reset_index(drop=True)
    abertas = []; camada = []
    for _, r in h.iterrows():
        abertas = [x for x in abertas if x > r.ib]
        camada.append(len(abertas) + 1); abertas.append(r['is'])
    h['camada'] = camada
    print('\nCamada (1 = primeira posição; 2-3 = somadas com as outras no zero a zero), swap proporcional')
    print(h.groupby('camada').agg(n=('R', 'size'), R=('R', 'mean'), soma=('R', 'sum'), alvo=('tipo', lambda t: (t == 1).mean())).round(3).to_string())
