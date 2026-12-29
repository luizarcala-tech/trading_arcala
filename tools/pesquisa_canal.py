"""Tamanho do canal de rompimento no Blue Dragon 1.14 (29/12/2026, pedido do dono: "testamos canais diferentes de 20 velas?").

Só o número de velas do canal muda; o resto é o preset Demo (motor e regras em robustez_bd.py: H4, stop 2 ATR, alvo 3x,
zero a zero 1R, trava 1,25R -> 0,5R, 2 posições, mão 0,375/0,75/1,5%).

RÉGUA, escrita ANTES de rodar. Um canal "se destaca" do 20 se TUDO for verdade:
 a) CAGR maior que o do 20 em 2011-18 E em 2019-26;
 b) queda máxima 2011-26 não maior que 1,1x a do 20, e PF >= 1,2;
 c) vizinhança: a média dos canais a até 10% de distância também ganha do 20 em 2011-26;
 d) diferença mensal contra o 20 (sorteio em blocos de 6 meses) positiva em >= 95% dos sorteios.
Passar em a+b+c sem d = "candidato para o Testador".

Uso: python3 tools/pesquisa_canal.py PASTA_SAIDA
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import motor_bd11 as M, robustez_bd as Z

CANAIS = (10, 15, 20, 30, 40, 55, 80, 100)
PER = {**Z.PER, '2011-14': ('2011-05-20', '2015-01-01'), '2015-18': ('2015-01-01', '2019-01-01'), '2017-21': ('2017-01-01', '2022-01-01'), '2022-26': ('2022-01-01', '2026-12-17')}

def mensal(d, meses):
    """retorno log mensal pela data de saída (risco sobre o saldo na saída, aproximação só para o sorteio pareado)"""
    s = pd.Series(np.log1p(d.f.values * d.R.values), index=pd.PeriodIndex(d.t_out, freq='M'))
    return s.groupby(level=0).sum().reindex(meses, fill_value=0.).values

def sorteio(dif, n=20000, b=6, seed=20):
    rng = np.random.default_rng(seed); k = len(dif)
    ix = (rng.integers(0, k, (n, k // b + 1))[:, :, None] + np.arange(b)).reshape(n, -1)[:, :k] % k
    m = dif[ix].mean(1) * 12 * 100
    return dict(dif_ano=float(dif.mean() * 1200), ic90=[float(v) for v in np.percentile(m, (5, 95))], positiva=float((m > 0).mean() * 100))

def main(S):
    os.makedirs(S, exist_ok=True); B = Z.carregar(); out = {}
    varr = list(range(5, 121)); D = {n: Z.rodar(B, dict(N=n)) for n in varr}
    T = {n: {p: Z.med(D[n], *v) for p, v in PER.items()} for n in varr}
    meses = pd.period_range('2011-05', '2026-12', freq='M'); m20 = mensal(D[20], meses)
    print('canal | ' + ' | '.join(PER))
    for n in CANAIS:
        print(n, ' | '.join(f"{r['cagr']:+.1f}% q{r['dd']:.1f} pf{r['pf']:.2f} n{r['n']}" for r in T[n].values()))
    anos = range(2011, 2027)
    A = pd.DataFrame({n: {y: Z.med(D[n], f'{y}-01-01', f'{y+1}-01-01')['ret'] for y in anos} for n in CANAIS}); print(A.round(1).to_string())
    print('risco fixo 0,75% (sem a mão)'); fixo = {n: {p: Z.med(D[n], *v, fixo=.0075) for p, v in Z.PER.items()} for n in CANAIS}
    for n in CANAIS: print(Z.linha(str(n), fixo[n]))
    sw = {}
    for nome, k in {'sem swap': dict(swap='nenhum'), 'swap proporcional': dict(swap='proporcional'), 'spread x2': dict(spr=.5)}.items():
        sw[nome] = {n: Z.todos(Z.rodar(B, dict(N=n), **k)) for n in CANAIS}
        print(nome, {n: tuple(round(sw[nome][n][p]['cagr'], 1) for p in ('2011-18', '2019-26', '2011-26')) for n in CANAIS})
    # fuso: velas H4 começando em outra hora (tudo montado do M5)
    m5 = pd.read_csv(M.M5_COMPLETO, index_col=0, parse_dates=True); fuso = {}
    for hh in (-1, 0, 1, 2):
        x = m5.copy(); x.index = x.index + pd.Timedelta(hours=hh); Bx = Z.base_dados(x)
        fuso[hh] = {n: Z.todos(Z.rodar(Bx, dict(N=n))) for n in CANAIS}
        print('fuso', hh, {n: tuple(round(fuso[hh][n][p]['cagr'], 1) for p in ('2011-18', '2019-26', '2011-26')) for n in CANAIS})
    reg = {}
    for n in varr:
        viz = [q for q in varr if abs(q - n) <= max(1, round(n * .1))]; t, b = T[n], T[20]
        r = dict(a=t['2011-18']['cagr'] > b['2011-18']['cagr'] and t['2019-26']['cagr'] > b['2019-26']['cagr'],
                 b=t['2011-26']['dd'] <= 1.1 * b['2011-26']['dd'] and t['2011-26']['pf'] >= 1.2,
                 viz=float(np.mean([T[q]['2011-26']['cagr'] for q in viz])), **sorteio(mensal(D[n], meses) - m20))
        r['c'] = r['viz'] > b['2011-26']['cagr']; r['d'] = r['positiva'] >= 95; r['corr'] = float(np.corrcoef(mensal(D[n], meses), m20)[0, 1]); reg[n] = r
        if n in CANAIS: print(n, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
    print('passam a+b:', [n for n in varr if reg[n]['a'] and reg[n]['b']], '| a+b+c:', [n for n in varr if reg[n]['a'] and reg[n]['b'] and reg[n]['c']], '| todos:', [n for n in varr if all(reg[n][k] for k in 'abcd')])
    for a, b in (('2011-18', '2019-26'), ('2019-26', '2011-18')):
        e = max(varr, key=lambda n: T[n][a]['cagr']); v = sorted(varr, key=lambda n: -T[n][b]['cagr'])
        print(f'melhor em {a}: {e} ({T[e][a]["cagr"]:.1f}%) -> em {b}: {T[e][b]["cagr"]:.1f}%, posto {v.index(e)+1} de {len(varr)}; o 20: posto {v.index(20)+1}, {T[20][b]["cagr"]:.1f}%')
    x = pd.DataFrame({p: {n: T[n][p]['cagr'] for n in varr} for p in Z.PER}); print('correlação entre metades:', round(x['2011-18'].corr(x['2019-26'], method='spearman'), 2))
    q = pd.DataFrame({p: {n: T[n][p]['dd'] for n in varr} for p in Z.PER})
    print('médias por faixa'); f = pd.cut(x.index, [4, 14, 19, 25, 35, 50, 70, 120]); print(x.groupby(f, observed=True).mean().round(1).join(q.groupby(f, observed=True).mean().round(1), rsuffix=' queda').to_string())
    print(x.loc[14:30].round(1).T.to_string())
    json.dump(dict(periodos=T, ano=A.to_dict(), fixo=fixo, custos=sw, fuso=fuso, regua=reg), open(f'{S}/canal.json', 'w'), indent=1, default=lambda v: v.item() if hasattr(v, 'item') else str(v))

if __name__ == '__main__': main(sys.argv[1])
