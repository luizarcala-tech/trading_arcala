#!/usr/bin/env python3
"""100 cenários para a 1.13 do RedDragonPT. Rode da raiz do repo: python3 tools/cenarios_113.py
Escolhe em 2011-2014, confere em 2015-2018 e 2026. Custo: US$0,17 (spread + comissão) a US$3.700, proporcional ao preço."""
import sys, itertools, random, pickle; sys.path.insert(0,'tools')
from pesquisa_grade import *
A=Dados(carregar_hist(range(2011,2015))); B=Dados(carregar_hist(range(2015,2019))); Z=Dados(carregar_2026())
for D in (A,B,Z): D.SP=D.C*(0.17/3700)   # spread+comissão da Pepperstone (~US$0,17 a US$3.700), proporcional ao preço
rnd=random.Random(13)
cen=[]
# família 1: grade original (passo/alvo em US$ escalados pelo preço) com travas
for nmax,mult,risco,eq in itertools.product((5,8,12),(1.59,1.2),(0.01,0.03),(0,0.05)):
    cen.append(('F1 original+travas',dict(modo=0,step_v=0.22/3700,tp_v=0.20/3700,mult=mult,nmax=nmax,risco=risco,eq_stop=eq,filtro_rsi=1,nova_barra=1)))
# família 2: passo/alvo maiores em US$ (escalados)
while len(cen)<45:
    st=rnd.choice((1,2,4,8,12)); tp=st*rnd.choice((0.5,1,2,3))
    cen.append(('F2 passo maior',dict(modo=0,step_v=st/3700,tp_v=tp/3700,mult=rnd.choice((1.0,1.3,1.59)),nmax=rnd.choice((3,5,8,12)),risco=rnd.choice((0.01,0.02,0.03)),filtro_rsi=rnd.choice((0,1)),nova_barra=1,eq_stop=rnd.choice((0,0.05)))))
# família 3: passo/alvo em ATR + filtros de tendência/volatilidade
while len(cen)<75:
    st=rnd.choice((0.5,1,2,3)); 
    cen.append(('F3 ATR+filtros',dict(modo=1,step_v=st,tp_v=st*rnd.choice((0.5,1,2)),mult=rnd.choice((1.0,1.3,1.59)),nmax=rnd.choice((3,5,8)),risco=rnd.choice((0.01,0.02)),filtro_tend=rnd.choice((0,1)),filtro_vol=rnd.choice((0,2.0)),filtro_rsi=rnd.choice((0,1)),nova_barra=rnd.choice((0,1)),sexta_fecha=rnd.choice((0,1)),eq_stop=rnd.choice((0,0.05)))))
# família 4: janelas de horário (UTC) + só a favor da tendência
while len(cen)<100:
    h=rnd.choice(((0,7),(7,13),(13,20),(1,21),(8,17)))
    st=rnd.choice((0.5,1,2,3))
    cen.append(('F4 horário',dict(modo=1,step_v=st,tp_v=st*rnd.choice((0.5,1,2)),mult=rnd.choice((1.0,1.3,1.59)),nmax=rnd.choice((3,5,8)),risco=rnd.choice((0.01,0.02)),filtro_tend=rnd.choice((0,1)),filtro_vol=2.0,h_ini=h[0],h_fim=h[1],nova_barra=1,sexta_fecha=1)))
out=[]
for i,(fam,p) in enumerate(cen):
    p=dict(p,slip=0.0)
    r=[met(D.rodar(bal0=5e4,**p),5e4) for D in (A,B,Z)]
    out.append((i+1,fam,p,r))
    print(i+1,fam,' | '.join(fmt(m) for m in r),flush=True)
pickle.dump(out,open('/tmp/cenarios_113.pkl','wb'))
