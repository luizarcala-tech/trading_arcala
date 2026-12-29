"""Resumo por período e por ano dos relatórios .htm do Testador, pela coluna Saldo (já com swap). Uso: canal_testador.py nome=arquivo.htm ..."""
import re, html, sys, json
import pandas as pd
def linhas(f):
    b = open(f, 'rb').read(); s = b.decode('utf-16') if b[:2] in (b'\xff\xfe', b'\xfe\xff') else b.decode('utf-8', 'ignore')
    return [[html.unescape(re.sub('<[^>]+>', '', c)).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)] for r in re.findall(r'<tr[^>]*>(.*?)</tr>', s, re.S)]
num = lambda x: float(x.replace('\xa0', '').replace(' ', '') or 0)
def ler(f):
    L = linhas(f); k = L.index(['Transações']); d = pd.DataFrame([x for x in L[k + 2:] if len(x) == 13 and x[0]], columns=L[k + 1])
    d['t'] = pd.to_datetime(d['Horário'], format='%Y.%m.%d %H:%M:%S')
    for c in ('Comissão', 'Swap', 'Lucro', 'Saldo'): d[c] = d[c].map(num)
    canal = [c for r in L for c in r if c.startswith('InpCanal=')]; return d, canal
def med(d, a, b):
    a, b = pd.Timestamp(a), pd.Timestamp(b); ant = d[d.t < a].Saldo; s0 = ant.iloc[-1] if len(ant) else 50000.
    x = d[(d.t >= a) & (d.t < b) & (d['Direção'] != '')]; s = pd.concat([pd.Series([s0]), x.Saldo]); r = s.iloc[-1] / s0
    v = (x.Lucro + x.Swap + x['Comissão'])[x['Direção'] == 'out']; an = (min(b, pd.Timestamp('2026-12-15')) - a).days / 365.25
    return dict(n=len(v), ret=(r - 1) * 100, cagr=(r ** (1 / an) - 1) * 100, dd=float((1 - s / s.cummax()).max() * 100), pf=float(v[v > 0].sum() / -v[v < 0].sum()))
if __name__ == '__main__':
    A = {}; o = {}
    for z in sys.argv[1:]:
        n, f = z.split('=', 1); d, c = ler(f); o[n] = {}
        print(n, c, 'lucro', round(d.Saldo.iloc[-1] - 50000, 2), 'swap', round(d.Swap.sum(), 2), 'comissão', round(d['Comissão'].sum(), 2))
        for a, b in (('2017', '2027'), ('2017', '2022'), ('2022', '2027')): o[n][a + '-' + b] = m = med(d, a, b); print('  ', a, b, {k: round(v, 2) for k, v in m.items()})
        A[n] = {y: med(d, str(y), str(y + 1))['ret'] for y in range(2017, 2027)}
    print(pd.DataFrame(A).round(1).to_string()); o['ano'] = A; json.dump(o, open('testador.json', 'w'), indent=1)
