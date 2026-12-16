#!/usr/bin/env python3
"""Pesquisa do GradeProtegida.mq5: a grade do RedDragon com e sem controle de risco.

Dados: ticks Dukascopy de XAUUSD (github.com/FX-Data/FX-Data-XAUUSD-DS, um branch
por ano, mai/2011 a jun/2018) convertidos para M1, e o M5 de 2026 de data/mercado.json.
Precisa de numpy, pandas e numba (pip install numba).

1. Converta cada ano (clone com: git clone --depth 1 -b XAUUSD-2015 URL y2015):
       python3 tools/pesquisa_grade.py converter PASTA_DO_CLONE ANO
2. Varredura de 768 variantes, escolhendo em 2011-2014 e medindo em 2015-2018 e 2026:
       python3 tools/pesquisa_grade.py varrer
3. Chance de quebra começando em cada segunda-feira (janelas de 3 meses) e ano a ano:
       python3 tools/pesquisa_grade.py ruina

Premissas: preço do ouro em US$, 1 lote = 100 onças, alavancagem 1:500, stop-out com
patrimônio abaixo de 50% da margem. Dentro de cada vela o caminho é abertura, mínima,
máxima e fechamento (vela de alta) ou abertura, máxima, mínima e fechamento (de baixa).
Ordens de grade e alvo são executadas no preço do nível. Custo: spread da Dukascopy
(US$0,25 fixo em 2026) mais US$0,05 de derrapagem. Os ticks estão em UTC.
"""
import os, sys, glob, itertools, numpy as np, pandas as pd, json, numba as nb
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
M1 = os.path.join(RAIZ, 'data', 'historico_m1')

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
    o = p.resample('1min').ohlc().dropna()
    o['spread'] = ((df['ask'] - df['bid']) * 100).resample('1min').mean()
    os.makedirs(M1, exist_ok=True)
    o.to_csv(f'{M1}/{year}.csv.gz', float_format='%.3f')


def carregar_hist(anos):
    ds = [pd.read_csv(f'{M1}/{y}.csv.gz', index_col=0, parse_dates=True) for y in anos]
    return pd.concat(ds)

def carregar_2026():
    d = json.load(open(os.path.join(RAIZ, 'data', 'mercado.json')))
    t = pd.to_datetime([l.split(',')[0] for l in d['csv'].split('\n')[1:] if l])
    o = d['ohlc']
    df = pd.DataFrame({'open': o['O'], 'high': o['H'], 'low': o['L'], 'close': o['C']}, index=t)
    df['spread'] = 0.25
    return df

