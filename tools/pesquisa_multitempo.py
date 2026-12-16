"""Pesquisa multi-tempo (16/12/2026): sinal no tempo curto, confirmado no tempo longo.

Teoria do dono: procurar o sinal num tempo gráfico curto e só entrar se o tempo longo
confirmar a mesma direção. Aqui:
- sinal curto: fechamento rompe o canal de N velas do tempo curto (M15, M30 ou H1);
- confirmação longa (vela longa já fechada, H4 ou D1), uma de:
    'meio'  fechamento acima/abaixo do meio do canal de 20 velas longas;
    'ema'   fechamento acima/abaixo da EMA50 longa;
    'romp'  direção do último rompimento do canal de 20 velas longas (estado do Blue Dragon);
    'nada'  sem confirmação (mostra quanto a confirmação acrescenta);
- entrada na abertura da vela curta seguinte; stop k x ATR(14) do tempo curto, alvo rr x stop,
  zero a zero quando o fechamento curto anda 1R a favor. Uma operação por vez.
Simulador: o mesmo do Blue Dragon 0.11 (tools/pesquisa_bluedragon_011.py), velas M5, pior caso.
Custo US$0,17 a US$3.700 (proporcional ao preço), e o dobro. Sem swap.
Histórico Dukascopy deslocado +2 h (perto do fuso do servidor).

Separação contra ajuste fino: a regra é escolhida só em 2011-2014 (dentro da amostra);
2015-2018 e 2026 são medidos depois, sem mexer em nada (fora da amostra).
Referência: Blue Dragon 0.10 (H4, canal 20, stop 2 ATR, alvo 3R, zero a zero 1R), mesmo simulador.

Uso: python3 tools/pesquisa_multitempo.py   (precisa de data/historico_m1/, ver tools/pesquisa_grade.py)
"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pesquisa_grade import carregar_hist, carregar_2026
from pesquisa_bluedragon_011 import ohlc, sim
import numpy as np, pandas as pd

CURTOS = ('15min', '30min', '1h')
LONGOS = ('4h', '1D')
CONF = ('nada', 'meio', 'ema', 'romp')


def atr14(h):
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(14).mean()


def estado_longo(h, tipo):
    if tipo == 'nada':
        return pd.Series(0, index=h.index)
    if tipo == 'meio':
        m = (h.high.rolling(20).max() + h.low.rolling(20).min()) / 2
        return pd.Series(np.sign(h.close - m), index=h.index)
    if tipo == 'ema':
        return pd.Series(np.sign(h.close - h.close.ewm(span=50).mean()), index=h.index)
    hi = h.high.rolling(20).max().shift(1); lo = h.low.rolling(20).min().shift(1)
    s = pd.Series(np.where(h.close > hi, 1.0, np.where(h.close < lo, -1.0, np.nan)), index=h.index)
    return s.ffill().fillna(0)


class Base:
    """Velas M5 e cache de séries por tempo gráfico de um período."""
    def __init__(self, m, desloc_h=0):
        if desloc_h:
            m = m.copy(); m.index = m.index + pd.Timedelta(hours=desloc_h)
        self.m = m; self.b5 = ohlc(m, '5min'); self.cache = {}
        self.dia = np.asarray((self.b5.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64)
        self.custo = 0.17 / 3700 * self.b5.close.mean()

    def tf(self, tf):
        if tf not in self.cache: self.cache[tf] = ohlc(self.m, tf)
        return self.cache[tf]

    def arrays(self, curto, N, longo, conf):
        h = self.tf(curto)
        hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1)
        sig = pd.Series(np.where(h.close > hi, 1, np.where(h.close < lo, -1, 0)), index=h.index)
        if conf != 'nada':
            L = self.tf(longo)
            est = estado_longo(L, conf).shift(1)        # vela longa anterior = já fechada
            # estado válido no fim da vela curta: vela longa que contém o início da próxima vela curta
            fim = h.index + pd.Timedelta(curto)
            e = est.reindex(fim.floor(longo)).values
            sig = sig.where(np.nan_to_num(e) == sig.values, 0)
        hs = pd.DataFrame({'sig': sig.values, 'atr': atr14(h).values, 'c': h.close.values}, index=h.index).shift(1)
        idx = self.b5.index.floor(curto)
        p = hs.reindex(idx)
        nova = np.r_[True, idx[1:] != idx[:-1]]
        return nova, np.nan_to_num(p.sig.values).astype(np.int64), np.nan_to_num(p.atr.values), np.nan_to_num(p.c.values)

    def rodar(self, curto='4h', N=20, longo='1D', conf='nada', k=2.0, rr=3.0, be=1.0, mult=1.0, risco=0.01):
        nova, sig, atr, hc = self.arrays(curto, N, longo, conf)
        b = self.b5
        o = sim(b.open.values, b.high.values, b.low.values, b.close.values, nova, sig, atr, hc, hc, self.dia,
                k, rr, be, 0.0, self.custo * mult, 0.0, 0.0, 0.5, 0, risco)
        R = o[:, 1]; B = np.r_[1.0, o[:, 2]]
        dd = (1 - B / np.maximum.accumulate(B)).max()
        g = R[R > 0].sum(); p = -R[R < 0].sum()
        return dict(n=len(R), er=R.mean() if len(R) else 0.0, ret=B[-1] - 1, dd=dd, pf=g / p if p > 0 else np.inf)


def fmt(r):
    return f"n{r['n']:5d} {r['er']:+.3f}R PF{r['pf']:5.2f} {r['ret']*100:+6.0f}% queda{r['dd']*100:4.0f}%"


if __name__ == '__main__':
    print('carregando...', flush=True)
    P = {'2011-14': Base(carregar_hist(range(2011, 2015)), 2),
         '2015-18': Base(carregar_hist(range(2015, 2019)), 2),
         '2026':    Base(carregar_2026())}
    ref = dict(curto='4h', N=20, conf='nada', k=2.0, rr=3.0)
    print('Blue Dragon 0.10 (H4, mesmo simulador):')
    for nm, b in P.items():
        print(f'  {nm}: {fmt(b.rodar(**ref))} | custo x2 {fmt(b.rodar(mult=2, **ref))}')

    grade = []
    for curto, N, longo, conf, k, rr in itertools.product(CURTOS, (20, 55), LONGOS, CONF, (2.0, 3.0), (2.0, 3.0)):
        if conf == 'nada' and longo == '1D': continue
        kw = dict(curto=curto, N=N, longo=longo, conf=conf, k=k, rr=rr)
        r = P['2011-14'].rodar(**kw)
        grade.append((kw, r)); print('.', end='', flush=True)
    print()
    n = len(grade); pos = sum(r['er'] > 0 for _, r in grade)
    print(f'\nDentro da amostra 2011-14: {pos} de {n} combinações com média positiva')

    # média por confirmação: a confirmação melhora o sinal curto?
    print('\nMédia em R por (tempo curto, confirmação), 2011-14, todas as variantes:')
    df = pd.DataFrame([dict(**kw, **r) for kw, r in grade])
    print(df.groupby(['curto', 'longo', 'conf']).er.mean().unstack().round(3).to_string())

    grade.sort(key=lambda x: -x[1]['er'] if x[1]['n'] >= 100 else 9)
    print('\n10 melhores em 2011-14 (mín. 100 ops) e o que fizeram fora da amostra:')
    for kw, r in grade[:10]:
        lbl = f"{kw['curto']:5s} N{kw['N']:2d} {kw['longo']:3s} {kw['conf']:4s} k{kw['k']:.0f} rr{kw['rr']:.0f}"
        print(f'  {lbl} | IS {fmt(r)}')
        for nm in ('2015-18', '2026'):
            b = P[nm]
            print(f'      {nm}: {fmt(b.rodar(**kw))} | custo x2 {fmt(b.rodar(mult=2, **kw))}')

    # escolhida: a melhor de 2011-14; e a mesma sem confirmação (efeito da confirmação fora da amostra)
    kw = grade[0][0]; sem = dict(kw, conf='nada')
    print('\nEscolhida vs mesma regra sem confirmação, fora da amostra:')
    for nm in ('2015-18', '2026'):
        print(f'  {nm}: com {fmt(P[nm].rodar(**kw))} | sem {fmt(P[nm].rodar(**sem))}')
