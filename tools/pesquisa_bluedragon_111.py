"""Pesquisa do Blue Dragon 1.11 (17/12/2026): a 1.1 refeita com o histórico completo 2011-2026.

Por que: a 1.1 (3 posições + juntar stops) foi escolhida sem 2019-2025 e foi reprovada no Testador
(PF 1,06, queda 39%). Agora o motor tem o período inteiro e os sinais saem das velas H4 da corretora.

Dados (só preços públicos, nada da conta):
- 2011-05 a 2016: ticks Dukascopy convertidos para M1 (data/historico_m1/, ver pesquisa_grade.py).
- 2017 a 22/07/2025: M1 no formato HistData (arquivos DAT_MT_XAUUSD_M1_<ano>.csv do repositório público
  github.com/tiumbj/M1_XAUUSD). Hora de Nova York com horário de verão: servidor = NY + 7 h
  (conferido contra Dukascopy 2017 e contra o M5 do MT5 em 2025: diferença mediana de US$0,04-0,24).
- 22/07/2025 a 17/12/2026: export M5 do MT5 do dono (Símbolos > Barras).
- Velas H4 do MT5 do dono desde fev/2016 (sinal, ATR e fechamento iguais aos do Testador).
O M5 montado fica em /mnt/project-files/robos/dados/XAUUSD_M5_servidor_2011-2026.csv.gz (motor_bd11.dados_completo).

Uso:
  python3 tools/pesquisa_bluedragon_111.py montar PASTA_HISTDATA ARQ_M5_MT5   # refaz o M5 completo
  python3 tools/pesquisa_bluedragon_111.py conferir REL_1.0.xlsx REL_1.1.xlsx  # compara com o Testador
  python3 tools/pesquisa_bluedragon_111.py grade                              # 2.000 combinações
  python3 tools/pesquisa_bluedragon_111.py finalistas                         # ano a ano das escolhidas

Resultado (swap do Testador, risco 1%, sinais H4 da corretora):
- Conferência: 1.0 no motor 2017-2026 = 511 ops, 42R (MT5: 496 ops, 50,9R); 450 entradas iguais, diferença
  mediana de R 0,004. 1.1 antiga: 705 posições casadas com o Testador, diferença total -1,7R.
- Escolher só por 2011-2018 levaria de novo a 3 posições + juntar (+124% ali), que dá +30% e queda 37% em 2019-2026:
  foi o erro da 1.1. Juntar stops ganha em 2011-18 e perde depois em todos os canais; 3 posições não melhoram 2019-26.
- 1.11 (2 posições, a somada com 50% do risco, trava 1,25R -> +0,5R, sem juntar): 2011-18 +55% (1.0 +19%),
  2019-26 +67% (1.0 +46%), 2017-26 +85% queda 16% PF 1,22 (1.0 +43% queda 24% PF 1,14). Melhor que a 1.0 nas quatro
  janelas (2011-18, 2019-26, 2017-21, 2022-26), com swap proporcional e com custo dobrado. A trava foi escolhida
  vendo o período todo (viés); o vizinho escolhido só em 2011-18 (1,25 -> 0,75) também ganha da 1.0 em 2019-26.
"""
import sys, os, glob, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from motor_bd11 import rodar, periodo, dados_completo, ohlc, para_servidor, M5_COMPLETO, preparar, h4_corretora

PER = {'A': ('2011-05-01', '2019-01-01'), 'B': ('2019-01-01', '2027-01-01'),
       'H1': ('2017-01-01', '2022-01-01'), 'H2': ('2022-01-01', '2027-01-01')}
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)


def histdata(pasta, anos):
    ds = []
    for y in anos:
        df = pd.read_csv(os.path.join(pasta, f'DAT_MT_XAUUSD_M1_{y}.csv'), header=None,
                         names=['d', 't', 'open', 'high', 'low', 'close', 'v'])
        df.index = pd.to_datetime(df.d + ' ' + df.t, format='%Y.%m.%d %H:%M') + pd.Timedelta(hours=7)
        ds.append(df[['open', 'high', 'low', 'close']])
    m = pd.concat(ds)
    return m[~m.index.duplicated()].sort_index()


def mt5_barras(arq):
    df = pd.read_csv(arq, sep='\t')
    df.columns = [c.strip('<>').lower() for c in df.columns]
    df.index = pd.to_datetime(df.date + ' ' + df.time, format='%Y.%m.%d %H:%M:%S')
    return df[['open', 'high', 'low', 'close']]


def montar(pasta_hd, arq_m5):
    from pesquisa_grade import carregar_hist
    z = mt5_barras(arq_m5)
    duk = para_servidor(carregar_hist(range(2011, 2017)))[['open', 'high', 'low', 'close']]
    hd = histdata(pasta_hd, range(2017, z.index[0].year + 1))
    m = pd.concat([duk[duk.index < '2017-01-01'], hd[hd.index < z.index[0]], z]).sort_index()
    m = ohlc(m[~m.index.duplicated()], '5min')
    m.index.name = 'hora_servidor'
    m.round(3).to_csv(M5_COMPLETO, compression='gzip')
    print('M5 completo:', len(m), m.index[0], '->', m.index[-1])


