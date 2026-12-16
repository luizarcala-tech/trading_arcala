"""Pesquisa (16/12/2026, pedido do dono): gatilho a X% do alvo no Blue Dragon 0.10.

Ideia do dono: quando o preço chega a 75% do alvo (2,25R com alvo 3R), levar o stop para a entrada
e/ou esticar o alvo 25% (3,75R). Compara com a 0.10 (zero a zero só no fechamento da vela H4, em 1R).
Mesmo motor da pesquisa_bluedragon_011.py: velas M5 montadas do M1 Dukascopy 2011-2018 (UTC, testado deslocado
0-3 h porque as velas H4 dependem do fuso do servidor) e M5 de 2026. Sem swap; custo US$0,17 por operação a US$3.700.
Dentro de uma vela M5, pior caso: stop antes do gatilho; depois do gatilho, se a mínima da mesma vela toca o novo stop, sai no zero.
Uso: python3 tools/pesquisa_bluedragon_gatilho.py
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, numba as nb, pickle
import pesquisa_bluedragon_011 as b

@nb.njit(cache=True)
def sim(O,H,L,C,nova,sig,atr,hc,k,rr,be,custo,g,mover_sl,ext,risco):
    """g = gatilho (fração do alvo, 0 = desligado); mover_sl = leva o stop à entrada no gatilho;
    ext = novo alvo em múltiplos do alvo original (0 = não estica). Retorna (saída, R, saldo, lado, viu_gatilho, barra_entrada)."""
    n=len(C); out=np.zeros((20000,6)); m=0
    B=1.0; pos=0; e=0.0; sl=0.0; tp=0.0; d=0.0; rs=0.0; bemov=False; gat=False; viu=False; ib=0
    for i in range(n):
        if nova[i]:
            if pos!=0:
                fav=(hc[i]-e)*pos
                if be>0 and not bemov and fav>=be*d:
                    sl=e+pos*custo; bemov=True
            if pos==0 and sig[i]!=0 and atr[i]>0:
                s=sig[i]
                pos=s; e=O[i]; d=k*atr[i]; sl=e-s*d; tp=e+s*rr*d
                rs=risco*B; bemov=False; gat=False; viu=False; ib=i
        if pos==0: continue
        sai=0.0; fechou=False
        if (pos==1 and O[i]<=sl) or (pos==-1 and O[i]>=sl): sai=O[i]; fechou=True
        elif (pos==1 and L[i]<=sl) or (pos==-1 and H[i]>=sl): sai=sl; fechou=True
        if not fechou:
            fav_ext=(H[i]-e) if pos==1 else (e-L[i])
            if not viu and fav_ext>=0.75*rr*d: viu=True
            if g>0 and not gat and fav_ext>=g*rr*d:
                gat=True
                if mover_sl and ((pos==1 and sl<e+custo) or (pos==-1 and sl>e-custo)):
                    sl=e+pos*custo; bemov=True
                if ext>0: tp=e+pos*ext*rr*d
                if (pos==1 and L[i]<=sl) or (pos==-1 and H[i]>=sl): sai=sl; fechou=True
            if not fechou and ((pos==1 and H[i]>=tp) or (pos==-1 and L[i]<=tp)):
                sai=tp; fechou=True
        if fechou:
            r=((sai-e)*pos-custo)/d
            B+=rs*r
            out[m,0]=i; out[m,1]=r; out[m,2]=B; out[m,3]=pos; out[m,4]=1.0 if viu else 0.0; out[m,5]=ib; m+=1
            pos=0
    return out[:m]

def roda(nome, **kw):
    p=dict(k=2.0,rr=3.0,be=1.0,g=0.0,mover_sl=0,ext=0.0,risco=0.01); p.update(kw)
    d=b.D[nome]; c=0.17/3700*np.mean(d['C'])
    o=sim(d['O'],d['H'],d['L'],d['C'],d['nova'],d['sig'],d['atr'],d['hc'],p['k'],p['rr'],p['be'],c,p['g'],p['mover_sl'],p['ext'],p['risco'])
    R=o[:,1]; B=np.r_[1.0,o[:,2]]; dd=(1-B/np.maximum.accumulate(B)).max()
    dias=(o[:,0]-o[:,5]).mean()*5/60/24 if len(o) else 0
    viu=o[:,4]>0
    return dict(n=len(R),er=R.mean(),ret=B[-1]-1,dd=dd,dias=dias,viu=viu.sum(),
                viu_perdeu=int(((R<-0.5)&viu).sum()),viu_alvo=int(((R>2.5)&viu).sum()),R=R)

def linha(lbl, **kw):
    rs=[roda(f'hist{h}',**kw) for h in (0,1,2,3)]; z=roda('2026',**kw)
    print(f"{lbl:40s} 2011-18 {np.mean([r['er'] for r in rs]):+.3f}R n{np.mean([r['n'] for r in rs]):4.0f} "
          f"ret {np.mean([r['ret'] for r in rs])*100:+4.0f}% queda {max(r['dd'] for r in rs)*100:3.0f}% dias {np.mean([r['dias'] for r in rs]):4.1f} "
          f"| fuso2h {rs[2]['er']:+.3f}R | 2026 {z['er']:+.3f}R {z['ret']*100:+4.0f}% n{z['n']}")
    return rs, z

if __name__=='__main__':
    b.D=b.dados()
    rs,z=linha('0.10 (base)')
    r=rs[2]; print(f"   base (fuso +2h): {r['viu']} operações chegaram a 75% do alvo; {r['viu_alvo']} terminaram no alvo; {r['viu_perdeu']} terminaram em perda de ~-1R")
    for g in (0.5,0.6,0.75,0.9): linha(f'só stop na entrada em {g:.0%} do alvo',g=g,mover_sl=1)
    linha('só esticar alvo 25% em 75% (sem mexer stop)',g=0.75,mover_sl=0,ext=1.25)
    linha('stop na entrada + esticar 25% em 75%',g=0.75,mover_sl=1,ext=1.25)
    linha('stop na entrada + esticar 50% em 75%',g=0.75,mover_sl=1,ext=1.5)
    linha('stop na entrada + esticar 25% em 90%',g=0.9,mover_sl=1,ext=1.25)
    linha('sem zero a zero em 1R, só 75% + 25%',be=0,g=0.75,mover_sl=1,ext=1.25)
    linha('sem zero a zero em 1R, só stop em 75%',be=0,g=0.75,mover_sl=1)
