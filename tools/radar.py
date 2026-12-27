"""Radar da Mesa (v1.02, 27/12/2026): tendência, correlações e dias anormais, a partir de velas D1.

Uso:
  python3 tools/radar.py ENTRADA [ENTRADA ...] [--saida data/radar.json]
ENTRADA: pasta com CSV do MT5 (<ATIVO>_D1_<ANO>.csv ou export Símbolos > Barras) ou os arquivos
mesa_d1_*.csv.gz do exportador/mac/consolidar.sh. Se um ativo vier em mais de uma entrada, vale a última.

O que calcula, só com velas D1 FECHADAS (a do dia corrente do servidor fica de fora):
- força da tendência = (fechamento - EMA200) / ATR14, a mesma régua da mão do Blue Dragon, mas em D1;
- rompimento do canal de 20 dias, variação de 20 e 60 dias;
- correlação dos retornos diários em 60 e 250 dias e os pares em que as duas janelas divergem mais do que o
  acaso explica: diferença das transformadas de Fisher acima de 2,6 erros-padrão E de 0,30 em módulo;
- dia anormal: movimento do dia, volatilidade, spread e gap comparados com o próprio histórico do ativo.
Ficam fora do ranking e dos alertas (velho=1, com o motivo em `mot`), porque a régua em ATR não vale para eles:
- parado: sem vela nova há mais de 4 dias em relação ao seu grupo. O iMac atualiza todo dia só os principais
  (arquivo mesa_d1_principais); os demais são comparados com a data mais comum entre eles (`base2`);
- travado: quase sem variação (ação em processo de compra, por exemplo), o ATR perto de zero infla a força;
- salto: abriu 45% abaixo ou 80% acima do fechamento anterior no último ano, ou mais de 5 vezes em
  qualquer ponto das 800 velas (em geral desdobramento ou mudança de unidade sem ajuste).
A versão "-24" de uma ação (negociada 24 h) é descartada quando a ação normal também veio.
Só preços públicos entram no radar.json (o repositório é público). Nada aqui prevê preço.
"""
import argparse, collections, csv, glob, gzip, json, math, os, re, time
from datetime import datetime, timedelta, timezone
import numpy as np

CLASSES = [
    ('Metais', r'^(XAU|XAG|XPT|XPD)(USD|EUR)$|^(Copper|Aluminium|Nickel|Zinc|Lead)$'),
    ('Energia', r'^(SpotCrude|SpotBrent|NatGas|Gasoline)$'),
    ('Dólar', r'^(USDX|DXY)$'),
    ('Índices', r'^(US500|NAS100|US30|US2000|GER40|UK100|JPN225|HK50|AUS200|EUSTX50|FRA40|CN50|SPA35|CA60|VIX)$'),
    ('Agrícolas', r'^(Cocoa|Coffee|Cotton|Sugar|Soybeans|Wheat|Corn|Cattle)$'),
    ('Juros', r'^(USTN\w+|US_Tbond|EUBund|EUBobl|UKGILT)-F$'),
    ('Cripto', r'^(BTC|ETH|LTC|SOL|XRP|BNB|ADA|DOGE|LINK|AVAX|XLM|DOT|BCH|AAV|ATM|FLO|JUP)(USD|EUR|GBP)$'),
    ('ETFs', r'^(SPY|TLT|GDX|GDXJ|SLV|GLD|EEM|IWM)\.US$'),
    ('Moedas', r'^[A-Z]{6}$'),
    ('Ações', r'\.[A-Z]{2}(-24)?$'),
]
# matriz de correlação da Mesa, nesta ordem; entram os que existirem
MATRIZ = ['XAUUSD', 'XAGUSD', 'Copper', 'SpotCrude', 'DXY', 'USDX', 'EURUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'USDCNH',
          'US500', 'NAS100', 'GER40', 'VIX', 'USTN10YR-F', 'BTCUSD']
DXYW = [('EURUSD', -.576), ('USDJPY', .136), ('GBPUSD', -.119), ('USDCAD', .091), ('USDSEK', .042), ('USDCHF', .036)]


def classe(s):
    return next((n for n, r in CLASSES if re.search(r, s)), 'Outros')


def abrir(p):
    b = (gzip.open(p, 'rb') if p.endswith('.gz') else open(p, 'rb')).read()
    return b.decode('utf-16') if b[:2] in (b'\xff\xfe', b'\xfe\xff') else b.decode('utf-8-sig', errors='replace')


