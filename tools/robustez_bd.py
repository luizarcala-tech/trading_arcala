"""Bateria de robustez do Blue Dragon 1.14 (28/12/2026, pedido do dono): os 6 testes
walk-forward, Monte Carlo, parâmetro, preço, só entrada e só saída.

Regras testadas = preset Demo (canal 20, ATR 14, stop 2 ATR, alvo 3x, zero a zero 1R, trava 1,25R -> 0,5R,
2 posições, a somada com metade do risco, mão F com base 0,75% = 0,375/0,75/1,5%).
Motor: motor_bd11.sim (pior caso dentro da vela M5, swap do Testador, spread 0,25 a US$4000).

RÉGUA, escrita ANTES de rodar (CAGR/queda sempre com a mão da demo):
 1 walk-forward  treino de 4 anos, prova no ano seguinte (2015-16 em diante), 320 combinações.
                 PASSA se a soma das provas é positiva, >= 60% dos anos de prova positivos e eficiência
                 (CAGR da prova / CAGR do treino) >= 50%.
 2 Monte Carlo   sobre as operações reais do Testador 2017-26 (e do motor 2011-26), 10.000 sorteios.
                 PASSA se chance de terminar no prejuízo < 5% e queda do pior 5% <= 1,5x a queda histórica.
 3 parâmetro     todos os números mexidos juntos até ±20%, 1.000 sorteios.
                 PASSA se >= 90% lucram em 2011-26, >= 80% lucram nas duas metades, e a mediana do CAGR >= 50% do atual.
 4 preço         ruído no preço de 5%, 10% e 20% do ATR H4 (200 históricos cada) e outros começos da vela H4.
                 PASSA se no ruído de 10% >= 90% lucram e a mediana do CAGR >= 50% do sem ruído, e todos os fusos lucram.
 5 só entrada    as entradas do robô contra as mesmas entradas deslocadas no tempo (mesmo ano, mesmo número de
                 compras e vendas). PASSA se ganha de >= 95% dos sorteios.
 6 só saída      as mesmas entradas, com a saída do robô contra saídas sorteadas com a mesma duração.
                 PASSA se ganha de >= 95% dos sorteios; e a saída do robô com entradas sorteadas mostra se ela ganha sozinha.

Uso: python3 tools/robustez_bd.py {base|wf|mc|par|preco|entrada|saida} PASTA_SAIDA
"""
import os, sys, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
from concurrent.futures import ProcessPoolExecutor as PE
import motor_bd11 as M

PADRAO = dict(N=20, atrp=14, k=2.0, rr=3.0, be=1.0, tr=1.25, tn=0.5, ema=200, l1=2.0, l2=5.0, mao=(.375, .75, 1.5), rc=0.5)
PER = {'2011-26': ('2011-05-20', '2026-12-17'), '2011-18': ('2011-05-20', '2019-01-01'), '2019-26': ('2019-01-01', '2026-12-17'),
       '2017-26': ('2017-01-01', '2026-12-17')}

