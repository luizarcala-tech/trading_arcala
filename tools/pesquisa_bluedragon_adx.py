"""Filtro ADX no Blue Dragon 1.11 (18/12/2026, pedido do dono): só entra se o ADX(14) H4 da vela do sinal >= limite.
Resultado (motor 2011-2026, swap do Testador, risco 1%): nenhum limite melhora 2011-18 e 2019-26 ao mesmo tempo.
Wilder: 20 ganha em 2019-26 (+85% x +67%) e perde em 2011-18 (+44% x +55%); 22 faz o contrário; 25 piora tudo (+32% x +85% em 2017-26).
ADX do jeito do MT5 (exponencial): todos os limites ~ iguais a sem filtro. Canal 55 + ADX 25: -1% em 2019-26. Veredito: não entra.
"""
import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from motor_bd11 import rodar, periodo, dados_completo, ohlc, M5_COMPLETO, h4_corretora
V111=dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
m=pd.read_csv(M5_COMPLETO,index_col=0,parse_dates=True)
h=ohlc(m,'4h'); h4=h4_corretora(); h=pd.concat([h[h.index<h4.index[0]],h4[['open','high','low','close']]])
def adx(h,n=14):
    up=h.high.diff(); dn=-h.low.diff()
    pdm=np.where((up>dn)&(up>0),up,0.0); mdm=np.where((dn>up)&(dn>0),dn,0.0)
    pc=h.close.shift(1); tr=pd.concat([h.high-h.low,(h.high-pc).abs(),(h.low-pc).abs()],axis=1).max(axis=1)
    a=1/n; atr=tr.ewm(alpha=a,adjust=False).mean()
    pdi=100*pd.Series(pdm,index=h.index).ewm(alpha=a,adjust=False).mean()/atr
    mdi=100*pd.Series(mdm,index=h.index).ewm(alpha=a,adjust=False).mean()/atr
    dx=100*(pdi-mdi).abs()/(pdi+mdi)
    return dx.ewm(alpha=a,adjust=False).mean()
A=adx(h).shift(1)   # valor da vela fechada que deu o sinal, visto na abertura da seguinte
PER={'2011-18':('2011-05-01','2019-01-01'),'2019-26':('2019-01-01','2027-01-01'),'2017-21':('2017-01-01','2022-01-01'),'2022-26':('2022-01-01','2027-01-01'),'2017-26':('2017-01-01','2027-01-01')}
rows=[]; anos={}
for N in (20,55):
    D=dados_completo(N)
    idx=D['idx'].floor('4h'); av=A.reindex(idx).values
    for thr in (0,20,25,30):
        d=dict(D); s=D['sig'].copy()
        if thr: s[np.nan_to_num(av,nan=0)<thr]=0
        d['sig']=s
        df=rodar(d,**V111)
        r={'canal':N,'adx':thr}
        for k,(a,b) in PER.items():
            p=periodo(df,a,b); r[k+' ret']=round(p['ret']*100); r[k+' dd']=round(p['dd']*100); r[k+' pf']=round(p['pf'],2)
            if k in('2011-18','2019-26'): r[k+' n']=p['n']; r[k+' R']=round(p['er'],3)
        rows.append(r)
        df['ano']=df.t_in.dt.year
        anos[(N,thr)]={y:round(periodo(df,f'{y}-01-01',f'{y+1}-01-01')['ret']*100) for y in range(2011,2027)}
pd.set_option('display.width',300)
print(pd.DataFrame(rows).to_string())
print(pd.DataFrame(anos).to_string())