def ler(entradas):
    """{ativo: {data: (o, h, l, c, spread)}}"""
    A = {}
    for e in entradas:
        novo = {}
        for p in (sorted(glob.glob(os.path.join(e, '**', '*D1*.csv*'), recursive=True)) if os.path.isdir(e) else [e]):
            linhas = abrir(p).splitlines()
            if not linhas:
                continue
            if '<CLOSE>' in linhas[0]:
                hd = [x.strip('<> ').upper() for x in linhas[0].split('\t')]
                ix = [hd.index(k) for k in ('DATE', 'OPEN', 'HIGH', 'LOW', 'CLOSE', 'SPREAD')]
                s = re.sub(r'_D1.*$|_Daily.*$', '', os.path.basename(p).split('.csv')[0])
                it = ((s, [c[i] for i in ix]) for c in (l.split('\t') for l in linhas[1:]) if len(c) > max(ix))
            else:   # consolidado: ativo data hora o h l c spread
                it = ((c[0], [c[1]] + c[3:8]) for c in (l.split('\t') for l in linhas) if len(c) >= 8)
            for s, v in it:
                try:
                    n = [float(x) for x in v[1:]]
                except ValueError:
                    continue
                if min(n[:4]) > 0 and n[1] >= n[2]:
                    novo.setdefault(s, {})[v[0].replace('.', '-')] = tuple(n)
        A.update(novo)
    return A


def derivar(A):
    if 'USDSEK' not in A and 'EURSEK' in A and 'EURUSD' in A:
        A['USDSEK'] = {d: (0, 0, 0, A['EURSEK'][d][3] / A['EURUSD'][d][3], 0) for d in A['EURSEK'] if d in A['EURUSD']}
        A['USDSEK']['_so_conta'] = True
    if 'USDX' not in A and all(s in A for s, _ in DXYW):
        dias = set.intersection(*[{d for d in A[s] if d[0] != '_'} for s, _ in DXYW])
        # só fechamento: máxima e mínima do índice não saem das dos pares
        A['DXY'] = {d: (0, 0, 0, 50.14348112 * math.prod(A[s][d][3] ** w for s, w in DXYW), 0) for d in dias}


def serie(B, hoje):
    ds = sorted(d for d in B if d[0] != '_' and d < hoje )
    X = np.array([B[d] for d in ds], float).reshape(-1, 5)
    return ds, X


def ema(c, n):
    k, e = 2 / (n + 1), c[0]
    for v in c[1:]:
        e += k * (v - e)
    return e


def analisar(s, ds, X):
    X = X[-800:]                 # basta para a EMA200 e evita velas antigas sem variação
    c = X[:, 3]
    so_fech = X[-1, 1] == 0
    pc = np.r_[c[0], c[:-1]]
    h, l, o = (c, c, c) if so_fech else (X[:, 1], X[:, 2], X[:, 0])
    tr = np.maximum(h, pc) - np.minimum(l, pc)
    atr = np.convolve(tr, np.ones(14) / 14, 'valid')          # atr[-1] = última vela
    a, a1 = atr[-1], atr[-2]
    if not a > 0 or not a1 > 0:
        return None
    r = dict(s=s, cl=classe(s), d=ds[-1], c=float('%.7g' % c[-1]), n=len(c),
             # sem máxima e mínima o ATR sai pequeno demais: a força não seria comparável
             f=round((c[-1] - ema(c, 200)) / a, 2) if len(c) >= 220 and not so_fech else None,
             v1=round((c[-1] / c[-2] - 1) * 100, 2), v20=round((c[-1] / c[-21] - 1) * 100, 1),
             v60=round((c[-1] / c[-61] - 1) * 100, 1),
             can=1 if c[-1] > h[-21:-1].max() else -1 if c[-1] < l[-21:-1].min() else 0,
             atr=round(a / c[-1] * 100, 2), vol=round(a / np.median(atr[-250:]), 2),
             sp=[float('%.5g' % x) for x in c[-60:]])
    # anormal: cada medida contra o próprio passado (sem contar o dia medido)
    an = []
    mov = (c - pc)[14:] / atr[:-1]                              # movimento do dia pelo ATR da véspera
    pas = np.abs(mov[-251:-1])
    if len(pas) >= 100:
        m = abs(mov[-1])
        if m > np.quantile(pas, .99):
            an.append(dict(t='movimento', v=round(float(mov[-1]), 1), x='andou %.1f vezes o ATR no dia' % m))
    pct = atr / c[-len(atr):]                                   # ATR em % do preço, para comparar preços diferentes
    if len(atr) >= 120 and pct[-1] > np.quantile(pct[-251:-1], .98):
        vz = pct[-1] / np.median(pct[-251:-1])
        an.append(dict(t='volatilidade', v=round(vz, 2), x='volatilidade %.1f vezes a normal do último ano' % vz))
    if not so_fech:
        sp = X[:, 4]
        base = np.median(sp[-61:-1])
        if base > 0 and sp[-1] > 3 * base and sp[-1] > np.quantile(sp[-251:-1], .98):
            an.append(dict(t='spread', v=round(sp[-1] / base, 1), x='spread %.1f vezes o normal' % (sp[-1] / base)))
        gap = np.abs(o - pc)[1:]
        if len(gap) >= 100 and gap[-1] > np.quantile(gap[-251:-1], .99) and gap[-1] > .5 * a1:
            an.append(dict(t='gap', v=round(gap[-1] / a1, 1), x='abriu com gap de %.1f ATR' % (gap[-1] / a1)))
    if an:
        r['an'] = an
    if not so_fech:
        g = o / pc
        # salto antigo ainda pesa na EMA200: o efeito cai pela metade a cada ~70 velas
        if g[-250:].min() < .55 or g[-250:].max() > 1.8 or g.min() < .2 or g.max() > 5:
            r['mot'] = 'salto'
        elif r['vol'] < .3 and r['atr'] < .5:
            r['mot'] = 'travado'
    return r


