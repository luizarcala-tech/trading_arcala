"""Pesquisa (16/12/2026, pedido do dono): Blue Dragon com sinal no M15 (muitas operações por dia), com e sem fechar na virada do dia.

Mesmo motor da pesquisa_bluedragon_virada.py, mas o canal (20 velas), o ATR(14) e o sinal vêm de velas M15 (execução em M5).
Custo por operação US$0,17 a US$3.700 (x1) e o dobro (x2); swap em R por noite como na pesquisa da virada.
Uso: python3 tools/pesquisa_bluedragon_m15.py
"""
import os, sys, pickle; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pesquisa_bluedragon_011 as b
import pesquisa_bluedragon_virada as v
from pesquisa_grade import carregar_hist, carregar_2026

ARQ='/tmp/bd_m15.pkl'
def dados(tf='15min', canal=20):
    arq=ARQ.replace('.pkl',f'_{tf}_{canal}.pkl')
    if os.path.exists(arq): return pickle.load(open(arq,'rb'))
    H=carregar_hist(range(2011,2019)); Z=carregar_2026()
    D={f'hist{h}':b.preparar(H,tf=tf,N=canal,desloc_h=h) for h in (0,1,2,3)}; D['2026']=b.preparar(Z,tf=tf,N=canal)
    pickle.dump(D,open(arq,'wb')); return D

def roda(D, nome, mult=1.0, swap=True, **kw):
    p=dict(k=2.0,rr=3.0,be=1.0,modo=0,reentra=1,risco=0.01); p.update(kw)
    d=D[nome]; c=0.17/3700*np.mean(d['C'])*mult
    swc,sws=(-0.0435,0.0132) if swap else (0.0,0.0)
    o=v.sim(d['O'],d['H'],d['L'],d['C'],d['nova'],d['sig'],d['atr'],d['hc'],d['dia'],p['k'],p['rr'],p['be'],c,p['modo'],p['reentra'],swc,sws,p['risco'])
    R=o[:,1]; B=np.r_[1.0,o[:,2]]; dd=(1-B/np.maximum.accumulate(B)).max()
    dias=len(np.unique(d['dia']))*5/7
    return dict(n=len(R),er=R.mean() if len(R) else 0,ret=B[-1]-1,dd=dd,por_dia=len(R)/dias,hold=o[:,4].mean()*5/60 if len(R) else 0)

def linha(D,lbl,**kw):
    rs=[roda(D,f'hist{h}',**kw) for h in (0,1,2,3)]; z=roda(D,'2026',**kw)
    print(f"{lbl:46s} {np.mean([r['er'] for r in rs]):+.3f}R n{np.mean([r['n'] for r in rs]):5.0f} ({np.mean([r['por_dia'] for r in rs]):.2f}/dia, {np.mean([r['hold'] for r in rs]):4.1f}h) "
          f"ret {np.mean([r['ret'] for r in rs])*100:+5.0f}% queda {max(r['dd'] for r in rs)*100:3.0f}% (fusos {' '.join(f'{r['ret']*100:+.0f}' for r in rs)}) | 2026 {z['er']:+.3f}R {z['ret']*100:+.0f}% queda {z['dd']*100:.0f}%")

if __name__=='__main__':
    for tf in ('4h','15min'):
        D=dados(tf); print(f'--- sinal em {tf} (canal 20) ---')
        for mult in (1.0,2.0):
            for modo,lbl in ((0,'segura a noite'),(1,'fecha tudo na virada'),(2,'fecha na virada só quem corre risco')):
                linha(D,f'custo x{mult:.0f}, {lbl}',mult=mult,modo=modo)
    D=dados('15min',60); print('--- M15 canal 60 ---')
    for modo,lbl in ((0,'segura a noite'),(1,'fecha tudo na virada')): linha(D,f'custo x1, {lbl}',modo=modo)
    D=dados('15min'); print('--- M15 stop/alvo ---')
    for k,rr in ((3.0,3.0),(2.0,2.0),(3.0,2.0)): linha(D,f'custo x1 stop {k} ATR alvo {rr}x segura',k=k,rr=rr)
