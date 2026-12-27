"""Rompimento de topo/fundo de swing do H1 no ouro (27/12/2026): primeira triagem da ideia.

Regras escritas a partir da descrição pública de um robô comercial (sem código dele):
- A cada vela H1 fechada, acha os topos/fundos de swing (pivô de N velas de cada lado) das últimas `olha` velas
  que o preço ainda não rompeu e deixa uma ordem stop no mais próximo de cada lado.
- Ordem a `dist` ATR(14) do H1 antes do nível; stop, alvo e stop móvel em ATR do H1. Uma posição por vez.
- Fecha tudo na sexta 23h do servidor.

LIMITE: os dados são velas M5. Saídas curtas (minutos) não dão para medir com precisão, por isso cada
resultado sai em duas contas:
- `pess`: na vela de entrada, se a mínima toca o stop conta como stop; se o stop móvel foi acionado e tocado
  dentro da mesma vela, sai no primeiro degrau (início - distância), sem aproveitar o pico da vela.
- `otim`: na vela de entrada só o fechamento conta; o stop móvel sai a `td` do pico da vela.
A verdade fica entre as duas. Quando as duas discordam, só ticks reais (Testador do MT5) decidem.
As duas supõem ordem executada no preço pedido: a derrapagem entra no `custo`.
Custo ida e volta proporcional ao preço: `custo` em US$ com o ouro a 4000.
"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
from motor_bd11 import M5_COMPLETO, ohlc

@nb.njit(cache=True)
def niveis(H, L, C, N, olha):
    """Para cada vela H1 i (já fechada): topo de swing não rompido mais próximo acima e fundo mais próximo abaixo."""
    n = len(H); up = np.full(n, np.nan); dn = np.full(n, np.nan)
    for i in range(2 * N, n):
        mx = -1e18; mn = 1e18
        for j in range(i, max(N, i - olha), -1):
            if j <= i - N:
                if np.isnan(up[i]) and H[j] > mx and H[j] > C[i]:
                    ok = True
                    for q in range(1, N + 1):
                        if H[j - q] > H[j]: ok = False; break
                    if ok: up[i] = H[j]
                if np.isnan(dn[i]) and L[j] < mn and L[j] < C[i]:
                    ok = True
                    for q in range(1, N + 1):
                        if L[j - q] < L[j]: ok = False; break
                    if ok: dn[i] = L[j]
            if H[j] > mx: mx = H[j]
            if L[j] < mn: mn = L[j]
            if not np.isnan(up[i]) and not np.isnan(dn[i]): break
    return up, dn

@nb.njit(cache=True)
def sim(O, H, L, C, up, dn, atr, sexta, dist, sl, tp, ini, td, custo, otim):
    out = np.zeros((200000, 5)); m = 0
    s = 0; e = 0.0; st = 0.0; al = 0.0; a = 0.0; ib = 0; best = 0.0
    usado_u = np.nan; usado_d = np.nan
    for i in range(len(O)):
        novo = False
        if s == 0 and atr[i] > 0 and not sexta[i]:
            pu = up[i] - dist * atr[i]; pd_ = dn[i] + dist * atr[i]
            bu = up[i] == up[i] and up[i] != usado_u and H[i] >= pu
            bd = dn[i] == dn[i] and dn[i] != usado_d and L[i] <= pd_
            if bu and bd:   # os dois na mesma vela: fica o mais perto da abertura
                if abs(O[i] - pu) <= abs(O[i] - pd_): bd = False
                else: bu = False
            if bu or bd:
                a = atr[i]; ib = i; novo = True
                if bu: s = 1; e = max(O[i], pu); usado_u = up[i]
                else: s = -1; e = min(O[i], pd_); usado_d = dn[i]
                st = e - s * sl * a; al = e + s * tp * a; best = e
        if s == 0: continue
        pior = L[i] if s == 1 else H[i]; mel = H[i] if s == 1 else L[i]
        sai = np.nan
        if novo and otim:
            if (C[i] - st) * s <= 0: sai = st
            elif (C[i] - al) * s >= 0: sai = al
        else:
            if not novo and (O[i] - st) * s <= 0: sai = O[i]
            elif (pior - st) * s <= 0: sai = st
            elif (mel - al) * s >= 0: sai = al
        if np.isnan(sai) and sexta[i]: sai = C[i]
        if not np.isnan(sai):
            c = custo * e / 4000.0
            out[m, 0] = ib; out[m, 1] = i; out[m, 2] = s
            out[m, 3] = ((sai - e) * s - c) / (sl * a); out[m, 4] = ((sai - e) * s - c) / e * 4000; m += 1
            s = 0; continue
        if td > 0:
            ref = C[i] if (novo and otim) else mel
            if (ref - best) * s > 0: best = ref
            if (best - e) * s >= ini * a:
                x = best - s * td * a
                if (C[i] - x) * s < 0:      # passou pelo stop móvel dentro da própria vela
                    if not otim:
                        deg = e + s * (ini - td) * a      # primeiro degrau
                        if (deg - st) * s < 0: deg = st
                        if (deg - x) * s < 0: x = deg
                    c = custo * e / 4000.0
                    out[m, 0] = ib; out[m, 1] = i; out[m, 2] = s
                    out[m, 3] = ((x - e) * s - c) / (sl * a); out[m, 4] = ((x - e) * s - c) / e * 4000; m += 1
                    s = 0
                elif (x - st) * s > 0: st = x
    return out[:m]

def carregar(controle=0):
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True)[['open', 'high', 'low', 'close']]
    if controle: m = espelhar(m, controle)
    h = ohlc(m, '1h'); pc = h.close.shift(1)
    atr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    return m, h, atr

def espelhar(m, semente=1):
    """Controle sem vantagem: cada vela M5 tem o sinal do movimento sorteado (mantém volatilidade e forma das velas)."""
    rng = np.random.default_rng(semente); x = np.log(m.values); f = rng.random(len(x)) < .5
    o = x[:, 0]; hi = x[:, 1] - o; lo = x[:, 2] - o; c = x[:, 3] - o
    H, L, C = np.where(f, -lo, hi), np.where(f, -hi, lo), np.where(f, -c, c)
    salto = np.r_[0, o[1:] - x[:-1, 3]] * np.where(rng.random(len(x)) < .5, -1, 1)
    ab = x[0, 0] + np.cumsum(salto) + np.r_[0, np.cumsum(C)[:-1]]
    return pd.DataFrame(np.exp(np.c_[ab, ab + H, ab + L, ab + C]), index=m.index, columns=['open', 'high', 'low', 'close'])

def alinhar(m, h, s):
    """valor da última vela H1 fechada em cada vela M5"""
    return pd.Series(s, index=h.index).shift(1).reindex(m.index.floor('1h')).values

def resumo(o, idx, a, b, risco=0.005):
    t = idx[o[:, 0].astype(int)]; x = o[(t >= a) & (t < b)]
    if len(x) < 30: return dict(n=len(x), R=np.nan, PF=np.nan, cagr=np.nan, dd=np.nan, usd=np.nan, win=np.nan)
    r = x[:, 3]; eq = np.cumprod(1 + risco * r); pk = np.maximum.accumulate(np.r_[1, eq])[1:]
    anos = (min(pd.Timestamp(b), idx[-1]) - max(pd.Timestamp(a), idx[0])).days / 365.25
    return dict(n=len(x), R=r.mean(), PF=r[r > 0].sum() / -r[r < 0].sum(), cagr=eq[-1] ** (1 / anos) - 1,
                dd=(1 - eq / pk).max(), usd=x[:, 4].mean(), win=(r > 0).mean())

if __name__ == '__main__':
    ctrl = int(sys.argv[1]) if len(sys.argv) > 1 else 0   # argumento 1, 2...: roda no controle sorteado
    m, h, atr = carregar(ctrl); idx = m.index
    A = np.nan_to_num(alinhar(m, h, atr.values)); O, H, L, C = (m[c].values for c in ('open', 'high', 'low', 'close'))
    sexta = ((idx.dayofweek == 4) & (idx.hour >= 23)) | (idx.dayofweek > 4)
    NV = {}
    for N, olha in ((2, 48), (5, 200), (10, 200), (20, 500)):
        u, d = niveis(h.high.values, h.low.values, h.close.values, N, olha); NV[N] = (alinhar(m, h, u), alinhar(m, h, d))
    P1, P2 = ('2011-01-01', '2019-01-01'), ('2019-01-01', '2027-01-01')
    # 1) vantagem bruta: quanto o preço anda depois do rompimento, sem stop nem custo
    print('MOVIMENTO MÉDIO DEPOIS DO ROMPIMENTO (em ATR do H1, sem custo, sem stop)')
    for N, (u, d) in NV.items():
        ent = []; pu = pd_ = np.nan
        for i in np.where((H >= u) | (L <= d))[0]:
            if A[i] <= 0: continue
            if H[i] >= u[i] and u[i] != pu: ent.append((i, 1, max(O[i], u[i]))); pu = u[i]
            elif L[i] <= d[i] and d[i] != pd_: ent.append((i, -1, min(O[i], d[i]))); pd_ = d[i]
        ii = np.array([e[0] for e in ent]); ss = np.array([e[1] for e in ent]); ee = np.array([e[2] for e in ent])
        for nome, (a, b) in (('11-18', P1), ('19-26', P2)):
            k = (idx[ii] >= a) & (idx[ii] < b) & (ii < len(C) - 100); lin = []
            for hz in (0, 1, 3, 12, 48):
                v = (C[ii[k] + hz] - ee[k]) * ss[k] / A[ii[k]]; lin.append(f'{hz*5+5:>3}min {v.mean():+.3f}±{2*v.std()/np.sqrt(len(v)):.3f}')
            print(f'  pivô {N:>2} {nome} n={k.sum():>6}  ' + '  '.join(lin))
    # 2) grade de saídas
    linhas = []
    for N, dist, sl, tp, (ini, td), custo, otim in itertools.product(NV, (0., .1), (.25, .5, 1., 2.), (.5, 1., 3.),
            ((0., 0.), (.1, .1), (.25, .25), (.5, .5), (1., 1.)), (0., .35, .7, 1.5), (False, True)):
        o = sim(O, H, L, C, *NV[N], A, sexta, dist, sl, tp, ini, td, custo, otim)
        r1, r2 = resumo(o, idx, *P1), resumo(o, idx, *P2)
        linhas.append(dict(N=N, dist=dist, sl=sl, tp=tp, ini=ini, td=td, custo=custo, otim=otim,
                           **{k + '1': v for k, v in r1.items()}, **{k + '2': v for k, v in r2.items()}))
    T = pd.DataFrame(linhas); T.to_csv(f'/tmp/swing{ctrl}.csv', index=False)
    print('\nGRADE:', len(T) // 8, 'variantes. % com PF>1 e mediana do PF')
    for (c, ot), g in T.groupby(['custo', 'otim']):
        print(f"  custo {c:.2f} {'otim' if ot else 'pess'}: 11-18 {100*(g.PF1>1).mean():3.0f}% (med {g.PF1.median():.2f})  19-26 {100*(g.PF2>1).mean():3.0f}% (med {g.PF2.median():.2f})  nas duas {100*((g.PF1>1)&(g.PF2>1)).mean():3.0f}%  PF>=1,2 nas duas {((g.PF1>=1.2)&(g.PF2>=1.2)).sum()}")
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
    for ot in (False, True):
        g = T[(T.custo == .35) & (T.otim == ot)].sort_values('PF1', ascending=False).head(6)
        print('\nMelhores de 2011-18, custo 0,35,', 'otimista' if ot else 'pessimista'); print(g.drop(columns=['otim', 'custo']).round(3).to_string(index=False))