def anos(a, b): return (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25

def base_dados(m, h4=None):
    """Tudo que não depende dos parâmetros: M5, H4 e a posição da última vela H4 fechada antes de cada M5."""
    b5 = M.ohlc(m, '5min'); h = M.ohlc(m, '4h')
    if h4 is not None: h = pd.concat([h[h.index < h4.index[0]], h4])
    fl = b5.index.floor('4h'); nova = np.r_[True, fl[1:] != fl[:-1]]
    pos = h.index.get_indexer(fl) - 1                       # vela fechada anterior; -2 = sem vela
    dia = np.asarray((b5.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64)
    return dict(O=b5.open.values, H=b5.high.values, L=b5.low.values, C=b5.close.values, nova=nova, pos=pos, dia=dia,
                wd=b5.index.dayofweek.values.astype(np.int64), idx=b5.index, h=h, fim=np.zeros(len(b5), np.int64))

def carregar():
    return base_dados(pd.read_csv(M.M5_COMPLETO, index_col=0, parse_dates=True), M.h4_corretora())

def ind(h, N, atrp, ema):
    c = h.close; pc = c.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    A = tr.rolling(atrp).mean().values
    hi = h.high.rolling(N).max().shift(1).values; lo = h.low.rolling(N).min().shift(1).values; c = c.values
    sig = np.where(c > hi, 1, np.where(c < lo, -1, 0)).astype(np.int64)
    E = h.close.ewm(span=ema, adjust=False).mean().values
    with np.errstate(all='ignore'): forca = (c - E) / A
    return sig, np.nan_to_num(A), c, np.nan_to_num(forca)

def rodar(B, p=None, sig=None, swap='testador', spr=0.25, **kw):
    """Operações com a coluna f = % de risco (mão da demo). sig: sinais H4 no lugar dos do robô."""
    q = dict(PADRAO); q.update(p or {}); q.update(kw)
    s0, A, hc, fo = ind(B['h'], int(q['N']), int(q['atrp']), int(q['ema']))
    if sig is not None: s0 = sig
    ps = B['pos']; ok = ps >= 0
    g = lambda v: np.where(ok, v[np.maximum(ps, 0)], 0)
    sc, sv, prop = {'testador': (M.SW_COMPRA, M.SW_VENDA, False), 'nenhum': (0., 0., False), 'proporcional': (M.SW_COMPRA, M.SW_VENDA, True)}[swap]
    o = M.sim(B['O'], B['H'], B['L'], B['C'], B['nova'], g(s0).astype(np.int64), g(A).astype(float), g(hc).astype(float), B['dia'], B['wd'], M.MULT,
              float(q['k']), float(q['rr']), float(q['be']), 0.30, spr, sc, sv, prop, 2, 0, 0, 0, 0.01, 0, 0, 0.0, float(q['rc']),
              float(q['tr']), float(q['tn']), 0.0, 0, 0, 0, B['fim'])
    o = o[np.argsort(o[:, 1], kind='stable')]
    ib = o[:, 0].astype(int); x = fo[np.maximum(ps[ib], 0)] * o[:, 2]
    m = q['mao']; mao = np.where(x < q['l1'], m[0], np.where(x < q['l2'], m[1], m[2])) / 100
    camada = o[:, 8] / 0.01
    return pd.DataFrame(dict(ib=ib, is_=o[:, 1].astype(int), lado=o[:, 2].astype(int), R=o[:, 3], Rp=o[:, 4], Rsw=o[:, 5], tipo=o[:, 6].astype(int),
                             cam=camada, f=mao * camada, forca=x, t_in=B['idx'][ib], t_out=B['idx'][o[:, 1].astype(int)]))

@nb.njit(cache=True)
def curva(ib, is_, R, f):
    """is_ ordenado. Saldo composto com o risco sobre o saldo na entrada; devolve saldo final, queda, ganho e perda em dinheiro."""
    n = len(ib); oi = np.argsort(ib, kind='mergesort'); st = np.zeros(n); B = 1.0; pk = 1.0; dd = 0.0; j = 0; g = 0.0; l = 0.0
    for i in range(n):
        while j < n and ib[oi[j]] <= is_[i]:
            st[oi[j]] = f[oi[j]] * B; j += 1
        v = st[i] * R[i]; B += v
        if v > 0: g += v
        else: l -= v
        if B > pk: pk = B
        if 1 - B / pk > dd: dd = 1 - B / pk
    return B, dd, g, l

def med(df, a, b, sai_antes=False, fixo=None):
    x = df[(df.t_in >= a) & (df.t_in < b)]
    if sai_antes: x = x[x.t_out < b]
    if len(x) == 0: return dict(n=0, R=0., ret=0., cagr=0., dd=0., pf=0.)
    f = x.f.values if fixo is None else x.cam.values * fixo
    B, dd, g, l = curva(x.ib.values, x.is_.values, x.R.values, f)
    return dict(n=len(x), R=x.R.mean(), ret=(B - 1) * 100, cagr=(max(B, 1e-9) ** (1 / anos(a, b)) - 1) * 100, dd=dd * 100, pf=g / l if l > 0 else 9.9)

def todos(df, **k): return {p: med(df, *v, **k) for p, v in PER.items()}
def linha(n, t): return f'{n:34s} ' + ' | '.join(f"{p} n{r['n']:4d} {r['R']:+.3f}R {r['cagr']:+5.1f}%/a q{r['dd']:4.1f} pf{r['pf']:.2f}" for p, r in t.items())

# ---------------------------------------------------------------- base
def base(B, S):
    d = rodar(B); d.to_pickle(f'{S}/base.pkl'); r = {}
    for nome, k in {'1.14 (swap do Testador)': {}, 'swap proporcional': dict(swap='proporcional'), 'sem swap': dict(swap='nenhum'),
                    'custo x2': dict(spr=.5), 'custo x3': dict(spr=.75), 'custo x4': dict(spr=1.0)}.items():
        r[nome] = todos(rodar(B, **k)); print(linha(nome, r[nome]))
    r['por ano'] = {y: med(d, f'{y}-01-01', f'{y+1}-01-01')['ret'] for y in range(2012, 2027)}; print(r['por ano'])
    r['por lado'] = {n: med(d[d.lado == s], *PER['2011-26']) for n, s in (('compras', 1), ('vendas', -1))}; print(r['por lado'])
    return r

# ---------------------------------------------------------------- 1 walk-forward
def _wf(a):
    B = G; N, k, rr, tr, mao = a
    d = rodar(B, dict(N=N, k=k, rr=rr, tr=tr, mao=mao)); o = {}
    for T in (3, 4, 5):
        for y in range(2015 if T == 3 else 2015 + T - 3, 2027):
            ini = f'{y-T}-01-01' if y - T >= 2012 else '2011-05-20'
            o[(T, y, 't')] = med(d, ini, f'{y}-01-01', sai_antes=True); o[(T, y, 'p')] = med(d, f'{y}-01-01', f'{y+1}-01-01' if y < 2026 else '2026-12-17')
    return a, o

def wf(B, S):
    grade = list(itertools.product((10, 20, 30, 40, 55), (1.5, 2., 2.5, 3.), (2., 3., 4., 5.), (0., 1.25), ((.375, .75, 1.5), (.75, .75, .75))))
    with PE(4) as ex: R = list(ex.map(_wf, grade, chunksize=8))
    pd.to_pickle(R, f'{S}/wf.pkl'); atual = (20, 2., 3., 1.25, (.375, .75, 1.5)); D = dict(R); out = {}
    for T in (3, 4, 5):
        ys = sorted({k[1] for k in R[0][1] if k[0] == T})
        for crit in ('cagr/queda', 'cagr'):
            L = []
            for y in ys:
                nota = lambda a: D[a][(T, y, 't')]['cagr'] / (max(D[a][(T, y, 't')]['dd'], 5) if crit != 'cagr' else 1)
                e = max(grade, key=nota); t, p = D[e][(T, y, 't')], D[e][(T, y, 'p')]
                todas = np.array([D[a][(T, y, 'p')]['ret'] for a in grade])
                L.append(dict(ano=y, escolhida=str(e[:4]) + ('F' if e[4][0] < .5 else 'fixa'), treino_cagr=t['cagr'], prova=p['ret'], prova_dd=p['dd'], prova_n=p['n'],
                              atual=D[atual][(T, y, 'p')]['ret'], mediana=np.median(todas), posto=(todas < p['ret']).mean() * 100))
            x = pd.DataFrame(L); acc = lambda c: ((1 + x[c] / 100).prod() ** (1 / len(x)) - 1) * 100
            r = dict(cagr_prova=acc('prova'), cagr_atual=acc('atual'), cagr_mediana=acc('mediana'), cagr_treino=x.treino_cagr.mean(), eficiencia=acc('prova') / x.treino_cagr.mean() * 100,
                     anos_pos=int((x.prova > 0).sum()), anos=len(x), atual_pos=int((x.atual > 0).sum()), posto_medio=x.posto.mean(), tabela=L)
            out[f'{T}a {crit}'] = r; print(f'== treino {T} anos, escolha por {crit}:', {k: round(v, 1) for k, v in r.items() if k != 'tabela'})
            if T == 4: print(x.round(1).to_string())
    return out

# ---------------------------------------------------------------- 2 Monte Carlo
def ops_mt5(arq='/mnt/project-files/robos/painel/relatorios/BlueDragon_v1.12_Teste5_FaixasF075_H4_2017-2026_50mil.xlsx'):
    sys.path.insert(0, '/mnt/project-files/robos/painel'); from parear_posicoes import parear
    v = pd.read_excel(arq, header=None); c = v[0].astype(str); io = c[c == 'Ordens'].index[0]; it = c[c == 'Transações'].index[0]
    o = v.iloc[io + 2:it].copy(); o.columns = list(v.iloc[io + 1]); o = o[o['Ordem'].notna()]
    d = v.iloc[it + 2:].copy(); d.columns = list(v.iloc[it + 1]); d = d[d['Oferta'].notna()]
    p = parear(d, o[o['Comentário'].astype(str).str.startswith('BlueDragon')])
    ev = sorted([(t, 1, i) for i, t in enumerate(p.t_in)] + [(t, 0, i) for i, t in enumerate(p.t_out)]); S = 50000.; f = np.zeros(len(p))
    for t, k, i in ev:
        if k: f[i] = p.risco[i] / S
        else: S += p.liq[i]
    p['f'] = f; print('MT5: posições', len(p), 'lucro', round(p.liq.sum()), 'saldo final', round(S)); return p.sort_values('t_out').reset_index(drop=True)

def _dd(M_):   # M_: sorteios x operações, retorno por operação em fração do saldo
    E = np.cumprod(1 + M_, axis=1); E = np.c_[np.ones(len(E)), E]; pk = np.maximum.accumulate(E, axis=1); return E[:, -1], (1 - E / pk).max(1)

def mc(B, S, n=10000):
    out = {}; rng = np.random.default_rng(114)
    dm = pd.read_pickle(f'{S}/base.pkl'); p = ops_mt5()
    for nome, x, an in (('MT5 2017-26', p, anos('2017-01-01', '2026-12-15')), ('motor 2011-26', dm, anos(*PER['2011-26']))):
        r = (x.f * x.R).values; k = len(r); f0, d0 = _dd(r[None]); o = dict(n=k, ret=(f0[0] - 1) * 100, dd=d0[0] * 100, por_ano=k / an)
        q = lambda v, ps=(5, 50, 95): [round(float(np.percentile(v, z)), 1) for z in ps]
        def reg(nm, X, yrs):
            fi, dd = _dd(X); o[nm] = dict(cagr=q((np.maximum(fi, 1e-9) ** (1 / yrs) - 1) * 100), dd=q(dd * 100, (5, 50, 95, 99)), prejuizo=float((fi < 1).mean() * 100),
                                          dd30=float((dd > .30).mean() * 100), dd40=float((dd > .40).mean() * 100)); print(nome, nm, o[nm])
        print(nome, o)
        reg('ordem sorteada', np.stack([rng.permutation(r) for _ in range(n)]), an)
        reg('reposição', r[rng.integers(0, k, (n, k))], an)
        b = 20; ix = (rng.integers(0, k, (n, k // b + 1))[:, :, None] + np.arange(b)).reshape(n, -1)[:, :k] % k; reg('reposição em blocos de 20', r[ix], an)
        reg('pula 10% das operações', np.where(rng.random((n, k)) < .1, 0, r), an)
        s = np.sort(r)
        for c in (5, 10, 20): o[f'sem as {c} melhores'] = float((np.prod(1 + s[:-c]) - 1) * 100); print(nome, f'sem as {c} melhores', round(o[f'sem as {c} melhores'], 1))
        for m_ in (3, 6, 12, 24, 36):
            kk = int(round(k / an * m_ / 12)); ix = (rng.integers(0, k, (n, kk // b + 1))[:, :, None] + np.arange(b)).reshape(n, -1)[:, :kk] % k; reg(f'{m_} meses', r[ix], m_ / 12)
        out[nome] = o
        if nome[0] == 'M': np.save(f'{S}/mc_curvas.npy', np.cumprod(1 + r[(rng.integers(0, k, (400, k // b + 1))[:, :, None] + np.arange(b)).reshape(400, -1)[:, :k] % k], axis=1)); np.save(f'{S}/mc_real.npy', np.cumprod(1 + r))
    return out

# ---------------------------------------------------------------- 3 parâmetro
NUM = ['N', 'atrp', 'k', 'rr', 'be', 'tr', 'tn', 'ema', 'l1', 'l2', 'rc']
def _par(p): return p, {k: v for k, v in todos(rodar(G, p)).items()}
def arr(k, v): return int(round(v)) if k in ('N', 'atrp', 'ema') else float(v)

def par(B, S, n=1000):
    rng = np.random.default_rng(1140); J = []
    for k in NUM:
        for z in (-.5, -.3, -.2, -.1, .1, .2, .3, .5): J.append({k: arr(k, PADRAO[k] * (1 + z))})
    J1 = len(J)
    for am in (.2, .4):
        for _ in range(n if am == .2 else 500):
            q = {k: arr(k, PADRAO[k] * (1 + rng.uniform(-am, am))) for k in NUM}
            m = [PADRAO['mao'][i] * (1 + rng.uniform(-am, am)) for i in range(3)]; q['mao'] = tuple(m); J.append(q)
    with PE(4) as ex: R = list(ex.map(_par, J, chunksize=8))
    pd.to_pickle(R, f'{S}/par.pkl'); out = {'um': [], 'junto': {}}
    for i, (q, t) in enumerate(R[:J1]):
        k, v = list(q.items())[0]; z = (-.5, -.3, -.2, -.1, .1, .2, .3, .5)[i % 8]
        out['um'].append(dict(par=k, z=z, valor=v, **{p: (round(t[p]['cagr'], 2), round(t[p]['dd'], 1)) for p in PER}))
    u = pd.DataFrame(out['um'])
    for p in ('2011-26', '2011-18', '2019-26'):
        print(p); print(u.assign(c=u[p].map(lambda a: a[0])).pivot(index='par', columns='z', values='c').reindex(NUM).round(1).to_string())
    b = todos(rodar(B))
    for nm, L in (('±20%', R[J1:J1 + n]), ('±40%', R[J1 + n:])):
        o = {}
        for p in PER:
            c = np.array([t[p]['cagr'] for _, t in L]); d = np.array([t[p]['dd'] for _, t in L])
            o[p] = dict(lucram=float((c > 0).mean() * 100), cagr=[float(v) for v in np.percentile(c, (5, 50, 95))], dd=[float(v) for v in np.percentile(d, (5, 50, 95))], atual=b[p]['cagr'], posto_atual=float((c < b[p]['cagr']).mean() * 100))
        o['duas metades'] = float(np.mean([t['2011-18']['cagr'] > 0 and t['2019-26']['cagr'] > 0 for _, t in L]) * 100); out['junto'][nm] = o; print(nm, json.dumps(o, default=lambda v: round(v, 1)))
    return out

# ---------------------------------------------------------------- 4 preço
def _ruido(a):
    s, semente = a; m = G5; rng = np.random.default_rng(semente); h = M.ohlc(m, '4h')
    A = pd.concat([h.high - h.low, (h.high - h.close.shift()).abs(), (h.low - h.close.shift()).abs()], axis=1).max(axis=1).rolling(14).mean().bfill()
    A = A.reindex(m.index.floor('4h')).ffill().bfill().values
    # caminho de ruído contínuo que volta a zero (memória de ~4 h), somado à vela M5 inteira: a vela H4 e a M5 continuam coerentes
    from scipy.signal import lfilter
    fi = np.exp(-1 / 48); e = lfilter([1], [1, -fi], rng.standard_normal(len(m)) * np.sqrt(1 - fi ** 2)) * s * A; e0 = np.r_[0, e[:-1]]; md = (e + e0) / 2
    o, c = m.open.values + e0, m.close.values + e
    x = pd.DataFrame(dict(open=o, high=np.maximum(m.high.values + md, np.maximum(o, c)), low=np.minimum(m.low.values + md, np.minimum(o, c)), close=c), index=m.index)
    return s, todos(rodar(base_dados(x)))

def _fuso(hh):
    m = G5.copy(); m.index = m.index + pd.Timedelta(minutes=int(hh * 60)); return hh, todos(rodar(base_dados(m)))

def _embaralha(semente):
    """Mesmos dias, em outra ordem: a alta total do ouro no bloco de 2 anos continua igual, a tendência ao longo dos dias some."""
    m = G5; rng = np.random.default_rng(semente); d = m.index.normalize(); ini = np.r_[0, np.nonzero(d[1:] != d[:-1])[0] + 1, len(m)]
    nd = len(ini) - 1; ano = d[ini[:-1]].year.values; blo = (ano - 2011) // 2; ordem = np.arange(nd)
    for b in np.unique(blo): i = np.nonzero(blo == b)[0]; ordem[i] = rng.permutation(i)
    V = np.log(m[['open', 'high', 'low', 'close']].values); fech = np.r_[V[0, 0], V[:, 3]]; P = np.empty_like(V); prev = V[0, 0]; pos = 0; tam = np.diff(ini)
    idx = []; dias0 = d[ini[:-1]]
    for alvo, j in enumerate(ordem):
        a, b = ini[j], ini[j + 1]; blc = V[a:b] - fech[a] + prev; P[pos:pos + b - a] = blc; prev = blc[-1, 3]; pos += b - a
        idx.append(dias0[alvo] + (m.index[a:b] - dias0[j]))
    x = pd.DataFrame(np.exp(P), columns=['open', 'high', 'low', 'close'], index=idx[0].append(idx[1:]))
    return semente, todos(rodar(base_dados(x)))

def preco(B, S, n=200):
    out = {}; b0 = todos(rodar(base_dados(G5))); print(linha('sem ruído, H4 montada do M5', b0)); out['sem'] = b0
    res = lambda L: {p: dict(lucram=float(np.mean([t[p]['cagr'] > 0 for t in L]) * 100), cagr=[float(v) for v in np.percentile([t[p]['cagr'] for t in L], (5, 50, 95))], dd=[float(v) for v in np.percentile([t[p]['dd'] for t in L], (5, 50, 95))],
                                 menor=float(np.mean([t[p]['cagr'] < b0[p]['cagr'] for t in L]) * 100)) for p in PER}
    with PE(4) as ex:
        out['fuso'] = {str(h): t for h, t in ex.map(_fuso, (-2, -1.5, -1, -.5, .5, 1, 1.5, 2))}
        for h, t in out['fuso'].items(): print(linha('fuso ' + h, t))
        R = list(ex.map(_ruido, [(s, 1000 * i + j) for i, s in enumerate((.05, .1, .2)) for j in range(n)], chunksize=4))
        for s in (.05, .1, .2): out[f'ruido {s}'] = res([t for z, t in R if z == s]); print('ruído', s, json.dumps(out[f'ruido {s}'], default=float))
        E = [t for _, t in ex.map(_embaralha, range(n * 2), chunksize=4)]; out['embaralhado'] = res(E); print('dias embaralhados', json.dumps(out['embaralhado']))
        pd.to_pickle((R, E), f'{S}/preco.pkl')
    return out

# ---------------------------------------------------------------- 5 e 6: entrada e saída
def deslocar(sig, h, rng, minimo=30):
    """Mesmos sinais, girados no tempo dentro de cada ano: mantém número, lado e agrupamento; troca só o momento."""
    s = sig.copy(); y = h.index.year.values
    for a in np.unique(y):
        i = np.nonzero(y == a)[0]
        if len(i) > 3 * minimo: s[i] = np.roll(sig[i], rng.integers(minimo, len(i) - minimo))
    return s

@nb.njit(cache=True)
def avanco(C, i0, lado, d, passo):
    """Resultado em R (risco = 2 ATR) sem stop nem alvo, saindo depois de 'passo' velas M5."""
    n = len(C); r = np.empty(len(i0))
    for q in range(len(i0)): r[q] = (C[min(i0[q] + passo, n - 1)] - C[max(i0[q] - 1, 0)]) * lado[q] / d[q]
    return r

HZ = (6, 12, 30, 60, 120)
def primeiros(B, sig, A):
    ps = B['pos']; i = np.nonzero(B['nova'] & (ps >= 1))[0]; s = sig[ps[i]]; ant = sig[ps[i] - 1]; k = (s != 0) & (s != ant) & (A[ps[i]] > 0); return i[k], s[k], 2 * A[ps[i[k]]]

def _ent(semente):
    B = G; sig, A, c, fo = ind(B["h"], 20, 14, 200); rng = np.random.default_rng(semente)
    s = deslocar(sig, B['h'], rng)
    i0, l, d = primeiros(B, s, A); o = {f'h{z}': float(avanco(B['C'], i0, l, d, z * 48).mean()) for z in HZ}; o['n'] = len(i0)
    x = rodar(B, sig=s); o['robo'] = todos(x); o['fixo'] = todos(x, fixo=.0075); o['R'] = float(np.average(x.R, weights=x.cam))
    # controle mais duro: mesmo número de sinais por ano, sempre do lado da EMA200 (só "estar a favor da tendência")
    if semente >= 0:
        s2 = np.where(s != 0, np.sign(fo), 0).astype(np.int64); x = rodar(B, sig=s2); o['ema'] = todos(x); o['ema_fixo'] = todos(x, fixo=.0075)
    return o

def entrada(B, S, n=1000):
    r = _ent_real(B); print('robô', {k: (round(v, 3) if not isinstance(v, dict) else None) for k, v in r.items()}); print(linha('robô', r['robo'])); print(linha('robô risco fixo 0,75%', r['fixo']))
    with PE(4) as ex: L = list(ex.map(_ent, range(n), chunksize=8))
    pd.to_pickle((r, L), f'{S}/entrada.pkl'); o = {'real': r}
    for z in [f'h{z}' for z in HZ] + ['R']:
        v = np.array([l[z] for l in L]); o[z] = dict(robo=r[z], sorteio=[float(a) for a in np.percentile(v, (5, 50, 95))], ganha_de=float((v < r[z]).mean() * 100)); print(z, o[z])
    for k in ('robo', 'fixo', 'ema', 'ema_fixo'):
        real = r['robo' if k in ('robo', 'ema') else 'fixo']
        for p in PER:
            v = np.array([l[k][p]['cagr'] for l in L]); d = np.array([l[k][p]['dd'] for l in L])
            o[f'{k} {p}'] = dict(robo=real[p]['cagr'], sorteio=[float(a) for a in np.percentile(v, (5, 50, 95))], dd=float(np.median(d)), ganha_de=float((v < real[p]['cagr']).mean() * 100), lucram=float((v > 0).mean() * 100)); print(k, p, o[f'{k} {p}'])
    return o

def _ent_real(B):
    sig, A, c, fo = ind(B['h'], 20, 14, 200); i0, l, d = primeiros(B, sig, A); o = {f'h{z}': float(avanco(B['C'], i0, l, d, z * 48).mean()) for z in HZ}
    x = rodar(B); o.update(n=len(i0), robo=todos(x), fixo=todos(x, fixo=.0075), R=float(np.average(x.R, weights=x.cam))); return o

@nb.njit(cache=True)
def sai(O, H, L, C, nova, hc, dia, wd, mult, i0, lado, dist, dur, modo, rr, be, tr, tn, swc, swv, spr0):
    """Cada entrada sozinha (sem trava de posições). dur em velas M5 (0 = sem limite).
    modo 0 só tempo, 1 stop+tempo, 2 stop+alvo, 3 stop+alvo+zero a zero+trava (a saída do robô), 4 só stop+zero+trava sem alvo."""
    n = len(C); R = np.empty(len(i0)); D = np.empty(len(i0), np.int64)
    for q in range(len(i0)):
        i = i0[q]; s = lado[q]; d = dist[q]; e = O[i] + (spr0 * O[i] / 4000 if s == 1 else 0.); sl = e - s * d; tp = e + s * rr * d; bm = False; sw = 0.; r = 0.; j = i
        while True:
            sp = 0. if s == 1 else spr0 * O[j] / 4000
            if j > i and dia[j] != dia[j - 1]: sw += (swc if s == 1 else swv) * mult[wd[j]] / (d * 100)
            if j > i and nova[j] and modo >= 3:
                fv = (hc[j] - e) * s
                if not bm and fv >= be * d: sl = e + s * .30; bm = True
                if bm and tr > 0 and fv >= tr * d:
                    z = e + s * tn * d
                    if (z - sl) * s > 0: sl = z
            if dur[q] > 0 and j - i >= dur[q]: r = (O[j] + sp - e) * s / d; break
            if modo >= 1:
                if (O[j] + sp - sl) * s <= 0: r = (O[j] + sp - e) * s / d; break
                if (s == 1 and L[j] <= sl) or (s == -1 and H[j] + sp >= sl): r = (sl - e) * s / d; break
            if (modo == 2 or modo == 3) and ((s == 1 and H[j] >= tp) or (s == -1 and L[j] + sp <= tp)): r = rr; break
            if j == n - 1: r = (C[j] + sp - e) * s / d; break
            j += 1
        R[q] = r + sw; D[q] = j - i
    return R, D

def _prep_saida(B):
    sig, A, c, fo = ind(B['h'], 20, 14, 200); ps = B['pos']; hc = np.where(ps >= 0, c[np.maximum(ps, 0)], 0.); return sig, A, hc, fo

def _roda_sai(B, hc, i0, l, d, dur, modo, rr=3., be=1., tr=1.25, tn=.5):
    return sai(B['O'], B['H'], B['L'], B['C'], B['nova'], hc, B['dia'], B['wd'], M.MULT, i0, l.astype(np.int64), d, dur, modo, rr, be, tr, tn, M.SW_COMPRA, M.SW_VENDA, .25)

def _saida(semente):
    B = G; sig, A, hc, fo = _prep_saida(B); rng = np.random.default_rng(semente); x = GX; i0 = x.ib.values; l = x.lado.values; d = 2 * A[B['pos'][i0]]; z = np.zeros(len(i0), np.int64)
    _, D = _roda_sai(B, hc, i0, l, d, z, 3); o = {}
    dur = rng.permutation(np.maximum(D, 1)); met = np.asarray(x.t_in < '2019-01-01')
    def reg(nm, R): o[nm] = (R.mean(), R[met].mean(), R[~met].mean())
    reg('real_tempo', _roda_sai(B, hc, i0, l, d, dur, 0)[0]); reg('real_stoptempo', _roda_sai(B, hc, i0, l, d, dur, 1)[0])
    # entradas sorteadas: outro momento do mesmo ano, mesmo lado
    y = B['idx'].year.values; nv = np.nonzero(B['nova'] & (B['pos'] > 210))[0]; yn = y[nv]; j0 = _sorteia(rng, nv, yn, y[i0]); dj = 2 * A[B['pos'][j0]]
    reg('sort_robo', _roda_sai(B, hc, j0, l, dj, z, 3)[0]); reg('sort_stoptempo', _roda_sai(B, hc, j0, l, dj, dur, 1)[0]); reg('sort_tempo', _roda_sai(B, hc, j0, l, dj, dur, 0)[0]); reg('sort_stopalvo', _roda_sai(B, hc, j0, l, dj, z, 2)[0])
    return o

def _sorteia(rng, nv, yn, ya):
    o = np.empty(len(ya), np.int64)
    for a in np.unique(ya): k = ya == a; o[k] = rng.choice(nv[yn == a], k.sum())
    return o

def saida(B, S, n=1000):
    sig, A, hc, fo = _prep_saida(B); x = GX; i0 = x.ib.values; l = x.lado.values; d = 2 * A[B['pos'][i0]]; z = np.zeros(len(i0), np.int64); met = np.asarray(x.t_in < '2019-01-01'); o = {'real': {}}
    for nm, kw in {'robo': dict(modo=3), 'stop+alvo': dict(modo=2), 'stop+alvo+zero': dict(modo=3, tr=0.), 'stop+zero+trava sem alvo': dict(modo=4)}.items():
        R, D = _roda_sai(B, hc, i0, l, d, z, **kw); o['real'][nm] = (R.mean(), R[met].mean(), R[~met].mean(), float(np.median(D) / 288)); print(nm, np.round(o['real'][nm], 3))
    print('conferência com o motor: R médio', round(x.R.mean(), 4))
    with PE(4) as ex: L = list(ex.map(_saida, range(n), chunksize=8))
    pd.to_pickle((o, L), f'{S}/saida.pkl'); rr = o['real']['robo']
    for k in L[0]:
        v = np.array([a[k] for a in L]); o[k] = {p: dict(robo=float(rr[i]), sorteio=[float(a) for a in np.percentile(v[:, i], (5, 50, 95))], ganha_de=float((v[:, i] < rr[i]).mean() * 100), positivos=float((v[:, i] > 0).mean() * 100)) for i, p in enumerate(('2011-26', '2011-18', '2019-26'))}; print(k, json.dumps(o[k]))
    v = np.array([[a['sort_robo'][i] - a['sort_stoptempo'][i] for i in range(3)] for a in L]); o['saida do robo - sorteada, entradas sorteadas'] = [float(a) for a in v.mean(0)] + [float((v[:, 0] > 0).mean() * 100)]; print(o['saida do robo - sorteada, entradas sorteadas'])
    return o

if __name__ == '__main__':
    cmd, S = sys.argv[1], sys.argv[2]; os.makedirs(S, exist_ok=True); G = carregar()
    if cmd == 'preco': G5 = pd.read_csv(M.M5_COMPLETO, index_col=0, parse_dates=True)
    if cmd == 'saida': GX = pd.read_pickle(f'{S}/base.pkl')
    r = dict(base=base, wf=wf, mc=mc, par=par, preco=preco, entrada=entrada, saida=saida)[cmd](G, S)
    json.dump(r, open(f'{S}/{cmd}.json', 'w'), indent=1, default=lambda v: v.item() if hasattr(v, 'item') else str(v))
