"""Pesquisa de scalp no ouro (16/12/2026): alguma regra simples de M1-M5 sobrevive ao custo?

Três famílias de regra, cada uma com um motivo de mercado:
  ORB   rompimento da faixa de abertura (primeiros N minutos) de Londres 08:00 (hora de Londres),
        COMEX 08:20 ou NY 09:30 (hora de Nova York). Ordens stop nas pontas da faixa, uma operação
        por sessão, stop = f x faixa, alvo = rr x stop, sai no fim da janela de W horas.
  ASIA  reversão à média: fechamento M5 fora da Bollinger(20, z) -> entra contra na abertura
        seguinte; stop k x ATR(14) M5, alvo rr x stop, sai depois de T velas. Janela: só Ásia
        (00-06 UTC) ou o dia todo.
  MOM   impulso: fechamento M5 rompe o canal de N velas M5 dentro de 07-16 UTC ou 12-16 UTC;
        stop k x ATR(14) M5, alvo rr x stop, sai depois de 48 velas (4 h).
Uma operação por vez. Sinais e níveis em M5; execução em M1 no histórico (2011-2018, Dukascopy,
UTC) e em M5 em 2026 (data/mercado.json, horário do servidor convertido para UTC). Dentro de uma
vela, se stop e alvo cabem, conta o stop (pior caso). Também rodo o histórico executado em M5 para
medir o viés de usar M5 em 2026.
Custo por operação (ida e volta, proporcional ao preço, já com comissão e derrapagem):
  otimista 3,4 bps (~US$0,15 com o ouro a 4.400) e realista 7,3 bps (~US$0,32).
Sem swap (scalp fecha no mesmo dia).
Escolha só em 2011-2014 (dentro da amostra); 2015-2018 e 2026 medidos depois sem mexer.

Uso: python3 tools/pesquisa_scalp.py   (precisa de data/historico_m1/, ver tools/pesquisa_grade.py)
"""
import os, sys, itertools, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pesquisa_grade import carregar_hist, carregar_2026
import numpy as np, pandas as pd, numba as nb

CUSTOS = {'otimista': 0.15 / 4400, 'realista': 0.32 / 4400}


def ohlc(df, regra):
    return df.resample(regra).agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()


def servidor_para_utc(df):
    """Arquivos MT5 da corretora (data/mercado.json): horário do servidor = UTC+3 o ano todo.
    Conferido pelos picos de volatilidade dos dados dos EUA (8:30 de NY = 12:30 UTC no verão e
    13:30 UTC no inverno) e pela pausa diária, que fica às 00h do servidor o ano inteiro."""
    df = df.copy(); df.index = df.index - pd.Timedelta(hours=3)
    return df


