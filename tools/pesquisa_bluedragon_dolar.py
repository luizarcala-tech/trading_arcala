"""Filtro do dólar (EUR/USD) no Blue Dragon 1.11 (18/12/2026, pedido do dono: olhar DXY ou ativo correlacionado).
Dados: EUR/USD Dukascopy 2011 a meados de 2022 (git clone -b EURUSD-ANO github.com/FX-Data/FX-Data-EURUSD-DS, ticks -> H1 em /tmp/eur).
Correlação diária ouro x EUR/USD 0,12 a 0,56 (média ~0,35). Filtros "dólar a favor" (EUR sobe N velas para compra), "EUR rompeu junto",
"EUR acima da média 50": melhoram 2011-18 (menos queda) e PERDEM em 2019-22 (-3% a -17% contra +8% sem filtro). Veredito: não entra.
"""
import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, glob
from motor_bd11 import rodar, periodo, dados_completo, ohlc, M5_COMPLETO, h4_corretora
V111=dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
e=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('/tmp/eur/EURUSD_*.parquet'))]).set_index('t').sort_index()
e.index=e.index.tz_localize('UTC').tz_convert('America/New_York').tz_localize(None)+pd.Timedelta(hours=7)
eh=ohlc(e,'4h')
D=dados_completo(20); idx=D['idx'].floor('4h')
# correlação diária ouro x EURUSD
m=pd.read_csv(M5_COMPLETO,index_col=0,parse_dates=True)
g=m.close.resample('1D').last().dropna(); ed=e.close.resample('1D').last().dropna()
r=pd.concat([g.pct_change(),ed.pct_change()],axis=1,keys=['ouro','eur']).dropna()
print('correl diária ouro x EURUSD por ano:'); print(r.groupby(r.index.year).corr().xs('ouro',level=1)['eur'].round(2).to_dict())
PER={'2011-18':('2011-05-01','2019-01-01'),'2019-22':('2019-01-01','2023-01-01'),'2011-14':('2011-05-01','2015-01-01'),'2015-18':('2015-01-01','2019-01-01')}
rows=[]
def run(nome,dirv):
    d=dict(D); s=D['sig'].copy()
    if dirv is not None:
        dv=np.nan_to_num(dirv.reindex(idx).values,nan=0)
        s[(s!=0)&(np.sign(dv)!=s)]=0
    d['sig']=s; df=rodar(d,**V111)
    rr={'filtro':nome}
    for k,(a,b) in PER.items():
        p=periodo(df,a,b); rr[k]=f"{p['ret']*100:+.0f}% dd{p['dd']*100:.0f} pf{p['pf']:.2f} n{p['n']}"
    rows.append(rr)
run('sem filtro',None)
for N in (6,20,60,120):
    mom=(eh.close/eh.close.shift(N)-1).shift(1)   # vela fechada antes da entrada
    run(f'dólar fraco p/ compra (EUR sobe {N} velas)',mom)
    run(f'contrário ({N})',-mom)
# rompimento junto: EUR rompe canal 20 no mesmo sentido nas últimas 6 velas
hi=eh.high.rolling(20).max().shift(1); lo=eh.low.rolling(20).min().shift(1)
b=pd.Series(np.where(eh.close>hi,1,np.where(eh.close<lo,-1,0)),index=eh.index).rolling(6).sum().shift(1)
run('EUR rompeu junto (6 velas)',b)
# acima/abaixo da média 50 do EUR
ma=(eh.close-eh.close.rolling(50).mean()).shift(1)
run('EUR acima da média 50',ma)
pd.set_option('display.width',300); print(pd.DataFrame(rows).to_string())
