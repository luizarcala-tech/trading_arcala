#!/usr/bin/env python3
"""Base do Blue Dragon: seguir tendência x reversão no ouro, em velas diárias.
Dados: M1 Dukascopy 2011-2018 (data/historico_m1) e M5 de 2026 (data/mercado.json). Posição com ~1% de volatilidade diária,
custo US$0,17 a US$3.700 por troca. Rode da raiz do repo: python3 tools/pesquisa_tendencia.py"""
import sys; sys.path.insert(0,'tools')
from pesquisa_grade import *
def diario(df):
    d=df.resample('1D').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna()
    return d[d.index.dayofweek<5]
H=diario(carregar_hist(range(2011,2019))); Z=diario(carregar_2026())
def avaliar(d, sinal, custo=0.17/3700):
    r=d.close.pct_change().fillna(0).values
    vol=pd.Series(r).rolling(20).std().bfill().values
    pos=np.r_[0,sinal[:-1]]                 # posição decidida no fechamento de ontem
    w=pos*(0.01/np.maximum(vol,1e-4))       # alvo de ~1% de volatilidade diária
    w=np.clip(w,-3,3)
    pnl=w*r - np.abs(np.diff(np.r_[0,w]))*custo
    return pnl
def stats(p):
    p=np.asarray(p); 
    if len(p)<20 or p.std()==0: return 'sem operações'
    sh=p.mean()/p.std()*np.sqrt(252); eq=np.cumprod(1+p); dd=(1-eq/np.maximum.accumulate(eq)).max()
    return f'ret {eq[-1]-1:+.0%} sharpe {sh:+.2f} dd {dd:.0%}'
def periodos(d,pnl):
    s=pd.Series(pnl,index=d.index)
    return s
estr={}
for L in (20,60,120):
    estr[f'Momento {L}d']=lambda d,L=L: np.sign(d.close.pct_change(L).fillna(0).values)
for N in (20,55):
    def don(d,N=N):
        hi=d.high.rolling(N).max().shift(1); lo=d.low.rolling(N).min().shift(1); x=N//2
        hx=d.high.rolling(x).max().shift(1); lx=d.low.rolling(x).min().shift(1)
        pos=np.zeros(len(d)); p=0
        for i in range(len(d)):
            c=d.close.iloc[i]
            if p<=0 and c>hi.iloc[i]: p=1
            elif p>=0 and c<lo.iloc[i]: p=-1
            elif p==1 and c<lx.iloc[i]: p=0
            elif p==-1 and c>hx.iloc[i]: p=0
            pos[i]=p
        return pos
    estr[f'Donchian {N}']=don
estr['Médias 50/200']=lambda d: np.sign((d.close.ewm(span=50).mean()-d.close.ewm(span=200).mean()).values)
estr['Comprar e segurar']=lambda d: np.ones(len(d))
estr['Reversão 5d (contra)']=lambda d: -np.sign(d.close.pct_change(5).fillna(0).values)
for nome,f in estr.items():
    sh=periodos(H,avaliar(H,f(H))); sz=periodos(Z,avaliar(Z,f(Z)))
    print(f'{nome:22s} | 2011-14 {stats(sh[:"2014"])} | 2015-18 {stats(sh["2015":])} | 2026 {stats(sz)}')
