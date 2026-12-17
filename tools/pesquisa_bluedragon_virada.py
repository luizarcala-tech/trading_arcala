"""Pesquisa (16/12/2026, pedido do dono): fechar as operações na virada do dia no Blue Dragon 0.10.

Mesmo motor da pesquisa_bluedragon_gatilho.py (M5 do M1 Dukascopy 2011-2018 deslocado 0-3 h = hora do servidor, e 2026).
Variantes: fechar toda posição na virada do dia do servidor (00:00), ou só as que ainda correm risco (stop antes da entrada),
com ou sem poder reentrar na vela de 00:00. Swap: modelo simples por noite em R, tirado do relatório da 0.10 no MT5 do dono
(compras -0,0435R por noite, vendas +0,0132R por noite, média 2017-2026; o swap real mudou muito ao longo dos anos, então é aproximação).
Uso: python3 tools/pesquisa_bluedragon_virada.py
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, numba as nb
import pesquisa_bluedragon_011 as b

@nb.njit(cache=True)
def sim(O,H,L,C,nova,sig,atr,hc,dia,k,rr,be,custo,modo,reentra,swc,sws,risco):
    """modo: 0 = não fecha; 1 = fecha tudo na virada do dia; 2 = fecha só se o stop ainda está antes da entrada.
    reentra: 1 = pode abrir nova operação na vela de 00:00. swc/sws = swap por noite em R (compra/venda; negativo = custo)."""
    n=len(C); out=np.zeros((30000,5)); m=0
    B=1.0; pos=0; e=0.0; sl=0.0; tp=0.0; d=0.0; rs=0.0; bemov=False; ib=0; sw=0.0
    for i in range(n):
        virou = i>0 and dia[i]!=dia[i-1]
        if virou and pos!=0:
            fecha = (modo==1) or (modo==2 and not bemov)
            if fecha:
                r=((O[i]-e)*pos-custo)/d + sw
                B+=rs*r; out[m,0]=i; out[m,1]=r; out[m,2]=B; out[m,3]=pos; out[m,4]=i-ib; m+=1; pos=0
            else:
                sw += (swc if pos==1 else sws)   # passou a noite aberta
        if nova[i]:
            if pos!=0:
                fav=(hc[i]-e)*pos
                if be>0 and not bemov and fav>=be*d:
                    sl=e+pos*custo; bemov=True
            if pos==0 and sig[i]!=0 and atr[i]>0 and (reentra==1 or not virou):
                s=sig[i]
                pos=s; e=O[i]; d=k*atr[i]; sl=e-s*d; tp=e+s*rr*d
                rs=risco*B; bemov=False; ib=i; sw=0.0
        if pos==0: continue
        sai=0.0; fechou=False
        if (pos==1 and O[i]<=sl) or (pos==-1 and O[i]>=sl): sai=O[i]; fechou=True
        elif (pos==1 and L[i]<=sl) or (pos==-1 and H[i]>=sl): sai=sl; fechou=True
        elif (pos==1 and H[i]>=tp) or (pos==-1 and L[i]<=tp): sai=tp; fechou=True
        if fechou:
            r=((sai-e)*pos-custo)/d + sw
            B+=rs*r; out[m,0]=i; out[m,1]=r; out[m,2]=B; out[m,3]=pos; out[m,4]=i-ib; m+=1; pos=0
    return out[:m]

def roda(nome, swap=True, **kw):
    p=dict(k=2.0,rr=3.0,be=1.0,modo=0,reentra=1,risco=0.01); p.update(kw)
    d=b.D[nome]; c=0.17/3700*np.mean(d['C'])
    swc,sws=(-0.0435,0.0132) if swap else (0.0,0.0)
    o=sim(d['O'],d['H'],d['L'],d['C'],d['nova'],d['sig'],d['atr'],d['hc'],d['dia'],p['k'],p['rr'],p['be'],c,p['modo'],p['reentra'],swc,sws,p['risco'])
    R=o[:,1]; B=np.r_[1.0,o[:,2]]; dd=(1-B/np.maximum.accumulate(B)).max()
    return dict(n=len(R),er=R.mean(),ret=B[-1]-1,dd=dd,dias=o[:,4].mean()*5/60/24,acerto=(R>0.5).mean(),totR=R.sum())

def linha(lbl, **kw):
    out=[]
    for swap in (False, True):
        rs=[roda(f'hist{h}',swap=swap,**kw) for h in (0,1,2,3)]; z=roda('2026',swap=swap,**kw)
        out.append(f"{'com swap' if swap else 'sem swap'}: {np.mean([r['er'] for r in rs]):+.3f}R n{np.mean([r['n'] for r in rs]):4.0f} ret {np.mean([r['ret'] for r in rs])*100:+4.0f}% "
                   f"queda {max(r['dd'] for r in rs)*100:2.0f}% (por fuso {' '.join(f'{r['ret']*100:+.0f}' for r in rs)}) 2026 {z['ret']*100:+.0f}%")
    print(f"{lbl:34s} | "+" | ".join(out))

if __name__=='__main__':
    b.D=b.dados()
    linha('0.10 (base, segura a noite)',modo=0)
    linha('fecha tudo na virada, reentra',modo=1,reentra=1)
    linha('fecha tudo na virada, sem reentrar',modo=1,reentra=0)
    linha('fecha só quem ainda corre risco',modo=2,reentra=1)
