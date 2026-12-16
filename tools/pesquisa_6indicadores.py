#!/usr/bin/env python3
"""Teste da regra dos 6 indicadores no ouro (XAUUSD) com data/mercado.json.

Regra testada (compra; venda é o espelho):
  preço > EMA 200, EMA 20 > EMA 50, ADX 14 > limite, RSI 14 entre 50 e 70,
  preço > VWAP do dia. Stop = k x ATR 14, alvo = rr x stop. Uma posição por vez.

Premissas importantes:
- Os dados têm só preço (sem volume). A VWAP aqui é a média do preço típico
  do dia com peso igual por vela. No MT5 a VWAP usaria volume de ticks.
- Entrada na abertura da vela seguinte ao sinal; custo de US$0,30 por operação.
- Se o stop e o alvo caem na mesma vela de M5, conta o stop (pessimista).
- Dentro da amostra: jan-jul de 2026. Fora da amostra: ago-dez de 2026.
Uso: python3 tools/pesquisa_6indicadores.py [data/mercado.json]
"""
import sys, os, json, datetime, itertools
import numpy as np

CAMINHO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'data', 'mercado.json')
d = json.load(open(CAMINHO))
t = [l.split(',')[0] for l in d['csv'].split('\n')[1:] if l]
O, H, L, C = (np.array(d['ohlc'][k], float) for k in 'OHLC')
n = len(C)
dt = [datetime.datetime.fromisoformat(s) for s in t]
dayk = np.array([x.toordinal() for x in dt])
month = np.array([x.month for x in dt])
split = next(i for i in range(n) if month[i] >= 8)
COST = 0.30


def ema(x, p):
    a = 2 / (p + 1); o = np.empty_like(x); o[0] = x[0]
    for i in range(1, len(x)): o[i] = o[i - 1] + a * (x[i] - o[i - 1])
    return o


def wilder(x, p):
    o = np.empty_like(x); o[0] = x[0]
    for i in range(1, len(x)): o[i] = o[i - 1] + (x[i] - o[i - 1]) / p
    return o


def indicadores(o, h, l, c, dk):
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    atr = wilder(tr, 14)
    up = h - np.r_[h[0], h[:-1]]; dn = np.r_[l[0], l[:-1]] - l
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    pdi = 100 * wilder(pdm, 14) / np.maximum(atr, 1e-9); mdi = 100 * wilder(mdm, 14) / np.maximum(atr, 1e-9)
    dx = 100 * abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    adx = wilder(dx, 14)
    dl = np.diff(c, prepend=c[0])
    au = wilder(np.maximum(dl, 0), 14); ad = wilder(np.maximum(-dl, 0), 14)
    rsi = 100 - 100 / (1 + au / np.maximum(ad, 1e-9))
    tp = (h + l + c) / 3
    vwap = np.empty_like(c); s = 0.0; k = 0; last = None
    for i in range(len(c)):
        if dk[i] != last: s = 0.0; k = 0; last = dk[i]
        s += tp[i]; k += 1; vwap[i] = s / k
    return dict(e200=ema(c, 200), e20=ema(c, 20), e50=ema(c, 50), adx=adx, rsi=rsi, atr=atr, vwap=vwap)