@nb.njit(cache=True)
def sim(O, H, L, C, dia, ano, mkt, bs, ss, dist, fim, rr, maxb, custo_bps):
    """mkt: entrada a mercado na abertura (+1/-1); bs/ss: ordens stop ativas na vela (nan = nenhuma);
    dist: distância do stop; fim: fecha na abertura e cancela ordens; maxb: velas máximas (0 = sem)."""
    n = len(C); out = np.zeros((n // 3 + 10, 3)); m = 0
    pos = 0; e = 0.0; sl = 0.0; tp = 0.0; d = 0.0; ib = 0; c = 0.0
    for i in range(n):
        if pos != 0:
            sai = 0.0; f = False
            if fim[i] or (maxb > 0 and i - ib >= maxb):
                sai = O[i]; f = True
            elif (pos == 1 and O[i] <= sl) or (pos == -1 and O[i] >= sl): sai = O[i]; f = True
            elif (pos == 1 and L[i] <= sl) or (pos == -1 and H[i] >= sl): sai = sl; f = True
            elif (pos == 1 and O[i] >= tp) or (pos == -1 and O[i] <= tp): sai = O[i]; f = True
            elif (pos == 1 and H[i] >= tp) or (pos == -1 and L[i] <= tp): sai = tp; f = True
            if f:
                out[m, 0] = i; out[m, 1] = ((sai - e) * pos - c) / d; out[m, 2] = ano[i]; m += 1
                pos = 0
            else:
                continue
        if fim[i] or dist[i] <= 0: continue
        s = 0; px = 0.0
        if mkt[i] != 0:
            s = mkt[i]; px = O[i]
        else:
            lb = not np.isnan(bs[i]) and H[i] >= bs[i]
            ls = not np.isnan(ss[i]) and L[i] <= ss[i]
            if lb and ls:  # as duas pontas na mesma vela: pior caso, conta a que leva ao stop
                s = 1 if C[i] < O[i] else -1
            elif lb: s = 1
            elif ls: s = -1
            if s == 1: px = max(O[i], bs[i])
            elif s == -1: px = min(O[i], ss[i])
        if s == 0: continue
        pos = s; e = px; d = dist[i]; sl = e - s * d; tp = e + s * rr * d; ib = i; c = custo_bps * e
        # na vela de entrada só o stop conta (pior caso)
        if (pos == 1 and L[i] <= sl) or (pos == -1 and H[i] >= sl):
            out[m, 0] = i; out[m, 1] = (-d - c) / d; out[m, 2] = ano[i]; m += 1; pos = 0
    return out[:m]


def atr14(h):
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(14).mean()


class Base:
    def __init__(self, m1, exec_tf):
        self.b5 = ohlc(m1, '5min')
        self.ex = self.b5 if exec_tf == '5min' else m1[['open', 'high', 'low', 'close']]
        ex = self.ex
        self.O, self.H, self.L, self.C = (ex[c].values.astype(np.float64) for c in ('open', 'high', 'low', 'close'))
        self.dia = np.asarray((ex.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64)
        self.ano = ex.index.year.values.astype(np.int64)
        self.n = len(ex)
        b = self.b5
        self.atr5 = atr14(b)
        self.cache = {}
        # posição de cada vela de execução na vela M5 (o sinal M5 vale a partir da 1ª vela M1 da M5 seguinte)
        self.k5 = ex.index.floor('5min')
        self.novo5 = np.r_[True, self.k5[1:] != self.k5[:-1]]

    def para_exec(self, serie5, so_primeira=False):
        """Valor da vela M5 anterior (já fechada) na escala de execução."""
        v = serie5.shift(1).reindex(self.k5).values
        if so_primeira:
            v = np.where(self.novo5, v, 0)
        return v

    # ---------- ORB ----------
    def orb(self, sessao, N, W, f):
        chave = ('orb', sessao, N, W)
        if chave not in self.cache:
            ex = self.ex; idx = ex.index
            tz, hh, mm = {'LON': ('Europe/London', 8, 0), 'COMEX': ('America/New_York', 8, 20),
                          'NY': ('America/New_York', 9, 30)}[sessao]
            loc = idx.tz_localize('UTC').tz_convert(tz)
            minuto = (loc.hour * 60 + loc.minute).values
            ini = hh * 60 + mm
            dl = np.asarray((loc.normalize().tz_localize(None) - pd.Timestamp('1970-01-01')).days)
            na_faixa = (minuto >= ini) & (minuto < ini + N)
            depois = (minuto >= ini + N) & (minuto < ini + W * 60)
            df = pd.DataFrame({'d': dl, 'h': ex.high.values, 'l': ex.low.values, 'f': na_faixa})
            g = df[df.f].groupby('d').agg(hi=('h', 'max'), lo=('l', 'min'), cnt=('h', 'size'))
            # exige a faixa quase completa (feriados e dias sem dados ficam fora)
            esp = N if len(idx) > 1 and (idx[1] - idx[0]) == pd.Timedelta('1min') else N // 5
            g = g[g.cnt >= 0.8 * esp]
            hi = pd.Series(dl).map(g.hi).values; lo = pd.Series(dl).map(g.lo).values
            bs = np.where(depois, hi, np.nan); ss = np.where(depois, lo, np.nan)
            # fecha no fim da janela: 1ª vela depois da janela
            fimj = (minuto >= ini + W * 60) & (minuto < ini + W * 60 + 30)
            self.cache[chave] = (bs, ss, hi - lo, fimj)
        bs, ss, rng, fimj = self.cache[chave]
        dist = np.nan_to_num(f * rng)
        return dict(mkt=np.zeros(self.n, np.int64), bs=bs, ss=ss, dist=dist, fim=fimj, maxb=0, um_por_dia=True)

    # ---------- reversão (Bollinger) ----------
    def bol(self, z, k, T, janela):
        b = self.b5
        mid = b.close.rolling(20).mean(); sd = b.close.rolling(20).std()
        s = pd.Series(np.where(b.close > mid + z * sd, -1, np.where(b.close < mid - z * sd, 1, 0)), index=b.index)
        h = b.index.hour
        if janela == 'asia': s = s.where((h >= 0) & (h < 6), 0)
        else: s = s.where((h >= 1) & (h < 21), 0)
        return self._mkt(s, k, T)

    # ---------- impulso (canal M5) ----------
    def mom(self, N, k, janela):
        b = self.b5
        hi = b.high.rolling(N).max().shift(1); lo = b.low.rolling(N).min().shift(1)
        s = pd.Series(np.where(b.close > hi, 1, np.where(b.close < lo, -1, 0)), index=b.index)
        h = b.index.hour
        a, z = (7, 16) if janela == 'lon_ny' else (12, 16)
        s = s.where((h >= a) & (h < z), 0)
        return self._mkt(s, k, 48)

    def _mkt(self, s, k, T):
        mkt = np.nan_to_num(self.para_exec(s, so_primeira=True)).astype(np.int64)
        dist = np.nan_to_num(k * self.para_exec(self.atr5))
        # T em velas M5 -> velas de execução
        fator = 5 if self.n > len(self.b5) * 2 else 1
        h = self.ex.index.hour
        fim = (h == 21)  # nada atravessa o fechamento diário
        return dict(mkt=mkt, bs=np.full(self.n, np.nan), ss=np.full(self.n, np.nan), dist=dist,
                    fim=fim, maxb=T * fator, um_por_dia=False)


def rodar(B, p, rr, custo):
    o = sim(B.O, B.H, B.L, B.C, B.dia, B.ano, p['mkt'], p['bs'], p['ss'], p['dist'], p['fim'], rr, p['maxb'], custo)
    if p['um_por_dia'] and len(o):
        # ORB: uma operação por sessão (a primeira)
        d = B.dia[o[:, 0].astype(np.int64)]
        o = o[np.r_[True, d[1:] != d[:-1]]]
    return o


def met(o):
    if len(o) == 0: return dict(n=0, er=0.0, pf=0.0, tot=0.0, dd=0.0, anos='')
    R = o[:, 1]; eq = np.cumsum(R)
    dd = (np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max()
    g = R[R > 0].sum(); p_ = -R[R < 0].sum()
    anos = pd.Series(R).groupby(o[:, 2].astype(int)).sum()
    return dict(n=len(R), er=R.mean(), pf=g / p_ if p_ > 0 else 9.9, tot=R.sum(), dd=dd,
                anos=f"{(anos > 0).sum()}/{len(anos)}")


def variantes():
    for s, N, W, f, rr in itertools.product(('LON', 'COMEX', 'NY'), (15, 30, 60), (2, 4), (0.5, 1.0), (1.0, 1.5, 2.0, 3.0)):
        yield ('ORB', f'{s} N{N} W{W}h f{f} rr{rr}', lambda B, s=s, N=N, W=W, f=f: B.orb(s, N, W, f), rr)
    for z, k, rr, T, j in itertools.product((2.0, 2.5, 3.0), (1.0, 2.0, 3.0), (0.5, 1.0, 1.5), (12, 36), ('asia', 'dia')):
        yield ('BOL', f'z{z} k{k} rr{rr} T{T} {j}', lambda B, z=z, k=k, T=T, j=j: B.bol(z, k, T, j), rr)
    for N, k, rr, j in itertools.product((12, 24, 48), (1.0, 1.5, 2.0), (1.0, 2.0, 3.0), ('lon_ny', 'ny')):
        yield ('MOM', f'N{N} k{k} rr{rr} {j}', lambda B, N=N, k=k, j=j: B.mom(N, k, j), rr)


ARQ = '/tmp/scalp_bases.pkl'


def bases():
    if os.path.exists(ARQ): return pickle.load(open(ARQ, 'rb'))
    H1 = carregar_hist(range(2011, 2015)); H2 = carregar_hist(range(2015, 2019))
    Z = servidor_para_utc(carregar_2026())
    D = {'IS': Base(H1, '1min'), 'OOS': Base(H2, '1min'), 'IS5': Base(H1, '5min'), 'OOS5': Base(H2, '5min'),
         '2026': Base(Z, '5min')}
    pickle.dump(D, open(ARQ, 'wb'))
    return D


def main():
    D = bases()
    linhas = []
    for fam, nome, fn, rr in variantes():
        res = {'fam': fam, 'var': nome}
        for per in ('IS', 'OOS', 'IS5', 'OOS5', '2026'):
            p = fn(D[per])
            for cn, cv in CUSTOS.items():
                if per in ('IS5', 'OOS5') and cn == 'otimista': continue
                mt = met(rodar(D[per], p, rr, cv))
                for kk, vv in mt.items(): res[f'{per}_{cn}_{kk}'] = vv
            mt0 = met(rodar(D[per], p, rr, 0.0))
            res[f'{per}_zero_er'] = mt0['er']
        linhas.append(res)
    T = pd.DataFrame(linhas)
    T.to_csv('/tmp/scalp_resultados.csv', index=False)
    return T


if __name__ == '__main__':
    T = main()
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
    for fam in ('ORB', 'BOL', 'MOM'):
        t = T[(T.fam == fam) & (T.IS_realista_n >= 100)].sort_values('IS_realista_er', ascending=False)
        print(f'\n=== {fam}: {len(T[T.fam == fam])} variantes; positivas (realista) IS {(T[T.fam == fam].IS_realista_er > 0).mean():.0%}, '
              f'OOS {(T[T.fam == fam].OOS_realista_er > 0).mean():.0%}, 2026 {(T[T.fam == fam]["2026_realista_er"] > 0).mean():.0%}')
        cols = ['var', 'IS_zero_er', 'IS_realista_n', 'IS_realista_er', 'OOS_zero_er', 'OOS_realista_n', 'OOS_realista_er',
                'OOS_otimista_er', 'OOS_realista_pf', 'OOS_realista_anos', 'IS5_realista_er', 'OOS5_realista_er',
                '2026_realista_n', '2026_realista_er', '2026_otimista_er']
        print(t[cols].head(8).round(3).to_string(index=False))
