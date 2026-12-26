"""Order block (SMC) no ouro e no Blue Dragon 1.11 (26/12/2026, pedido do dono). Só pesquisa: não muda robô nem demo.

Regra objetiva do order block (OB) de alta; o de baixa é o espelho. Tudo só com velas já fechadas:
  bos     : a vela t fecha acima do último topo confirmado (fractal de 3 velas de cada lado) ainda não rompido, e a perna
            (do fundo entre o topo e t até o fechamento de t) tem pelo menos 2 ATR(14).
            OB = última vela de baixa no fundo da perna ou antes dele (até 10 velas).
  impulso : em até 3 velas o preço anda pelo menos 2 ATR (fechamento de t - abertura da 1a). OB = última vela de baixa antes
            delas (até 5 velas).
  Zona = da máxima da vela do OB até a menor mínima entre ela e t. Cada vela vira OB uma vez só.
Parte A, OB sozinho (M15, H1, H4): vale o primeiro retorno à zona em até 50 velas. Entradas: ordem limitada na borda, no meio, ou
  'confirma' (depois do toque, até 3 velas, uma de alta fecha acima da zona: compra na abertura seguinte).
  Stop 0,1 ATR além da zona (mínimo 0,5 ATR), alvo 1/2/3R, no máximo 20 dias, uma posição por vez, risco 1% composto.
  Custo: spread US$0,25 a US$4.000 e swap da corretora, os dois proporcionais ao preço. Pior caso dentro da vela M5.
  216 variantes (3 tempos x 2 definições x com/sem exigir FVG na perna x 3 entradas x com/sem EMA200 x 3 alvos).
  Escolha em 2011-18, medida em 2019-26. Controle: a mesma ordem (lado, distância e tamanho da zona em ATR) posta numa vela
  sorteada do mesmo ano (e do mesmo lado da EMA200 quando a variante usa o filtro).
Parte B, Blue Dragon 1.11 (motor_bd11, swap do Testador, risco 1%): filtros e entrada limitada no OB.
  Controle dos filtros: cortar ao acaso a mesma fração dos sinais (200 sorteios).
Resultado (26/12/2026): sozinho REPROVADO (216 variantes: média +0,00R sem custo, -0,05R com custo, sorteio -0,04R; a melhor de
  2011-18 deu CAGR 1,2% em 2019-26, dentro do sorteio). No Blue Dragon: entrada no OB piora todas as 16; dos 72 filtros, 'não entrar
  com OB contrário H4 (bos) a até 6 ATR à frente' foi o melhor de 2011-18 (+98% x +55%) e se manteve em 2019-26 (+107% x +67%),
  queda 13% x 22%. Com a mão da demo o ganho é pequeno (CAGR 9,9% x 9,3%). CANDIDATO a teste no Testador, não aprovado.
Uso: python3 tools/pesquisa_orderblock.py PASTA_DE_SAIDA [a] [b]
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
from motor_bd11 import rodar, periodo, ohlc, M5_COMPLETO, h4_corretora, dados_completo, MULT, SW_COMPRA, SW_VENDA

V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
FIM = '2026-12-17'
PER = {'2011-18': ('2011-05-10', '2019-01-01'), '2019-26': ('2019-01-01', FIM), '2011-14': ('2011-05-10', '2015-01-01'),
       '2015-18': ('2015-01-01', '2019-01-01'), '2019-22': ('2019-01-01', '2023-01-01'), '2023-26': ('2023-01-01', FIM),
       '2017-26': ('2017-01-01', FIM), '2011-26': ('2011-05-10', FIM)}
PASSO = {'15min': 15, '1h': 60, '4h': 240, '1D': 1440}
VALE = 50

def cagr(ret, p):
    a, b = PER[p]; anos = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
    return (1 + ret) ** (1 / anos) - 1 if ret > -1 else -1.0

def atr(h, n=14):
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    return np.nan_to_num(tr.rolling(n).mean().values)

def _alta(O, H, L, C, A, modo, disp=2.0, k=3):
    """OBs de alta: (t, topo, fundo, tem_fvg). O de baixa usa os preços com sinal trocado."""
    out = []; usado = set(); topo = None
    for t in range(20, len(C)):
        a = A[t]
        if a <= 0: continue
        ob = -1
        if modo == 'bos':
            j = t - k - 1                               # topo confirmado no fechamento da vela t-1
            if H[j] == H[j - k:j + k + 1].max(): topo = j
            if topo is None or C[t] <= H[topo]: continue
            j = topo; topo = None                       # nível rompido: não vale de novo
            g = j + int(np.argmin(L[j:t + 1]))
            if C[t] - L[g] < disp * a: continue
            q0, lim = g, 10
        else:
            for n in (1, 2, 3):
                if C[t] - O[t - n + 1] >= disp * a: break
            else: continue
            q0, lim = t - n, 5
        for q in range(q0, max(q0 - lim, 0), -1):
            if C[q] < O[q]: ob = q; break
        if ob < 0 or ob in usado or ob == t: continue
        usado.add(ob)
        top, bot = H[ob], L[ob:t + 1].min()
        if C[t] <= top: continue                        # o preço precisa ter saído da zona
        fvg = any(L[x] > H[x - 2] for x in range(max(ob + 1, 2), t + 1))
        out.append((t, top, bot, fvg))
    return out

def orderblocks(h, modo):
    O, H, L, C = (h[c].values for c in ('open', 'high', 'low', 'close')); A = atr(h)
    z = [(t, 1, a, b, f) for t, a, b, f in _alta(O, H, L, C, A, modo)]
    z += [(t, -1, -a, -b, f) for t, a, b, f in _alta(-O, -L, -H, -C, A, modo)]   # borda (perto do preço), fundo (longe)
    z.sort()
    return dict(t=np.array([x[0] for x in z]), s=np.array([x[1] for x in z]), borda=np.array([x[2] for x in z]),
                longe=np.array([x[3] for x in z]), fvg=np.array([x[4] for x in z]))

# ---------------- Parte A ----------------
@nb.njit(cache=True, parallel=True)
def simular(O, H, L, C, swm, ini, ho, hh, hl, hc, t, lado, borda, longe, at, entrada, rr, spr_b, swc, swv, maxb):
    """entrada 0 borda, 1 meio, 2 confirma. Devolve R, barra de entrada e de saída (-1 = sem operação)."""
    n = len(t); N = len(C); R = np.full(n, np.nan); E = np.full(n, -1); S = np.full(n, -1)
    for k in nb.prange(n):
        s = lado[k]; a0 = ini[t[k] + 1]; tf = min(t[k] + 1 + VALE, len(ini) - 1); a1 = ini[tf]
        nivel = borda[k] if entrada != 1 else (borda[k] + longe[k]) / 2
        f = -1; ep = 0.0
        for i in range(a0, a1):
            spr = spr_b * O[i] / 4000.0
            if s == 1:
                if O[i] + spr <= nivel: f = i; ep = O[i] + spr; break
                if L[i] + spr <= nivel: f = i; ep = nivel; break
            else:
                if O[i] >= nivel: f = i; ep = O[i]; break
                if H[i] >= nivel: f = i; ep = nivel; break
        if f < 0: continue
        sl = longe[k] - s * 0.1 * at[k]
        if entrada == 2:
            u = np.searchsorted(ini, f, side='right') - 1; ok = -1
            for x in range(u, min(u + 3, len(hc) - 1)):
                if (hc[x] - longe[k]) * s < 0: break
                if (hc[x] - ho[x]) * s > 0 and (hc[x] - borda[k]) * s > 0: ok = x; break
            if ok < 0: continue
            for x in range(u, ok + 1):
                ex = hl[x] if s == 1 else hh[x]
                if (ex - s * 0.1 * at[k] - sl) * s < 0: sl = ex - s * 0.1 * at[k]
            f = ini[ok + 1]
            if f >= N: continue
            ep = O[f] + (spr_b * O[f] / 4000.0 if s == 1 else 0.0)
            if (ep - sl) * s <= 0: continue
            if abs(ep - sl) < 0.5 * at[k]: sl = ep - s * 0.5 * at[k]
        else:
            if abs(nivel - sl) < 0.5 * at[k]: sl = nivel - s * 0.5 * at[k]
        ref = ep if entrada == 2 else nivel
        d = abs(ref - sl); tp = ref + s * rr * d; r = np.nan; sw = 0.0
        ult = min(f + maxb, N) - 1; j = ult
        for i in range(f, ult + 1):
            spr = spr_b * O[i] / 4000.0
            if i > f and swm[i] > 0: sw += (swc if s == 1 else swv) * O[i] / 4000.0 * swm[i] / (d * 100.0)
            if s == 1:
                if L[i] <= sl: r = ((min(sl, O[i]) if i > f else sl) - ep) / d; j = i; break
                if H[i] >= tp and (i > f or entrada == 2): r = (max(tp, O[i]) - ep) / d if i > f else (tp - ep) / d; j = i; break
            else:
                if H[i] + spr >= sl: r = (ep - (max(sl, O[i] + spr) if i > f else sl)) / d; j = i; break
                if L[i] + spr <= tp and (i > f or entrada == 2): r = (ep - (min(tp, O[i] + spr) if i > f else tp)) / d; j = i; break
        if np.isnan(r): r = (C[j] - ep) / d if s == 1 else (ep - C[j] - spr_b * C[j] / 4000.0) / d
        R[k] = r + sw; E[k] = f; S[k] = j
    return R, E, S

@nb.njit(cache=True)
def uma_por_vez(E, S, ordem):
    ok = np.zeros(len(E), np.bool_); livre = -1
    for k in ordem:
        if E[k] >= 0 and E[k] > livre: ok[k] = True; livre = S[k]
    return ok

def curva(R, risco=0.01):
    B = np.cumprod(1 + risco * R); pico = np.maximum.accumulate(np.r_[1.0, B])[1:]
    return (B[-1] - 1, (1 - B / pico).max()) if len(R) else (0.0, 0.0)

class Tempo:
    def __init__(self, m, tf):
        h = ohlc(m, tf); self.h = h; self.tf = tf; self.A = atr(h)
        self.o, self.hi, self.lo, self.c = (h[x].values for x in ('open', 'high', 'low', 'close'))
        self.ema = h.close.ewm(span=200, adjust=False).mean().values
        self.ini = np.searchsorted(m.index.values, h.index.values); self.ano = h.index.year.values
        self.lado_ema = np.where(self.c > self.ema, 1, -1)

ENT = {'borda': 0, 'meio': 1, 'confirma': 2}
class ParteA:
    def __init__(self, m):
        self.O, self.H, self.L, self.C = (m[c].values for c in ('open', 'high', 'low', 'close'))
        dia = m.index.normalize().values; novo = np.r_[False, dia[1:] != dia[:-1]]
        self.swm = np.where(novo, MULT[m.index.dayofweek.values], 0.0)
        self.t5 = m.index.values
        self.T = {tf: Tempo(m, tf) for tf in ('15min', '1h', '4h')}
        self.Z = {(tf, mo): orderblocks(self.T[tf].h, mo) for tf in self.T for mo in ('bos', 'impulso')}
        self.lim = {p: (np.datetime64(a), np.datetime64(b)) for p, (a, b) in PER.items()}

    def eventos(self, tf, modo, fvg, tend):
        T = self.T[tf]; Z = self.Z[tf, modo]; q = (Z['t'] > 220) & (Z['t'] < len(T.c) - 2)
        if fvg: q &= Z['fvg']
        if tend: q &= T.lado_ema[Z['t']] == Z['s']
        return {k: v[q] for k, v in Z.items()}

    def sorteio(self, tf, z, tend, rng):
        """Mesma geometria (em ATR) numa vela sorteada do mesmo ano, com o mesmo lado da EMA200 se tend."""
        T = self.T[tf]; t = z['t']; novo = np.empty_like(t); valid = np.arange(221, len(T.c) - 2)
        for ano in np.unique(T.ano[t]):
            for s in (1, -1):
                q = (T.ano[t] == ano) & (z['s'] == s)
                v = valid[(T.ano[valid] == ano) & ((T.lado_ema[valid] == s) if tend else True)]
                if q.any(): novo[q] = rng.choice(v, q.sum())
        f = T.A[novo] / T.A[t]
        return dict(t=novo, s=z['s'], borda=T.c[novo] - (T.c[t] - z['borda']) * f, longe=T.c[novo] - (T.c[t] - z['longe']) * f)

    def rodar(self, tf, z, entrada, rr, spr=0.25, swap=True):
        T = self.T[tf]
        R, E, S = simular(self.O, self.H, self.L, self.C, self.swm, T.ini, T.o, T.hi, T.lo, T.c, z['t'], z['s'], z['borda'], z['longe'],
                          T.A[z['t']], ENT[entrada], rr, spr, SW_COMPRA if swap else 0.0, SW_VENDA if swap else 0.0, 20 * 276)
        ordem = np.argsort(E, kind='stable'); ok = uma_por_vez(E, S, ordem); ordem = ordem[ok[ordem]]
        return R[ordem], self.t5[E[ordem]], z['s'][ordem]

    def medir(self, R, te):
        r = {}
        for p, (a, b) in self.lim.items():
            x = R[(te >= a) & (te < b)]; g = x[x > 0].sum(); l = -x[x < 0].sum(); ret, dd = curva(x)
            r.update({p + ' n': len(x), p + ' R': x.mean() if len(x) else 0.0, p + ' pf': g / l if l > 0 else 0, p + ' cagr': cagr(ret, p), p + ' dd': dd})
        return r

def parte_a(m, saida, nsort=100):
    P = ParteA(m)
    for k, z in P.Z.items(): print(k, 'OBs', len(z['t']), 'com FVG', int(z['fvg'].sum()))
    G = [(tf, mo, fv, en, te, rr) for tf in P.T for mo in ('bos', 'impulso') for fv in (False, True) for te in (False, True)
         for en in ENT for rr in (1.0, 2.0, 3.0)]
    ev = {(tf, mo, fv, te): P.eventos(tf, mo, fv, te) for tf, mo, fv, en, te, rr in G}
    linhas = []
    for g in G:
        tf, mo, fv, en, te, rr = g; z = ev[tf, mo, fv, te]
        base = dict(tempo=tf, regra=mo, fvg=fv, entrada=en, ema200=te, alvo=rr)
        R0, _, _ = P.rodar(tf, z, en, rr, 0.0, False); R, t, s = P.rodar(tf, z, en, rr)
        linhas.append({**base, 'R sem custo': R0.mean(), 'acerto': (R > 0).mean(), **P.medir(R, t)})
    df = pd.DataFrame(linhas)
    # controle: todas as variantes com as ordens em velas sorteadas
    a, b = P.lim['2011-18']; c, d = P.lim['2019-26']
    X = np.zeros((nsort, len(G), 4)); rng = np.random.default_rng(26)
    for i in range(nsort):
        sz = {k: P.sorteio(k[0], z, k[3], rng) for k, z in ev.items()}
        for j, (tf, mo, fv, en, te, rr) in enumerate(G):
            R, t, s = P.rodar(tf, sz[tf, mo, fv, te], en, rr); u = R[(t >= a) & (t < b)]; v = R[(t >= c) & (t < d)]
            X[i, j] = u.mean(), v.mean(), R.mean(), curva(R)[0]
    df['sorteio 11-18'] = X[:, :, 0].mean(0); df['sorteio 19-26'] = X[:, :, 1].mean(0); df['sorteio R'] = X[:, :, 2].mean(0)
    df['pct 11-18'] = (X[:, :, 0] < df['2011-18 R'].values).mean(0); df['pct 19-26'] = (X[:, :, 1] < df['2019-26 R'].values).mean(0)
    df['pct 11-26'] = (X[:, :, 2] < df['2011-26 R'].values).mean(0)
    df.to_csv(os.path.join(saida, 'ob_sozinho.csv'), index=False); np.save(os.path.join(saida, 'ob_sorteio.npy'), X)
    return df, X

# ---------------- Parte B ----------------
def barras_h4(m):
    h = ohlc(m, '4h'); h4 = h4_corretora()
    return pd.concat([h[h.index < h4.index[0]], h4[['open', 'high', 'low', 'close']]])

def sinal_base(h, N=20):
    hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1); c = h.close.values
    return np.where(c > hi, 1, np.where(c < lo, -1, 0))

def zonas(D, hf, tf, modo, vale=100):
    """OBs com a hora em que ficam conhecidos e a hora do primeiro toque (fim da validade; no máximo 'vale' velas)."""
    Z = orderblocks(hf, modo); t5 = D['idx'].values; p = np.timedelta64(PASSO[tf], 'm')
    nasce = hf.index.values[Z['t']] + p; morre = nasce + vale * p
    fim_i = hf.index.values[np.minimum(Z['t'] + vale, len(hf) - 1)] + p; morre = np.maximum(morre, fim_i)
    for k in range(len(nasce)):
        i0, i1 = np.searchsorted(t5, [nasce[k], morre[k]])
        x = (D['L'][i0:i1] <= Z['borda'][k]) if Z['s'][k] == 1 else (D['H'][i0:i1] >= Z['borda'][k])
        if x.any(): morre[k] = t5[i0 + int(np.argmax(x))]
    return dict(Z, nasce=nasce, morre=morre)

def situacao(h, base, z):
    """Para cada sinal: distância (ATR) até o OB a favor mais perto atrás do preço, até o OB contrário mais perto à frente, e idade
    (h) do OB a favor mais novo."""
    A = atr(h); c = h.close.values; ts = h.index.values + np.timedelta64(240, 'm'); n = len(h)
    apoio = np.full(n, np.inf); parede = np.full(n, np.inf); idade = np.full(n, np.inf); nivel = np.full(n, np.nan)
    for t in np.nonzero(base)[0]:
        if A[t] <= 0: continue
        s = base[t]; viva = (z['nasce'] <= ts[t]) & (z['morre'] > ts[t])
        q = viva & (z['s'] == s) & ((c[t] - z['borda']) * s >= 0)
        if q.any():
            d = (c[t] - z['borda'][q]) * s / A[t]; apoio[t] = d.min(); nivel[t] = z['borda'][q][d.argmin()]
        q = viva & (z['s'] == -s) & ((z['borda'] - c[t]) * s >= 0)
        if q.any(): parede[t] = ((z['borda'][q] - c[t]) * s / A[t]).min()
        q = (z['nasce'] <= ts[t]) & (z['s'] == s)
        if q.any(): idade[t] = (ts[t] - z['nasce'][q].max()) / np.timedelta64(1, 'h')
    return apoio, parede, idade, nivel

def com_sinal(D, h, sig):
    d = dict(D); s = pd.Series(sig, index=h.index).shift(1)
    d['sig'] = np.nan_to_num(s.reindex(D['idx'].floor('4h')).values).astype(np.int64)
    return d

def entrada_limite(D, h, base, nivel, W, sem):
    """Ordem limitada no nível por W velas H4; sem OB ou sem execução: 'pula' ou 'mercado'."""
    t5 = D['idx'].values; O = D['O'].copy(); nova = D['nova'].copy(); sig = np.zeros(len(O), np.int64); ini = np.searchsorted(t5, h.index.values)
    for t in np.nonzero(base)[0]:
        if t + 1 + W >= len(h): continue
        s = base[t]; a0, a1 = ini[t + 1], ini[t + 1 + W]; e = nivel[t]
        if a0 >= len(O): continue
        if np.isnan(e):
            if sem == 'mercado': sig[a0] = s
            continue
        for i in range(a0, min(a1, len(O))):
            sp = 0.25 * O[i] / 4000.0
            if s == 1 and D['L'][i] + sp <= e or s == -1 and D['H'][i] >= e:
                if s == 1: O[i] = min(D['O'][i], e - sp)
                else: O[i] = max(D['O'][i], e)
                sig[i] = s; nova[i] = True; break
        else:
            if sem == 'mercado' and a1 < len(O): sig[a1] = s
    d = dict(D); d['O'] = O; d['nova'] = nova; d['sig'] = sig
    return d

def mao(df, h):
    """Mão F075 da demo (0,375/0,75/1,5% conforme a força da tendência)."""
    A = atr(h); f = (h.close - h.close.ewm(span=200, adjust=False).mean()).values / np.where(A > 0, A, np.nan)
    p = h.index.searchsorted(df.t_in.dt.floor('4h').values) - 1; x = f[p] * df.lado.values
    y = df.copy(); y['f'] = y.f * np.where(x < 2, .375, np.where(x < 5, .75, 1.5))
    return y

def resumo(df, nome, h, **ex):
    r = {'variante': nome, **ex}
    for p, (a, b) in PER.items():
        x = periodo(df, a, b); r.update({p + ' n': x['n'], p + ' R': x['er'], p + ' ret': x['ret'], p + ' cagr': cagr(x['ret'], p), p + ' dd': x['dd'], p + ' pf': x['pf']})
    y = mao(df, h)
    for p in ('2011-18', '2019-26', '2011-26'):
        x = periodo(y, *PER[p]); r.update({'demo ' + p + ' cagr': cagr(x['ret'], p), 'demo ' + p + ' dd': x['dd']})
    return r

def parte_b(m, saida, nsort=200):
    D = dados_completo(20); h = barras_h4(m); base = sinal_base(h); tot = (base != 0).sum(); rng = np.random.default_rng(26)
    L = [resumo(rodar(com_sinal(D, h, base), **V111), '1.11 atual', h, mantem=1.0)]
    for tf, nome in (('1h', 'H1'), ('4h', 'H4'), ('1D', 'D1')):
        hf = h if tf == '4h' else ohlc(m, tf)
        for modo in ('bos', 'impulso'):
            ap, pa, idd, niv = situacao(h, base, zonas(D, hf, tf, modo)); hs = PASSO[tf] / 60
            F = {'OB a favor a até 2 ATR': ap <= 2, 'OB a favor a até 4 ATR': ap <= 4, 'OB a favor nas últimas 3 velas': idd <= 3 * hs,
                 'OB a favor nas últimas 10 velas': idd <= 10 * hs, 'sem OB contrário a até 3 ATR': pa > 3, 'sem OB contrário a até 6 ATR': pa > 6}
            for n, f in F.items():
                for inv in (False, True):
                    g = ~f if inv else f; sg = np.where(g, base, 0)
                    L.append(resumo(rodar(com_sinal(D, h, sg), **V111), f'{nome} {modo}: {"NÃO " if inv else ""}{n}', h, mantem=(sg != 0).sum() / tot, tipo='filtro'))
            if tf != '1D':
                for W in (3, 6):
                    for sem in ('pula', 'mercado'):
                        L.append(resumo(rodar(entrada_limite(D, h, base, niv, W, sem), **V111), f'{nome} {modo}: limite no OB, {W} velas, senão {sem}', h, mantem=1.0, tipo='entrada'))
    L.append(resumo(rodar(entrada_limite(D, h, base, np.where(base != 0, h.close.values + base * 1e4, np.nan), 3, 'pula'), **V111), 'conferência: limite sempre executado = a mercado', h, mantem=1.0))
    df = pd.DataFrame(L)
    niveis = np.arange(0.05, 1.0, 0.05); S = np.zeros((len(niveis), nsort, 3))
    for i, q in enumerate(niveis):
        for j in range(nsort):
            x = rodar(com_sinal(D, h, np.where(rng.random(len(base)) < q, base, 0)), **V111)
            S[i, j] = [periodo(x, *PER[p])['ret'] for p in ('2011-18', '2019-26', '2011-26')]
    for c, p in enumerate(('2011-18', '2019-26', '2011-26')):
        df['pct ' + p] = [(S[np.abs(niveis - k).argmin(), :, c] < v).mean() if t == 'filtro' else np.nan for k, v, t in zip(df.mantem, df[p + ' ret'], df.tipo)]
    df.to_csv(os.path.join(saida, 'ob_bluedragon.csv'), index=False)
    return df

if __name__ == '__main__':
    saida = sys.argv[1]; os.makedirs(saida, exist_ok=True); q = sys.argv[2:] or ['a', 'b']
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True)
    if 'a' in q: parte_a(m, saida)
    if 'b' in q: parte_b(m, saida)
