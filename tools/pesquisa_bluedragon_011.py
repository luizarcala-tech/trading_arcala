"""Pesquisa do Blue Dragon 0.11 (BlueDragon.mq5): meta do dia, saída parcial, filtro EMA e stop móvel.

Simula em velas M5 (montadas do M1 Dukascopy 2011-2018 e do M5 de 2026 em data/mercado.json)
com o sinal da vela H4 fechada, como o robô faz no MT5:
- entra na abertura da vela H4 seguinte; stop k x ATR(14) (média simples, como o iATR do MT5);
- zero a zero e stop móvel só com o fechamento da vela H4;
- dentro de cada M5, pior caso: stop antes de parcial, meta do dia e alvo;
- meta do dia: patrimônio >= patrimônio do início do dia x (1 + meta) -> fecha e não abre mais no dia.
As velas H4 dependem do fuso do servidor; o histórico (em UTC) é testado deslocado 0, 1, 2 e 3 horas.
Resultado em R (1R = risco da operação) e saldo composto com risco de 1% por operação.

Uso: python3 tools/pesquisa_bluedragon_011.py   (prepara os dados na 1ª vez em /tmp/bd011_dados.pkl)
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pesquisa_grade import carregar_hist, carregar_2026
import numpy as np, pandas as pd, numba as nb, itertools, pickle, os

def ohlc(df, regra):
    return df.resample(regra).agg({'open':'first','high':'max','low':'min','close':'last'}).dropna()

def preparar(m, tf='4h', N=20, desloc_h=0):
    if desloc_h: m = m.copy(); m.index = m.index + pd.Timedelta(hours=desloc_h)
    b5 = ohlc(m, '5min')
    h = ohlc(m, tf)
    pc = h.close.shift(1)
    tr = pd.concat([h.high-h.low,(h.high-pc).abs(),(h.low-pc).abs()],axis=1).max(axis=1)
    atr = tr.rolling(14).mean()                       # iATR do MT5 = média simples
    hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1)
    sig = np.where(h.close>hi,1,np.where(h.close<lo,-1,0))
    ema = h.close.ewm(span=200).mean()
    # sinal da vela H4 fechada vale para a 1ª barra M5 da vela seguinte
    hs = pd.DataFrame({'sig':sig,'atr':atr.values,'c':h.close.values,'ema':ema.values},index=h.index)
    prox = hs.shift(1)                                  # valores da vela anterior, no início da atual
    idx = b5.index.floor(tf)
    nova = np.r_[True, idx[1:] != idx[:-1]]
    p = prox.reindex(idx)
    dia = np.asarray((b5.index.normalize()-pd.Timestamp('1970-01-01')).days, dtype=np.int64)
    dow = b5.index.dayofweek.values.astype(np.int64)
    hora = b5.index.hour.values.astype(np.int64)
    return dict(O=b5.open.values,H=b5.high.values,L=b5.low.values,C=b5.close.values,
                nova=nova, sig=np.nan_to_num(p.sig.values).astype(np.int64), atr=np.nan_to_num(p.atr.values),
                hc=np.nan_to_num(p.c.values), ema=np.nan_to_num(p.ema.values), dia=dia, dow=dow, hora=hora,
                idx=b5.index)

@nb.njit(cache=True)
def sim(O,H,L,C,nova,sig,atr,hc,ema,dia,k,rr,be,trail,custo,meta,part_r,part_f,filtro_ema,risco):
    """Retorna array de (barra, R da operação, saldo depois). Saldo em múltiplos do inicial.
    meta: meta do dia em fração do patrimônio do início do dia (0 = sem). Ao bater, fecha e não abre mais no dia."""
    n=len(C); out=np.zeros((20000,4)); m=0
    B=1.0; pos=0; e=0.0; sl=0.0; tp=0.0; d=0.0; rs=0.0; frac=1.0; bemov=False; parc=False; Racum=0.0
    E0=1.0; diaAt=-1; pausa=False
    for i in range(n):
        if dia[i]!=diaAt:
            diaAt=dia[i]; pausa=False
            fl = 0.0
            if pos!=0: fl = rs*frac*((O[i]-e)*pos-custo)/d
            E0 = B+fl
        # nova vela H4: gestão (zero a zero/trailing com o fechamento) e entrada
        if nova[i]:
            if pos!=0:
                fav=(hc[i]-e)*pos
                if be>0 and not bemov and fav>=be*d:
                    sl=e+pos*custo; bemov=True
                if trail>0 and bemov:
                    nsl=hc[i]-pos*trail*atr[i]
                    if (pos==1 and nsl>sl) or (pos==-1 and nsl<sl): sl=nsl
            if pos==0 and not pausa and sig[i]!=0 and atr[i]>0:
                s=sig[i]
                if filtro_ema==0 or (s==1 and hc[i]>ema[i]) or (s==-1 and hc[i]<ema[i]):
                    pos=s; e=O[i]; d=k*atr[i]; sl=e-s*d; tp=e+s*rr*d if rr>0 else e+s*1e9
                    rs=risco*B; frac=1.0; bemov=False; parc=False; Racum=0.0
        if pos==0: continue
        # ordem dentro da barra (pior caso): stop, depois parcial/meta/alvo
        sai=0.0; fechou=False
        if (pos==1 and O[i]<=sl) or (pos==-1 and O[i]>=sl): sai=O[i]; fechou=True
        elif (pos==1 and L[i]<=sl) or (pos==-1 and H[i]>=sl): sai=sl; fechou=True
        if not fechou:
            fav_ext = (H[i]-e) if pos==1 else (e-L[i])
            if part_r>0 and not parc and fav_ext>=part_r*d:
                px=e+pos*part_r*d
                g=rs*part_f*((px-e)*pos-custo)/d; B+=g; Racum+=part_f*((px-e)*pos-custo)/d
                frac=1.0-part_f; parc=True
                if not bemov: sl=e+pos*custo; bemov=True
            if meta>0:
                # preço em que o patrimônio atinge E0*(1+meta)
                alvoE=E0*(1+meta)
                falta=alvoE-B
                if falta<=0: px=O[i]
                else: px=e+pos*(falta*d/(rs*frac)+custo)
                if (pos==1 and H[i]>=px) or (pos==-1 and L[i]<=px):
                    if (pos==1 and O[i]>px) or (pos==-1 and O[i]<px): px=O[i]
                    sai=px; fechou=True; pausa=True
            if not fechou and ((pos==1 and H[i]>=tp) or (pos==-1 and L[i]<=tp)):
                sai=tp; fechou=True
        if fechou:
            r=frac*((sai-e)*pos-custo)/d
            B+=rs*r; Racum+=r
            out[m,0]=i; out[m,1]=Racum; out[m,2]=B; out[m,3]=pos; m+=1
            pos=0
            if meta>0 and B>=E0*(1+meta)-1e-12: pausa=True
    return out[:m]


ARQ = '/tmp/bd011_dados.pkl'

def dados():
    if os.path.exists(ARQ):
        return pickle.load(open(ARQ, 'rb'))
    H = carregar_hist(range(2011, 2019)); Z = carregar_2026()
    D = {f'hist{h}': preparar(H, desloc_h=h) for h in (0, 1, 2, 3)}
    D['2026'] = preparar(Z)
    pickle.dump(D, open(ARQ, 'wb'))
    return D

D = None

def roda(nome, mult_custo=1.0, **kw):
    p = dict(k=2.0, rr=3.0, be=1.0, trail=0.0, meta=0.0, part_r=0.0, part_f=0.5, filtro_ema=0, risco=0.01); p.update(kw)
    d = D[nome]; c = 0.17 / 3700 * np.mean(d['C']) * mult_custo
    o = sim(d['O'], d['H'], d['L'], d['C'], d['nova'], d['sig'], d['atr'], d['hc'], d['ema'], d['dia'], p['k'], p['rr'], p['be'],
            p['trail'], c, p['meta'], p['part_r'], p['part_f'], p['filtro_ema'], p['risco'])
    R = o[:, 1]; B = np.r_[1.0, o[:, 2]]; dd = (1 - B / np.maximum.accumulate(B)).max()
    return dict(n=len(R), er=R.mean() if len(R) else 0, ret=B[-1] - 1, dd=dd)

def linha(lbl, **kw):
    rs = [roda(f'hist{h}', **kw) for h in (0, 1, 2, 3)]; z = roda('2026', **kw)
    print(f"{lbl:34s} 2011-18 (0/1/2/3h) " + ' '.join(f"{r['er']:+.2f}R" for r in rs) +
          f" | ret médio {np.mean([r['ret'] for r in rs])*100:+4.0f}% queda máx {max(r['dd'] for r in rs)*100:3.0f}%"
          f" | 2026 {z['er']:+.2f}R {z['ret']*100:+4.0f}% queda {z['dd']*100:3.0f}% n{z['n']}")

if __name__ == '__main__':
    D = dados()
    linha('0.10 (H4 c20 k2 rr3 be1)')
    for meta in (0.005, 0.01, 0.02, 0.03): linha(f'0.10 + meta do dia {meta:.1%}', meta=meta)
    for pr, pf in ((1, 0.5), (1.5, 0.5), (2, 0.5), (1, 0.33)): linha(f'parcial {pf:.0%} em {pr}R', part_r=pr, part_f=pf)
    for be in (0.5, 1.5, 2): linha(f'zero a zero em {be}R', be=be)
    for tr in (2, 3, 4): linha(f'stop móvel {tr} ATR', trail=tr)
    linha('filtro EMA200 H4', filtro_ema=1)
    linha('0.11 = EMA200 + stop móvel 4 ATR', filtro_ema=1, trail=4.0)
    for meta in (0.01, 0.02, 0.03): linha(f'0.11 + meta do dia {meta:.0%}', filtro_ema=1, trail=4.0, meta=meta)
