#!/usr/bin/env python3
"""Pesquisa do Blue Eagle (robô 2): as regras fixas do Blue Dragon 1.0 em 30 pares de forex (17/12/2026).

Pergunta: a mesma lógica do Blue Dragon 1.0 (= 0.10) funciona em pares de moedas, e os
resultados andam separados do ouro? Nenhum parâmetro é otimizado por par.

Regras (iguais às da 1.0): vela H4 em hora do servidor (Nova York + 7 h, como a Pepperstone);
compra quando o fechamento passa a máxima das 20 velas anteriores, venda quando passa a mínima;
entra na abertura da vela seguinte; stop 2 ATR(14) (média simples do TR, como o iATR); alvo 3x o
stop; zero a zero quando uma vela H4 fecha 1x o risco a favor, com folga de 30 pontos; 1 posição
por par. Dentro de cada vela M5 vale o pior caso (stop antes do alvo).

Custos: spread de cada vela M5 da Dukascopy (mediana dos ticks; compra entra e sai pelo ask);
comissão Razor de US$3,50 por lote por lado (US$7 ida e volta ~ 0,007% do valor); swap por noite
como fração anual do valor da posição, igual para compra e venda (cenário base -1% ao ano,
testado também 0% e -3%), triplo na virada de quarta para quinta. O swap real depende dos juros
de cada moeda e muda no tempo: o Testador do MT5 usa o swap de hoje para todo o histórico.

Dados: ticks Dukascopy de github.com/FX-Data/FX-Data-<PAR>-DS (um branch por ano), 2011-2018,
convertidos para M5 em data/historico_fx_m5/ (fora do git).

Uso:
  git clone --depth 1 -b EURUSD-2015 https://github.com/FX-Data/FX-Data-EURUSD-DS PASTA
  python3 tools/pesquisa_blueeagle.py converter PASTA EURUSD 2015     (um par e ano por vez; apague o clone depois)
  python3 tools/pesquisa_blueeagle.py rodar       # cada par: 2011-14 (escolha) e 2015-18 (conferência), 3 cenários de swap
  python3 tools/pesquisa_blueeagle.py variantes   # H4/D1 x canal 20/55, iguais para todos os pares, e a vantagem bruta
  python3 tools/pesquisa_blueeagle.py carteira    # todos os pares numa conta, travas de posições/moeda, correlação com o ouro

Resultado (17/12/2026): não passou. Ver presets/VERSOES_BlueEagle.md.
"""
import os, sys, glob, json, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DIR = os.environ.get('FX_M5', os.path.join(RAIZ, 'data', 'historico_fx_m5'))
ANOS = range(2011, 2019)
MAJORS = ['EURUSD', 'USDJPY', 'GBPUSD', 'AUDUSD', 'USDCAD', 'USDCHF', 'NZDUSD']
CRUZADOS = ['EURGBP', 'EURJPY', 'EURAUD', 'EURCAD', 'EURCHF', 'EURNZD', 'GBPJPY', 'GBPAUD', 'GBPCAD',
            'GBPCHF', 'GBPNZD', 'AUDJPY', 'AUDCAD', 'AUDCHF', 'AUDNZD', 'NZDJPY', 'NZDCAD', 'NZDCHF',
            'CADJPY', 'CADCHF', 'CHFJPY']
NORDICOS = ['USDSEK', 'USDNOK']
PARES = MAJORS + CRUZADOS + NORDICOS          # 30
COMISSAO = 0.00007                            # US$7 por lote ida e volta / US$100 mil
SW_OURO = (-0.748, 0.264)                     # US$ por onça por noite (Testador da 1.0, dez/2026)


