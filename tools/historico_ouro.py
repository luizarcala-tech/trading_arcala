#!/usr/bin/env python3
"""Teste do OuroFaixa em histórico longo de XAUUSD (ticks Dukascopy).

Fonte dos ticks: repositório público github.com/FX-Data/FX-Data-XAUUSD-DS
(um branch por ano; mai/2011 a jun/2018 disponíveis, preços divididos por 100).
1. Converta cada ano para M5:  python3 tools/historico_ouro.py converter PASTA_DO_CLONE ANO
2. Rode a regra:               python3 tools/historico_ouro.py testar [HORAS_UTC=3]
Os ticks vêm em UTC; o teste soma HORAS_UTC para imitar o horário do servidor.
"""
import sys, glob, os, numpy as np, pandas as pd
M5 = os.path.join(os.path.dirname(__file__), '..', 'data', 'historico_m5')
SLIP = 0.10

def converter(root, year):
    parts = []
    for f in sorted(glob.glob(f'{root}/XAUUSD/{year}/*/*.csv')):
        try:
            df = pd.read_csv(f, header=None, usecols=[0, 1, 2], names=['t', 'bid', 'ask'])
        except Exception:
            continue
        if len(df): parts.append(df)
    df = pd.concat(parts)
    df['t'] = pd.to_datetime(df['t'], format='%Y.%m.%d %H:%M:%S.%f')
    df = df.set_index('t').sort_index()
    p = df['bid'] * 100
    o = p.resample('5min').ohlc().dropna()
    o['spread'] = ((df['ask'] - df['bid']) * 100).resample('5min').mean()
    os.makedirs(M5, exist_ok=True)
    o.to_csv(f'{M5}/{year}.csv')
def regra(df, h0=1,h1=9,h2=18,k=0.5,rr=2.0, fixed_cost=None):
    O,H,L,C=(df[c].values for c in ('open','high','low','close'))
    sp=df['spread'].values if 'spread' in df and fixed_cost is None else np.full(len(df), fixed_cost if fixed_cost is not None else 0.30)
    idx=df.index; hour=idx.hour.values; day=(idx.normalize()).values
    out=[]; n=len(C)
    # group by day
    starts=np.r_[0,np.where(day[1:]!=day[:-1])[0]+1,n]
    for a,b in zip(starts[:-1],starts[1:]):
        hrs=hour[a:b]
        rng=np.arange(a,b)[(hrs>=h0)&(hrs<h1)]
        if len(rng)<6: continue
        hi=H[rng].max(); lo=L[rng].min(); w=hi-lo
        aft=np.arange(a,b)[(hrs>=h1)&(hrs<h2)]
        sig=None
        for i in aft:
            if C[i]>hi: sig=(i,1);break
            if C[i]<lo: sig=(i,-1);break
        if not sig or sig[0]+1>=b: continue
        i,s=sig; cost=sp[i+1]+SLIP
        e=O[i+1]+s*cost/2; sl=k*w; stop=e-s*sl; tgt=e+s*rr*sl; r=None
        for j in range(i+1,b):
            if (s==1 and L[j]<=stop) or (s==-1 and H[j]>=stop): r=-sl;break
            if (s==1 and H[j]>=tgt) or (s==-1 and L[j]<=tgt): r=rr*sl;break
        if r is None: r=s*(C[b-1]-e)
        r-=cost/2
        out.append((idx[i],s,r/sl,sl))
    return pd.DataFrame(out,columns=['t','lado','R','stop'])
def resumo(tr,risk=0.005):
    R=tr['R'].values
    if not len(R): return {}
    eq=np.cumsum(R); dd=(np.maximum.accumulate(np.r_[0,eq])[1:]-eq).max()
    comp=np.prod(1+risk*R)-1
    g=np.cumprod(1+risk*R); ddp=(1-g/np.maximum.accumulate(np.r_[1,g])[1:]).max()
    return dict(ops=len(R),acerto=f"{(R>0).mean():.0%}",somaR=round(R.sum(),1),mediaR=round(R.mean(),3),
                PF=round(R[R>0].sum()/max(1e-9,-R[R<0].sum()),2),ddR=round(dd,1),ret=f"{comp:+.1%}",dd=f"{ddp:.1%}")

if __name__ == '__main__':
    if len(sys.argv) > 3 and sys.argv[1] == 'converter':
        converter(sys.argv[2], sys.argv[3]); sys.exit()
    shift = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    todos = []
    for f in sorted(glob.glob(f'{M5}/*.csv')):
        df = pd.read_csv(f, index_col=0, parse_dates=True)
        df.index = df.index + pd.Timedelta(hours=shift)
        tr = regra(df); todos.append(tr)
        print(os.path.basename(f)[:4], resumo(tr))
    if todos: print('TOTAL', resumo(pd.concat(todos)))
