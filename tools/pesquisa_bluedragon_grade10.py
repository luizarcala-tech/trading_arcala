"""Triagem (17/12/2026) no lugar da otimização do MT5: grade de canal, stop, alvo e zero a zero do Blue Dragon 1.0 (regras da 0.10).
Simulação M5 (M1 Dukascopy 2011-2018 em 4 fusos + swap modelado, como pesquisa_bluedragon_virada.py), sinal H4.
Divide em duas metades: 2011-2014 e 2015-2018 (R médio por operação, média dos 4 fusos). Também mostra 2026 (só conferência).
Uso: python3 tools/pesquisa_bluedragon_grade10.py
"""
import os, sys, itertools; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pesquisa_bluedragon_011 as b
import pesquisa_bluedragon_virada as v
import pesquisa_bluedragon_m15 as t

def meio(D, nome, k, rr, be):
    d=D[nome]; c=0.17/3700*np.mean(d['C'])
    o=v.sim(d['O'],d['H'],d['L'],d['C'],d['nova'],d['sig'],d['atr'],d['hc'],d['dia'],k,rr,be,c,0,1,-0.0435,0.0132,0.01)
    if len(o)==0: return (0,0,0,0,0)
    ano=d['idx'][o[:,0].astype(int)].year; R=o[:,1]
    a=ano<=2014 if nome!='2026' else np.ones(len(R),bool); bb=~a if nome!='2026' else np.zeros(len(R),bool)
    return (R[a].mean() if a.any() else 0, a.sum(), R[bb].mean() if bb.any() else 0, bb.sum(), R.mean())

if __name__=='__main__':
    canais=(10,20,30,40,60); ks=(1.5,2.0,2.5,3.0); rrs=(2.0,3.0,4.0,5.0); bes=(0.0,1.0,1.5,2.0)
    res=[]
    for N in canais:
        D=t.dados('4h',N)
        for k,rr,be in itertools.product(ks,rrs,bes):
            m=np.array([meio(D,f'hist{h}',k,rr,be) for h in (0,1,2,3)])
            z=meio(D,'2026',k,rr,be)
            res.append((N,k,rr,be,m[:,0].mean(),m[:,2].mean(),m[:,1].mean()+m[:,3].mean(),z[4]))
    res.sort(key=lambda x:-min(x[4],x[5]))
    print('canal stop alvo zero | R 2011-14  R 2015-18  ops/fuso | 2026')
    def pr(x): print(f"{x[0]:3d} {x[1]:4.1f} {x[2]:3.0f} {x[3]:4.1f} | {x[4]:+.3f}R  {x[5]:+.3f}R  {x[6]:5.0f} | {x[7]:+.3f}R")
    print('--- base (20, 2, 3, 1)'); pr([r for r in res if r[:4]==(20,2.0,3.0,1.0)][0])
    print('--- 15 melhores pelo pior das duas metades'); [pr(x) for x in res[:15]]
    ambos=[r for r in res if r[4]>0 and r[5]>0]
    print(f'--- combinações positivas nas duas metades: {len(ambos)} de {len(res)}')
    for nome,idx in (('canal',0),('stop',1),('alvo',2),('zero a zero',3)):
        vals=sorted(set(r[idx] for r in res)); print(nome,' '.join(f"{x}: {np.mean([min(r[4],r[5]) for r in res if r[idx]==x]):+.3f}" for x in vals))
