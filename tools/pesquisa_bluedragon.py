"""Pesquisa do Blue Dragon (BlueDragon.mq5): rompimento de canal a favor da tendência.

Regra simulada: vela do tempo gráfico fecha acima da máxima (abaixo da mínima) das N velas
anteriores -> entra na abertura da vela seguinte. Stop = k x ATR(14), alvo = rr x stop,
zero a zero quando o fechamento anda `be` vezes o risco a favor (stop vai para a entrada + custo),
stop móvel opcional a `trail` x ATR do fechamento depois do zero a zero.
Pior caso dentro da vela: se stop e alvo cabem na mesma vela, conta o stop.

Dados: data/historico_m1/ (ticks Dukascopy 2011-2018 em M1, fora do git; veja tools/pesquisa_grade.py)
e data/mercado.json (M5 de 2026). As velas H1/H4/D1 aqui são montadas em UTC; no MT5 elas seguem
o horário do servidor (UTC+3), então as velas não são idênticas às do Testador.
ATR aqui é de Wilder (média exponencial); o iATR do MT5 usa média simples. Diferença pequena.

Uso: python3 tools/pesquisa_bluedragon.py   (roda as 720 combinações e imprime o resumo)
"""
import sys, itertools, pickle; sys.path.insert(0, __import__('os').path.dirname(__file__))
from pesquisa_grade import *
import numba as nb
def barras(df, regra):
    d=df.resample(regra).agg({'open':'first','high':'max','low':'min','close':'last'}).dropna()
    return d
@nb.njit(cache=True)
def sim(O,H,L,C,ATR,HI,LO,k,rr,be,trail,custo):
    # entra na abertura da vela seguinte ao fechamento acima da máxima/abaixo da mínima de N velas
    n=len(C); R=[]; T=[]
    pos=0; e=0.0; sl=0.0; tp=0.0; risk=0.0; bemov=False
    for i in range(1,n):
        if pos!=0:
            # pior caso: stop antes do alvo quando os dois cabem na vela
            if pos==1:
                if O[i]<=sl: R.append((O[i]-e-custo)/risk); T.append(i); pos=0
                elif L[i]<=sl: R.append((sl-e-custo)/risk); T.append(i); pos=0
                elif H[i]>=tp: R.append((tp-e-custo)/risk); T.append(i); pos=0
            else:
                if O[i]>=sl: R.append((e-O[i]-custo)/risk); T.append(i); pos=0
                elif H[i]>=sl: R.append((e-sl-custo)/risk); T.append(i); pos=0
                elif L[i]<=tp: R.append((e-tp-custo)/risk); T.append(i); pos=0
            if pos!=0:
                # ajustes de stop com o fechamento da vela (valem a partir da próxima)
                fav=(C[i]-e)*pos
                if be>0 and not bemov and fav>=be*risk:
                    sl=e+pos*custo; bemov=True
                if trail>0 and bemov:
                    nsl=C[i]-pos*trail*ATR[i]
                    if pos==1 and nsl>sl: sl=nsl
                    if pos==-1 and nsl<sl: sl=nsl
        if pos==0 and i+1<n and ATR[i]>0:
            s=0
            if C[i]>HI[i]: s=1
            elif C[i]<LO[i]: s=-1
            if s!=0:
                e=O[i+1]; risk=k*ATR[i]; pos=s; bemov=False
                sl=e-s*risk; tp=e+s*rr*risk if rr>0 else e+s*1e9
    return np.array(R), np.array(T)
def prep(d,N):
    pc=d.close.shift(1); tr=pd.concat([d.high-d.low,(d.high-pc).abs(),(d.low-pc).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14).mean()
    return [x.values.astype(np.float64) for x in (d.open,d.high,d.low,d.close,atr.bfill(),d.high.rolling(N).max().shift(1).fillna(1e9),d.low.rolling(N).min().shift(1).fillna(-1e9))]
H1m=carregar_hist(range(2011,2019)); Z5=carregar_2026()
dados={}
for tf,regra in (('H4','4h'),('D1','1D'),('H1','1h')):
    dados[tf]=(barras(H1m,regra), barras(Z5,regra))
rows=[]
for tf,N,k,rr,be,trail in itertools.product(('H1','H4','D1'),(20,55),(1.5,2,3),(0,2,3,4),(0,1,1.5,2),(0,2,3)):
    if be==0 and trail>0: continue
    hd,zd=dados[tf]; out=[]
    for d in (hd,zd):
        c=0.17/3700*d.close.mean()
        R,T=sim(*prep(d,N),k,rr,be,trail,c)
        out.append(pd.Series(R,index=d.index[T]) if len(R) else pd.Series(dtype=float))
    rows.append(((tf,N,k,rr,be,trail),out[0][:'2014'],out[0]['2015':],out[1]))
def m(r):
    r=r.values
    if len(r)==0: return dict(n=0,er=0,pf=0,tot=0)
    return dict(n=len(r),er=r.mean(),pf=r[r>0].sum()/max(1e-9,-r[r<0].sum()),tot=r.sum(),win=(r>0).mean())
res=[(p,m(a),m(b),m(z)) for p,a,b,z in rows]
pickle.dump(res,open('/tmp/bluedragon.pkl','wb'))
print(len(res),'combinações')
f=lambda x:f"n{x['n']} {x['er']:+.2f}R PF{x['pf']:.2f}"
for tf in ('H1','H4','D1'):
    sub=[r for r in res if r[0][0]==tf and r[1]['n']>=30]
    print(tf,'mediana E[R] IS/OOS/2026', np.round(np.median([[r[i]['er'] for i in (1,2,3)] for r in sub],0),3), 'positivos nos 3:',sum(all(r[i]['er']>0 for i in (1,2,3)) for r in sub),'de',len(sub))
top=sorted([r for r in res if r[1]['n']>=30],key=lambda r:-r[1]['er'])[:15]
print('--- melhores em 2011-14 (tf,N,k,rr,be,trail)')
for p,a,b,z in top: print(p,'|',f(a),'|',f(b),'|',f(z))

print('=== escolhida')
for cfg in (('H4',20,2,3,1,0),('H4',20,2,3,1.5,0),('H1',20,2,3,1,0)):
    tf,N,k,rr,be,trail=cfg; hd,zd=dados[tf]
    for lab,d,c in (('hist custo 0,17',hd,0.17/3700*hd.close.mean()),('hist custo 0,45',hd,0.45),('2026',zd,0.17/3700*zd.close.mean())):
        R,T=sim(*prep(d,N),k,rr,be,trail,c); s=pd.Series(R,index=d.index[T])
        g=np.cumprod(1+0.01*R); dd=(1-g/np.maximum.accumulate(g)).max()
        seq=0;mx=0
        for x in R:
            seq=seq+1 if x<0 else 0; mx=max(mx,seq)
        anos=s.groupby(s.index.year).apply(lambda x:np.prod(1+0.01*x.values)-1)
        print(cfg,lab,'ops',len(R),'E %.2fR'%R.mean(),'ret 1%%/op %+.0f%%'%((g[-1]-1)*100),'dd %.0f%%'%(dd*100),'maior sequência de perdas',mx,'| anos',' '.join(f'{y}:{v:+.0%}' for y,v in anos.items()))
