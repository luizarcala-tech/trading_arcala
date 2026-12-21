"""Motor de pesquisa do Blue Dragon 1.1 (17/12/2026).

Diferenças para os motores anteriores (pesquisa_bluedragon_011/virada):
- Hora do servidor da corretora com horário de verão (servidor = Nova York + 7 h, como Pepperstone/MT5),
  em vez de 4 fusos fixos. As velas H4 começam em 00, 04, 08... do servidor.
- Swap como o Testador do MT5 cobra (medido no relatório da 1.0 do dono, 17/12/2026):
  compra -US$74,8 por lote por noite, venda +US$26,4, triplo na virada de quarta para quinta,
  fim de semana cobrado uma vez (na segunda). Em R: swap_lote x mult / (distância do stop x 100).
  O Testador usa o swap de HOJE para todo o histórico, então em 2017-2021 o swap das compras pesa
  muito mais do que pesou na vida real. Modo 'proporcional' escala o swap pelo preço (preço/4000).
- Spread: compra entra no ask (bid + spread); venda sai no ask (stop e alvo comparados com bid + spread).
- Várias posições (piramidar): nova entrada no mesmo sentido só se todas as abertas já estão no zero a zero.
- Zero a zero que cobre o swap já pago (na hora de mover, ou contínuo a cada vela H4).
- Saída por tempo (dias) e fechamento na virada do dia de quem ainda corre risco.
Dentro de cada vela M5: pior caso (stop antes do alvo).
"""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb

SW_COMPRA = -74.8; SW_VENDA = 26.4   # US$ por lote por noite (Testador, Pepperstone, dez/2026)

def para_servidor(df):
    idx = df.index.tz_localize('UTC').tz_convert('America/New_York').tz_localize(None) + pd.Timedelta(hours=7)
    df = df.copy(); df.index = idx
    return df

def ohlc(df, regra):
    return df.resample(regra).agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()

def preparar(m, N=20, atrp=14, tf='4h', h4=None):
    """m: velas (M1 ou M5) em hora do servidor, preços bid. Devolve arrays para o simulador.
    h4: velas H4 da corretora (export do MT5); onde existem, substituem as montadas de m (sinal, ATR e fechamento iguais aos do Testador)."""
    b5 = ohlc(m, '5min')
    h = ohlc(m, tf)
    if h4 is not None:
        h = pd.concat([h[h.index < h4.index[0]], h4[['open', 'high', 'low', 'close']]])
    pc = h.close.shift(1)
    tr = pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(atrp).mean()
    hi = h.high.rolling(N).max().shift(1); lo = h.low.rolling(N).min().shift(1)
    sig = np.where(h.close > hi, 1, np.where(h.close < lo, -1, 0))
    hs = pd.DataFrame({'sig': sig, 'atr': atr.values, 'c': h.close.values}, index=h.index)
    prox = hs.shift(1)
    idx = b5.index.floor(tf)
    nova = np.r_[True, idx[1:] != idx[:-1]]
    p = prox.reindex(idx)
    dia = np.asarray((b5.index.normalize() - pd.Timestamp('1970-01-01')).days, dtype=np.int64)
    wd = b5.index.dayofweek.values.astype(np.int64)
    return dict(O=b5.open.values, H=b5.high.values, L=b5.low.values, C=b5.close.values, nova=nova,
                sig=np.nan_to_num(p.sig.values).astype(np.int64), atr=np.nan_to_num(p.atr.values),
                hc=np.nan_to_num(p.c.values), dia=dia, wd=wd, idx=b5.index)

# multiplicador do swap pelo dia da semana do novo dia (seg=0): fim de semana na segunda, triplo na quinta
MULT = np.array([1.0, 1.0, 1.0, 3.0, 1.0, 0.0, 0.0])

