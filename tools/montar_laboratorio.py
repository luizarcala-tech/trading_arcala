"""Dados do Laboratório e do teste de estresse da Mesa (v1.00, 22/12/2026). Só preços públicos do ouro.

Uso: python3 tools/montar_laboratorio.py [mesa_h4_1.csv.gz]
Grava:
  data/ouro_h4.json   velas H4 do XAUUSD em hora do servidor, de mai/2011 até a última vela fechada.
                      Até fev/2016 montadas do M5 (Dukascopy); depois, as velas H4 da corretora.
  data/estresse.json  os piores e os melhores dias do ouro e os dias de CPI, Payroll e FOMC de 2026, em %.
O argumento opcional (saída do consolidar.sh) acrescenta as velas H4 mais novas do XAUUSD.
"""
import gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from motor_bd11 import M5_COMPLETO, h4_corretora, ohlc

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def velas(extra=None):
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True)
    h = ohlc(m, '4h')
    c = h4_corretora()
    if extra:
        with gzip.open(extra, 'rt') as f:
            L = [l.rstrip('\n').split('\t') for l in f if l.startswith('XAUUSD\t')]
        n = pd.DataFrame([[float(x) for x in l[3:7]] for l in L], columns=['open', 'high', 'low', 'close'],
                         index=pd.to_datetime([l[1] + ' ' + l[2] for l in L], format='%Y.%m.%d %H:%M:%S'))
        c = pd.concat([c, n[n.index > c.index[-1]]])
    return pd.concat([h[h.index < c.index[0]], c])


def main():
    h = velas(sys.argv[1] if len(sys.argv) > 1 else None)
    h = h[~h.index.duplicated()].sort_index()
    t0 = pd.Timestamp('2011-01-01')
    u, h = h.iloc[-1], h[:-1]     # a última vela pode estar em formação: vai separada, em 'ab', e não entra nos testes
    ab = [int((u.name - t0).total_seconds() // 3600)] + [int(round(u[k] * 100)) for k in ('open', 'high', 'low', 'close')]
    cent = lambda s: (s * 100).round().astype(int).tolist()
    json.dump(dict(v='1.00', ativo='XAUUSD', t0='2011-01-01T00:00:00', t=((h.index - t0).total_seconds() // 3600).astype(int).tolist(),
                   o=cent(h.open), h=cent(h.high), l=cent(h.low), c=cent(h.close), ab=ab),
              open(os.path.join(RAIZ, 'data', 'ouro_h4.json'), 'w'), separators=(',', ':'))
    d = ohlc(h, '1D')
    d = d[d.index.dayofweek < 5]
    pc = d.close.shift(1)
    x = pd.DataFrame(dict(f=(d.close / pc - 1) * 100, lo=(d.low / pc - 1) * 100, hi=(d.high / pc - 1) * 100)).dropna()
    lin = lambda q, tipo=None: [dict(d=str(i.date()), f=round(r.f, 2), lo=round(r.lo, 2), hi=round(r.hi, 2), **({'t': tipo[i]} if tipo else {})) for i, r in q.iterrows()]
    off = dict(re.findall(r"\['(2026-\d\d-\d\d)T[\d:]+','(\w+)'\]", open(os.path.join(RAIZ, 'index.html'), encoding='utf-8').read()))
    ev = x[[str(i.date()) in off for i in x.index]]
    json.dump(dict(v='1.00', de=str(x.index[0].date()), ate=str(x.index[-1].date()), n=len(x),
                   piores=lin(x.nsmallest(8, 'f')), melhores=lin(x.nlargest(8, 'f')),
                   noticias=lin(ev, {i: off[str(i.date())] for i in ev.index}),
                   normal=round(x.f.abs().median(), 2), normal_12m=round(x.f[-250:].abs().median(), 2), p99=round(x.f.abs().quantile(.99), 2)),
              open(os.path.join(RAIZ, 'data', 'estresse.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    print(len(h), 'velas H4 de', h.index[0], 'a', h.index[-1])


if __name__ == '__main__':
    main()