def conferir(rel10, rel11):
    sys.path.insert(0, '/mnt/project-files/robos/painel')
    from ler_relatorio import ler
    from parear_posicoes import parear
    D = dados_completo(20)
    _, mt = ler(rel10)
    mt['t_in'] = pd.to_datetime(mt.t_in, format='%Y.%m.%d %H:%M:%S')
    s = rodar(D, swap='testador'); s = s[s.t_in >= '2017-01-01']
    a = s.set_index(s.t_in.dt.floor('4h')); b = mt.set_index(mt.t_in.dt.floor('4h'))
    com = a.index.intersection(b.index)
    print(f'1.0: motor {len(s)} ops {s.R.sum():.1f}R | MT5 {len(mt)} ops {mt.R.sum():.1f}R | entradas iguais {len(com)}')
    v = pd.read_excel(rel11, header=None); c0 = v[0].astype(str)
    io = c0[c0 == 'Ordens'].index[0]; it = c0[c0.isin(['Transações', 'Ofertas'])].index[0]
    od = v.iloc[io + 2:it].copy(); od.columns = list(v.iloc[io + 1]); od = od[od['Ordem'].notna()]
    dl = v.iloc[it + 2:].copy(); dl.columns = list(v.iloc[it + 1]); dl = dl[dl['Oferta'].notna()]
    m11 = parear(dl, od)
    s11 = rodar(D, swap='testador', maxpos=3, junta=1); s11 = s11[s11.t_in >= '2017-01-01']
    t = pd.DataFrame({'motor_1.0': s.groupby(s.t_in.dt.year).R.sum(), 'MT5_1.0': mt.groupby(mt.t_in.dt.year).R.sum(),
                      'motor_1.1': s11.groupby(s11.t_in.dt.year).R.sum(), 'MT5_1.1': m11.groupby(m11.t_in.dt.year).R.sum()})
    print(t.round(1).to_string())


def grade():
    L = []
    travas = [(0, 0, 0), (2, 1, 0), (1.5, 0.5, 0), (3, 1.5, 0)]
    for N in (20, 30, 40, 55):
        D = dados_completo(N)
        pir = [(1, 0, 0, 1.0)] + [(mp, j, a, rc) for mp in (2, 3) for j in (0, 1) for a in (0, 2) for rc in (1.0, 0.5)]
        for (mp, j, a, rc), (tr, tn, es), cob, dm in itertools.product(pir, travas, (0, 2), (0, 10)):
            df = rodar(D, swap='testador', maxpos=mp, junta=j, add_r=a, risco_cam=rc, trava_r=tr, trava_nv=tn,
                       escada=es, cobre=cob, dias_max=dm)
            l = dict(N=N, mp=mp, junta=j, add_r=a, rc=rc, trava=f'{tr}/{tn}', cobre=cob, dias=dm)
            for p, (i, f) in PER.items():
                m = periodo(df, i, f)
                for k in ('er', 'ret', 'dd', 'pf'): l[f'{p}_{k}'] = round(m[k], 3)
            L.append(l)
        print(N, len(L), flush=True)
    g = pd.DataFrame(L)
    base = g[(g.N == 20) & (g.mp == 1) & (g.trava == '0/0') & (g.cobre == 0) & (g.dias == 0)].iloc[0]
    print('1.0:', base[[c for c in g.columns if '_' in c]].to_dict())
    ok = g[(g.A_ret > base.A_ret) & (g.B_ret > base.B_ret) & (g.H1_ret > base.H1_ret) & (g.H2_ret > base.H2_ret)]
    print(f'melhores que a 1.0 nas 4 janelas: {len(ok)} de {len(g)}')
    print('escolha só por 2011-2018 (retorno/queda):')
    g['A_mar'] = g.A_ret / g.A_dd.clip(lower=0.05)
    print(g.sort_values('A_mar', ascending=False).head(10).to_string())
    return g


def finalistas():
    D = dados_completo(20)
    V = {'1.0': {}, 'so_trava': dict(trava_r=1.25, trava_nv=0.5), '1.11': V111,
         '1.11_risco_cheio': dict(V111, risco_cam=1.0), '2pos_sem_trava': dict(maxpos=2, risco_cam=0.5),
         '1.1_antiga': dict(maxpos=3, junta=1)}
    anos, tot = {}, {}
    for sw, spr in (('testador', 0.25), ('proporcional', 0.25), ('testador', 0.5)):
        for k, kw in V.items():
            df = rodar(D, swap=sw, spr=spr, **kw)
            if sw == 'testador' and spr == 0.25:
                anos[k] = {y: round(periodo(df, f'{y}-01-01', f'{y + 1}-01-01')['ret'] * 100, 1) for y in range(2012, 2027)}
            for nome, (a, b) in {'2011-18': PER['A'], '2019-26': PER['B'], '2017-21': PER['H1'], '2022-26': PER['H2'],
                                 'MT5 2017-26': ('2017-01-01', '2026-12-16')}.items():
                m = periodo(df, a, b)
                tot[(f'{sw} {spr}', k, nome)] = {x: round(m[x], 3) for x in ('n', 'er', 'ret', 'dd', 'pf')}
    print('Retorno por ano (%), swap do Testador:'); print(pd.DataFrame(anos).to_string())
    print(pd.DataFrame(tot).T.to_string())


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'finalistas'
    if cmd == 'montar': montar(sys.argv[2], sys.argv[3])
    elif cmd == 'conferir': conferir(sys.argv[2], sys.argv[3])
    elif cmd == 'grade': grade()
    else: finalistas()
