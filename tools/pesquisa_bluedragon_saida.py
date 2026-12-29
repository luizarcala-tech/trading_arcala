"""Saída antecipada por sinal no Blue Dragon 1.14 (29/12/2026, pedido do dono): sair antes do alvo de 3x o risco (6 ATR)
quando o preço recente enfraquece (média curta, momento, fundo do canal, RSI, MACD, vela contra, operação parada, devolução de lucro).

Base = preset Demo (tools/robustez_bd.py: PADRAO). A regra olha a vela H4 fechada e sai na abertura da seguinte; stop, alvo,
zero a zero e trava continuam valendo. A vaga liberada pode receber entrada nova, como no robô.

RÉGUA, escrita ANTES de rodar:
 1 escolhe em 2011-18 (CAGR/queda) e confere em 2019-26: PASSA se CAGR e CAGR/queda ficam acima da base nas DUAS metades.
 2 os vizinhos do parâmetro também melhoram as duas metades (maioria).
 3 sorte: os mesmos sinais de saída girados no tempo dentro do ano, com TODAS as regras de sinal refeitas; a melhor regra
   (menor das melhoras de CAGR nas duas metades) tem de superar 95% das "melhores por sorte".
 4 continua melhor sem swap, com swap proporcional e com a vela H4 deslocada em 1 hora.

Uso: python3 tools/pesquisa_bluedragon_saida.py {todas|sorte|resta|finalistas} PASTA_SAIDA
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
from concurrent.futures import ProcessPoolExecutor as PE
import motor_bd11 as M, robustez_bd as Z

P = Z.PADRAO
@nb.njit(cache=True)
def grava(o, m, a, b, c, d, e, f, g, h, i):
    o[m, 0] = a; o[m, 1] = b; o[m, 2] = c; o[m, 3] = d; o[m, 4] = e; o[m, 5] = f; o[m, 6] = g; o[m, 7] = h; o[m, 8] = i

@nb.njit(cache=True)
def sim(O, H, L, C, nova, sig, atr, hc, dia, wd, mult, k, rr, be, folga, spr0, swc, swv, prop, rc, tr, tn, xl, xs, gate, nmax, xmin, dev, pico_min):
    """xl/xs: sair de compras/vendas nesta abertura. gate 0 sempre, 1 antes do zero a zero, 2 depois do zero a zero, 3 no prejuízo, 4 lucro >= 1,5R, 5 lucro >= 2R.
    nmax/xmin: sai se passaram nmax velas H4 e o lucro é menor que xmin R. dev/pico_min: sai se devolveu dev R do melhor fechamento, que foi >= pico_min R."""
    n = len(C); out = np.empty((30000, 9)); m = 0
    on = np.zeros(2, np.int64); e = np.zeros(2); d = np.zeros(2); sl = np.zeros(2); tp = np.zeros(2); sw = np.zeros(2); bm = np.zeros(2, np.bool_)
    ib = np.zeros(2, np.int64); f = np.zeros(2); nv = np.zeros(2, np.int64); pk = np.zeros(2)
    for i in range(n):
        spr = spr0 * O[i] / 4000; swf = O[i] / 4000 if prop else 1.0
        if i > 0 and dia[i] != dia[i - 1]:
            for j in range(2):
                if on[j]: sw[j] += (swc if on[j] == 1 else swv) * swf * mult[wd[i]] / (d[j] * 100)
        if nova[i]:
            for j in range(2):
                if on[j] == 0: continue
                s = on[j]; mv = (hc[i] - e[j]) * s / d[j]; nv[j] += 1; pk[j] = max(pk[j], mv)
                if be > 0 and not bm[j] and mv >= be: sl[j] = e[j] + s * folga; bm[j] = True
                if tr > 0 and bm[j] and mv >= tr:
                    z = e[j] + s * tn * d[j]
                    if (z - sl[j]) * s > 0: sl[j] = z
                g = gate == 0 or (gate == 1 and not bm[j]) or (gate == 2 and bm[j]) or (gate == 3 and mv < 0) or (gate == 4 and mv >= 1.5) or (gate == 5 and mv >= 2)
                x = g and ((s == 1 and xl[i]) or (s == -1 and xs[i]))
                if nmax > 0 and nv[j] >= nmax and mv < xmin: x = True
                if dev > 0 and pk[j] >= pico_min and pk[j] - mv >= dev: x = True
                if x:
                    rp = (O[i] + (0. if s == 1 else spr) - e[j]) * s / d[j]
                    grava(out, m, ib[j], i, s, rp + sw[j], rp, sw[j], 7, 0, f[j]); m += 1; on[j] = 0
            if sig[i] != 0 and atr[i] > 0:
                s = sig[i]; nab = 0; ok = True
                for j in range(2):
                    if on[j]:
                        nab += 1
                        if not bm[j] or on[j] != s: ok = False
                if nab < 2 and ok:
                    j = 0 if on[0] == 0 else 1
                    d[j] = k * atr[i]; e[j] = O[i] + spr if s == 1 else O[i]; on[j] = s; sl[j] = e[j] - s * d[j]; tp[j] = e[j] + s * rr * d[j]
                    f[j] = rc if nab else 1.0; sw[j] = 0; bm[j] = False; ib[j] = i; nv[j] = 0; pk[j] = 0
        for j in range(2):
            if on[j] == 0: continue
            s = on[j]; a = 0. if s == 1 else spr; o_ = O[i] + a; h_ = H[i] + a; l_ = L[i] + a; t = -1; x_ = 0.
            if (o_ - sl[j]) * s <= 0: x_ = o_; t = 0
            elif (s == 1 and l_ <= sl[j]) or (s == -1 and h_ >= sl[j]): x_ = sl[j]; t = 0
            elif (s == 1 and h_ >= tp[j]) or (s == -1 and l_ <= tp[j]): x_ = tp[j]; t = 1
            if t >= 0:
                if t == 0 and bm[j]: t = 2
                rp = (x_ - e[j]) * s / d[j]; grava(out, m, ib[j], i, s, rp + sw[j], rp, sw[j], t, 0, f[j]); m += 1; on[j] = 0
    for j in range(2):
        if on[j]: rp = (C[-1] - e[j]) * on[j] / d[j]; grava(out, m, ib[j], n - 1, on[j], rp + sw[j], rp, sw[j], 5, 0, f[j]); m += 1
    return out[:m]

def sinais(h):
    """{nome: (família, parâmetro, sair de compras, sair de vendas)} na vela H4 fechada. Tudo simétrico."""
    c = h.close; o = {}; A = pd.concat([h.high - h.low, (h.high - c.shift()).abs(), (h.low - c.shift()).abs()], axis=1).max(axis=1).rolling(14).mean()
    ema = lambda x, n: x.ewm(span=n, adjust=False).mean()
    def p(nm, fam, v): v = np.nan_to_num(np.asarray(v, float)); o[nm] = (fam, v < 0, v > 0)   # v = força a favor da alta, <0 fecha compra
    def lim(nm, fam, v, x): v = np.nan_to_num(np.asarray(v, float)); o[nm] = (fam, v <= -x, v >= x)
    for n in (5, 10, 20, 30, 50, 100): p(f'fecha além da média {n}', 'preço x média', c - ema(c, n))
    for a, b in ((3, 10), (5, 20), (10, 20), (10, 30), (10, 50), (20, 50)): p(f'média {a} cruza a {b}', 'cruzamento', ema(c, a) - ema(c, b))
    for n in (5, 10, 20, 50): p(f'média {n} vira', 'média vira', ema(c, n).diff())
    for n in (3, 6, 12, 18):
        for x in (0.5, 1., 1.5, 2.): lim(f'andou {x} ATR contra em {n} velas', 'momento', (c - c.shift(n)) / A, x)
    for n in (3, 5, 10, 15, 20): o[f'fecha além da mín/máx de {n}'] = ('canal curto', (c < h.low.rolling(n).min().shift()).values, (c > h.high.rolling(n).max().shift()).values)
    dl = c.diff(); u = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); w = (-dl).clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); rsi = 100 * u / (u + w)
    for x in (0, 5, 10): lim(f'RSI abaixo de {50-x}', 'RSI', rsi - 50, x if x else 1e-9)
    for x in (70, 75, 80): o[f'RSI volta de {x}'] = ('RSI esticado', ((rsi.shift() >= x) & (rsi < x)).values, ((rsi.shift() <= 100 - x) & (rsi > 100 - x)).values)
    mc = ema(c, 12) - ema(c, 26); p('MACD cruza', 'MACD', mc - ema(mc, 9)); p('MACD abaixo de zero', 'MACD', mc)
    for x in (1., 1.5, 2.): lim(f'vela contra de {x} ATR', 'vela contra', (c - h.open) / A, x)
    for n in (2, 3, 4): s = np.sign(c - h.open); o[f'{n} velas seguidas contra'] = ('velas seguidas', (s.rolling(n).sum() == -n).values, (s.rolling(n).sum() == n).values)
    return o

GATES = {0: 'sempre', 1: 'antes do zero a zero', 2: 'depois do zero a zero', 3: 'no prejuízo', 4: 'lucro >= 1,5R', 5: 'lucro >= 2R'}

def prep(B):
    s, A, hc, fo = Z.ind(B['h'], 20, 14, 200); ps = B['pos']; ok = ps >= 0; g = lambda v: np.where(ok, v[np.maximum(ps, 0)], 0)
    B['a'] = (g(s).astype(np.int64), g(A).astype(float), g(hc).astype(float)); B['fo'] = fo; B['nul'] = np.zeros(len(ps), np.bool_); return B

def rodar(B, xl=None, xs=None, gate=0, nmax=0, xmin=0., dev=0., pico=0., swap='testador', spr=.25):
    ps = B['pos']; g = lambda v: B['nul'] if v is None else (ps >= 0) & v[np.maximum(ps, 0)]
    sc, sv, pr = {'testador': (M.SW_COMPRA, M.SW_VENDA, False), 'nenhum': (0., 0., False), 'proporcional': (M.SW_COMPRA, M.SW_VENDA, True)}[swap]
    o = sim(B['O'], B['H'], B['L'], B['C'], B['nova'], *B['a'], B['dia'], B['wd'], M.MULT, 2., 3., 1., .30, spr, sc, sv, pr, .5, 1.25, .5, g(xl), g(xs), gate, nmax, xmin, dev, pico)
    o = o[np.argsort(o[:, 1], kind='stable')]; ib = o[:, 0].astype(int); x = B['fo'][np.maximum(ps[ib], 0)] * o[:, 2]
    m = P['mao']; f = np.where(x < 2, m[0], np.where(x < 5, m[1], m[2])) / 100 * o[:, 8]; is_ = o[:, 1].astype(int)
    return pd.DataFrame(dict(ib=ib, is_=is_, lado=o[:, 2].astype(int), R=o[:, 3], Rp=o[:, 4], Rsw=o[:, 5], tipo=o[:, 6].astype(int), cam=o[:, 8], f=f, t_in=B['idx'][ib], t_out=B['idx'][is_]))

def regras(S):
    L = [(n, GATES[g], v[0], dict(xl=v[1], xs=v[2], gate=g)) for n, v in S.items() for g in GATES]
    for n in (6, 12, 18, 30, 42, 60):
        for x in (0., .5, 1.): L.append((f'{n} velas sem chegar a {x}R', '-', 'operação parada', dict(nmax=n, xmin=x)))
    for a in (.75, 1., 1.25, 1.5):
        for p in (1., 1.5, 2., 2.5): L.append((f'devolveu {a}R depois de {p}R', '-', 'devolução', dict(dev=a, pico=p)))
    return L

def _um(i):
    n, g, fam, kw = GR[i]; d = rodar(G, **kw); t = Z.todos(d); return dict(regra=n, quando=g, familia=fam, agiu=int((d.tipo == 7).sum()), **{f'{p}|{k}': t[p][k] for p in Z.PER for k in ('n', 'R', 'cagr', 'dd', 'pf')})

def quadro(L, b):
    x = pd.DataFrame(L)
    for p in Z.PER: x[p + '|dc'] = x[p + '|cagr'] - b[p]['cagr']; x[p + '|rq'] = x[p + '|cagr'] / x[p + '|dd']
    A, C = '2011-18', '2019-26'; x['pior'] = x[[A + '|dc', C + '|dc']].min(axis=1)
    x['duas'] = (x.pior > 0) & (x[A + '|rq'] > b[A]['cagr'] / b[A]['dd']) & (x[C + '|rq'] > b[C]['cagr'] / b[C]['dd']); return x

def ver(x): return x[['regra', 'quando', 'agiu'] + [f'{p}|{k}' for p in ('2011-18', '2019-26', '2011-26', '2017-26') for k in ('cagr', 'dd')] + ['2011-26|pf', 'duas']].round(2).to_string()

def todas(S):
    b = Z.todos(rodar(G)); m = Z.todos(Z.rodar(G)); print(Z.linha('base aqui', b)); print(Z.linha('base motor oficial', m)); assert abs(b['2011-26']['ret'] - m['2011-26']['ret']) < 1e-6
    with PE(4) as ex: x = quadro(list(ex.map(_um, range(len(GR)), chunksize=8)), b)
    x.to_pickle(f'{S}/todas.pkl'); json.dump(b, open(f'{S}/base.json', 'w'), default=float); pd.set_option('display.width', 250)
    x.drop(columns=[]).round(3).to_csv(f'{S}/todas.csv', index=False)
    print(len(x), 'regras; melhoram as duas metades:', int(x.duas.sum()), '; CAGR maior em 2011-18:', int((x['2011-18|dc'] > 0).sum()), 'em 2019-26:', int((x['2019-26|dc'] > 0).sum()))
    print('TOP 2011-18 (escolha)'); print(ver(x.sort_values('2011-18|rq', ascending=False).head(12)))
    print('DUAS METADES'); print(ver(x[x.duas].sort_values('pior', ascending=False)))
    print('MÉDIA POR FAMÍLIA E MOMENTO (variação do CAGR 2011-26)'); print(x.pivot_table(index='familia', columns='quando', values='2011-26|dc').round(1).to_string())
    print('melhor de cada família'); print(ver(x.sort_values('pior', ascending=False).groupby('familia').head(1)))

def _sorte(sem):
    rng = np.random.default_rng(sem); y = G['h'].index.year.values; ix = np.arange(len(y))
    for a in np.unique(y):
        i = np.nonzero(y == a)[0]
        if len(i) > 100: ix[i] = np.roll(i, rng.integers(30, len(i) - 30))
    r = []
    for n, g, fam, kw in GR:
        if 'xl' not in kw: continue
        d = rodar(G, xl=kw['xl'][ix], xs=kw['xs'][ix], gate=kw['gate']); r.append([Z.med(d, *Z.PER[p])['cagr'] for p in ('2011-18', '2019-26', '2011-26')])
    return np.array(r)

def sorte(S, n=200):
    with PE(4) as ex: R = np.array(list(ex.map(_sorte, range(n))))
    np.save(f'{S}/sorte.npy', R); b = json.load(open(f'{S}/base.json')); x = pd.read_pickle(f'{S}/todas.pkl'); x = x[~x.familia.isin(['operação parada', 'devolução'])].reset_index(drop=True)
    D = R - np.array([b[p]['cagr'] for p in ('2011-18', '2019-26', '2011-26')]); pior = D[:, :, :2].min(2); mx = pior.max(1)
    x['ganha'] = (R[:, :, 2] < x['2011-26|cagr'].values).mean(0) * 100; x['sorteio'] = np.median(R[:, :, 2], 0)
    print('melhor por sorte, menor melhora das duas metades: mediana', np.median(mx).round(2), 'P95', np.percentile(mx, 95).round(2), '| melhor real', round(x.pior.max(), 2), 'supera', (mx < x.pior.max()).mean() * 100, '%')
    t = x.sort_values('pior', ascending=False).head(12); print(t[['regra', 'quando', 'pior', '2011-26|cagr', 'sorteio', 'ganha']].round(2).to_string())
    print('sinal real x girado: regras com CAGR acima da mediana do sorteio', (x['2011-26|cagr'] > x.sorteio).mean().round(3)); x.to_pickle(f'{S}/sorte_quadro.pkl')

def resta(S):
    """Quanto a operação ainda rende, em média, a partir de cada abertura H4 (resultado final menos sair agora), com e sem o sinal de fraqueza."""
    d = rodar(G); SG = sinais(G['h']); nv = np.nonzero(G['nova'])[0]; hc = G['a'][2]; Dn = 2 * G['a'][1]; L = []
    for q, r in enumerate(d.itertuples()):
        i = nv[np.searchsorted(nv, r.ib, 'right'):np.searchsorted(nv, r.is_, 'right')]; s = r.lado; sp = .25 * G['O'][i] / 4000; e = G['O'][r.ib] + (.25 * G['O'][r.ib] / 4000 if s == 1 else 0)
        ag = (G['O'][i] + (0 if s == 1 else sp) - e) * s / Dn[r.ib]; L.append(pd.DataFrame(dict(q=q, i=i, s=s, mv=(hc[i] - e) * s / Dn[r.ib], agora=ag, resta=r.Rp - ag, t=r.t_in)))
    x = pd.concat(L, ignore_index=True); ps = G['pos'][x.i.values]; o = []; x['fx'] = pd.cut(x.mv, [-9, -.5, 0, .5, 1, 1.5, 2, 9])
    def l(nm, z):
        for p in ('2011-18', '2019-26'):
            w = z[(z.t >= Z.PER[p][0]) & (z.t < Z.PER[p][1])]
            # primeira vez em cada operação, para não contar a mesma várias vezes
            u = w.drop_duplicates('q'); o.append(dict(caso=nm, per=p, ops=len(u), resta=u.resta.mean(), erro=u.resta.std() / max(len(u), 1) ** .5))
    for k, z in x.groupby('fx', observed=True): l(f'todas, lucro {k}', z)
    for nm in ('fecha além da média 20', 'fecha além da média 50', 'média 5 cruza a 20', 'andou 1.0 ATR contra em 6 velas', 'fecha além da mín/máx de 10', 'RSI abaixo de 50', 'MACD cruza', 'RSI volta de 70', 'vela contra de 1.5 ATR'):
        f = np.where(x.s == 1, SG[nm][1][ps], SG[nm][2][ps])
        for k, c in (('qualquer', x.mv > -9), ('no prejuízo', x.mv < 0), ('no lucro', x.mv >= 0), ('lucro >= 1R', x.mv >= 1), ('lucro >= 2R', x.mv >= 2)): l(f'{nm}, {k}', x[f & c])
    t = pd.DataFrame(o).pivot(index='caso', columns='per', values=['ops', 'resta', 'erro']); t = t.reindex(dict.fromkeys(a['caso'] for a in o)); print(t.round(2).to_string()); t.to_csv(f'{S}/resta.csv')
    e = d[d.t_in >= '2011']; print('tipos de saída', e.groupby('tipo').R.agg(['size', 'mean', 'sum']).round(2).to_string())

def _fin(a):
    nome, xk, gate, cen = a; B = G; kw = {}
    if cen in ('nenhum', 'proporcional'): kw['swap'] = cen
    elif cen == 'spread x3': kw['spr'] = .75
    elif cen.startswith('fuso'):
        m = G5.copy(); m.index = m.index + pd.Timedelta(minutes=int(float(cen.split()[1]) * 60)); B = prep(Z.base_dados(m))
    r = {}
    for n, k, g in [('base', None, 0)] + FIN:
        v = sinais(B['h'])[k] if k else (0, None, None); d = rodar(B, v[1], v[2], g, **kw); r[n] = Z.todos(d)
    return cen, r

FIN = [('canal 10, antes do zero a zero', 'fecha além da mín/máx de 10', 1), ('canal 10, no prejuízo', 'fecha além da mín/máx de 10', 3), ('canal 5, no prejuízo', 'fecha além da mín/máx de 5', 3),
       ('vela contra 1,5 ATR, sempre', 'vela contra de 1.5 ATR', 0), ('média 10 x 20, antes do zero a zero', 'média 10 cruza a 20', 1), ('1,5 ATR contra em 3 velas, antes do zero a zero', 'andou 1.5 ATR contra em 3 velas', 1)]

def finalistas(S):
    global G5; G5 = pd.read_csv(M.M5_COMPLETO, index_col=0, parse_dates=True); T = {}
    for cen in ('testador', 'nenhum', 'proporcional', 'spread x3', 'fuso 0', 'fuso -1', 'fuso -0.5', 'fuso 0.5', 'fuso 1', 'fuso 2'):
        _, r = _fin((0, 0, 0, cen)); T[cen] = r; print('==', cen)
        for n, t in r.items(): print(Z.linha(n[:33], t), '' if n == 'base' else ('duas metades' if all(t[p]['cagr'] > r['base'][p]['cagr'] for p in ('2011-18', '2019-26')) else ''))
    json.dump(T, open(f'{S}/finalistas.json', 'w'), default=float)
    print('== vizinhos do canal'); h = G['h']; c = h.close
    for g in (1, 3):
        for n in range(4, 20): print(Z.linha(f'canal {n} gate {g}', Z.todos(rodar(G, (c < h.low.rolling(n).min().shift()).values, (c > h.high.rolling(n).max().shift()).values, g))))
    A = pd.concat([h.high - h.low, (h.high - c.shift()).abs(), (h.low - c.shift()).abs()], axis=1).max(axis=1).rolling(14).mean(); w = ((c - h.open) / A).values
    print('== vizinhos da vela contra')
    for x in np.arange(.8, 2.1, .1): print(Z.linha(f'vela contra {x:.1f} sempre', Z.todos(rodar(G, w <= -x, w >= x, 0))))
    print('== por ano'); L = {}
    for n, k, g in [('base', None, 0)] + FIN:
        v = GSIG[k] if k else (0, None, None); d = rodar(G, v[1], v[2], g); L[n] = {y: Z.med(d, f'{y}-01-01', f'{y+1}-01-01')['ret'] for y in range(2011, 2027)}; L[n]['n'] = len(d); L[n]['alvos'] = int((d.tipo == 1).sum()); L[n]['stops'] = int((d.tipo == 0).sum())
        if k: L[n].update(agiu=int((d.tipo == 7).sum()), r_sai=round(d[d.tipo == 7].R.mean(), 2))
    t = pd.DataFrame(L).round(1); print(t.T.to_string()); t.to_csv(f'{S}/por_ano.csv')


if __name__ == '__main__':
    cmd, S = sys.argv[1], sys.argv[2]; os.makedirs(S, exist_ok=True); pd.set_option('display.width', 250); G = prep(Z.carregar()); GSIG = sinais(G['h']); GR = regras(GSIG)
    globals()[cmd](S)
