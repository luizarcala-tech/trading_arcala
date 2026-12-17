"""Ranking dos 12 indicadores mais citados como regra de entrada no ouro (17/12/2026).

Pedido do dono: testar cada indicador em separado no XAUUSD e fazer um ranking.

Como a comparação é feita
- Cada indicador vira uma regra clássica e simples de entrada (2 ou 3 leituras por indicador).
- O gerenciamento é o mesmo para todos, o do Blue Dragon 1.0 (= 0.10): entrada na abertura da vela
  seguinte, stop 2 x ATR(14), alvo 3x o stop gravado na ordem, zero a zero quando o fechamento anda
  1R a favor. Uma operação por vez, sem saída por sinal contrário. Assim só o sinal muda.
- Tempos gráficos: H1, H4 e D1.
- Simulador: o mesmo do Blue Dragon 0.11/multi-tempo (velas M5, pior caso dentro da vela).
  Custo US$0,17 a US$3.700 (proporcional ao preço) e o dobro. Sem swap. Risco 1% por operação.
- Dados: ticks Dukascopy 2011-2018 (deslocados +2 h) e M5 de 2026 (data/mercado.json, servidor UTC+3).
- Contra ajuste fino: a leitura e o tempo de cada indicador são escolhidos só em 2011-2014;
  2015-2018 e 2026 são medidos depois, sem mexer. O ranking é pela média fora da amostra.
- Controle: entradas aleatórias (cara ou coroa) com o mesmo gerenciamento, para saber quanto
  o gerenciamento sozinho dá. Um indicador só vale algo se ficar acima do aleatório.

Adaptações (não existe regra de entrada própria):
- ATR: só mede volatilidade, não dá direção. Testado como "expansão": fechamento anda mais de
  1 ATR (ou 1,5 ATR) em relação ao fechamento anterior, na direção do movimento.
- VWAP: o histórico não tem volume (nem de ticks). Usado o preço típico médio do dia/semana com
  peso igual por vela M5 (TWAP), que é o que sobra do VWAP sem volume. É uma aproximação.
- Fibonacci: os níveis dependem de onde se marca o topo e o fundo. Regra mecânica: topo e fundo
  das últimas 50 velas; se o topo é mais recente (alta), compra quando a vela toca a retração de
  61,8% (ou 38,2%) e fecha acima dela; o contrário na baixa.

Uso: python3 tools/pesquisa_indicadores.py   (precisa de data/historico_m1/, ver tools/pesquisa_grade.py)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pesquisa_grade import carregar_hist, carregar_2026
from pesquisa_bluedragon_011 import sim
from pesquisa_multitempo import Base, atr14
import numpy as np, pandas as pd, numba as nb

TEMPOS = ('1h', '4h', '1D')
NOME_TF = {'1h': 'H1', '4h': 'H4', '1D': 'D1'}


# ---------- ferramentas ----------
def cruza(a, b):
    """+1 quando a cruza b para cima nesta vela, -1 para baixo, 0 senão."""
    d = np.sign(a - b); dp = d.shift(1)
    return pd.Series(np.where((d > 0) & (dp <= 0), 1, np.where((d < 0) & (dp >= 0), -1, 0)), index=a.index)

def wilder(x, n):
    return x.ewm(alpha=1 / n, adjust=False).mean()

def rsi(c, n=14):
    d = c.diff(); g = wilder(d.clip(lower=0), n); p = wilder(-d.clip(upper=0), n)
    return 100 - 100 / (1 + g / p)

def ema(x, n):
    return x.ewm(span=n, adjust=False).mean()


@nb.njit(cache=True)
def _psar(H, L, af0, afmax):
    n = len(H); out = np.zeros(n); tend = np.zeros(n)
    up = True; sar = L[0]; ep = H[0]; af = af0
    for i in range(1, n):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, L[i - 1], L[i - 2] if i > 1 else L[i - 1])
            if L[i] < sar:
                up = False; sar = ep; ep = L[i]; af = af0
            elif H[i] > ep:
                ep = H[i]; af = min(af + af0, afmax)
        else:
            sar = max(sar, H[i - 1], H[i - 2] if i > 1 else H[i - 1])
            if H[i] > sar:
                up = True; sar = ep; ep = H[i]; af = af0
            elif L[i] < ep:
                ep = L[i]; af = min(af + af0, afmax)
        out[i] = sar; tend[i] = 1.0 if up else -1.0
    return out, tend


# ---------- regras: cada uma devolve +1/-1/0 no fechamento da vela ----------
def r_media(h, a, b):
    return cruza(ema(h.close, a), ema(h.close, b))

def r_preco_ema(h, n):
    return cruza(h.close, ema(h.close, n))

def r_macd(h, modo):
    m = ema(h.close, 12) - ema(h.close, 26)
    return cruza(m, ema(m, 9)) if modo == 'sinal' else cruza(m, pd.Series(0.0, index=m.index))

def r_adx(h, lim):
    up = h.high.diff(); dn = -h.low.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=h.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=h.index)
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    atr = wilder(tr, 14); pdi = 100 * wilder(pdm, 14) / atr; mdi = 100 * wilder(mdm, 14) / atr
    adx = wilder(100 * (pdi - mdi).abs() / (pdi + mdi), 14)
    s = cruza(pdi, mdi)
    return s.where(adx > lim, 0)

def _ichi(h):
    ten = (h.high.rolling(9).max() + h.low.rolling(9).min()) / 2
    kij = (h.high.rolling(26).max() + h.low.rolling(26).min()) / 2
    sa = ((ten + kij) / 2).shift(26)
    sb = ((h.high.rolling(52).max() + h.low.rolling(52).min()) / 2).shift(26)
    return ten, kij, np.maximum(sa, sb), np.minimum(sa, sb)

def r_ichimoku(h, modo):
    ten, kij, topo, base = _ichi(h)
    if modo == 'tk':   # Tenkan cruza Kijun, a favor da nuvem
        s = cruza(ten, kij)
        return pd.Series(np.where((s == 1) & (h.close > topo), 1, np.where((s == -1) & (h.close < base), -1, 0)), index=h.index)
    # rompimento da nuvem
    return pd.Series(np.where(cruza(h.close, topo) == 1, 1, np.where(cruza(h.close, base) == -1, -1, 0)), index=h.index)

def r_psar(h, af):
    _, t = _psar(h.high.values, h.low.values, af, 0.2)
    t = pd.Series(t, index=h.index)
    return pd.Series(np.where((t == 1) & (t.shift(1) == -1), 1, np.where((t == -1) & (t.shift(1) == 1), -1, 0)), index=h.index)

def r_rsi(h, modo):
    r = rsi(h.close)
    if modo == 'reversao':   # sai de sobrevenda (cruza 30 para cima) compra; sai de sobrecompra vende
        a = cruza(r, pd.Series(30.0, index=r.index)); b = cruza(r, pd.Series(70.0, index=r.index))
        return pd.Series(np.where(a == 1, 1, np.where(b == -1, -1, 0)), index=h.index)
    # momento: cruza 50
    return cruza(r, pd.Series(50.0, index=r.index))

def r_estoc(h, modo):
    ll = h.low.rolling(14).min(); hh = h.high.rolling(14).max()
    k = (100 * (h.close - ll) / (hh - ll)).rolling(3).mean(); d = k.rolling(3).mean()
    if modo == 'kd':   # %K cruza %D dentro da zona 20/80
        s = cruza(k, d)
        return pd.Series(np.where((s == 1) & (d < 20), 1, np.where((s == -1) & (d > 80), -1, 0)), index=h.index)
    a = cruza(k, pd.Series(20.0, index=k.index)); b = cruza(k, pd.Series(80.0, index=k.index))
    return pd.Series(np.where(a == 1, 1, np.where(b == -1, -1, 0)), index=h.index)

def r_atr(h, m):
    a = atr14(h).shift(1); d = h.close.diff()
    return pd.Series(np.where(d > m * a, 1, np.where(d < -m * a, -1, 0)), index=h.index)

def r_bollinger(h, modo):
    mm = h.close.rolling(20).mean(); sd = h.close.rolling(20).std(ddof=0)
    up = mm + 2 * sd; lo = mm - 2 * sd
    if modo == 'reversao':   # volta para dentro da banda
        return pd.Series(np.where(cruza(h.close, lo) == 1, 1, np.where(cruza(h.close, up) == -1, -1, 0)), index=h.index)
    return pd.Series(np.where(cruza(h.close, up) == 1, 1, np.where(cruza(h.close, lo) == -1, -1, 0)), index=h.index)

def r_donchian(h, n):
    hi = h.high.rolling(n).max().shift(1); lo = h.low.rolling(n).min().shift(1)
    return pd.Series(np.where(h.close > hi, 1, np.where(h.close < lo, -1, 0)), index=h.index)

def r_vwap(h, b5, ancora):
    tp = (b5.high + b5.low + b5.close) / 3
    g = b5.index.floor('1D') if ancora == 'dia' else b5.index.to_period('W').start_time
    tw = tp.groupby(g).cumsum() / tp.groupby(g).cumcount().add(1)
    # valor no fim de cada vela do tempo h (última M5 dentro dela)
    v = tw.groupby(b5.index.floor(h.attrs['tf'])).last().reindex(h.index)
    return cruza(h.close, v)

def r_fibo(h, nivel, L=50):
    H = h.high.values; Lo = h.low.values; C = h.close.values; n = len(C)
    s = np.zeros(n, dtype=np.int64)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    if n <= L: return pd.Series(s, index=h.index)
    wh = sw(H[:-1], L); wl = sw(Lo[:-1], L)          # janela das L velas anteriores
    ih = wh.argmax(1); il = wl.argmin(1); hh = wh.max(1); ll = wl.min(1)
    i = np.arange(L, n)
    alta = ih > il; rng = hh - ll
    lv_c = hh - nivel * rng; lv_v = ll + nivel * rng
    compra = alta & (Lo[i] <= lv_c) & (C[i] > lv_c) & (Lo[i] > ll)
    venda = (~alta) & (H[i] >= lv_v) & (C[i] < lv_v) & (H[i] < hh)
    s[i] = np.where(compra, 1, np.where(venda, -1, 0))
    return pd.Series(s, index=h.index)


REGRAS = {
    'Médias móveis': {'EMA 20x50': lambda h, b: r_media(h, 20, 50), 'EMA 50x200': lambda h, b: r_media(h, 50, 200),
                      'preço x EMA 200': lambda h, b: r_preco_ema(h, 200)},
    'MACD': {'cruza sinal': lambda h, b: r_macd(h, 'sinal'), 'cruza zero': lambda h, b: r_macd(h, 'zero')},
    'ADX': {'+DI x -DI com ADX>20': lambda h, b: r_adx(h, 20), '+DI x -DI com ADX>25': lambda h, b: r_adx(h, 25)},
    'Ichimoku': {'Tenkan x Kijun a favor da nuvem': lambda h, b: r_ichimoku(h, 'tk'), 'rompe a nuvem': lambda h, b: r_ichimoku(h, 'nuvem')},
    'Parabolic SAR': {'virada 0,02/0,2': lambda h, b: r_psar(h, 0.02), 'virada 0,01/0,2': lambda h, b: r_psar(h, 0.01)},
    'RSI': {'reversão 30/70': lambda h, b: r_rsi(h, 'reversao'), 'momento cruza 50': lambda h, b: r_rsi(h, 'momento')},
    'Estocástico': {'%K x %D em 20/80': lambda h, b: r_estoc(h, 'kd'), 'sai de 20/80': lambda h, b: r_estoc(h, 'zona')},
    'ATR (adaptado)': {'expansão 1 ATR': lambda h, b: r_atr(h, 1.0), 'expansão 1,5 ATR': lambda h, b: r_atr(h, 1.5)},
    'Bandas de Bollinger': {'reversão (volta para dentro)': lambda h, b: r_bollinger(h, 'reversao'),
                            'rompimento da banda': lambda h, b: r_bollinger(h, 'rompe')},
    'Donchian': {'canal 20': lambda h, b: r_donchian(h, 20), 'canal 55': lambda h, b: r_donchian(h, 55)},
    'VWAP (sem volume)': {'cruza média do dia': lambda h, b: r_vwap(h, b, 'dia'), 'cruza média da semana': lambda h, b: r_vwap(h, b, 'semana')},
    'Fibonacci (adaptado)': {'toque em 61,8%': lambda h, b: r_fibo(h, 0.618), 'toque em 38,2%': lambda h, b: r_fibo(h, 0.382)},
}


class BaseInd(Base):
    def arrays_sig(self, tf, sig):
        h = self.tf(tf)
        hs = pd.DataFrame({'sig': sig.values, 'atr': atr14(h).values, 'c': h.close.values}, index=h.index).shift(1)
        idx = self.b5.index.floor(tf)
        p = hs.reindex(idx)
        nova = np.r_[True, idx[1:] != idx[:-1]]
        return nova, np.nan_to_num(p.sig.values).astype(np.int64), np.nan_to_num(p.atr.values), np.nan_to_num(p.c.values)

    def sinal(self, ind, var, tf):
        h = self.tf(tf); h.attrs['tf'] = tf
        return REGRAS[ind][var](h, self.b5).fillna(0).astype(int)

    def rodar_sig(self, tf, sig, mult=1.0, risco=0.01, anos=False):
        nova, s, atr, hc = self.arrays_sig(tf, sig)
        b = self.b5
        o = sim(b.open.values, b.high.values, b.low.values, b.close.values, nova, s, atr, hc, hc, self.dia,
                2.0, 3.0, 1.0, 0.0, self.custo * mult, 0.0, 0.0, 0.5, 0, risco)
        R = o[:, 1]; B = np.r_[1.0, o[:, 2]]
        dd = (1 - B / np.maximum.accumulate(B)).max()
        g = R[R > 0].sum(); p = -R[R < 0].sum()
        r = dict(n=len(R), er=R.mean() if len(R) else 0.0, ret=B[-1] - 1, dd=dd, pf=g / p if p > 0 else np.inf,
                 sd=R.std() if len(R) > 1 else 0.0)
        if anos and len(R):
            yr = b.index[o[:, 0].astype(int)].year
            r['anos'] = pd.Series(R).groupby(np.asarray(yr)).sum().to_dict()
        return r

    def aleatorio(self, tf, n_seeds=20, mult=1.0):
        """Cara ou coroa a cada vela (sempre há sinal): o gerenciamento sozinho."""
        h = self.tf(tf); out = []
        for sd in range(n_seeds):
            rng = np.random.default_rng(sd)
            out.append(self.rodar_sig(tf, pd.Series(rng.choice([-1, 1], len(h)), index=h.index), mult=mult))
        return dict(n=np.mean([r['n'] for r in out]), er=np.mean([r['er'] for r in out]),
                    ret=np.mean([r['ret'] for r in out]), dd=np.mean([r['dd'] for r in out]),
                    pf=np.mean([r['pf'] for r in out]), er_sd=np.std([r['er'] for r in out]))


def fmt(r):
    return f"n{r['n']:5.0f} {r['er']:+.3f}R PF{r['pf']:5.2f} {r['ret']*100:+6.0f}% queda{r['dd']*100:4.0f}%"


def oos(l, alea=None):
    """R médio fora da amostra (2015-18 + 2026, ponderado pelo número de operações) e o erro padrão."""
    n1, n2 = l['2015-18_n'], l['2026_n']
    er = (l['2015-18_er'] * n1 + l['2026_er'] * n2) / max(n1 + n2, 1)
    var = ((l['2015-18_sd'] ** 2) * n1 + (l['2026_sd'] ** 2) * n2) / max(n1 + n2, 1)
    se = np.sqrt(var / max(n1 + n2, 1))
    a = None
    if alea is not None:
        A = alea[l['_tf']]
        a = (A['2015-18']['er'] * n1 + A['2026']['er'] * n2) / max(n1 + n2, 1)
    return er, se, a


def ranking(df, alea, n_min=60):
    print('\n=== RANKING: leitura e tempo escolhidos só em 2011-14 (mín. %d operações), medidos fora da amostra ===' % n_min)
    esc = []
    for ind, g in df.groupby('ind', sort=False):
        g = g[g['2011-14_n'] >= n_min]
        l = g.loc[g['2011-14_er'].idxmax()]
        er, se, a = oos(l, alea)
        anos = {**l['2011-14_anos'], **l['2015-18_anos']}
        pos = sum(v > 0 for v in anos.values())
        # média de todas as leituras H1/H4 do indicador, fora da amostra, menos o aleatório (robustez)
        gg = df[(df.ind == ind) & (df._tf != '1D')]
        todas = np.mean([oos(r, alea)[0] - oos(r, alea)[2] for _, r in gg.iterrows()])
        esc.append(dict(ind=ind, var=l['var'], tf=l['tf'], is_er=l['2011-14_er'], n15=l['2015-18_n'], er15=l['2015-18_er'],
                        er15c2=l['2015-18_er2'], ret15=l['2015-18_ret'], dd15=l['2015-18_dd'], pf15=l['2015-18_pf'],
                        n26=l['2026_n'], er26=l['2026_er'], er26c2=l['2026_er2'], ret26=l['2026_ret'], dd26=l['2026_dd'],
                        oos=er, se=se, alea=a, exc=er - a, anos_pos=pos, anos_n=len(anos), todas=todas))
    R = pd.DataFrame(esc).sort_values('oos', ascending=False).reset_index(drop=True)
    R.index += 1
    pd.set_option('display.width', 250)
    print(R[['ind', 'var', 'tf', 'is_er', 'er15', 'er15c2', 'pf15', 'dd15', 'er26', 'er26c2', 'oos', 'se', 'alea', 'exc', 'anos_pos', 'todas']].round(3).to_string())
    R.to_pickle('/tmp/indicadores_ranking.pkl')
    return R


def main():
    print('carregando...', flush=True)
    P = {'2011-14': BaseInd(carregar_hist(range(2011, 2015)), 2),
         '2015-18': BaseInd(carregar_hist(range(2015, 2019)), 2),
         '2026':    BaseInd(carregar_2026())}
    linhas = []
    for ind, vs in REGRAS.items():
        for var in vs:
            for tf in TEMPOS:
                if ind.startswith('VWAP') and tf == '1D' and 'dia' in var: continue
                l = dict(ind=ind, var=var, tf=NOME_TF[tf], _tf=tf)
                for nm, b in P.items():
                    sig = b.sinal(ind, var, tf)
                    r = b.rodar_sig(tf, sig, anos=(nm != '2026'))
                    r2 = b.rodar_sig(tf, sig, mult=2)
                    for k_, v in r.items(): l[f'{nm}_{k_}'] = v
                    l[f'{nm}_er2'] = r2['er']
                linhas.append(l)
                print(f"{ind:22s} {var:32s} {NOME_TF[tf]} | " +
                      ' | '.join(f"{nm} {l[f'{nm}_er']:+.3f}R n{l[f'{nm}_n']}" for nm in P), flush=True)
    df = pd.DataFrame(linhas)
    df.to_pickle('/tmp/indicadores.pkl')

    print('\nControle aleatório (média de 20 sorteios):')
    alea = {}
    for tf in TEMPOS:
        alea[tf] = {nm: P[nm].aleatorio(tf) for nm in P}
        print(f"  {NOME_TF[tf]}: " + ' | '.join(f"{nm} {fmt(r)} (±{r['er_sd']:.3f})" for nm, r in alea[tf].items()))
    pd.to_pickle(alea, '/tmp/indicadores_alea.pkl')
    ranking(df, alea)


if __name__ == '__main__':
    main()
