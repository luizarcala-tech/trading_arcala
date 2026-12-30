"""Blue Dragon 1.14 (preset Demo) com conta pequena: lote mínimo 0,01, arredondado para BAIXO, e sinal PULADO quando
o lote calculado fica abaixo do mínimo (AjustarLote e TentarEntrar do BlueDragon.mq5). 30/12/2026, pedido do dono (US$ 6 mil).
Quem pula fica livre para entrar no próximo sinal, por isso o caminho muda e é preciso simular de novo.
Motor: mesmas regras do motor_bd11.sim (pior caso na vela M5, swap do Testador), com saldo em dinheiro e comissão US$7/lote.
Uso: python3 tools/conta_pequena_bd.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb
import motor_bd11 as M, robustez_bd as Z

@nb.njit(cache=True)
def sim(O, H, L, nova, sig, atr, hc, fo, dia, wd, mult, ini, fim, dep, m1, m2, m3, vmin, passo, sw_c, sw_v, arredonda):
    MX = 2; out = np.zeros((20000, 10)); m = 0; pul = np.zeros((20000, 4)); np_ = 0; B = dep
    s_ = np.zeros(MX, np.int64); e = np.zeros(MX); sl = np.zeros(MX); tp = np.zeros(MX); d = np.zeros(MX); v = np.zeros(MX)
    sw = np.zeros(MX); be = np.zeros(MX, np.bool_); ib = np.zeros(MX, np.int64); b0 = np.zeros(MX); cam = np.zeros(MX)
    for i in range(ini, fim):
        spr = .25 * O[i] / 4000.
        if i > ini and dia[i] != dia[i-1]:
            for j in range(MX):
                if s_[j] != 0: sw[j] += (sw_c if s_[j] == 1 else sw_v) * mult[wd[i]] * v[j]
        if nova[i]:
            for j in range(MX):
                if s_[j] == 0: continue
                mv = (hc[i] - e[j]) * s_[j] / d[j]
                if mv >= 1 and not be[j]: sl[j] = e[j] + s_[j] * .30; be[j] = True
                if mv >= 1.25 and be[j]:
                    n = e[j] + s_[j] * .5 * d[j]
                    if (n - sl[j]) * s_[j] > 0: sl[j] = n
            if sig[i] != 0 and atr[i] > 0:
                s = sig[i]; nab = 0; ok = True
                for j in range(MX):
                    if s_[j] != 0:
                        nab += 1
                        if not be[j] or s_[j] != s: ok = False
                if ok and nab < 2:
                    x = fo[i] * s; mao = m1 if x < 2 else (m2 if x < 5 else m3)
                    r = mao / 100 * (.5 if nab > 0 else 1.); dist = 2 * atr[i]
                    lote = np.floor(B * r / (dist * 100) / passo + 1e-9) * passo
                    if lote > 5: lote = 5.
                    if lote < vmin - 1e-12 and arredonda: lote = vmin
                    if lote < vmin - 1e-12:
                        pul[np_, 0] = i; pul[np_, 1] = r; pul[np_, 2] = dist; pul[np_, 3] = nab; np_ += 1
                    else:
                        for j in range(MX):
                            if s_[j] == 0:
                                s_[j] = s; e[j] = O[i] + spr if s == 1 else O[i]; d[j] = dist; sl[j] = e[j] - s * dist; tp[j] = e[j] + s * 3 * dist
                                v[j] = lote; sw[j] = 0; be[j] = False; ib[j] = i; b0[j] = B; cam[j] = nab + 1; break
        for j in range(MX):
            if s_[j] == 0: continue
            s = s_[j]; a = 0. if s == 1 else spr; o_ = O[i] + a; h_ = H[i] + a; l_ = L[i] + a; sai = 0.
            if (o_ - sl[j]) * s <= 0: sai = o_
            elif (s == 1 and l_ <= sl[j]) or (s == -1 and h_ >= sl[j]): sai = sl[j]
            elif (s == 1 and h_ >= tp[j]) or (s == -1 and l_ <= tp[j]): sai = tp[j]
            if sai > 0:
                p = (sai - e[j]) * s * v[j] * 100 + sw[j] - 7 * v[j]; B += p
                out[m, 0] = ib[j]; out[m, 1] = i; out[m, 2] = s; out[m, 3] = p; out[m, 4] = d[j] * v[j] * 100 / b0[j]
                out[m, 5] = v[j]; out[m, 6] = d[j]; out[m, 7] = B; out[m, 8] = cam[j]; out[m, 9] = sw[j]; m += 1; s_[j] = 0
    return out[:m], pul[:np_]

def rodar(D, a, b, dep, base=.75, mao=(.5, 1., 2.), arredonda=False):
    ps = D['pos']; ok = ps >= 0
    if 'ind' not in D: D['ind'] = Z.ind(D['h'], 20, 14, 200)
    s0, A, hc, fo = D['ind']; g = lambda z: np.where(ok, z[np.maximum(ps, 0)], 0)
    i, f = D['idx'].searchsorted(pd.Timestamp(a)), D['idx'].searchsorted(pd.Timestamp(b))
    o, p = sim(D['O'], D['H'], D['L'], D['nova'], g(s0).astype(np.int64), g(A).astype(float), g(hc).astype(float), g(fo).astype(float), D['dia'], D['wd'],
               M.MULT, i, f, float(dep), *[base * x for x in mao], .01, .01, M.SW_COMPRA, M.SW_VENDA, arredonda)
    o = pd.DataFrame(o, columns='ib is lado lucro risco lote dist saldo cam swap'.split())
    o['t_in'] = D['idx'][o.ib.astype(int)]; o['t_out'] = D['idx'][o['is'].astype(int)]
    p = pd.DataFrame(p, columns='i risco dist cam'.split()); p['t'] = D['idx'][p.i.astype(int)]
    return o, p

def med(o, p, a, b, dep):
    s = np.r_[dep, o.saldo.values]; pk = np.maximum.accumulate(s); an = Z.anos(a, b)
    r = o.risco * 100; g = o.lucro[o.lucro > 0].sum(); l = -o.lucro[o.lucro < 0].sum()
    return dict(ops=len(o), pulos=len(p), lucro=round(s[-1] - dep), ret=(s[-1] / dep - 1) * 100, cagr=((s[-1] / dep) ** (1 / an) - 1) * 100, dd=(1 - s / pk).max() * 100,
                pf=g / l if l else 9.9, rmed=r.mean(), rmax=r.max(), ac1=int((r > 1).sum()), ac2=int((r > 2).sum()), min_lote=(o.lote < .0101).mean() * 100)

if __name__ == '__main__':
    D = Z.carregar(); b = '2026-12-15'; pd.set_option('display.width', 250)
    for a in ('2017-01-01', '2022-01-01', '2025-01-01', '2026-01-01'):
        L = {}
        for n, k in {'50 mil': dict(dep=50000), '30 mil': dict(dep=30000), '20 mil': dict(dep=20000), '12 mil': dict(dep=12000), '6 mil': dict(dep=6000), '6 mil arredondando p/ cima': dict(dep=6000, arredonda=True),
                     '6 mil risco 1%': dict(dep=6000, base=1.), '6 mil risco 1,5%': dict(dep=6000, base=1.5), '6 mil risco fixo 1,5%': dict(dep=6000, base=1.5, mao=(1, 1, 1))}.items():
            L[n] = med(*rodar(D, a, b, **k), a, b, k['dep'])
        print('\n', a); print(pd.DataFrame(L).T.round(2).to_string())
