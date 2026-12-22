"""O método do Blue Dragon 1.0 em outros ativos (22/12/2026, ideia 4 das oito da Mesa).

Uso: python3 tools/pesquisa_bd_ativos.py mesa_h4_1.csv.gz mesa_h4_2.csv.gz ... [--saida data/bd_ativos.json]
Dados: velas H4 da corretora do dono, juntadas pelo exportador/mac/consolidar.sh.
Regras, sem ajuste por ativo: canal de 20 velas H4, stop 2 ATR(14), alvo 3x o stop, zero a zero em 1x, uma posição por vez;
o stop vale antes do alvo quando os dois cabem na mesma vela; abertura além do stop sai na abertura.
Custo: spread mediano dos últimos 2 anos gravado nas velas, aplicado ao preço, + 0,007% de comissão nas moedas e metais.
SWAP NÃO ENTRA na coluna principal (não foi exportado); a coluna 'com financiamento' cobra 5% ao ano nos dois lados.
Metades: cada ativo dividido no meio do seu próprio histórico H4. Controle: 400 rodadas com entradas sorteadas, mesma proporção de
compras e mesma saída. Com dezenas de ativos, alguns passam por sorte: o corte do controle é 0,05 dividido pelo número de ativos.
"""
import argparse, gzip, json, os, re, sys
import numba as nb, numpy as np, pandas as pd

MIN_VELAS = 6000     # ~4 anos de H4


def ler(arqs):
    df = pd.concat([pd.read_csv(p, sep='\t', header=None, names=['a', 'd', 't', 'o', 'h', 'l', 'c', 's'], dtype={'a': str}) for p in arqs])
    df['i'] = pd.to_datetime(df.d + ' ' + df.t, format='%Y.%m.%d %H:%M:%S')
    return {a: g.drop_duplicates('i').sort_values('i').set_index('i')[['o', 'h', 'l', 'c', 's']] for a, g in df.groupby('a')}


def so_h4(g):
    """corta o começo em que a corretora só tem velas diárias e tudo antes do último buraco de mais de 10 dias
    (o BTCUSD tem um em 2017, com o preço triplicando de uma vela para a outra)"""
    g = g[(g.l > 0) & (g.h >= g.l)]
    dia = g.groupby(g.index.normalize()).size()
    ok = (dia >= 4).rolling(60).mean() > .8
    if not ok.any():
        return g[:0]
    g = g[g.index >= ok.idxmax()]
    b = np.flatnonzero(np.diff(g.index.values) > np.timedelta64(10, 'D'))
    return g.iloc[b[-1] + 1:] if len(b) else g


@nb.njit(cache=True)
def sim(O, H, L, C, atr, dia, sinal, custo, fin, kst=2.0, rr=3.0, be=1.0):
    n = len(C); out = np.zeros((n, 4)); m = 0; i = 1
    while i < n:
        s = sinal[i - 1]
        if s == 0 or not atr[i - 1] > 0:
            i += 1; continue
        e = O[i]; R = kst * atr[i - 1]; sl = e - s * R; tp = e + s * rr * R; z = False; x = np.nan; j = i; ab = False
        while j < n:
            if j > i:
                if not z and (C[j - 1] - e) * s >= be * R:
                    z = True; sl = e + s * custo * e
                if (O[j] - sl) * s <= 0:
                    x = O[j]; ab = True; break
            if (L[j] <= sl) if s > 0 else (H[j] >= sl):
                x = sl; break
            if (H[j] >= tp) if s > 0 else (L[j] <= tp):
                x = tp; break
            j += 1
        if np.isnan(x): break
        out[m, 0] = i; out[m, 1] = s
        out[m, 2] = ((x - e) * s - custo * e) / R
        out[m, 3] = out[m, 2] - fin * (dia[j] - dia[i]) * e / R
        m += 1; i = j if ab and j > i else j + 1
    return out[:m]


