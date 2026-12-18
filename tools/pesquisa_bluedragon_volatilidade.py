"""Stop/alvo e risco conforme a volatilidade (18/12/2026, pedido do dono). Regime = ATR H4 da vela do sinal / mediana das 500 velas H4 anteriores.
Resultado (motor 2011-2026, 1.11, swap do Testador): o regime troca de sinal entre os períodos (baixa volatilidade +0,26R em 2011-18 e ~0 em 2019-26;
alta +0,04R e +0,16R). Alvo por volatilidade e risco maior na alta melhoram uma metade e pioram a outra. Veredito: não entra.
Alvo 4x fixo no motor repete o MT5 (pior 2017-21, melhor 2022-26).
"""
import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from motor_bd11 import rodar, periodo, dados_completo
V=dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
D=dados_completo(20)
# regime: ATR da vela do sinal / mediana do ATR das ~500 velas H4 anteriores (~4 meses)
nb=D['nova']; atr_h4=pd.Series(D['atr'][nb],index=D['idx'][nb])
ratio=(atr_h4/atr_h4.rolling(500,min_periods=100).median().shift(1))
rmap=pd.Series(ratio.values,index=np.where(nb)[0])
PER={'2011-18':('2011-05-01','2019-01-01'),'2019-26':('2019-01-01','2027-01-01'),'2017-21':('2017-01-01','2022-01-01'),'2022-26':('2022-01-01','2027-01-01')}
def met(df):
    return {k:"%+.0f%% dd%.0f pf%.2f"%(p['ret']*100,p['dd']*100,p['pf']) for k,(a,b) in PER.items() for p in [periodo(df,a,b)]}
def reg(df):
    # ib = barra M5 da entrada; a nova vela H4 de entrada é ib
    return rmap.reindex(df.ib.astype(int)).values
rows=[]
base=rodar(D,**V); base['reg']=reg(base)
rows.append(dict(cenario='1.11 (alvo 3x, risco 1%)',**met(base)))
print('regime: quantis',np.nanquantile(base.reg,[.25,.5,.75]).round(2))
# Ideia 1: alvo por regime (aprox.: resultado de cada entrada vem da rodada com o alvo do seu regime)
runs={rr:rodar(D,rr=rr,**V) for rr in (2.0,3.0,4.0)}
for rr,df in runs.items(): df['reg']=reg(df); rows.append(dict(cenario=f'alvo {rr:.0f}x fixo',**met(df)))
for lo,hi,nome in ((0.8,1.2,'baixa<0,8:2x, alta>1,2:4x'),(0.9,1.1,'baixa<0,9:2x, alta>1,1:4x')):
    parts=[runs[2.0][runs[2.0].reg<lo], runs[3.0][(runs[3.0].reg>=lo)&(runs[3.0].reg<=hi)], runs[4.0][runs[4.0].reg>hi]]
    mix=pd.concat(parts).sort_values('ib').reset_index(drop=True)
    rows.append(dict(cenario='alvo por volatilidade '+nome,**met(mix)))
# Ideia 2: risco por regime (mesmas operações da 1.11, tamanho muda)
for nome,fn in (('risco 1,5% na alta (>1,2), 0,5% na baixa (<0,8)',lambda r: np.where(r>1.2,1.5,np.where(r<0.8,0.5,1.0))),
                ('risco 1,5% na baixa, 0,5% na alta (contrário)',lambda r: np.where(r<0.8,1.5,np.where(r>1.2,0.5,1.0))),
                ('risco 1,5% em todas',lambda r: np.full(len(r),1.5))):
    x=base.copy(); k=fn(np.nan_to_num(x.reg,nan=1.0)); x['f']=x.f*k; x['rs']=x.rs*k
    rows.append(dict(cenario=nome,**met(x)))
# R médio por regime
b=base.dropna(subset=['reg']); b['faixa']=pd.cut(b.reg,[0,.8,1.0,1.2,9],labels=['<0,8','0,8-1','1-1,2','>1,2'])
print(b.groupby(['faixa',b.t_in.dt.year>=2019]).R.agg(['size','mean']).round(3))
pd.set_option('display.width',300); print(pd.DataFrame(rows).to_string())
