#!/usr/bin/env python3
"""Pesquisa do robô de ouro (OuroFaixa.mq5) com os dados de data/mercado.json.

Testa 4 famílias de regras com SL e TP fixos, escolhe pelo período jan-jul
(dentro da amostra) e mede em ago-dez (fora da amostra). Resultados em R
(múltiplos do risco por operação), já com custo de US$0,30 por operação.
Uso: python3 tools/pesquisa_ouro.py [data/mercado.json]
"""
import sys, os
CAMINHO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'data', 'mercado.json')
import json, numpy as np, datetime
d=json.load(open(CAMINHO))
t=[l.split(',')[0] for l in d['csv'].split('\n')[1:] if l]
O,H,L,C=(np.array(d['ohlc'][k]) for k in 'OHLC')
n=len(C)
dt=[datetime.datetime.fromisoformat(s) for s in t]
hour=np.array([x.hour for x in dt]); minute=np.array([x.minute for x in dt])
dayk=np.array([x.toordinal() for x in dt]); wd=np.array([x.weekday() for x in dt])
month=np.array([x.month for x in dt])
COST=0.30
def ema(x,p):
    a=2/(p+1); o=np.empty_like(x); o[0]=x[0]
    for i in range(1,len(x)): o[i]=o[i-1]+a*(x[i]-o[i-1])
    return o
def atr(p,H=H,L=L,C=C):
    pc=np.r_[C[0],C[:-1]]; tr=np.maximum(H-L,np.maximum(abs(H-pc),abs(L-pc)))
    return ema(tr,2*p-1)  # wilder approx
