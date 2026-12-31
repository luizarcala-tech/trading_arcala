"""Blue Dragon 1.14 como day trade (31/12/2026, pedido do dono: "simule um cenário de daytrade em que o robô fecha
as operações dentro do dia e não opera de sexta e sábado").

Dia = dia do servidor (Nova York + 7 h; começa às 18-19 h de Brasília). Fecha tudo às 23:00 do servidor, 1 h antes da virada
(sem swap e fora do spread aberto do fim do dia). Sem entradas na sexta; no sábado o ouro não negocia.
RÉGUA, escrita antes de rodar: passa se nas duas metades (2011-18 e 2019-26) dá lucro, PF >= 1,2 em 2011-26, e CAGR/queda
não fica abaixo do robô da demo nas duas metades. Versões adaptadas (tempo, stop, alvo): escolhe em 2011-18, confere em 2019-26.

Uso: python3 tools/pesquisa_bluedragon_daytrade.py {base|adaptado|sorteio} PASTA_SAIDA
"""
import os, sys, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import motor_bd11 as M, robustez_bd as Z
from concurrent.futures import ProcessPoolExecutor as PE

SWAPS = {'swap antigo': (-74.8, 26.4), 'swap 30/12': (-272., 113.), 'sem swap': (0., 0.)}

def base_tf(m, tf, h4=None):
    if tf == '4h': return Z.base_dados(m, h4)
    b5 = M.ohlc(m, '5min'); h = M.ohlc(m, tf); fl = b5.index.floor(tf)
    dia = np.asarray((b5.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64)
    return dict(O=b5.open.values, H=b5.high.values, L=b5.low.values, C=b5.close.values, nova=np.r_[True, fl[1:] != fl[:-1]],
                pos=h.index.get_indexer(fl) - 1, dia=dia, wd=b5.index.dayofweek.values.astype(np.int64), idx=b5.index, h=h, fim=np.zeros(len(b5), np.int64))

def fecha_no_dia(idx, hora=23):
    """1 na última vela M5 que termina até 'hora' de cada dia de idx."""
    k = np.nonzero(idx.hour < hora)[0]; d = idx[k].normalize(); u = k[np.r_[d[1:] != d[:-1], True]]
    f = np.zeros(len(idx), np.int64); f[u] = 1; return f

def brasilia(idx):
    ny = (idx - pd.Timedelta(hours=7)).tz_localize('America/New_York', ambiguous='NaT', nonexistent='shift_forward')
    x = pd.Series(ny.tz_convert('America/Sao_Paulo').tz_localize(None)); return pd.DatetimeIndex(x.ffill())

def sinais(B, p, bloq):
    """Sinais do robô sem as entradas das velas M5 marcadas em bloq."""
    q = dict(Z.PADRAO); q.update(p); s = Z.ind(B['h'], q['N'], q['atrp'], q['ema'])[0].copy()
    k = B['pos'][B['nova'] & bloq & (B['pos'] >= 0)]; s[k] = 0; return s

def rodar(B, p=None, bloq=None, fim=None, swap='swap antigo', spr=.25, sig=None):
    M.SW_COMPRA, M.SW_VENDA = SWAPS[swap]; p = p or {}; b = dict(B)
    if fim is not None: b['fim'] = fim
    if sig is None: sig = sinais(B, p, np.zeros(len(B['C']), bool) if bloq is None else bloq)
    return Z.rodar(b, p, sig=sig, spr=spr)

def base(S):
    B = Z.carregar(); i = B['idx']; br = brasilia(i); sex = B['wd'] >= 4; fd = fecha_no_dia(i); tarde = i.hour >= 16
    V = {'demo': {}, 'demo sem sexta': dict(bloq=sex), 'fecha no dia, com sexta': dict(fim=fd), 'DAY TRADE': dict(bloq=sex, fim=fd),
         'DT dia de Brasília': dict(bloq=br.dayofweek.values >= 4, fim=fecha_no_dia(br, 23)),
         'DT mesmo dia no Brasil': dict(bloq=sex | (i.hour < 4), fim=fd),
         'DT entradas até 12h serv': dict(bloq=sex | tarde, fim=fd), 'DT fecha 22h': dict(bloq=sex, fim=fecha_no_dia(i, 22))}
    out = {}
    for sw in SWAPS:
        print('##', sw)
        for n, k in V.items(): t = Z.todos(rodar(B, swap=sw, **k)); out[f'{sw}|{n}'] = t; print(Z.linha(n, t))
    for c in (0., .5, .75): t = Z.todos(rodar(B, spr=c, **V['DAY TRADE'])); out[f'spread {c}'] = t; print(Z.linha(f'DT spread {c}', t))
    d = rodar(B); x = rodar(B, **V['DAY TRADE']); d.to_pickle(f'{S}/demo.pkl'); x.to_pickle(f'{S}/dt.pkl')
    h = lambda y: ((y.t_out - y.t_in).dt.total_seconds() / 3600)
    for n, y in (('demo', d), ('DT', x)):
        out['saidas ' + n] = {int(a): dict(n=len(g), R=g.R.mean(), soma=g.R.sum()) for a, g in y.groupby('tipo')}
        out['horas ' + n] = float(h(y).median()); out['swapR ' + n] = float(y.Rsw.abs().sum())
        out['ano ' + n] = {a: Z.med(y, f'{a}-01-01', f'{a+1}-01-01')['ret'] for a in range(2012, 2027)}
        out['lado ' + n] = {int(s): (len(g), g.R.mean()) for s, g in y.groupby('lado')}
        out['hora ' + n] = {int(a): (len(g), g.R.mean()) for a, g in y.groupby(y.t_in.dt.floor('4h').dt.hour)}
        out['max_dia ' + n] = float((y.f * y.R).groupby(y.t_out.dt.normalize()).sum().min() * 100)
        print(n, {k: v for k, v in out.items() if k.endswith(' ' + n) and '|' not in k})
    # operações da demo: quanto do lucro vem das que passam da noite
    vira = d.t_in.dt.normalize() != d.t_out.dt.normalize()
    out['demo vira a noite'] = dict(n=int(vira.sum()), R=d.R[vira].sum(), mesmo_dia_n=int((~vira).sum()), mesmo_dia_R=d.R[~vira].sum()); print(out['demo vira a noite'])
    return out

def adaptado(S):
    m = pd.read_csv(M.M5_COMPLETO, index_col=0, parse_dates=True); L = []
    for tf in ('15min', '30min', '1h', '2h', '4h'):
        B = base_tf(m, tf, M.h4_corretora()); i = B['idx']; fd = fecha_no_dia(i)
        for N, k, rr, ate in itertools.product((20, 55), (1., 2., 3.), (1., 2., 3.), (12, 21)):
            t = Z.todos(rodar(B, dict(N=N, k=k, rr=rr), bloq=(B['wd'] >= 4) | (i.hour >= ate), fim=fd))
            L.append(dict(tf=tf, N=N, k=k, rr=rr, ate=ate, **{f'{p} {c}': t[p][c] for p in ('2011-18', '2019-26', '2011-26') for c in ('n', 'R', 'cagr', 'dd', 'pf')}))
    x = pd.DataFrame(L); x['nota'] = x['2011-18 cagr'] / x['2011-18 dd'].clip(lower=5); x = x.sort_values('nota', ascending=False); x.to_csv(f'{S}/adaptado.csv', index=False)
    pd.set_option('display.width', 250); print(x.head(8).round(2).T.to_string())
    a, b = x['2011-18 cagr'] > 0, x['2019-26 cagr'] > 0
    r = dict(total=len(x), lucro_1a=int(a.sum()), lucro_2a=int(b.sum()), lucro_duas=int((a & b).sum()), pf12_duas=int(((x['2011-18 pf'] >= 1.2) & (x['2019-26 pf'] >= 1.2)).sum()),
             por_tf={t: dict(n=int(g['2011-26 n'].median()), R=g['2011-26 R'].mean(), cagr=g['2011-26 cagr'].median(), lucro_duas=int((g['2011-18 cagr'].gt(0) & g['2019-26 cagr'].gt(0)).sum())) for t, g in x.groupby('tf')},
             escolhida=x.iloc[0].to_dict()); print(json.dumps(r, indent=1, default=float))
    print(x[a & b].round(2).to_string()); return r

def _s(j):
    s = Z.deslocar(S0, G['h'], np.random.default_rng(j)); s = s.copy(); s[BL] = 0; return Z.todos(rodar(G, fim=FD, sig=s), fixo=.0075)

def sorteio(S, n=400):
    """As entradas do robô dentro do dia valem mais que as mesmas entradas em outro momento do ano?"""
    global G, S0, BL, FD
    G = Z.carregar(); S0 = Z.ind(G['h'], 20, 14, 200)[0]; BL = G['pos'][G['nova'] & (G['wd'] >= 4) & (G['pos'] >= 0)]; FD = fecha_no_dia(G['idx'])
    s = S0.copy(); s[BL] = 0; real = Z.todos(rodar(G, fim=FD, sig=s), fixo=.0075)
    with PE(4) as ex: L = list(ex.map(_s, range(n), chunksize=8))
    o = {p: dict(robo=real[p]['R'], sorteio=[float(v) for v in np.percentile([l[p]['R'] for l in L], (5, 50, 95))], ganha_de=float(np.mean([l[p]['R'] < real[p]['R'] for l in L]) * 100)) for p in Z.PER}
    print(json.dumps(o, indent=1)); return o

if __name__ == '__main__':
    c, S = sys.argv[1:3]; os.makedirs(S, exist_ok=True)
    json.dump(dict(base=base, adaptado=adaptado, sorteio=sorteio)[c](S), open(f'{S}/{c}.json', 'w'), indent=1, default=float)