@nb.njit(cache=True)
def sim(O, H, L, C, nova, sig, atr, hc, dia, wd, mult,
        k, rr, be, folga, spr_base, sw_c, sw_v, sw_prop, maxpos, cobre, dias_max, virada, risco, oposto, junta,
        add_r, risco_cam, trava_r, trava_nv, escada, lado_regra, quarta, tempo_so_risco, fim):
    """Devolve matriz de operações: [barra_entrada, barra_saida, lado, R_total, R_preco, R_swap, tipo_saida, risco_$_rel]
    tipo_saida: 0 stop, 1 alvo, 2 zero a zero (stop no lucro/zero), 3 tempo, 4 virada, 5 fim, 6 fechamento forçado (fim).
    add_r: camada nova só se TODAS as abertas fecharam a vela H4 com pelo menos add_r x risco a favor (0 = basta o zero a zero).
    risco_cam: fração do risco usada nas camadas 2 em diante (1 = igual à primeira).
    trava_r/trava_nv/escada: quando o fechamento H4 anda trava_r x risco a favor, o stop sobe para entrada + trava_nv x risco;
    com escada > 0, cada escada x risco a mais sobe a trava mais escada x risco.
    lado_regra 1: virada/quarta/dias_max só valem para compras (as que pagam swap). quarta 1: fecha na virada de quarta para
    quinta (swap triplo) quem ainda corre risco. tempo_so_risco 1: dias_max só fecha quem ainda não chegou no zero a zero.
    fim[i] 1: fecha tudo no fechamento da vela M5 i (tipo 6; ex.: antes do fim de semana)."""
    n = len(C); MX = 8
    out = np.zeros((60000, 9)); m = 0
    B = 1.0
    pd_ = np.zeros(MX, np.int64)      # lado (0 = livre)
    pe = np.zeros(MX); psl = np.zeros(MX); ptp = np.zeros(MX); pdist = np.zeros(MX)
    prs = np.zeros(MX); pfr = np.zeros(MX); psw = np.zeros(MX); pbe = np.zeros(MX, np.bool_); pib = np.zeros(MX, np.int64)
    for i in range(n):
        P = O[i]
        spr = spr_base * P / 4000.0
        swf = 1.0
        if sw_prop: swf = P / 4000.0
        # virada do dia: fecha por tempo/virada, depois cobra swap
        if i > 0 and dia[i] != dia[i - 1]:
            for j in range(MX):
                if pd_[j] == 0: continue
                fecha = -1
                aplica = lado_regra == 0 or pd_[j] == 1
                if aplica and virada == 1 and not pbe[j]: fecha = 4
                if aplica and quarta == 1 and wd[i] == 3 and not pbe[j]: fecha = 4
                if aplica and dias_max > 0 and (dia[i] - dia[pib[j]]) >= dias_max and not (tempo_so_risco == 1 and pbe[j]): fecha = 3
                if fecha >= 0:
                    s = pd_[j]
                    sai = O[i] if s == 1 else O[i] + spr
                    rp = (sai - pe[j]) * s / pdist[j]
                    r = rp + psw[j]
                    B += prs[j] * r
                    out[m, 0] = pib[j]; out[m, 1] = i; out[m, 2] = s; out[m, 3] = r; out[m, 4] = rp; out[m, 5] = psw[j]; out[m, 6] = fecha; out[m, 7] = prs[j]; out[m, 8] = pfr[j]; m += 1
                    pd_[j] = 0
                else:
                    sw = (sw_c if pd_[j] == 1 else sw_v) * swf * mult[wd[i]]
                    psw[j] += sw / (pdist[j] * 100.0)
        if nova[i]:
            # gestão: zero a zero com o fechamento da vela H4 anterior
            for j in range(MX):
                if pd_[j] == 0: continue
                s = pd_[j]
                cob = 0.0
                if cobre > 0 and psw[j] < 0: cob = -psw[j] * pdist[j]
                if be > 0 and not pbe[j] and (hc[i] - pe[j]) * s >= be * pdist[j]:
                    psl[j] = pe[j] + s * (folga + cob); pbe[j] = True
                elif pbe[j] and cobre == 2:
                    nsl = pe[j] + s * (folga + cob)
                    if (nsl - psl[j]) * s > 0: psl[j] = nsl
                if trava_r > 0 and pbe[j]:
                    mv = (hc[i] - pe[j]) * s / pdist[j]
                    if mv >= trava_r:
                        lv = trava_nv
                        if escada > 0: lv += np.floor((mv - trava_r) / escada) * escada
                        nsl = pe[j] + s * lv * pdist[j]
                        if (nsl - psl[j]) * s > 0: psl[j] = nsl
            # entrada
            if sig[i] != 0 and atr[i] > 0:
                s = sig[i]
                nab = 0; ok = True
                for j in range(MX):
                    if pd_[j] != 0:
                        nab += 1
                        if not pbe[j]: ok = False
                        if pd_[j] != s and oposto == 0: ok = False
                        if add_r > 0 and (hc[i] - pe[j]) * pd_[j] < add_r * pdist[j]: ok = False
                if nab < maxpos and ok:
                    for j in range(MX):
                        if pd_[j] == 0:
                            d = k * atr[i]
                            e = O[i] + spr if s == 1 else O[i]
                            pd_[j] = s; pe[j] = e; pdist[j] = d; psl[j] = e - s * d; ptp[j] = e + s * rr * d
                            pfr[j] = risco * (risco_cam if nab > 0 else 1.0); prs[j] = pfr[j] * B; psw[j] = 0.0; pbe[j] = False; pib[j] = i
                            if junta == 1:
                                # sobe o stop das posições antigas do mesmo lado até o stop da nova
                                for q in range(MX):
                                    if q != j and pd_[q] == s and (psl[j] - psl[q]) * s > 0: psl[q] = psl[j]
                            break
        # saídas dentro da vela (pior caso)
        for j in range(MX):
            if pd_[j] == 0: continue
            s = pd_[j]
            if s == 1:
                o_ = O[i]; h_ = H[i]; l_ = L[i]
            else:
                o_ = O[i] + spr; h_ = H[i] + spr; l_ = L[i] + spr
            sai = 0.0; tipo = -1
            if (s == 1 and o_ <= psl[j]) or (s == -1 and o_ >= psl[j]): sai = o_; tipo = 0
            elif (s == 1 and l_ <= psl[j]) or (s == -1 and h_ >= psl[j]): sai = psl[j]; tipo = 0
            elif (s == 1 and h_ >= ptp[j]) or (s == -1 and l_ <= ptp[j]): sai = ptp[j]; tipo = 1
            if tipo >= 0:
                if tipo == 0 and pbe[j]: tipo = 2
                rp = (sai - pe[j]) * s / pdist[j]
                r = rp + psw[j]
                B += prs[j] * r
                out[m, 0] = pib[j]; out[m, 1] = i; out[m, 2] = s; out[m, 3] = r; out[m, 4] = rp; out[m, 5] = psw[j]; out[m, 6] = tipo; out[m, 7] = prs[j]; out[m, 8] = pfr[j]; m += 1
                pd_[j] = 0
        if fim[i] == 1:
            for j in range(MX):
                if pd_[j] == 0: continue
                s = pd_[j]
                sai = C[i] if s == 1 else C[i] + spr
                rp = (sai - pe[j]) * s / pdist[j]
                r = rp + psw[j]
                B += prs[j] * r
                out[m, 0] = pib[j]; out[m, 1] = i; out[m, 2] = s; out[m, 3] = r; out[m, 4] = rp; out[m, 5] = psw[j]; out[m, 6] = 6; out[m, 7] = prs[j]; out[m, 8] = pfr[j]; m += 1
                pd_[j] = 0
    for j in range(MX):
        if pd_[j] != 0:
            s = pd_[j]; rp = (C[n - 1] - pe[j]) * s / pdist[j]; r = rp + psw[j]; B += prs[j] * r
            out[m, 0] = pib[j]; out[m, 1] = n - 1; out[m, 2] = s; out[m, 3] = r; out[m, 4] = rp; out[m, 5] = psw[j]; out[m, 6] = 5; out[m, 7] = prs[j]; out[m, 8] = pfr[j]; m += 1
    return out[:m]