def indicadores(df):
    c = df['close']
    def rs(rule):
        return df.resample(rule).agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    h2 = rs('2h'); d = h2.close.diff()
    up = d.clip(lower=0).ewm(alpha=1/14).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14).mean()
    rsi = (100 - 100/(1+up/dn)).shift(1)
    h1 = rs('1h'); pc = h1.close.shift(1)
    tr = pd.concat([h1.high-h1.low, (h1.high-pc).abs(), (h1.low-pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/14).mean().shift(1)
    atr_med = atr.rolling(24*20, min_periods=24*5).median()
    ema = h1.close.ewm(span=200).mean().shift(1)
    h1c = h1.close.shift(1)
    out = pd.DataFrame(index=df.index)
    # valores do último candle fechado, levados para cada barra menor
    out['rsi'] = rsi.reindex(df.index, method='ffill')
    out['atr'] = atr.reindex(df.index, method='ffill')
    out['atrmed'] = atr_med.reindex(df.index, method='ffill')
    out['ema'] = ema.reindex(df.index, method='ffill')
    out['h1c'] = h1c.reindex(df.index, method='ffill')
    return out.bfill().values.T

@nb.njit(cache=True)
def margem_ok(lots, ent, n, bal, novo, b, sp):
    """A corretora recusa a ordem se não houver margem livre (alavancagem 1:500)."""
    flut = 0.0; marg = 0.0
    for s in range(2):
        for k in range(n[s]):
            if s == 0: flut += lots[s, k]*100*(b - ent[s, k])
            else: flut += lots[s, k]*100*(ent[s, k] - b - sp)
            marg += lots[s, k]*100*b/500.0
    return marg + novo*100*b/500.0 <= bal + flut

@nb.njit(cache=True)
def simular(O, H, L, C, SP, RSI, ATR, ATRMED, EMA, H1C, hora, dow, ini, fim,
            modo, step_v, tp_v, mult, nmax, risco, lote_fixo, bal0,
            filtro_rsi, filtro_tend, filtro_vol, eq_stop, h_ini, h_fim, sexta_fecha, slip, nova_barra=0):
    # nova_barra=1: como o NextBarOpen do RedDragon, novos níveis só na abertura da vela,
    # no máximo um por vela e por lado, ao preço de abertura.
    # modo 2: passo/alvo em US$ fixos.
    # modo 0: passo/alvo em fração do preço (réplica). 1: em ATR(H1).
    # risco>0: lote pelo risco com stop da cesta um passo depois do último nível.
    # risco==0: lote fixo (lote_fixo por 1 de saldo inicial) e sem stop (só stop-out).
    bal = bal0; pico = bal0; ddmax = 0.0
    MAXN = 64
    lots = np.zeros((2, MAXN)); ent = np.zeros((2, MAXN)); n = np.zeros(2, np.int64)
    step = np.zeros(2); tp = np.zeros(2); stp = np.zeros(2); nxt = np.zeros(2)
    res = np.zeros(3000000); nres = 0; arruinou = 0
    pts = np.zeros(4)
    for i in range(ini, fim):
        sp = SP[i] + slip
        # NextBarOpen: um nível novo por vela, na abertura
        if nova_barra:
            for s in range(2):
                if n[s] == 0 or n[s] >= nmax: continue
                if s == 0 and O[i] + sp <= ent[s, n[s]-1] - step[s] and margem_ok(lots, ent, n, bal, lots[s, n[s]-1]*mult, O[i], sp):
                    lots[s, n[s]] = lots[s, n[s]-1]*mult; ent[s, n[s]] = O[i] + sp; n[s] += 1
                elif s == 1 and O[i] >= ent[s, n[s]-1] + step[s] and margem_ok(lots, ent, n, bal, lots[s, n[s]-1]*mult, O[i], sp):
                    lots[s, n[s]] = lots[s, n[s]-1]*mult; ent[s, n[s]] = O[i]; n[s] += 1
        # abre cestas no início da barra
        if ATR[i] > 0:
            for s in range(2):
                if n[s] > 0: continue
                if hora[i] < h_ini or hora[i] >= h_fim: continue
                if sexta_fecha and dow[i] == 4 and hora[i] >= 18: continue
                if filtro_rsi:
                    if s == 0 and RSI[i] > 80: continue
                    if s == 1 and RSI[i] < 20: continue
                if filtro_tend:
                    if s == 0 and H1C[i] < EMA[i]: continue
                    if s == 1 and H1C[i] > EMA[i]: continue
                if filtro_vol > 0 and ATRMED[i] > 0 and ATR[i] > filtro_vol*ATRMED[i]: continue
                if modo == 0:
                    st = step_v*O[i]; t = tp_v*O[i]
                elif modo == 2:
                    st = step_v; t = tp_v
                else:
                    st = step_v*ATR[i]; t = tp_v*ATR[i]
                if risco > 0:
                    soma = 0.0
                    for k in range(nmax): soma += mult**k*(nmax-k)
                    l0 = risco*bal/(100.0*soma*st)
                else:
                    l0 = lote_fixo*bal0
                if not (l0 > 0): continue
                e = O[i] + sp if s == 0 else O[i]
                lots[s, 0] = l0; ent[s, 0] = e; n[s] = 1
                step[s] = st; tp[s] = t
                stp[s] = (e - nmax*st) if s == 0 else (e + nmax*st)
                nxt[s] = e - st if s == 0 else e + st
        # caminho dentro da barra
        if C[i] >= O[i]:
            pts[0] = O[i]; pts[1] = L[i]; pts[2] = H[i]; pts[3] = C[i]
        else:
            pts[0] = O[i]; pts[1] = H[i]; pts[2] = L[i]; pts[3] = C[i]
        for q in range(1, 4):
            a = pts[q-1]; b = pts[q]
            for s in range(2):
                if n[s] == 0: continue
                # preço de execução do lado: compra fecha no bid, venda fecha no ask
                if s == 0:
                    if b < a:  # queda: novos níveis e stop
                        while n[s] > 0 and not nova_barra and b + sp <= nxt[s]:
                            if n[s] < nmax and margem_ok(lots, ent, n, bal, lots[s, n[s]-1]*mult, b, sp):
                                lots[s, n[s]] = lots[s, n[s]-1]*mult; ent[s, n[s]] = nxt[s]; n[s] += 1
                                nxt[s] -= step[s]
                            else:
                                break
                        if risco > 0 and b <= stp[s] - sp + sp:  # stop pelo bid
                            pnl = 0.0
                            for k in range(n[s]): pnl += lots[s, k]*100*(min(stp[s], a) - ent[s, k])
                            bal += pnl; res[nres] = pnl; nres += 1; n[s] = 0
                    else:
                        sl = 0.0; sp_ = 0.0
                        for k in range(n[s]): sl += lots[s, k]; sp_ += lots[s, k]*ent[s, k]
                        alvo = sp_/max(sl, 1e-12) + tp[s]
                        if b >= alvo:
                            pnl = 0.0
                            for k in range(n[s]): pnl += lots[s, k]*100*(alvo - ent[s, k])
                            bal += pnl; res[nres] = pnl; nres += 1; n[s] = 0
                else:
                    if b > a:
                        while n[s] > 0 and not nova_barra and b >= nxt[s]:
                            if n[s] < nmax and margem_ok(lots, ent, n, bal, lots[s, n[s]-1]*mult, b, sp):
                                lots[s, n[s]] = lots[s, n[s]-1]*mult; ent[s, n[s]] = nxt[s]; n[s] += 1
                                nxt[s] += step[s]
                            else:
                                break
                        if risco > 0 and b + sp >= stp[s]:
                            pnl = 0.0
                            for k in range(n[s]): pnl += lots[s, k]*100*(ent[s, k] - max(stp[s], a + sp))
                            bal += pnl; res[nres] = pnl; nres += 1; n[s] = 0
                    else:
                        sl = 0.0; sp_ = 0.0
                        for k in range(n[s]): sl += lots[s, k]; sp_ += lots[s, k]*ent[s, k]
                        alvo = sp_/max(sl, 1e-12) - tp[s]
                        if b + sp <= alvo:
                            pnl = 0.0
                            for k in range(n[s]): pnl += lots[s, k]*100*(ent[s, k] - alvo)
                            bal += pnl; res[nres] = pnl; nres += 1; n[s] = 0
            # patrimônio no ponto extremo
            flut = 0.0; marg = 0.0
            for s in range(2):
                for k in range(n[s]):
                    if s == 0: flut += lots[s, k]*100*(b - ent[s, k])
                    else: flut += lots[s, k]*100*(ent[s, k] - b - sp)
                    marg += lots[s, k]*100*b/500.0
            eq = bal + flut
            if eq > pico: pico = eq
            dd = 1 - eq/pico
            if dd > ddmax: ddmax = dd
            stopout = marg > 0 and eq < 0.5*marg
            prot = eq_stop > 0 and eq < (1-eq_stop)*bal and (n[0] + n[1]) > 0
            if stopout or prot or eq <= 0:
                bal = eq; res[nres] = flut; nres += 1; n[0] = 0; n[1] = 0
                if eq <= 0.1*bal0 or stopout:
                    return bal, ddmax, 1, res[:nres], i
        # sexta: fecha tudo antes do fim de semana
        if sexta_fecha and dow[i] == 4 and hora[i] == 20 and (n[0] + n[1]) > 0:
            flut = 0.0
            for s in range(2):
                for k in range(n[s]):
                    if s == 0: flut += lots[s, k]*100*(C[i] - ent[s, k])
                    else: flut += lots[s, k]*100*(ent[s, k] - C[i] - sp)
            bal += flut; res[nres] = flut; nres += 1; n[0] = 0; n[1] = 0
    # fecha o que sobrou no fim
    flut = 0.0
    for s in range(2):
        for k in range(n[s]):
            if s == 0: flut += lots[s, k]*100*(C[fim-1] - ent[s, k])
            else: flut += lots[s, k]*100*(ent[s, k] - C[fim-1] - SP[fim-1])
    bal += flut
    return bal, ddmax, arruinou, res[:nres], fim

class Dados:
    def __init__(self, df):
        self.df = df
        self.O, self.H, self.L, self.C = (df[c].values.astype(np.float64) for c in ('open', 'high', 'low', 'close'))
        self.SP = df['spread'].fillna(0.3).values.astype(np.float64)
        self.ind = [x.astype(np.float64) for x in indicadores(df)]
        self.hora = df.index.hour.values.astype(np.int64)
        self.dow = df.index.dayofweek.values.astype(np.int64)
        self.idx = df.index

    def rodar(self, ini=0, fim=None, **p):
        fim = len(self.C) if fim is None else fim
        a = dict(modo=1, step_v=1.0, tp_v=1.0, mult=1.0, nmax=6, risco=0.02, lote_fixo=0.0, bal0=10000.0,
                 filtro_rsi=0, filtro_tend=0, filtro_vol=0.0, eq_stop=0.0, h_ini=0, h_fim=24, sexta_fecha=0, slip=0.05, nova_barra=0)
        a.update(p)
        return simular(self.O, self.H, self.L, self.C, self.SP, *self.ind, self.hora, self.dow, ini, fim,
                       a['modo'], a['step_v'], a['tp_v'], a['mult'], a['nmax'], a['risco'], a['lote_fixo'], a['bal0'],
                       a['filtro_rsi'], a['filtro_tend'], a['filtro_vol'], a['eq_stop'], a['h_ini'], a['h_fim'],
                       a['sexta_fecha'], a['slip'], a['nova_barra'])


# Réplica: lote do .set do RedDragon (FixedLot1 = 0,1); pip = US$0,10 é suposição
REPLICA = dict(modo=0, step_v=2.2/4300, tp_v=2.0/4300, mult=1.59, nmax=40, risco=0, filtro_rsi=1)
MELHORADA = dict(modo=1, step_v=3, tp_v=2, mult=1.0, nmax=5, risco=0.01, filtro_tend=1, filtro_vol=2.0,
                 eq_stop=0.05, sexta_fecha=1)

def met(r, bal0=10000.0):
    res = r[3]; g = res[res > 0].sum(); l = -res[res < 0].sum()
    return dict(ret=max(r[0]/bal0 - 1, -1), dd=min(r[1], 1), ruina=r[2], n=len(res), pf=g/max(l, 1e-9))

def fmt(m):
    return '%+.0f%% dd %.0f%% PF %.2f n %d' % (m['ret']*100, m['dd']*100, m['pf'], m['n'])

def varrer():
    A = Dados(carregar_hist(range(2011, 2015))); B = Dados(carregar_hist(range(2015, 2019))); Z = Dados(carregar_2026())
    rows = []
    for mult, nmax, st, tp, tend, vol in itertools.product((1.0, 1.2, 1.4, 1.59), (3, 5, 8, 12), (0.5, 1, 2, 3),
                                                          (0.5, 1, 2), (0, 1), (0, 2.0)):
        p = dict(modo=1, step_v=st, tp_v=tp, mult=mult, nmax=nmax, risco=0.02, filtro_tend=tend, filtro_vol=vol)
        rows.append((p, met(A.rodar(**p)), met(B.rodar(**p)), met(Z.rodar(**p))))
    rows.sort(key=lambda x: -x[1]['pf'])
    print('melhores pelo PF de 2011-2014 | 2015-2018 | 2026 (2% por cesta)')
    for p, a, b, z in rows[:10]:
        print({k: p[k] for k in ('mult', 'nmax', 'step_v', 'tp_v', 'filtro_tend', 'filtro_vol')}, fmt(a), '|', fmt(b), '|', fmt(z))
    for i, nome in ((1, '2011-2014'), (2, '2015-2018'), (3, '2026')):
        print(nome, 'variantes com lucro: %d de %d' % (sum(r[i]['ret'] > 0 for r in rows), len(rows)))

def janelas(D, meses=3):
    idx = D.idx; dow = idx.dayofweek
    seg = np.where((dow == 0) & np.r_[True, dow[1:] != dow[:-1]])[0]
    out = []
    for a in seg:
        fimt = idx[a] + pd.DateOffset(months=meses)
        if fimt > idx[-1]: break
        out.append((a, idx.searchsorted(fimt)))
    return out

def ruina():
    H = Dados(carregar_hist(range(2011, 2019))); Z = Dados(carregar_2026())
    V = {'Réplica RedDragon (0,01 lote por US$2 mil)': dict(REPLICA, lote_fixo=0.01/2000),
         'Réplica + proteção de equity 10%': dict(REPLICA, lote_fixo=0.01/2000, eq_stop=0.10),
         'GradeProtegida (padrão do .mq5)': MELHORADA}
    for nome, p in V.items():
        for lab, D in (('2011-18', H), ('2026', Z)):
            R = []; DD = []; RU = []
            for a, b in janelas(D):
                r = D.rodar(ini=a, fim=b, bal0=10000.0, **p)
                R.append(max(r[0]/1e4 - 1, -1)); DD.append(min(r[1], 1)); RU.append(bool(r[2]))
            R = np.array(R); DD = np.array(DD); RU = np.array(RU)
            print(f'{nome} [{lab}] janelas={len(R)} quebrou={RU.mean():.0%} perda>30%={(R < -0.3).mean():.0%} '
                  f'com lucro={(R > 0).mean():.0%} ret mediano={np.median(R):+.1%} queda máx mediana={np.median(DD):.0%} p95={np.percentile(DD, 95):.0%}')
    for y in list(range(2011, 2019)) + [2026]:
        D = Dados(carregar_2026() if y == 2026 else carregar_hist([y]))
        print(y, 'GradeProtegida', fmt(met(D.rodar(bal0=1e4, **MELHORADA))))

if __name__ == '__main__':
    if len(sys.argv) > 3 and sys.argv[1] == 'converter':
        converter(sys.argv[2], sys.argv[3])
    elif len(sys.argv) > 1 and sys.argv[1] == 'varrer':
        varrer()
    else:
        ruina()
