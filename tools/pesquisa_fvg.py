"""Fair value gap (FVG) no ouro e no Blue Dragon 1.11 (20/12/2026, pedido do dono).

FVG de alta na vela t (padrão de 3 velas t-2, t-1, t): mínima de t acima da máxima de t-2. Faixa = [máx(t-2), mín(t)].
FVG de baixa: máxima de t abaixo da mínima de t-2. Faixa = [máx(t), mín(t-2)].

Parte A, FVG sozinho (H1 e H4 montados do M5 em hora do servidor, 2011-05 a 2026-12):
  ordem limitada na borda da faixa (ou no meio) por até W velas depois do FVG; compra quando o ask toca o preço.
  Stop do outro lado da faixa + 0,1 ATR (mínimo 0,5 ATR), alvo 1R/2R/3R, sem zero a zero, saída forçada em 20 dias.
  Cada operação é medida sozinha (sem fila de posições), em R, com e sem spread (US$0,25 a US$4.000, proporcional).
  Variantes: tamanho mínimo da faixa (0 / 0,5 ATR) e só a favor da tendência (fechamento acima/abaixo da EMA200 do tempo).
Parte B, Blue Dragon 1.11 (motor tools/motor_bd11.py, swap do Testador, risco 1%):
  filtro : só entra se houve FVG no sentido do rompimento nas últimas K velas H4 (ou o contrário: só se NÃO houve).
  entrada: em vez de entrar a mercado, ordem limitada na borda do FVG H4 (ou H1) aberto mais próximo abaixo do preço
           (compra) / acima (venda), válida por W velas H4; sem FVG, pula o sinal (ou entra a mercado).
           Controle: ordem limitada a 0,25 / 0,5 ATR abaixo da abertura, sem FVG (para saber se é o FVG ou só o recuo).
  Stop 2 ATR da entrada, alvo 3R, zero a zero e trava como a 1.11.
Resultado (20/12/2026): REPROVADO como robô sozinho e no Blue Dragon.
  A: todos os FVGs ~0R antes do custo e -0,02 a -0,07R com spread (48 variantes com spread: média -0,05R nos FVGs
     de qualquer tamanho, +0,01R nos grandes >=0,5 ATR). A melhor de 2011-18 (+0,09R) deu -0,04R em 2019-26.
     Só 2 de 48 positivas nos 4 quadrimestres (H4, faixa grande, meio da faixa, a favor da EMA200, alvo 1R: +0,08R,
     536 operações): pista fraca, dentro do acaso para 48 tentativas.
  B: 1.11 a mercado 2011-18 +55% | 2019-26 +67% | 2017-26 +85% (queda 16%, PF 1,22).
     Filtro FVG nas últimas 3 H4: +53 | +36 | +69%; última 1 H4: +53 | +14 | +23%; faixa >=0,5 ATR: +12 | +37 | +31%.
     Filtro inverso (sem FVG): +17 | +57 | +50%. Entrada limitada no FVG H4/H1: -14 a +31% em 2011-18, 2017-21 negativo em
     todas. O controle (limite 0,25-1 ATR abaixo, sem FVG) também piora (+3 a +19% em 2017-26): esperar recuo perde os
     rompimentos que não voltam, e o FVG não é melhor que um recuo qualquer. Limite 0 ATR = 1.11 (confere o mecanismo).
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
from motor_bd11 import rodar, periodo, ohlc, M5_COMPLETO, h4_corretora, dados_completo

V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
PER = {'2011-18': ('2011-05-01', '2019-01-01'), '2019-26': ('2019-01-01', '2027-01-01'),
       '2017-21': ('2017-01-01', '2022-01-01'), '2022-26': ('2022-01-01', '2027-01-01'),
       '2017-26': ('2017-01-01', '2027-01-01')}
QUAD = [('2011-14', 2011, 2015), ('2015-18', 2015, 2019), ('2019-22', 2019, 2023), ('2023-26', 2023, 2027)]

def atr(h, n=14):
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean().values

def fvgs(h, minsz=0.0):
    """Lista de FVGs: (t, lado, topo, fundo, atr). Topo/fundo = limites da faixa."""
    H, L = h.high.values, h.low.values; A = atr(h)
    out = []
    for t in range(2, len(h)):
        a = A[t]
        if not a > 0: continue
        if L[t] > H[t - 2] and L[t] - H[t - 2] >= minsz * a: out.append((t, 1, L[t], H[t - 2], a))
        elif H[t] < L[t - 2] and L[t - 2] - H[t] >= minsz * a: out.append((t, -1, L[t - 2], H[t], a))
    return out

# ---------------- Parte A ----------------
@nb.njit(cache=True)
def sim_limite(O, H, L, C, i0, i1, lado, ent, stp, rr, spr_b, maxb):
    """Para cada ordem: procura a execução entre as barras M5 i0..i1-1, depois anda até stop/alvo (pior caso).
    Devolve R (nan se não executou) e barra de entrada."""
    n = len(ent); R = np.full(n, np.nan); IB = np.full(n, -1)
    for k in range(n):
        s = lado[k]; e = ent[k]; sl = stp[k]; d = abs(e - sl); tp = e + s * rr * d
        f = -1; ep = 0.0
        for i in range(i0[k], min(i1[k], len(C))):
            spr = spr_b * O[i] / 4000.0
            if s == 1:
                if O[i] + spr <= e: f = i; ep = O[i] + spr; break
                if L[i] + spr <= e: f = i; ep = e; break
            else:
                if O[i] >= e: f = i; ep = O[i]; break
                if H[i] >= e: f = i; ep = e; break
        if f < 0: continue
        IB[k] = f; r = np.nan
        for i in range(f, min(f + maxb, len(C))):
            spr = spr_b * O[i] / 4000.0
            if s == 1:
                if L[i] <= sl: r = (min(sl, O[i]) - ep) / d if i > f else (sl - ep) / d; break
                if H[i] >= tp and i > f: r = (tp - ep) / d; break
            else:
                if H[i] + spr >= sl: r = (ep - max(sl, O[i] + spr)) / d if i > f else (ep - sl) / d; break
                if L[i] + spr <= tp and i > f: r = (ep - tp) / d; break
        if np.isnan(r):
            j = min(f + maxb, len(C)) - 1
            r = ((C[j] - ep) if s == 1 else (ep - C[j] - spr_b * C[j] / 4000.0)) / d
        R[k] = r
    return R, IB

def parte_a(m):
    O, H, L, C = (m[c].values for c in ('open', 'high', 'low', 'close'))
    t5 = m.index.values
    rows = []
    for tf, W in (('1h', 12), ('4h', 6)):
        h = ohlc(m, tf); A = atr(h)
        ema = h.close.ewm(span=200, adjust=False).mean().values; cl = h.close.values
        ini = np.searchsorted(t5, h.index.values)            # 1a barra M5 de cada vela
        for minsz in (0.0, 0.5):
            F = fvgs(h, minsz)
            for onde in ('borda', 'meio'):
                for filtro in ('todos', 'tendencia'):
                    sel = [f for f in F if f[0] + 1 + W < len(h) and
                           (filtro == 'todos' or (cl[f[0]] - ema[f[0]]) * f[1] > 0)]
                    t = np.array([f[0] for f in sel]); s = np.array([f[1] for f in sel], dtype=np.int64)
                    top = np.array([f[2] for f in sel]); bot = np.array([f[3] for f in sel]); a = np.array([f[4] for f in sel])
                    if onde == 'borda': e = np.where(s == 1, top, bot)
                    else: e = (top + bot) / 2
                    far = np.where(s == 1, bot, top)
                    sl = far - s * 0.1 * a
                    d = np.maximum(np.abs(e - sl), 0.5 * a); sl = e - s * d
                    i0 = ini[t + 1]; i1 = ini[t + 1 + W]
                    for rr in (1.0, 2.0, 3.0):
                        for spr in (0.0, 0.25):
                            R, IB = sim_limite(O, H, L, C, i0, i1, s, e, sl, rr, spr, 20 * 288)
                            ok = ~np.isnan(R); ano = pd.DatetimeIndex(t5[np.where(IB >= 0, IB, 0)]).year.values
                            r = dict(tempo=tf.upper(), faixa_min=minsz, entrada=onde, filtro=filtro, alvo=rr, spread=spr,
                                     fvgs=len(sel), exec_pct=round(100 * ok.mean()), n=int(ok.sum()),
                                     acerto=round(100 * (R[ok] > 0).mean()), R=round(np.nanmean(R), 3))
                            for nome, a0, a1 in QUAD:
                                q = ok & (ano >= a0) & (ano < a1)
                                r[nome] = round(R[q].mean(), 3) if q.any() else np.nan
                            rows.append(r)
    return pd.DataFrame(rows)

# ---------------- Parte B ----------------
def barras_h4(m):
    h = ohlc(m, '4h'); h4 = h4_corretora()
    return pd.concat([h[h.index < h4.index[0]], h4[['open', 'high', 'low', 'close']]])

def sinal_base(h, N=20):
    hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1)
    c = h.close.values
    return np.where(c > hi, 1, np.where(c < lo, -1, 0))

def resumo(df, nome):
    r = {'variante': nome}
    for p, (a, b) in PER.items():
        x = periodo(df, a, b)
        r[p + ' ret%'] = round(x['ret'] * 100); r[p + ' dd%'] = round(x['dd'] * 100); r[p + ' pf'] = round(x['pf'], 2)
        if p in ('2011-18', '2019-26'): r[p + ' n'] = x['n']
    return r

def filtro_b(D, h, base, K, minsz, inverso=False):
    A = atr(h); H, L = h.high.values, h.low.values
    bull = np.zeros(len(h), bool); bear = np.zeros(len(h), bool)
    for t in range(2, len(h)):
        if A[t] > 0:
            bull[t] = L[t] > H[t - 2] and L[t] - H[t - 2] >= minsz * A[t]
            bear[t] = H[t] < L[t - 2] and L[t - 2] - H[t] >= minsz * A[t]
    tb = pd.Series(bull).rolling(K, min_periods=1).max().values > 0
    tr = pd.Series(bear).rolling(K, min_periods=1).max().values > 0
    tem = np.where(base == 1, tb, np.where(base == -1, tr, False))
    if inverso: tem = ~tem
    sig = np.where(tem, base, 0)
    s = pd.Series(sig, index=h.index).shift(1)
    d = dict(D); d['sig'] = np.nan_to_num(s.reindex(D['idx'].floor('4h')).values).astype(np.int64)
    return d

def entrada_b(D, h, base, modo, W, hf=None, look=10, onde='borda', sem='pula', recuo=0.0):
    """Troca a entrada a mercado por ordem limitada. Devolve dados para o motor com a entrada na barra M5 da execução
    (nova=True nessa barra; o motor repete a gestão com o mesmo fechamento H4, o que não muda nada)."""
    t5 = D['idx'].values; O = D['O'].copy(); Hm, Lm = D['H'], D['L']
    nova = D['nova'].copy(); sig = np.zeros(len(O), np.int64)
    ini = np.searchsorted(t5, h.index.values); A = atr(h)
    if hf is not None:   # FVGs no tempo hf (H4 ou H1)
        F = fvgs(hf); fim_f = hf.index.values + (hf.index.values[1] - hf.index.values[0])  # fecha a vela t
        ft = np.array([fim_f[f[0]] for f in F]); fs = np.array([f[1] for f in F])
        fe = np.array([(f[2] if f[1] == 1 else f[3]) if onde == 'borda' else (f[2] + f[3]) / 2 for f in F])
        ffar = np.array([f[3] if f[1] == 1 else f[2] for f in F])
        passo = hf.index.values[1] - hf.index.values[0]
    nfvg = nexec = 0
    for t in np.nonzero(base)[0]:
        if t + 1 + W >= len(h): continue
        s = base[t]; a0 = ini[t + 1]; a1 = ini[t + 1 + W]
        if a0 >= len(O): continue
        P = O[a0]; spr = 0.25 * P / 4000.0
        e = np.nan
        if hf is None:
            e = (P + spr - recuo * A[t]) if s == 1 else (P + recuo * A[t])
        else:
            t_fim = h.index.values[t] + (h.index.values[1] - h.index.values[0])
            j = np.nonzero((ft <= t_fim) & (ft > t_fim - look * passo) & (fs == s))[0]
            best = np.nan
            for q in j:
                lv = fe[q]
                if (P - lv) * s <= 0: continue                     # a borda tem de estar do lado do recuo
                k0 = np.searchsorted(t5, ft[q])                    # ainda não tocada desde que se formou
                if k0 < a0 and ((Lm[k0:a0].min() <= lv) if s == 1 else (Hm[k0:a0].max() >= lv)): continue
                if np.isnan(best) or (lv - best) * s > 0: best = lv
            e = best
        if np.isnan(e):
            if sem == 'mercado': sig[a0] = s
            continue
        nfvg += 1
        for i in range(a0, min(a1, len(O))):
            sp = 0.25 * O[i] / 4000.0
            if s == 1:
                if O[i] + sp <= e: sig[i] = 1; nova[i] = True; nexec += 1; break
                if Lm[i] + sp <= e: O[i] = e - sp; sig[i] = 1; nova[i] = True; nexec += 1; break
            else:
                if O[i] >= e: sig[i] = -1; nova[i] = True; nexec += 1; break
                if Hm[i] >= e: O[i] = e; sig[i] = -1; nova[i] = True; nexec += 1; break
        else:
            if sem == 'mercado' and a1 < len(O): sig[a1] = s     # não executou: entra a mercado no fim da janela
    d = dict(D); d['O'] = O; d['nova'] = nova; d['sig'] = sig
    return d, nfvg, nexec

def parte_b(m):
    D = dados_completo(20); h = barras_h4(m); base = sinal_base(h)
    h1 = ohlc(m, '1h')
    rows = [resumo(rodar(D, **V111), '1.11 atual (a mercado)')]
    for K in (1, 3, 5, 10):
        for minsz in (0.0, 0.5):
            rows.append(resumo(rodar(filtro_b(D, h, base, K, minsz), **V111), f'filtro: FVG nas últimas {K} H4, faixa>={minsz} ATR'))
    for K in (1, 5):
        rows.append(resumo(rodar(filtro_b(D, h, base, K, 0.0, True), **V111), f'filtro inverso: SEM FVG nas últimas {K} H4'))
    info = []
    for nomef, hf, look in (('H4', h, 10), ('H1', h1, 40)):
        for W in (3, 6):
            for onde in ('borda', 'meio'):
                for sem in ('pula', 'mercado'):
                    d, nf, ne = entrada_b(D, h, base, 'fvg', W, hf=hf, look=look, onde=onde, sem=sem)
                    nome = f'entrada: limite FVG {nomef} {onde}, {W} velas, sem FVG/sem execução {sem}'
                    rows.append(resumo(rodar(d, **V111), nome)); info.append((nome, nf, ne))
    for rc in (0.0, 0.25, 0.5, 1.0):
        for W in (3, 6):
            d, nf, ne = entrada_b(D, h, base, 'recuo', W, recuo=rc)
            nome = f'controle: limite {rc} ATR abaixo/acima da abertura, {W} velas, sem execução pula'
            rows.append(resumo(rodar(d, **V111), nome)); info.append((nome, nf, ne))
    return pd.DataFrame(rows), pd.DataFrame(info, columns=['variante', 'sinais_com_ordem', 'executadas'])

def main():
    pd.set_option('display.width', 400); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 500)
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True)
    if 'a' in sys.argv[1:] or len(sys.argv) == 1:
        A = parte_a(m); A.to_csv('/tmp/fvg_a.csv', index=False); print(A.to_string())
    if 'b' in sys.argv[1:] or len(sys.argv) == 1:
        B, I = parte_b(m); B.to_csv('/tmp/fvg_b.csv', index=False); print(B.to_string()); print(I.to_string())

if __name__ == '__main__':
    main()
