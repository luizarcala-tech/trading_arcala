"""Fronteira eficiente do Blue Dragon 1.14 em vários ativos (30/12/2026, pedido do dono, a partir de um vídeo sobre Markowitz).

Uso: python3 tools/fronteira_robos.py mesa_h4_1.csv.gz ... mesa_h4_4.csv.gz [--saida data/fronteira.json] [--det PASTA]
SIMULAÇÃO, não Testador: velas H4 da corretora do dono (consolidar.sh), regras do preset Demo da 1.14 sem nenhum ajuste por ativo
(canal 20, ATR 14, stop 2 ATR, alvo 3x, zero a zero 1R, trava 1,25R -> 0,5R, 2 posições, a somada com metade do risco,
mão 0,375/0,75/1,5% pela distância à EMA200). Dentro da vela H4 vale o pior caso (stop antes do alvo).
Resultado marcado a mercado por dia; correlação e fronteira com retornos mensais.

ESCOLHIDO ANTES DE RODAR
 ativos   12, um grupo por classe: ouro, prata, NAS100, US30, GER40, UK100, JPN225, petróleo WTI, gás natural, BTC, ETH e GBPJPY.
          Carteira pedida = ouro + prata + NAS100. Carteira ampla = os 12. (US500 fora: só começa em 2019-05 e repete o US30/NAS100.)
 janela   2019-01 a 2026-12 (o ETHUSD só tem H4 desde set/2018). Pesos escolhidos em 2019-22 e provados em 2023-26.
 custo    2x o spread mediano gravado nas velas (a vela grava perto do mínimo) + comissão de US$7/lote em metais e moedas.
 swap     % ao ano sobre o valor da posição, constante: metais = taxa medida no Testador para o ouro; índices = juro local +-2,5%
          (fórmula publicada pela Pepperstone); cripto = 20% na compra (exemplo da Pepperstone), 0 na venda (o exemplo credita);
          GBPJPY = diferença de juros -3%; energia = 5% nos dois lados (chute conservador, taxa real não conferida).
 régua    a carteira só vale se, em 2023-26, com os pesos de 2019-22, tiver Sharpe maior que o do ouro sozinho E queda menor com a
          mesma volatilidade, e se o sorteio em blocos der >= 90% de chance de Sharpe maior que o do ouro. Comparar com pesos iguais.
Sharpe com taxa livre de risco 0: o lucro do CFD já é líquido do financiamento e a margem não rende juros.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
import motor_bd11 as M, pesquisa_bd_ativos as P

# nome: (rótulo, compra % a.a. (negativo = paga), venda % a.a., comissão em fração do preço, swap todo dia)
AT = {'XAUUSD': ('Ouro', -6.73, 2.38, 2e-5, 0), 'XAGUSD': ('Prata', -6.73, 2.38, 3e-5, 0), 'NAS100': ('NAS100', -6.8, 1.8, 0, 0),
      'US30': ('US30', -6.8, 1.8, 0, 0), 'GER40': ('GER40', -4.5, -.5, 0, 0), 'UK100': ('UK100', -6.5, 1.5, 0, 0), 'JPN225': ('JPN225', -3., -2., 0, 0),
      'SpotCrude': ('Petróleo WTI', -5., -5., 0, 0), 'NatGas': ('Gás natural', -5., -5., 0, 0), 'BTCUSD': ('Bitcoin', -20., 0., 0, 1),
      'ETHUSD': ('Ethereum', -20., 0., 0, 1), 'GBPJPY': ('GBPJPY', .5, -6.5, 7e-5, 0)}
PEDIDA = ['XAUUSD', 'XAGUSD', 'NAS100']
INI, MEIO, FIM = '2019-01-01', '2023-01-01', '2027-01-01'
MAO = (.375, .75, 1.5)

@nb.njit(cache=True)
def marcar(o, O, C, atr, dia, wd, mult, spr, swc, swv, f, k, nd, d0):
    """resultado de cada dia (soma de f x variação do R), marcado no fechamento das velas H4"""
    r = np.zeros(nd)
    for q in range(len(o)):
        a, b, s = int(o[q, 0]), int(o[q, 1]), o[q, 2]
        d = k * atr[a]; e = O[a] + (spr * O[a] / 4000 if s > 0 else 0.0); ant = 0.0; sw = 0.0
        for j in range(a, b):
            if j > a and dia[j] != dia[j - 1]:
                sw += (swc if s > 0 else swv) * O[j] / 4000 * mult[wd[j]] / (d * 100)
            v = (C[j] - e) * s / d + sw
            r[dia[j] - d0] += f[q] * (v - ant); ant = v
        r[dia[b] - d0] += f[q] * (o[q, 3] - ant)
    return r

def ativo(a, g, mult_custo=2.0, mult_swap=1.0):
    _, c1, v1, com, todo = AT[a]
    dg = max(len(('%.6f' % v).rstrip('0').split('.')[1]) for v in np.r_[g.c.values[-300:], g.o.values[-300:]])
    rec = g[g.index >= g.index[-1] - pd.Timedelta(days=730)]
    spr = float((rec.s * 10.0 ** -dg / rec.c).median()) * mult_custo + com
    e = 4000 / g.c.iloc[-1]; O, H, L, C = (g[x].values.astype(float) * e for x in 'ohlc')
    pc = np.r_[C[0], C[:-1]]; atr = pd.Series(np.maximum(H, pc) - np.minimum(L, pc)).rolling(14).mean().values
    hi = pd.Series(H).rolling(20).max().shift(1).values; lo = pd.Series(L).rolling(20).min().shift(1).values
    sig = np.where(C > hi, 1, np.where(C < lo, -1, 0)); em = pd.Series(C).ewm(span=200, adjust=False).mean().values
    sig[:250] = 0
    ant = lambda v: np.r_[0, np.nan_to_num(v)[:-1]]
    dia = np.asarray((g.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64); wd = g.index.dayofweek.values.astype(np.int64)
    mt = np.ones(7) if todo else M.MULT
    swc, swv = (x * mult_swap / 100 / 360 * 4000 * 100 for x in (c1, v1))
    A = ant(atr); n = len(C)
    o = M.sim(O, H, L, C, np.ones(n, np.bool_), ant(sig).astype(np.int64), A, ant(C), dia, wd, mt, 2.0, 3.0, 1.0, .30, spr * 4000, swc, swv, True,
              2, 0, 0, 0, .01, 0, 0, 0.0, .5, 1.25, .5, 0.0, 0, 0, 0, np.zeros(n, np.int64))
    o = o[np.argsort(o[:, 1], kind='stable')]; ib = o[:, 0].astype(int)
    fo = (ant(C) - ant(em))[ib] / A[ib] * o[:, 2]
    f = np.where(fo < 2, MAO[0], np.where(fo < 5, MAO[1], MAO[2])) / 100 * o[:, 8] / .01
    r = marcar(o, O, C, A, dia, wd, mt, spr * 4000, swc, swv, f, 2.0, int(dia[-1] - dia[0] + 1), dia[0])
    s = pd.Series(r, index=pd.date_range(g.index[0].normalize(), periods=len(r)))
    t = pd.DataFrame(dict(t_in=g.index[ib], R=o[:, 3], f=f, lado=o[:, 2]))
    assert abs(s.sum() - (t.f * t.R).sum()) < 1e-9          # a marcação diária soma o mesmo que as operações
    return s, t, spr * 100

def mes(d): return (1 + d).resample('ME').prod() - 1
def est(d):
    """d: retornos diários da carteira"""
    m = mes(d); c = (1 + d).cumprod(); c = np.r_[1, c]; an = len(d) / 365.25; v = m.std() * 12 ** .5
    return dict(ret=(c[-1] - 1) * 100, cagr=(c[-1] ** (1 / an) - 1) * 100, vol=v * 100, sharpe=m.mean() * 12 / v if v else 0,
                dd=(1 - c / np.maximum.accumulate(c)).max() * 100)

@nb.njit(cache=True)
def otimo(mu, S, lam, w0, L, n=3000):
    """min w'Sw/2 - lam mu'w, pesos >= 0 somando 1 (gradiente projetado acelerado)"""
    N = len(mu); w = w0.copy(); y = w0.copy(); t = 1.0
    for _ in range(n):
        v = y - (S @ y - lam * mu) / L
        u = np.sort(v)[::-1]; c = 0.0; th = 0.0
        for i in range(N):
            c += u[i]
            if u[i] - (c - 1) / (i + 1) > 0: th = (c - 1) / (i + 1)
        z = np.maximum(v - th, 0.0); t2 = (1 + (1 + 4 * t * t) ** .5) / 2; y = z + (t - 1) / t2 * (z - w)
        if np.abs(z - w).max() < 1e-10: return z
        w = z; t = t2
    return w
def fronteira(m, pontos=60):
    mu = m.mean().values * 12; S = m.cov().values * 12
    L = np.linalg.eigvalsh(S)[-1]; W = []; w = np.ones(len(mu)) / len(mu)
    for l in np.r_[0, np.geomspace(1e-3, 30, pontos)]: w = otimo(mu, S, l, w, L); W.append(w)
    sh = [w @ mu / (w @ S @ w) ** .5 for w in W]
    return W, W[0], W[int(np.argmax(sh))]
def fmt(w, c): return ' '.join(f'{k}:{x*100:.0f}' for k, x in zip(c, w) if x > .005)

def blocos(a, b, n=5000, L=3, seed=7):
    """chance de a ter Sharpe maior que b, sorteando blocos de 3 meses"""
    rg = np.random.default_rng(seed); T = len(a); x = np.c_[a, b]; ok = 0
    for _ in range(n):
        i = (rg.integers(0, T, (T // L + 1))[:, None] + np.arange(L)).ravel()[:T] % T; y = x[i]; s = y.mean(0) / y.std(0); ok += s[0] > s[1]
    return ok / n * 100

def tabela(D, nome, cols, pr=True):
    A, B, T = D[:MEIO][:-1][cols], D[MEIO:][cols], D[cols]; mA = mes(A); W, mv, ms = fronteira(mA)
    iv = 1 / mA.std().values; iv /= iv.sum()
    P_ = {'Só ouro': np.array([c == 'XAUUSD' for c in cols], float), 'Pesos iguais': np.ones(len(cols)) / len(cols), 'Risco igual': iv, 'Mínima variância': mv, 'Maior Sharpe': ms}
    g = B['XAUUSD']; out = {}
    if pr: print('\n==', nome)
    for k, w in P_.items():
        a, b, t = est(A @ w), est(B @ w), est(T @ w)
        esc = est(g)['vol'] / b['vol']; bs = est(B @ w * esc)
        p = blocos(mes(B @ w).values, mes(g).values) if k != 'Só ouro' else None
        out[k] = dict(w=dict(zip(cols, (w * 100).round(1))), a=a, b=b, t=t, esc=esc, b_mesma_vol=bs, p=p)
        if pr: print(f"{k:17s} esc CAGR {a['cagr']:5.1f} vol {a['vol']:4.1f} S {a['sharpe']:.2f} q {a['dd']:4.1f} | prova CAGR {b['cagr']:5.1f} vol {b['vol']:4.1f} S {b['sharpe']:.2f} q {b['dd']:4.1f} | x{esc:.2f} CAGR {bs['cagr']:5.1f} q {bs['dd']:4.1f} p {p} | tudo CAGR {t['cagr']:.1f} S {t['sharpe']:.2f} q {t['dd']:.1f} | {fmt(w, cols)}")
    return out

def anual(D, cols):
    """walk-forward: todo janeiro refaz os pesos só com o passado (mín. 2 anos)"""
    out = {k: [] for k in ('Só ouro', 'Pesos iguais', 'Mínima variância', 'Maior Sharpe')}
    for y in range(2021, 2027):
        tr = mes(D[cols][:f'{y-1}-12-31']); te = D[cols][f'{y}-01-01':f'{y}-12-31']; _, mv, ms = fronteira(tr, 40)
        for k, w in zip(out, (np.array([c == 'XAUUSD' for c in cols], float), np.ones(len(cols)) / len(cols), mv, ms)): out[k].append(te @ w)
        print(y, 'maior Sharpe:', fmt(ms, cols))
    return {k: est(pd.concat(v)) for k, v in out.items()}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('arqs', nargs='+'); ap.add_argument('--det')
    ap.add_argument('--saida', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'fronteira.json')); a = ap.parse_args()
    G = P.ler(a.arqs); G = {k: P.so_h4(G[k]) for k in AT}; todos = list(AT); res = {}
    for cen, (mc, ms) in {'base': (2, 1), 'spread 1x': (1, 1), 'spread 3x': (3, 1), 'swap 0': (2, 0), 'swap 2x': (2, 2)}.items():
        X = {k: ativo(k, G[k], mc, ms) for k in todos}
        D = pd.DataFrame({k: v[0] for k, v in X.items()})[INI:].fillna(0)
        if cen == 'base':
            DB = D; ind = {}
            for k, (s, t, c) in X.items():
                t = t[t.t_in >= INI]; gp = lambda x: (x.f * x.R)[x.R > 0].sum() / -(x.f * x.R)[x.R < 0].sum()
                ind[k] = dict(n=len(t), R=t.R.mean(), pf=gp(t), custo=c, a=est(D[k][:MEIO][:-1]), b=est(D[k][MEIO:]), t=est(D[k]))
                i = ind[k]; print(f"{k:10s} n{i['n']:4d} {i['R']:+.3f}R pf {i['pf']:.2f} custo {c:.3f}% | S 19-22 {i['a']['sharpe']:+.2f} 23-26 {i['b']['sharpe']:+.2f} | CAGR {i['t']['cagr']:+.1f} vol {i['t']['vol']:.1f} S {i['t']['sharpe']:+.2f} q {i['t']['dd']:.1f}")
            res['ind'] = ind; m = mes(D); print(m.corr().round(2).to_string())
            res['corr'] = m.corr().round(3).to_dict(); res['corr_a'] = mes(D[:MEIO][:-1]).corr().XAUUSD.round(3).to_dict(); res['corr_b'] = mes(D[MEIO:]).corr().XAUUSD.round(3).to_dict()
            print('corr com ouro 19-22', res['corr_a']); print('corr com ouro 23-26', res['corr_b'])
            pr = {k: mes(G[k].c.resample('D').last().pct_change(fill_method=None).fillna(0)[INI:]) for k in todos}; res['corr_preco'] = pd.DataFrame(pr).corr().XAUUSD.round(3).to_dict(); print('corr de PREÇO com ouro', res['corr_preco'])
        res[cen] = {'pedida': tabela(D, cen + ' | ouro+prata+NAS100', PEDIDA), 'ampla': tabela(D, cen + ' | 12 ativos', todos)}
        # acrescentado DEPOIS de ver o resultado dos 12: o ouro com cada parceiro (11 tentativas, então o melhor par tem sorte embutida)
        res[cen]['pares'] = {k: tabela(D, f'{cen} | ouro+{k}', ['XAUUSD', k], cen == 'base' and k in ('XAGUSD', 'BTCUSD', 'ETHUSD') or k == 'BTCUSD') for k in todos[1:]}
        if cen == 'base':
            print('\nmetade ouro, metade parceiro, por período (Sharpe / CAGR / queda)')
            V = pd.DataFrame({k: v[0] for k, v in X.items()}); res['antes'] = {}
            for k in todos[1:]:
                q = V[['XAUUSD', k]].dropna(); q = q[q.index[0] + pd.Timedelta(days=60):]; w = q[:INI][:-1]; m2 = D[['XAUUSD', k]].mean(axis=1)
                e = [est(m2[:MEIO][:-1]), est(m2[MEIO:]), est(m2)] + ([est(w.mean(axis=1)), est(w.XAUUSD), est(w[k])] if len(w) > 300 else [])
                res['antes'][k] = dict(de=str(q.index[0].date()), e=e); print(f'{k:10s}', ' | '.join(f"{x['sharpe']:+.2f} {x['cagr']:+5.1f} {x['dd']:4.1f}" for x in e), '| antes de 2019: metade/ouro/parceiro desde', q.index[0].date() if len(w) > 300 else '-')
    res['anual'] = {}
    for n, c in (('pedida', PEDIDA), ('ampla', todos), ('ouro+btc', ['XAUUSD', 'BTCUSD'])):
        res['anual'][n] = anual(DB, c); print('ano a ano', n, {k: {q: round(z, 2) for q, z in v.items()} for k, v in res['anual'][n].items()})
    # fragilidade: pesos de maior Sharpe em 1.000 históricos sorteados (blocos de 3 meses, 2019-26)
    m = mes(DB); rg = np.random.default_rng(1); T = len(m)
    for n, c in (('pedida', PEDIDA), ('ampla', todos), ('ouro+btc', ['XAUUSD', 'BTCUSD'])):
        w = []
        for _ in range(300):
            i = (rg.integers(0, T, T // 3 + 1)[:, None] + np.arange(3)).ravel()[:T] % T; x = m[c].iloc[i]; w.append(fronteira(x, 25)[2])
        w = np.array(w) * 100; res.setdefault('sorteio', {})[n] = {k: [float(q) for q in np.percentile(w[:, j], (10, 50, 90))] for j, k in enumerate(c)}; print('peso maior Sharpe p10/50/90', n, res['sorteio'][n])
        res.setdefault('tudo', {})[n] = {k: dict(w=dict(zip(c, (v * 100).round(1))), **est(DB[c] @ v)) for k, v in zip(('Mínima variância', 'Maior Sharpe'), fronteira(m[c])[1:])}; print('com todos os dados', n, res['tudo'][n])
    if a.det: os.makedirs(a.det, exist_ok=True); json.dump(res, open(a.det + '/fronteira_resultado.json', 'w'), indent=1, ensure_ascii=False, default=float); m.to_csv(a.det + '/retornos_mensais.csv'); DB.to_pickle('/tmp/DB.pkl')
    json.dump(dict(v='1.00', em=str(pd.Timestamp.now().date()), ate=str(DB.index[-1].date()), de=INI[:7], meses=[str(x.date())[:7] for x in m.index],
                   robos=[dict(id=k, n='BD ' + AT[k][0], ops=ind[k]['n'], dd=round(ind[k]['t']['dd'], 1), r=[round(float(v) * 100, 3) for v in m[k]]) for k in todos]),
              open(a.saida, 'w'), separators=(',', ':'), ensure_ascii=False)

if __name__ == '__main__': main()