def converter(root, par, ano):
    import polars as pl
    fs = [f for f in sorted(glob.glob(f'{root}/{par}/{ano}/*/*.csv')) if os.path.getsize(f) > 0]
    sch = {'t': pl.Utf8, 'bid': pl.Float64, 'ask': pl.Float64, 'v1': pl.Float64, 'v2': pl.Float64}
    df = pl.concat([pl.scan_csv(f, has_header=False, schema=sch) for f in fs])
    df = df.with_columns(pl.col('t').str.strptime(pl.Datetime('ms'), '%Y.%m.%d %H:%M:%S%.3f')).sort('t')
    o = df.group_by_dynamic('t', every='5m').agg([
        pl.col('bid').first().alias('open'), pl.col('bid').max().alias('high'),
        pl.col('bid').min().alias('low'), pl.col('bid').last().alias('close'),
        (pl.col('ask') - pl.col('bid')).median().alias('spread')]).collect()
    os.makedirs(DIR, exist_ok=True)
    o.write_parquet(f'{DIR}/{par}_{ano}.parquet')


def carregar(par):
    ds = [pd.read_parquet(f'{DIR}/{par}_{a}.parquet') for a in ANOS if os.path.exists(f'{DIR}/{par}_{a}.parquet')]
    df = pd.concat(ds).set_index('t').sort_index()
    if par == 'XAUUSD':
        df[['open', 'high', 'low', 'close', 'spread']] *= 100
    df.index = df.index.tz_localize('UTC').tz_convert('America/New_York').tz_localize(None) + pd.Timedelta(hours=7)
    return df


