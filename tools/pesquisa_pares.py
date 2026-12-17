"""Pares de indicadores no ouro: sinal combinado e correlação (17/12/2026).

Pedido do dono: cruzar os 12 indicadores de 2 em 2, buscando sinal combinado, e analisar a correlação.

Método (continua tools/pesquisa_indicadores.py)
- Tempo H4 (o único em que os indicadores sozinhos ficaram perto ou acima do aleatório).
- Cada indicador usa a leitura que foi a melhor no H4 em 2011-2014.
- "Estado" de um indicador = direção do último sinal que ele deu (+1 compra, -1 venda).
- Sinal combinado A+B: entra quando um dos dois dá sinal e o estado do outro já aponta para o
  mesmo lado (os dois concordam). Simétrico: A+B = B+A. 66 pares.
- Gerenciamento igual ao Blue Dragon 1.0 (stop 2 ATR, alvo 3R, zero a zero 1R), custo, sem swap.
- Escolha em 2011-14; medida fora da amostra em 2015-18 + 2026. Controle: aleatório H4.
- Viés de múltiplas comparações: com 66 pares, o melhor deles passa de ~2,4 erros padrão só por sorte.
  Por isso o teste que vale é: o par escolhido em 2011-14 mantém o resultado fora da amostra?

Correlação
- Direção: correlação entre os estados (+1/-1) dos indicadores, vela a vela, 2011-2018.
- Resultado: correlação entre o R semanal das estratégias de um indicador só, 2011-2018.

Uso: python3 tools/pesquisa_pares.py   (precisa de data/historico_m1/)
"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pesquisa_grade import carregar_hist, carregar_2026
from pesquisa_indicadores import BaseInd, REGRAS, sim
import numpy as np, pandas as pd

TF = '4h'
CURTO = {'Médias móveis': 'Médias', 'MACD': 'MACD', 'ADX': 'ADX', 'Ichimoku': 'Ichimoku', 'Parabolic SAR': 'SAR',
         'RSI': 'RSI', 'Estocástico': 'Estoc', 'ATR (adaptado)': 'ATR', 'Bandas de Bollinger': 'Bollinger',
         'Donchian': 'Donchian', 'VWAP (sem volume)': 'VWAP', 'Fibonacci (adaptado)': 'Fibo'}


def estado(s):
    return s.replace(0, np.nan).ffill().fillna(0)


def combinar(a, b):
    ea, eb = estado(a), estado(b)
    s = np.where((a != 0) & (eb == a), a, np.where((b != 0) & (ea == b), b, 0))
    return pd.Series(s, index=a.index).astype(int)


def trades(base, sig):
    nova, s, atr, hc = base.arrays_sig(TF, sig); b = base.b5
    return sim(b.open.values, b.high.values, b.low.values, b.close.values, nova, s, atr, hc, hc, base.dia,
               2.0, 3.0, 1.0, 0.0, base.custo, 0.0, 0.0, 0.5, 0, 0.01)


def main():
    print('carregando...', flush=True)
    P = {'2011-14': BaseInd(carregar_hist(range(2011, 2015)), 2),
         '2015-18': BaseInd(carregar_hist(range(2015, 2019)), 2),
         '2026':    BaseInd(carregar_2026())}
    # leitura de cada indicador: a melhor no H4 em 2011-14
    leit = {}
    for ind, vs in REGRAS.items():
        best = max(vs, key=lambda v: P['2011-14'].rodar_sig(TF, P['2011-14'].sinal(ind, v, TF))['er'])
        leit[ind] = best
    print('Leituras:', leit)
    S = {nm: {ind: b.sinal(ind, leit[ind], TF) for ind in REGRAS} for nm, b in P.items()}

    linhas = []
    inds = list(REGRAS)
    for ind in inds:   # sozinhos (diagonal)
        l = dict(a=ind, b=ind)
        for nm, b in P.items():
            r = b.rodar_sig(TF, S[nm][ind]); l.update({f'{nm}_{k}': v for k, v in r.items()})
        linhas.append(l)
    for a, c in itertools.combinations(inds, 2):
        l = dict(a=a, b=c)
        for nm, b in P.items():
            r = b.rodar_sig(TF, combinar(S[nm][a], S[nm][c])); l.update({f'{nm}_{k}': v for k, v in r.items()})
        linhas.append(l)
        print(f"{CURTO[a]:9s}+{CURTO[c]:9s} | " + ' | '.join(f"{nm} {l[f'{nm}_er']:+.3f}R n{l[f'{nm}_n']}" for nm in P), flush=True)
    df = pd.DataFrame(linhas)
    n1, n2 = df['2015-18_n'], df['2026_n']
    df['oos'] = (df['2015-18_er'] * n1 + df['2026_er'] * n2) / (n1 + n2).clip(lower=1)
    df['se'] = np.sqrt(((df['2015-18_sd'] ** 2) * n1 + (df['2026_sd'] ** 2) * n2) / (n1 + n2).clip(lower=1) / (n1 + n2).clip(lower=1))
    df.to_pickle('/tmp/pares.pkl')

    alea = {nm: P[nm].aleatorio(TF) for nm in P}
    a_oos = (alea['2015-18']['er'] * alea['2015-18']['n'] + alea['2026']['er'] * alea['2026']['n']) / (alea['2015-18']['n'] + alea['2026']['n'])
    print(f'\nAleatório H4 fora da amostra: {a_oos:+.3f}R')

    pares = df[df.a != df.b].copy()
    print('\nPares com média positiva em 2011-14: %d de %d; fora da amostra: %d; acima do aleatório fora: %d'
          % ((pares['2011-14_er'] > 0).sum(), len(pares), (pares.oos > 0).sum(), (pares.oos > a_oos).sum()))
    sel = pares[pares['2011-14_n'] >= 40].sort_values('2011-14_er', ascending=False)
    print('\n10 melhores pares em 2011-14 (mín. 40 ops) e o que fizeram fora da amostra:')
    print(sel.head(10)[['a', 'b', '2011-14_n', '2011-14_er', '2015-18_n', '2015-18_er', '2015-18_pf', '2015-18_dd', '2026_n', '2026_er', 'oos', 'se']].round(3).to_string())
    rho = np.corrcoef(sel['2011-14_er'], sel['oos'])[0, 1]
    print(f'\nCorrelação entre o resultado de 2011-14 e o fora da amostra, entre os pares: {rho:+.2f}')
    # o par ajuda? compara com o melhor dos dois sozinho
    so = df[df.a == df.b].set_index('a')
    pares['melhor_so'] = [max(so.loc[x, 'oos'], so.loc[y, 'oos']) for x, y in zip(pares.a, pares.b)]
    pares['ganho'] = pares.oos - pares.melhor_so
    print(f"Pares que superam o melhor dos dois sozinho, fora da amostra: {(pares.ganho > 0).sum()} de {len(pares)}; ganho médio {pares.ganho.mean():+.3f}R")
    pares.to_pickle('/tmp/pares_so.pkl')

    # ---- correlação
    hist = BaseInd(carregar_hist(range(2011, 2019)), 2)
    est = pd.DataFrame({CURTO[i]: estado(hist.sinal(i, leit[i], TF)) for i in inds})
    cd = est.corr()
    sem = {}
    for i in inds:
        o = trades(hist, hist.sinal(i, leit[i], TF))
        t = hist.b5.index[o[:, 0].astype(int)]
        sem[CURTO[i]] = pd.Series(o[:, 1], index=t).resample('W').sum()
    sem = pd.DataFrame(sem).fillna(0)
    cr = sem.corr()
    pd.set_option('display.width', 250)
    print('\nCorrelação da DIREÇÃO (estado +1/-1), H4 2011-2018:'); print(cd.round(2).to_string())
    print('\nCorrelação do RESULTADO semanal (R), H4 2011-2018:'); print(cr.round(2).to_string())
    pd.to_pickle(dict(cd=cd, cr=cr, leit=leit, a_oos=a_oos, alea=alea), '/tmp/pares_corr.pkl')


if __name__ == '__main__':
    main()
