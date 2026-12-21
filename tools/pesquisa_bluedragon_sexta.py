"""Sexta-feira e fim de semana no Blue Dragon (21/12/2026, pergunta do dono: "faz sentido não fazer operações de sexta-feira?
o mercado pode ficar diferente na abertura de domingo").
Variantes contra a 1.11 (2 posições, somada 50%, trava 1,25 -> 0,5, swap do Testador, risco 1%), motor tools/motor_bd11.py 2011-2026:
  A  não abre operação na sexta (dia do servidor = Nova York + 7 h; sexta do servidor = quinta 18-19h a sexta ~18h de Brasília)
  A' não abre operação na sexta de Brasília
  B  fecha tudo 1 h antes do fechamento da semana (e de feriados longos) e não abre na última vela H4 da semana
E a 1.12 faixas B (mão 75/100/150% do risco pela distância do fechamento à EMA200 H4 em ATR, limites 2 e 5) por cima de cada uma,
escalando o risco de cada operação (mesma aproximação de /mnt/project-files/robos/pesquisas/Risco_Tendencia_e_Stop_BD_2026-12-20.md).
Gap: posições que atravessam o fim de semana e as que o stop pegou na abertura de domingo (saída pior que o stop).
Resultado (21/12/2026, CAGR/queda/PF): 1.11 2011-18 5,9%/22%/1,20 | 2019-26 6,7%/16%/1,22 | 2011-26 6,3%/22%.
A (sexta do servidor) 5,7%/20%/1,21 | 1,5%/28%/1,07 | 3,6%/30%. A' (sexta de Brasília) 5,1% | 3,3% | 4,2%.
B (fecha antes do fim de semana) 4,6%/13%/1,16 | 2,0%/32%/1,08 | 3,2%/32%. Com a 1.12 faixas B: 9,0|9,6|9,3% x A 7,6|4,4|6,0%,
A' 6,9|6,4|6,6%, B 5,7|3,9|4,8%. Gap de domingo: mediana 0,12 ATR H4, 99% 1,7 ATR (stop = 2 ATR); das 1153 posições da 1.11,
573 atravessaram fim de semana e somaram +304R; só 9 foram ao stop na abertura (-4,2R), 2 passaram de -1R (pior -1,38R).
Conclusão: as duas variantes pioram nas duas metades; o risco do gap existe mas é pequeno para um stop de 2 ATR H4. Não vira regra.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import motor_bd11 as M

V111 = dict(swap='testador', maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)

def anos(a, b): return (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25

def tendencia(D):
    """(fechamento H4 - EMA200) / ATR14 nas mesmas velas H4 que o motor usa."""
    m = pd.read_csv(M.M5_COMPLETO, index_col=0, parse_dates=True)
    h5 = M.ohlc(m, '4h'); hb = M.h4_corretora()
    h = pd.concat([h5[h5.index < hb.index[0]], hb])
    C = h.close
    tr = pd.concat([h.high - h.low, (h.high - C.shift()).abs(), (h.low - C.shift()).abs()], axis=1).max(axis=1)
    return h.index, ((C - C.ewm(span=200, adjust=False).mean()) / tr.rolling(14).mean()).values

def mao_b(df, hidx, tend):
    ix = hidx.searchsorted(df.t_in, side='left') - 1
    tl = tend[ix] * df.lado.values
    return np.where(tl < 2, 0.75, np.where(tl < 5, 1.0, 1.5))

def main():
    D = M.dados_completo(20)
    idx = D['idx']; n = len(idx)
    ini = str(idx[0].date()); fimd = '2026-12-17'
    P = [('2011-18', ini, '2019-01-01'), ('2019-26', '2019-01-01', fimd), ('2017-26', '2017-01-01', fimd), ('2011-26', ini, fimd)]
    # fim de semana: última vela antes de uma pausa de mais de 24 h
    gap = np.r_[np.diff(idx.values).astype('timedelta64[m]').astype(np.int64) > 24 * 60, False]
    ult = np.where(gap)[0]
    fim = np.zeros(n, np.int64); bloq = np.zeros(n, bool)
    for u in ult:
        corte = idx[u] - pd.Timedelta(minutes=55)            # fecha no fechamento da vela que termina 1 h antes do fim
        k = idx.searchsorted(corte, side='right') - 1
        fim[k] = 1
        bloq[idx.searchsorted(idx[u].floor('4h'), side='left'):u + 1] = True   # última vela H4 da semana: não abre
    wd_br = M_br = None
    br = (idx - pd.Timedelta(hours=7)).tz_localize('America/New_York', ambiguous='NaT', nonexistent='shift_forward').tz_convert('America/Sao_Paulo')
    sexta_br = np.asarray(br.dayofweek == 4)
    var = {'1.11': {}, 'A sem entrada sexta (servidor)': {'sig0': D['wd'] == 4},
           "A' sem entrada sexta (Brasília)": {'sig0': sexta_br},
           'B fecha antes do fim de semana': {'sig0': bloq, 'fim': fim}}
    hidx, tend = tendencia(D)
    # tamanho do gap de domingo em ATR
    prim = ult + 1; prim = prim[prim < n]
    g = np.abs(D['O'][prim] - D['C'][prim - 1]) / np.where(D['atr'][prim] > 0, D['atr'][prim], np.nan)
    print(f"gaps de fim de semana: {len(g)}; mediana {np.nanmedian(g):.2f} ATR H4, 90% {np.nanpercentile(g, 90):.2f}, 99% {np.nanpercentile(g, 99):.2f}, máx {np.nanmax(g):.2f}")
    primset = set(prim.tolist())
    rows = []
    for nome, v in var.items():
        d = dict(D)
        if 'sig0' in v: s = D['sig'].copy(); s[v['sig0']] = 0; d['sig'] = s
        if 'fim' in v: d['fim'] = v['fim']
        x = M.rodar(d, **V111)
        # atravessou fim de semana?
        cruza = np.array([np.any((ult >= a) & (ult < b)) for a, b in zip(x.ib.astype(int), x['is'].astype(int))])
        gapstop = x['is'].astype(int).isin(primset) & x.tipo.isin([0, 2])
        pior = (x.Rp < -1.0) & gapstop
        print(f"\n{nome}: {len(x)} pos; atravessaram fim de semana {cruza.sum()} (R médio {x.R[cruza].mean():+.2f}, soma {x.R[cruza].sum():+.1f}R); "
              f"stop na abertura de domingo {gapstop.sum()} (soma {x.R[gapstop].sum():+.1f}R); pior que -1R por gap {pior.sum()}, pior {x.Rp[gapstop].min() if gapstop.any() else 0:+.2f}R; "
              f"fechadas na sexta {(x.tipo == 6).sum()} (soma {x.R[x.tipo == 6].sum():+.1f}R)")
        for mao in ('1.11', '1.12 B'):
            y = x.copy()
            if mao == '1.12 B': y['f'] = y.f * mao_b(y, hidx, tend)
            r = {'variante': nome, 'mão': mao}
            for pn, a, b in P:
                p = M.periodo(y, a, b); cg = (1 + p['ret']) ** (1 / anos(a, b)) - 1
                r[pn] = f"{p['ret']*100:+.0f}% CAGR {cg*100:+.1f}% queda {p['dd']*100:.0f}% PF {p['pf']:.2f}"
            rows.append(r)
    pd.set_option('display.width', 400); pd.set_option('display.max_colwidth', 60)
    print('\n' + pd.DataFrame(rows).to_string(index=False))

if __name__ == '__main__':
    main()