def correl(S, nomes, fim, n):
    """correlação par a par, em dias em que os dois fecharam (retorno entre fechamentos comuns)"""
    k = len(nomes)
    M = [[None] * k for _ in range(k)]
    N = [[0] * k for _ in range(k)]
    for i in range(k):
        M[i][i] = 1.0
        for j in range(i):
            a, b = S[nomes[i]], S[nomes[j]]
            ds = sorted(d for d in a.keys() & b.keys() if d <= fim)[-(n + 1):]
            if len(ds) < n * .9:
                continue
            x = np.diff(np.log([a[d] for d in ds])); y = np.diff(np.log([b[d] for d in ds]))
            M[i][j] = M[j][i] = round(float(np.corrcoef(x, y)[0, 1]), 2)
            N[i][j] = N[j][i] = len(x)
    return M, N


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('entradas', nargs='+')
    ap.add_argument('--saida', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'radar.json'))
    ap.add_argument('--hoje', help='data do servidor (AAAA-MM-DD); as velas desse dia em diante ficam de fora')
    a = ap.parse_args()
    hoje = a.hoje or (datetime.now(timezone.utc) + timedelta(hours=2)).strftime('%Y-%m-%d')
    A = ler(a.entradas)
    derivar(A)
    for s in [s for s in A if s.endswith('-24') and s[:-3] in A]:
        del A[s]
    ativos, S, curtos = [], {}, []
    for s, B in A.items():
        ds, X = serie(B, hoje)
        if B.get('_so_conta'):
            continue
        if len(ds) < 100:
            curtos.append(s)
            continue
        S[s] = dict(zip(ds, X[:, 3]))
        r = analisar(s, ds, X)
        if r:
            ativos.append(r)
    if not ativos:
        raise SystemExit('nenhum ativo com histórico suficiente; radar.json não foi alterado')
    base = max(r['d'] for r in ativos)
    menos4 = lambda d: (datetime.fromisoformat(d) - timedelta(days=4)).strftime('%Y-%m-%d')
    pr = set(ler([e for e in a.entradas if 'principais' in os.path.basename(e)]))
    outros = [r['d'] for r in ativos if r['s'] not in pr]
    base2 = collections.Counter(outros).most_common(1)[0][0] if pr and outros else base
    for r in ativos:
        if r['d'] < menos4(base):   # alerta de dia anormal só com vela recente
            r.pop('an', None)
        if r['d'] < menos4(base if r['s'] in pr else base2):
            r['mot'] = 'parado'
        if 'mot' in r:        # fica marcado e não entra no ranking nem em alerta de dia anormal
            r['velho'] = 1
            r.pop('an', None)
    ativos.sort(key=lambda r: -abs(r['f'] or 0))
    nomes = [s for s in MATRIZ if s in S]
    fim = min(max(S[s]) for s in nomes) if nomes else base
    c60, n60 = correl(S, nomes, '9999', 60)
    c250, n250 = correl(S, nomes, '9999', 250)
    mud = []
    for i in range(len(nomes)):
        for j in range(i):
            x, y = c60[i][j], c250[i][j]
            if x is None or y is None or {nomes[i], nomes[j]} == {'DXY', 'EURUSD'}:
                continue
            z = (math.atanh(max(-.99, min(.99, x))) - math.atanh(max(-.99, min(.99, y)))) / math.sqrt(1 / (n60[i][j] - 3) - 1 / (n250[i][j] - 3))
            if abs(z) > 2.6 and abs(x - y) >= .3 and max(abs(x), abs(y)) >= .25:
                mud.append(dict(a=nomes[j], b=nomes[i], r60=x, r250=y, z=round(z, 1)))
    mud.sort(key=lambda m: -abs(m['z']))
    out = dict(v='1.02', at=int(time.time() * 1000), base=base, base2=base2, n2=len(outros) if pr else 0, ativos=ativos, curtos=sorted(curtos),
               corr=dict(nomes=nomes, r60=c60, r250=c250, pares=len(nomes) * (len(nomes) - 1) // 2, mudou=mud))
    json.dump(out, open(a.saida, 'w'), separators=(',', ':'), ensure_ascii=False)
    print('%d ativos até %s (%d fora do ranking), %d com pouco histórico; %d pares mudaram; %d em dia anormal' % (
        len(ativos), base, sum('velho' in r for r in ativos), len(curtos), len(mud), sum('an' in r for r in ativos)))


if __name__ == '__main__':
    main()