def preparar(m, N=20, atrp=14, tf='4h'):
    h = m.resample(tf).agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(atrp).mean()
    hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1)
    sig = np.where(h.close > hi, 1, np.where(h.close < lo, -1, 0))
    prox = pd.DataFrame({'sig': sig, 'atr': atr.values, 'c': h.close.values}, index=h.index).shift(1)
    idx = m.index.floor(tf)
    nova = np.r_[True, idx[1:] != idx[:-1]]
    p = prox.reindex(idx)
    dia = np.asarray((m.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64)
    spr = m.spread.fillna(m.spread.median()).values
    return dict(O=m.open.values, H=m.high.values, L=m.low.values, C=m.close.values, S=spr, nova=nova,
                sig=np.nan_to_num(p.sig.values).astype(np.int64), atr=np.nan_to_num(p.atr.values),
                hc=np.nan_to_num(p.c.values), dia=dia, wd=m.index.dayofweek.values.astype(np.int64), idx=m.index)


MULT = np.array([1.0, 1.0, 1.0, 3.0, 1.0, 0.0, 0.0])   # pelo dia que começa: segunda cobra a noite de sexta, quinta cobra 3 noites


@nb.njit(cache=True)
def sim(O, H, L, C, S, nova, sig, atr, hc, dia, wd, mult, k, rr, be, folga, com, swl_f, sws_f, swl_a, sws_a):
    """Uma posição por vez. Saída: [barra_in, barra_out, lado, R, R_swap, tipo] (tipo 0 stop, 1 alvo, 2 zero, 5 fim)."""
    n = len(C); out = np.zeros((20000, 6)); m = 0
    lado = 0; e = 0.0; sl = 0.0; tp = 0.0; d = 0.0; sw = 0.0; bz = False; ib = 0
    for i in range(n):
        if lado != 0 and i > 0 and dia[i] != dia[i - 1]:
            px = (swl_f * O[i] + swl_a) if lado == 1 else (sws_f * O[i] + sws_a)
            sw += px * mult[wd[i]] / d
        if nova[i]:
            if lado != 0 and not bz and (hc[i] - e) * lado >= be * d:
                sl = e + lado * folga; bz = True
            if lado == 0 and sig[i] != 0 and atr[i] > 0:
                lado = sig[i]; d = k * atr[i]
                e = O[i] + S[i] if lado == 1 else O[i]
                sl = e - lado * d; tp = e + lado * rr * d; sw = 0.0; bz = False; ib = i
        if lado != 0:
            if lado == 1:
                o_ = O[i]; h_ = H[i]; l_ = L[i]
            else:
                o_ = O[i] + S[i]; h_ = H[i] + S[i]; l_ = L[i] + S[i]
            sai = 0.0; tipo = -1
            if (lado == 1 and o_ <= sl) or (lado == -1 and o_ >= sl): sai = o_; tipo = 0
            elif (lado == 1 and l_ <= sl) or (lado == -1 and h_ >= sl): sai = sl; tipo = 0
            elif (lado == 1 and h_ >= tp) or (lado == -1 and l_ <= tp): sai = tp; tipo = 1
            if tipo >= 0:
                if tipo == 0 and bz: tipo = 2
                r = (sai - e) * lado / d - com * e / d + sw
                out[m, 0] = ib; out[m, 1] = i; out[m, 2] = lado; out[m, 3] = r; out[m, 4] = sw; out[m, 5] = tipo; m += 1
                lado = 0
    if lado != 0:
        r = (C[n - 1] - e) * lado / d - com * e / d + sw
        out[m, 0] = ib; out[m, 1] = n - 1; out[m, 2] = lado; out[m, 3] = r; out[m, 4] = sw; out[m, 5] = 5; m += 1
    return out[:m]


def ponto(par):
    return 0.001 if par.endswith('JPY') else (0.01 if par == 'XAUUSD' else 0.00001)


def rodar(par, d, swap_ano=-0.01, com=COMISSAO):
    if par == 'XAUUSD':   # swap do Testador (US$ fixo por onça), como no motor da 1.1
        args = (0.0, 0.0, SW_OURO[0], SW_OURO[1])
    else:
        f = swap_ano / 360.0
        args = (f, f, 0.0, 0.0)
    o = sim(d['O'], d['H'], d['L'], d['C'], d['S'], d['nova'], d['sig'], d['atr'], d['hc'], d['dia'], d['wd'],
            MULT,
            2.0, 3.0, 1.0, 30 * ponto(par), com, *args)
    df = pd.DataFrame(o, columns=['ib', 'is', 'lado', 'R', 'Rsw', 'tipo'])
    df['t_in'] = d['idx'][df.ib.astype(int)]; df['t_out'] = d['idx'][df['is'].astype(int)]
    df['par'] = par
    return df


def resumo(df):
    if len(df) == 0: return dict(n=0, er=0.0, pf=0.0, soma=0.0)
    g = df.R[df.R > 0].sum(); l = -df.R[df.R < 0].sum()
    return dict(n=len(df), er=df.R.mean(), pf=g / l if l > 0 else 9.9, soma=df.R.sum())


def carteira(ops, risco=0.005, maxpos=0, maxmoeda=0):
    """Junta as operações de vários pares por horário, como o Blue Eagle faz numa conta só.
    Entrada recusada se já há maxpos posições abertas, ou se passaria de maxmoeda posições apostando
    na mesma moeda no mesmo sentido (0 = sem trava). Saldo composto, risco fixo sobre o saldo da entrada.
    Devolve métricas, as operações aceitas e o saldo no fim de cada dia em que algo fechou."""
    ops = ops.sort_values(['t_in', 'par']).reset_index(drop=True)
    ev = [(t, 1, i) for i, t in enumerate(ops.t_in)] + [(t, 0, i) for i, t in enumerate(ops.t_out)]
    ev.sort(key=lambda x: (x[0], x[1]))
    R = ops.R.values; par = ops.par.values; lado = ops.lado.values.astype(int)
    B = 1.0; pico = 1.0; dd = 0.0; abertas = {}; aceitas = []; curva = {}; exp = {}
    for t, tipo, i in ev:
        b, q, s = par[i][:3], par[i][3:], lado[i]
        if tipo == 1:
            if maxpos and len(abertas) >= maxpos: continue
            if maxmoeda and (exp.get((b, s), 0) >= maxmoeda or exp.get((q, -s), 0) >= maxmoeda): continue
            abertas[i] = risco * B
            exp[(b, s)] = exp.get((b, s), 0) + 1; exp[(q, -s)] = exp.get((q, -s), 0) + 1
        elif i in abertas:
            B += abertas.pop(i) * R[i]; aceitas.append(i)
            exp[(b, s)] -= 1; exp[(q, -s)] -= 1
            pico = max(pico, B); dd = max(dd, 1 - B / pico)
            curva[t.normalize()] = B
    sel = ops.loc[sorted(aceitas)]
    c = pd.Series(curva).sort_index()
    return dict(n=len(sel), er=sel.R.mean() if len(sel) else 0.0, ret=B - 1, dd=dd), sel, c


def principal():
    cache = '/tmp/blueeagle_ops.pkl'
    cen = {'base': -0.01, 'sem_swap': 0.0, 'swap3': -0.03}
    if os.path.exists(cache):
        T = pickle.load(open(cache, 'rb'))
    else:
        T = {c: [] for c in cen}
        for par in PARES + ['XAUUSD']:
            d = preparar(carregar(par))
            for c, s in cen.items():
                T[c].append(rodar(par, d, s))
            print(par, 'ok', flush=True)
        T = {c: pd.concat(v, ignore_index=True) for c, v in T.items()}
        pickle.dump(T, open(cache, 'wb'))
    return T


def variantes():
    rows = []
    for par in PARES:
        m = carregar(par)
        for tf in ['4h', '1D']:
            for N in [20, 55]:
                d = preparar(m, N, 14, tf)
                o = rodar(par, d, -0.01); o['ano'] = o.t_in.dt.year
                d0 = dict(d); d0['S'] = np.zeros_like(d['S'])
                bruto = rodar(par, d0, 0.0, com=0.0).R.mean()
                a = o[o.ano <= 2014]; b = o[o.ano >= 2015]
                rows.append(dict(par=par, tf=tf, N=N, nA=len(a), rA=a.R.mean(), nB=len(b), rB=b.R.mean(), bruto=bruto))
    df = pd.DataFrame(rows)
    g = df.groupby(['tf', 'N'])
    print(g[['nA', 'rA', 'nB', 'rB', 'bruto']].mean().round(3))
    print(g.apply(lambda x: pd.Series(dict(posA=(x.rA > 0).sum(), posB=(x.rB > 0).sum(), ambos=((x.rA > 0) & (x.rB > 0)).sum()))))


def relatorio_carteira(T):
    ops = T['base']; fx = ops[ops.par != 'XAUUSD']; au = ops[ops.par == 'XAUUSD']
    for nome, f, a in [('2011-14', 2011, 2014), ('2015-18', 2015, 2018)]:
        sub = fx[(fx.t_in.dt.year >= f) & (fx.t_in.dt.year <= a)]
        for mp, mm in [(0, 0), (8, 3), (5, 2)]:
            m, _, _ = carteira(sub, 0.005, mp, mm)
            print(nome, f'máx {mp} posições/{mm} por moeda, risco 0,5%:', {k: round(float(v), 3) for k, v in m.items()})
    mfx = fx.groupby(fx.t_out.dt.to_period('M')).R.sum(); mau = au.groupby(au.t_out.dt.to_period('M')).R.sum()
    j = pd.concat([mfx, mau], axis=1, keys=['fx', 'ouro']).fillna(0)
    print('correlação mensal (R somado) carteira de forex x Blue Dragon no ouro:', round(j.corr().iloc[0, 1], 3))


if __name__ == '__main__':
    if sys.argv[1] == 'converter':
        converter(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1] == 'variantes':
        variantes()
    elif sys.argv[1] == 'carteira':
        relatorio_carteira(principal())
    elif sys.argv[1] == 'rodar':
        T = principal()
        for c, ops in T.items():
            ops['ano'] = ops.t_in.dt.year
            print('\n==', c)
            for par, g in ops.groupby('par'):
                a = resumo(g[g.ano <= 2014]); b = resumo(g[g.ano >= 2015])
                print(f"{par} 2011-14 n={a['n']:3d} {a['er']:+.3f}R PF {a['pf']:.2f} | 2015-18 n={b['n']:3d} {b['er']:+.3f}R PF {b['pf']:.2f}")