PADRAO = dict(k=2.0, rr=3.0, be=1.0, folga=0.30, spr=0.25, swap='testador', maxpos=1, cobre=0, dias_max=0,
              virada=0, risco=0.01, oposto=0, junta=0, add_r=0.0, risco_cam=1.0, trava_r=0.0, trava_nv=0.0, escada=0.0,
              lado_regra=0, quarta=0, tempo_so_risco=0)

def rodar(d, **kw):
    p = dict(PADRAO); p.update(kw)
    if p['swap'] == 'nenhum': sc, sv, prop = 0.0, 0.0, False
    elif p['swap'] == 'proporcional': sc, sv, prop = SW_COMPRA, SW_VENDA, True
    else: sc, sv, prop = SW_COMPRA, SW_VENDA, False
    o = sim(d['O'], d['H'], d['L'], d['C'], d['nova'], d['sig'], d['atr'], d['hc'], d['dia'], d['wd'], MULT,
            p['k'], p['rr'], p['be'], p['folga'], p['spr'], sc, sv, prop, p['maxpos'], p['cobre'], p['dias_max'],
            p['virada'], p['risco'], p['oposto'], p['junta'], p['add_r'], p['risco_cam'], p['trava_r'], p['trava_nv'], p['escada'],
            p['lado_regra'], p['quarta'], p['tempo_so_risco'],
            d['fim'] if 'fim' in d else np.zeros(len(d['C']), np.int64))
    o = o[np.argsort(o[:, 1], kind='stable')]
    df = pd.DataFrame(o, columns=['ib', 'is', 'lado', 'R', 'Rp', 'Rsw', 'tipo', 'rs', 'f'])
    df['t_in'] = d['idx'][df.ib.astype(int)]; df['t_out'] = d['idx'][df['is'].astype(int)]
    return df