@nb.njit(cache=True)
def sorteio(O, H, L, C, atr, dia, custo, pr, pc, vezes, seed):
    np.random.seed(seed); r = np.zeros(vezes); n = len(C); s = np.zeros(n, np.int64)
    for k in range(vezes):
        for i in range(n):
            s[i] = 0 if np.random.random() >= pr else (1 if np.random.random() < pc else -1)
        o = sim(O, H, L, C, atr, dia, s, custo, 0.0); r[k] = o[:, 2].mean() if len(o) else 0.0
    return r


def pf(r):
    p = -r[r < 0].sum()
    return float(r[r > 0].sum() / p) if p > 0 else 9.9


def ativo(a, g, N):
    from math import erf, sqrt
    O, H, L, C = (g[k].values.astype(float) for k in 'ohlc')
    pc = np.r_[C[0], C[:-1]]; tr = np.maximum(H, pc) - np.minimum(L, pc)
    atr = pd.Series(tr).rolling(14).mean().values
    hi = pd.Series(H).rolling(20).max().shift(1).values; lo = pd.Series(L).rolling(20).min().shift(1).values
    s = np.where(C > hi, 1, np.where(C < lo, -1, 0)).astype(np.int64)
    # valor do ponto = menor casa decimal usada nos preços recentes
    dg = max(len(('%.6f' % v).rstrip('0').split('.')[1]) for v in np.r_[C[-300:], O[-300:]])
    rec = g[g.index >= g.index[-1] - pd.Timedelta(days=730)]
    spr = float((rec.s * 10.0 ** -dg / rec.c).median())
    custo = spr + (7e-5 if re.fullmatch('[A-Z]{6}', a) and not re.match('BTC|ETH|SOL', a) else 0)
    dia = ((g.index.normalize() - pd.Timestamp('1970-01-01')).days).values.astype(np.int64)
    t = sim(O, H, L, C, atr, dia, s, custo, .05 / 365)
    if len(t) < 60:
        return None
    r = t[:, 2]; ent = t[:, 0].astype(int); meio = g.index[0] + (g.index[-1] - g.index[0]) / 2
    A = g.index[ent] < meio
    livres = len(C) - 0
    pr = len(t) / max(1, livres - (len(t) * 12)); pcs = (t[:, 1] > 0).mean()
    ac = sorteio(O, H, L, C, atr, dia, custo, pr, pcs, 400, 7)
    z = (r.mean() - ac.mean()) / ac.std(); p = .5 * (1 - erf(z / sqrt(2)))
    acc = np.cumsum(r); dd = float((np.maximum.accumulate(np.r_[0, acc]) - np.r_[0, acc]).max())
    c = [r[A].mean() > 0 and r[~A].mean() > 0, pf(r) >= 1.2, p <= .05 / N, t[:, 3].mean() > 0]
    return dict(s=a, de=str(g.index[0].date()), ate=str(g.index[-1].date()), n=len(r), custo=round(custo * 100, 4), m=round(r.mean(), 3), a=round(r[A].mean(), 3), b=round(r[~A].mean(), 3),
                pf=round(pf(r), 2), fin=round(t[:, 3].mean(), 3), ac=round(ac.mean(), 3), p=round(p, 4), dd=round(dd, 1),
                v='passou' if all(c) else 'pista' if c[0] and c[1] and c[3] else 'reprovado')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('arqs', nargs='+')
    ap.add_argument('--saida', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'bd_ativos.json'))
    a = ap.parse_args()
    G = {k: so_h4(g) for k, g in ler(a.arqs).items()}
    curtos = sorted(k for k, g in G.items() if len(g) < MIN_VELAS)
    G = {k: g for k, g in G.items() if len(g) >= MIN_VELAS}
    R = [x for x in (ativo(k, g, len(G)) for k, g in G.items()) if x]
    R.sort(key=lambda x: ({'passou': 0, 'pista': 1, 'reprovado': 2}[x['v']], -x['m']))
    json.dump(dict(v='1.00', em=str(pd.Timestamp.now().date()), ativos=R, curtos=curtos), open(a.saida, 'w'), separators=(',', ':'), ensure_ascii=False)
    print(pd.DataFrame(R).to_string()); print('curtos:', curtos)


if __name__ == '__main__':
    main()