def agrupa(m):
    """Agrupa velas de M5 em velas de m minutos. Devolve OHLC e o índice M5 do fechamento."""
    key = [(x.toordinal(), (x.hour * 60 + x.minute) // m) for x in dt]
    grupos = []; last = None
    for i, kk in enumerate(key):
        if kk != last: grupos.append([]); last = kk
        grupos[-1].append(i)
    o = np.array([O[g[0]] for g in grupos]); h = np.array([H[g].max() for g in grupos])
    l = np.array([L[g].min() for g in grupos]); c = np.array([C[g[-1]] for g in grupos])
    fim = np.array([g[-1] for g in grupos]); dk = dayk[fim]
    return o, h, l, c, fim, dk


TF = {}
for nome, m in (('M5', 5), ('M15', 15), ('H1', 60)):
    o, h, l, c, fim, dk = agrupa(m)
    TF[nome] = (c, fim, indicadores(o, h, l, c, dk))


def sinais(tf, adx_min=20, ksl=1.5, rr=2.0, gatilho='cruza', sem=()):
    c, fim, I = TF[tf]
    cond_c = np.ones(len(c), bool); cond_v = np.ones(len(c), bool)
    if 'e200' not in sem: cond_c &= c > I['e200']; cond_v &= c < I['e200']
    if 'e2050' not in sem: cond_c &= I['e20'] > I['e50']; cond_v &= I['e20'] < I['e50']
    if 'adx' not in sem: cond_c &= I['adx'] > adx_min; cond_v &= I['adx'] > adx_min
    if 'rsi' not in sem:
        cond_c &= (I['rsi'] > 50) & (I['rsi'] < 70); cond_v &= (I['rsi'] < 50) & (I['rsi'] > 30)
    if 'vwap' not in sem: cond_c &= c > I['vwap']; cond_v &= c < I['vwap']
    cond_c[:250] = False; cond_v[:250] = False
    if gatilho == 'cruza':  # só a vela em que todas as condições passam a valer
        cond_c = cond_c & ~np.r_[False, cond_c[:-1]]; cond_v = cond_v & ~np.r_[False, cond_v[:-1]]
    out = []
    for j in np.where(cond_c | cond_v)[0]:
        sl = ksl * I['atr'][j]
        out.append((fim[j], 1 if cond_c[j] else -1, sl, rr * sl))
    return out


def simula(sigs, eod=True, maxbars=288 * 3):
    R = []; E = []; busy = -1
    for i, s, sl, tp in sigs:
        if i <= busy or i + 1 >= n or sl <= 0: continue
        e = O[i + 1]; stop = e - s * sl; alvo = e + s * tp; r = None
        for j in range(i + 1, min(n, i + 1 + maxbars)):
            if (s == 1 and L[j] <= stop) or (s == -1 and H[j] >= stop): r = -sl; break
            if (s == 1 and H[j] >= alvo) or (s == -1 and L[j] <= alvo): r = tp; break
            if eod and j + 1 < n and dayk[j + 1] != dayk[j]: r = s * (C[j] - e); break
        else:
            r = s * (C[j] - e)
        R.append((r - COST) / sl); E.append(i); busy = j
    return np.array(R), np.array(E)


def resumo(R, E):
    out = {}
    for nome, m in (('dentro', E < split), ('fora', E >= split)):
        r = R[m]
        if len(r) == 0: out[nome] = (0, 0.0, 0.0, 0.0, 0.0); continue
        eq = np.cumsum(r); dd = (np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()
        pf = r[r > 0].sum() / max(1e-9, -r[r < 0].sum())
        out[nome] = (len(r), round(r.mean(), 3), round(pf, 2), round(dd, 1), round((r > 0).mean(), 2))
    return out


def linha(rotulo, s):
    a, b = s['dentro'], s['fora']
    print(f"{rotulo:46s} dentro: {a[0]:4d} trades {a[1]:+.3f}R PF {a[2]:.2f} | fora: {b[0]:4d} trades {b[1]:+.3f}R PF {b[2]:.2f} DD {b[3]:.1f}R acerto {b[4]:.0%}")


if __name__ == '__main__':
    print('(trades, R médio por trade, fator de lucro, queda máxima em R, acerto)\n')
    print('=== 1. Regra exatamente como sugerida (ADX>20, stop 1,5 ATR, alvo 2x) ===')
    for tf in TF:
        for g in ('cruza', 'estado'):
            linha(f'{tf} gatilho={g}', resumo(*simula(sinais(tf, gatilho=g), eod=(tf != 'H1'))))
        if tf == 'H1':
            linha('H1 cruza, sem fechar no fim do dia', resumo(*simula(sinais('H1'), eod=False)))
            linha('H1 cruza, fechando no fim do dia', resumo(*simula(sinais('H1'), eod=True)))

    print('\n=== 2. Grade de parâmetros (escolha só pelo período dentro da amostra) ===')
    res = []
    for tf, g, adx, ksl, rr in itertools.product(TF, ('cruza', 'estado'), (20, 25), (1.5, 2.0), (1.5, 2.0, 3.0)):
        s = resumo(*simula(sinais(tf, adx, ksl, rr, g), eod=(tf != 'H1')))
        res.append(((tf, g, adx, ksl, rr), s))
    print('combinações:', len(res), '| positivas dentro:', sum(s['dentro'][1] > 0 for _, s in res),
          '| positivas fora:', sum(s['fora'][1] > 0 for _, s in res))
    res.sort(key=lambda x: -x[1]['dentro'][1] * np.sqrt(max(1, x[1]['dentro'][0])))
    for p, s in res[:5]: linha('top dentro ' + str(p), s)

    print('\n=== 3. Quanto cada indicador ajuda (tira um de cada vez, M15 cruza) ===')
    for sem in ((), ('e200',), ('e2050',), ('adx',), ('rsi',), ('vwap',)):
        linha('sem ' + (sem[0] if sem else 'nada (todos)'), resumo(*simula(sinais('M15', sem=sem))))

    print('\n=== 4. Custo zero (só para ver se existe vantagem bruta) ===')
    COST = 0.0
    for tf in TF: linha(f'{tf} cruza custo 0', resumo(*simula(sinais(tf), eod=(tf != 'H1'))))