def metricas(df, risco=0.01):
    """Saldo composto: cada operação arrisca 'rs' (fração do saldo no momento da entrada)."""
    if len(df) == 0: return dict(n=0, er=0, soma=0, ret=0, dd=0, pf=0)
    B = 1.0; pico = 1.0; dd = 0.0
    for r, rs in zip(df.R.values, df.rs.values):
        B += rs * r; pico = max(pico, B); dd = max(dd, 1 - B / pico)
    g = df.R[df.R > 0].sum(); l = -df.R[df.R < 0].sum()
    return dict(n=len(df), er=df.R.mean(), soma=df.R.sum(), ret=B - 1, dd=dd, pf=g / l if l > 0 else 9.9)

def periodo(df, ini, fim):
    """Métricas só das operações que entraram em [ini, fim), com saldo começando em 1 (cada uma arrisca f do saldo na entrada)."""
    x = df[(df.t_in >= ini) & (df.t_in < fim)]
    if len(x) == 0: return dict(n=0, er=0, ret=0, dd=0, pf=0, rpond=0)
    ev = sorted([(t, 1, i) for i, t in zip(x.index, x.ib)] + [(t, 0, i) for i, t in zip(x.index, x['is'])])
    B = 1.0; pico = 1.0; dd = 0.0; st = {}
    for t, tipo, i in ev:
        if tipo == 1: st[i] = x.at[i, 'f'] * B
        elif i in st:
            B += st.pop(i) * x.at[i, 'R']; pico = max(pico, B); dd = max(dd, 1 - B / pico)
    w = x.f / x.f.max(); rw = x.R * w
    g = rw[rw > 0].sum(); l = -rw[rw < 0].sum()
    return dict(n=len(x), er=x.R.mean(), ret=B - 1, dd=dd, pf=g / l if l > 0 else 9.9, rpond=rw.sum())

ARQ = '/tmp/motor11_{}.pkl'

# Histórico completo (17/12/2026): M5 em hora do servidor 2011-05 a 2026-12 montado por tools/pesquisa_bluedragon_111.py
# (Dukascopy 2011-2016, HistData 2017 a jul/2025, export M5 do MT5 do dono depois) e velas H4 da corretora (export do MT5, desde fev/2016).
DADOS = '/mnt/project-files/robos/dados/'
M5_COMPLETO = DADOS + 'XAUUSD_M5_servidor_2011-2026.csv.gz'
H4_CORRETORA = DADOS + 'XAUUSD_H4_201001040000_202612170000.csv'

def h4_corretora(arq=H4_CORRETORA):
    """Velas H4 exportadas do MT5 (Símbolos > Barras). Antes de fev/2016 a corretora só tem velas diárias: ficam de fora."""
    df = pd.read_csv(arq, sep='\t')
    df.columns = [c.strip('<>').lower() for c in df.columns]
    df.index = pd.to_datetime(df.date + ' ' + df.time, format='%Y.%m.%d %H:%M:%S')
    d = df.index.to_series().diff().dt.total_seconds()
    k = int(np.argmax(((d == 4 * 3600).rolling(50).mean() > 0.7).values))   # 50 velas seguidas quase todas de 4 h
    return df.iloc[k - 50:][['open', 'high', 'low', 'close']]

def dados_completo(N=20, atrp=14):
    """Histórico 2011-2026 com os sinais pelas velas H4 da corretora (confere com o Testador: 450 de 496 entradas da 1.0 iguais)."""
    arq = ARQ.format(f'completo_{N}_{atrp}')
    if os.path.exists(arq): return pickle.load(open(arq, 'rb'))
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True)
    D = preparar(m, N, atrp, '4h', h4=h4_corretora())
    pickle.dump(D, open(arq, 'wb'))
    return D

def dados(N=20, atrp=14, tf='4h', desloc=0):
    """desloc: horas somadas à hora do servidor (teste de robustez do fuso: as velas H4 mudam de fronteira)."""
    from pesquisa_grade import carregar_hist, carregar_2026
    arq = ARQ.format(f'{N}_{atrp}_{tf}' + (f'_d{desloc}' if desloc else ''))
    if os.path.exists(arq): return pickle.load(open(arq, 'rb'))
    H = para_servidor(carregar_hist(range(2011, 2019)))
    Z = carregar_2026()   # já está em hora do servidor (export do MT5)
    if desloc:
        H.index = H.index + pd.Timedelta(hours=desloc); Z = Z.copy(); Z.index = Z.index + pd.Timedelta(hours=desloc)
    D = {'hist': preparar(H, N, atrp, tf), '2026': preparar(Z, N, atrp, tf)}
    pickle.dump(D, open(arq, 'wb'))
    return D