def resample(k):
    # k M5 bars per bar, aligned on hour boundaries by timestamp grouping
    key=[(x.toordinal(), (x.hour*60+x.minute)//(5*k)) for x in dt]
    idx=[];last=None
    for i,kk in enumerate(key):
        if kk!=last: idx.append([]); last=kk
        idx[-1].append(i)
    Oh=np.array([O[g[0]] for g in idx]);Hh=np.array([H[g].max() for g in idx]);Lh=np.array([L[g].min() for g in idx]);Ch=np.array([C[g[-1]] for g in idx])
    end=np.array([g[-1] for g in idx]); 
    # map each m5 bar to index of last COMPLETED htf bar
    m=np.empty(n,int); j=-1
    for gi,g in enumerate(idx):
        for i in g: m[i]=gi-1
    return Oh,Hh,Lh,Ch,m
def simulate(sigs, maxbars=288, eod=True):
    """sigs: list of (i, side, sl, tp) entry at O[i+1]. returns arrays of R and exit idx; one position at a time"""
    R=[];E=[];busy=-1
    for i,s,sl,tp in sigs:
        if i<=busy or i+1>=n or sl<=0: continue
        e=O[i+1]+s*COST/2; stop=e-s*sl; tgt=e+s*tp; r=None
        for j in range(i+1,min(n,i+1+maxbars)):
            if (s==1 and L[j]<=stop) or (s==-1 and H[j]>=stop): r=-sl; break
            if (s==1 and H[j]>=tgt) or (s==-1 and L[j]<=tgt): r=tp; break
            if eod and j+1<n and dayk[j+1]!=dayk[j]: r=s*(C[j]-e)-0*COST; break
        else:
            r=s*(C[j]-e)
        r-=COST/2
        R.append(r/sl); E.append((i,j)); busy=j
    return np.array(R),E
def stats(R,E,split_idx):
    out={}
    for name,mask in (('IS',[e[0]<split_idx for e in E]),('OOS',[e[0]>=split_idx for e in E])):
        r=R[np.array(mask,bool)] if len(R) else np.array([])
        if len(r)==0: out[name]=(0,0,0,0);continue
        eq=np.cumsum(r); dd=(np.maximum.accumulate(np.r_[0,eq])[1:]-eq).max()
        pf=r[r>0].sum()/max(1e-9,-r[r<0].sum())
        out[name]=(len(r),round(r.mean(),3),round(pf,2),round(dd,1))
    return out
split=next(i for i in range(n) if month[i]>=8)

import itertools
A14=atr(14)
Oh,Hh,Lh,Ch,mH=resample(12)   # H1
Ah=atr(14,Hh,Lh,Ch)
def htf(x,m): return np.where(m>=0, x[np.maximum(m,0)], np.nan)
res=[]
# F1: Donchian breakout on H1 (signal checked on H1 close = last m5 of hour), trend filter EMA(p) H1
def f1(look,emap,ksl,rr):
    e=ema(Ch,emap); sigs=[]
    hi=np.array([Hh[max(0,j-look):j].max() if j>=look else np.nan for j in range(len(Ch))])
    lo=np.array([Lh[max(0,j-look):j].min() if j>=look else np.nan for j in range(len(Ch))])
    # last m5 bar of each H1
    last=np.where(np.r_[mH[1:]!=mH[:-1],True])[0]
    for i in last:
        j=mH[i]+1
        if j<look+1 or j>=len(Ch): continue
        sl=ksl*Ah[j]
        if Ch[j]>hi[j] and Ch[j]>e[j]: sigs.append((i,1,sl,rr*sl))
        elif Ch[j]<lo[j] and Ch[j]<e[j]: sigs.append((i,-1,sl,rr*sl))
    return sigs
# F2: session opening range breakout: range of hours [h0,h1) broker time, trade break until h2, one per day
E200=htf(ema(Ch,200),mH)
DAYS=[np.where(dayk==dk)[0] for dk in np.unique(dayk)]
def f2(h0,h1,h2,ksl,rr,trend):
    sigs=[]; eh=E200
    for idx in DAYS:
        rng=idx[(hour[idx]>=h0)&(hour[idx]<h1)]
        if len(rng)<6: continue
        hi=H[rng].max(); lo=L[rng].min(); w=hi-lo
        after=idx[(hour[idx]>=h1)&(hour[idx]<h2)]
        for i in after:
            tr=np.sign(C[i]-eh[i]) if trend else 0
            if C[i]>hi and tr>=0: sigs.append((i,1,ksl*w,rr*ksl*w)); break
            if C[i]<lo and tr<=0: sigs.append((i,-1,ksl*w,rr*ksl*w)); break
    return sigs
# F3: trend pullback: H1 EMA50>EMA200 trend; M5 RSI(14) crosses back above 30 (long) / below 70
def rsi(x,p=14):
    dlt=np.diff(x,prepend=x[0]); up=np.maximum(dlt,0); dn=np.maximum(-dlt,0)
    au=ema(up,2*p-1); ad=ema(dn,2*p-1); return 100-100/(1+au/np.maximum(ad,1e-9))
R5=rsi(C)
def f3(lv,ksl,rr):
    f=htf(ema(Ch,50),mH); s_=htf(ema(Ch,200),mH); sigs=[]
    for i in range(300,n-1):
        if f[i]>s_[i] and R5[i-1]<lv and R5[i]>=lv: sigs.append((i,1,ksl*A14[i],rr*ksl*A14[i]))
        elif f[i]<s_[i] and R5[i-1]>100-lv and R5[i]<=100-lv: sigs.append((i,-1,ksl*A14[i],rr*ksl*A14[i]))
    return sigs
# F4: mean reversion (Bollinger 20,k) fade against when H1 ADX-free: just price outside band, no trend filter
from numpy.lib.stride_tricks import sliding_window_view as sw
SD20=np.r_[np.full(19,np.nan),sw(C,20).std(axis=1)]
def f4(k,ksl,rr):
    m=np.convolve(C,np.ones(20)/20,'full')[:n]; sd=SD20
    sigs=[]
    for i in range(30,n-1):
        if C[i-1]<m[i-1]-k*sd[i-1] and C[i]>m[i]-k*sd[i]: sigs.append((i,1,ksl*A14[i],rr*ksl*A14[i]))
        elif C[i-1]>m[i-1]+k*sd[i-1] and C[i]<m[i]+k*sd[i]: sigs.append((i,-1,ksl*A14[i],rr*ksl*A14[i]))
    return sigs
def run(name,fn,grid,**kw):
    for p in itertools.product(*grid):
        R,E=simulate(fn(*p),**kw); s=stats(R,E,split)
        res.append((name,p,s))
run('F1 Donchian H1',f1,[(12,24,48),(50,200),(1.5,2.5),(1.5,2,3)],maxbars=288*3,eod=False)
run('F2 Rompimento de faixa',f2,[(1,3),(9,10),(18,22),(0.5,1.0),(1,1.5,2),(0,1)])
run('F3 Pullback tendencia',f3,[(25,30,35),(1.5,2.5),(1.5,2)])
run('F4 Reversao Bollinger',f4,[(2,2.5),(1.5,2.5),(1,1.5)])
for name in sorted(set(r[0] for r in res)):
    rs=[r for r in res if r[0]==name]
    ispos=sum(1 for r in rs if r[2]['IS'][1]>0)
    best=max(rs,key=lambda r:r[2]['IS'][1]*np.sqrt(max(1,r[2]['IS'][0])))
    print(name,'combos',len(rs),'IS positivos',ispos,'| OOS positivos',sum(1 for r in rs if r[2]['OOS'][1]>0))
    print('   melhor IS',best[1],best[2])

print('\n--- Regra escolhida: faixa 1h-9h, entrada ate 18h, stop 0,5 da faixa, alvo 2R ---')
P=(1,9,18,0.5,2,0)
def go(cost=0.30,shift=0,P=P):
    global COST; COST=cost
    h0,h1,h2,k,rr,tr=P
    sg=f2(h0+shift,h1+shift,h2+shift,k,rr,tr)
    R,E=simulate(sg); return R,E,sg
R,E,sg=go()
print('base',stats(R,E,split))
w=np.array([s[2]/0.5 for s in sg]); print('largura faixa $ p10/50/90',np.percentile(w,[10,50,90]).round(1))
for c in (0.5,0.8,1.2): r,e,_=go(c); print('custo',c,stats(r,e,split))
for sh in (-2,-1,1,2): r,e,_=go(shift=sh); print('desloca hora',sh,stats(r,e,split))
R,E,sg=go()
side=np.array([sg_[1] for sg_ in sg][:len(R)])
# map side properly
sd={s[0]:s[1] for s in sg}; side=np.array([sd[e[0]] for e in E])
for s in (1,-1):
    m=side==s; print('lado',s,len(R[m]),R[m].mean().round(3))
mo=np.array([month[e[0]] for e in E])
for m in range(1,13):
    k=mo==m
    if k.any(): print('mes',m,k.sum(),'soma R',R[k].sum().round(1))
print('acerto',(R>0).mean().round(2),'total R',R.sum().round(1))
# fraction exits by EOD
