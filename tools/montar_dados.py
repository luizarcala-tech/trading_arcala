"""Monta data/mercado.json a partir dos arquivos que o MT5 exporta em Símbolos → Barras.

Uso: python tools/montar_dados.py PASTA_COM_OS_CSV [--principal XAUUSD]

Mesmas regras da Mesa: guias que cobrem menos de 60% dos horários do ativo
principal ficam de fora; o DXY é calculado pela fórmula da ICE quando há
EURUSD, USDJPY, GBPUSD, USDCAD e USDCHF; o spread real vira o perfil de custo
por hora. Só preços públicos de mercado entram aqui, nunca ordens da conta.
"""
import argparse, glob, json, os, re, statistics, time
from datetime import datetime

def ler(path):
    b = open(path, 'rb').read()
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return b.decode('utf-16')
    return b.decode('utf-8-sig', errors='replace')

def norm(s):
    return re.sub(r'[^A-Z]', '', s.upper())[:6]

def barras(path):
    t = ler(path).strip().splitlines()
    if not t or '<CLOSE>' not in t[0].upper():
        return None
    hd = [h.strip().strip('<>').upper() for h in t[0].split('\t')]
    ix = {k: hd.index(k) for k in hd}
    nome = os.path.basename(path)
    nome = re.sub(r'^[0-9a-f]{8}-', '', nome)  # prefixo de upload
    partes = os.path.splitext(nome)[0].split('_')
    sym = partes[0]
    tf = next((p.upper() for p in partes if re.fullmatch(r'(M\d+|H\d+|D1)', p, re.I)), '')
    bars, dg = {}, 0
    for l in t[1:]:
        c = l.split('\t')
        if len(c) <= ix['CLOSE']:
            continue
        k = c[ix['DATE']].replace('.', '-') + 'T' + (c[ix['TIME']] if 'TIME' in ix else '00:00:00')
        if len(bars) < 200 and '.' in c[ix['CLOSE']]:
            dg = max(dg, len(c[ix['CLOSE']].split('.')[1]))
        f = lambda n: float(c[ix[n]]) if n in ix else None
        bars[k] = dict(o=f('OPEN'), h=f('HIGH'), l=f('LOW'), c=f('CLOSE'), s=f('SPREAD'))
    return dict(sym=sym, tf=tf, bars=bars, dg=dg)

def dxy(lst):
    g = {norm(x['sym']): x for x in lst}
    need = ['EURUSD', 'USDJPY', 'GBPUSD', 'USDCAD', 'USDCHF']
    if any(n not in g for n in need) or 'DXY' in g or 'USDX' in g:
        return None
    w = [('EURUSD', -.576), ('USDJPY', .136), ('GBPUSD', -.119), ('USDCAD', .091), ('USDCHF', .036)]
    if 'USDSEK' in g:
        w.append(('USDSEK', .042))
    out = {}
    for k in g['EURUSD']['bars']:
        v = 50.14348112
        for s, e in w:
            b = g[s]['bars'].get(k)
            if not b:
                break
            v *= b['c'] ** e
        else:
            out[k] = dict(o=v, h=v, l=v, c=v, s=None)
    syn = 'DXY calculado (fórmula ICE)' if 'USDSEK' in g else 'DXY calculado sem a coroa sueca (aproximado)'
    return dict(sym='DXY' if 'USDSEK' in g else 'DXY~', tf=g['EURUSD']['tf'], bars=out, dg=3, syn=syn)

def perfil(m):
    por = [[] for _ in range(24)]
    tudo = []
    p = 10 ** -(m['dg'] or 2)
    for k, b in m['bars'].items():
        if b['s'] is None or not b['c']:
            continue
        v = b['s'] * p / b['c'] * 1e4
        por[int(k[11:13])].append(v)
        tudo.append(v)
    if not tudo or statistics.median(tudo) <= 0:
        return None, None
    M = statistics.median(tudo)
    mult = [min(5, max(.3, statistics.median(a) / M)) if a else 1 for a in por]
    return M, [round(x, 3) for x in mult]

DXYW = [('EURUSD', -.576), ('USDJPY', .136), ('GBPUSD', -.119), ('USDCAD', .091), ('USDCHF', .036), ('USDSEK', .042)]

def atualizar(delta_path, saida):
    """Acrescenta ao data/mercado.json as barras novas do arquivo do RoboMesa."""
    j = json.load(open(saida))
    linhas = j['csv'].split('\n')
    cols = linhas[0].split(',')
    ultimo = linhas[-1].split(',')[0]
    t = ler(delta_path).strip().splitlines()
    hd = t[0].split('\t')
    ix = {h: i for i, h in enumerate(hd)}
    main = cols[1]
    novas = 0
    for l in t[1:]:
        c = l.split('\t')
        k = c[0].replace('.', '-').replace(' ', 'T')
        if k <= ultimo:
            continue
        v = lambda n: float(c[ix[n]]) if n in ix and ix[n] < len(c) and c[ix[n]].strip() else None
        row = {main: v(main + '_C')}
        for col in cols[2:]:
            if col.startswith('DXY'):
                ws = [w for w in DXYW if col == 'DXY' or w[0] != 'USDSEK']
                x = 50.14348112
                for s, e in ws:
                    q = next((v(h) for h in hd if norm(h) == s), None)
                    if q is None:
                        x = None
                        break
                    x *= q ** e
                row[col] = x
            else:
                row[col] = next((v(h) for h in hd if norm(h) == norm(col) and not h.endswith(('_O', '_H', '_L', '_C', '_S'))), None)
        o, h_, lo = v(main + '_O'), v(main + '_H'), v(main + '_L')
        if any(row[x] is None for x in cols[1:]) or None in (o, h_, lo):
            continue
        linhas.append(k + ',' + ','.join(repr(row[x]) for x in cols[1:]))
        for key, val in (('O', o), ('H', h_), ('L', lo), ('C', row[main])):
            j['ohlc'][key].append(val)
        ultimo = k
        novas += 1
    j['csv'] = '\n'.join(linhas)
    if novas:
        j['at'] = int(time.time() * 1000)
    json.dump(j, open(saida, 'w'), separators=(',', ':'))
    print(f"{novas} barras novas; última {ultimo}")
    return novas

def delta_consolidado(gz):
    """Converte o mesa_m5.csv.gz do consolidar.sh no formato do RoboMesa, para usar o mesmo atualizar()."""
    import gzip, tempfile
    G = {}
    with gzip.open(gz, 'rt') as f:
        for l in f:
            c = l.rstrip('\n').split('\t')
            G.setdefault(c[0], {})[c[1] + ' ' + c[2]] = c[3:8]
    main_ = next(s for s in G if norm(s) == 'XAUUSD')
    guias = [s for s in G if s != main_]
    ts = sorted(G[main_])           # o ExportadorMesa só grava velas fechadas
    p = tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False)
    p.write('\t'.join(['time'] + [main_ + k for k in ('_O', '_H', '_L', '_C', '_S')] + guias) + '\n')
    for t in ts:
        p.write('\t'.join([t] + G[main_][t] + [G[g][t][3] if t in G[g] else '' for g in guias]) + '\n')
    p.close()
    return p.name

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pasta')
    ap.add_argument('--principal', default='XAUUSD')
    ap.add_argument('--saida', default=os.path.join(os.path.dirname(__file__), '..', 'data', 'mercado.json'))
    ap.add_argument('--atualizar', action='store_true', help='pasta = mesa_ultimos_dias.csv do RoboMesa ou mesa_m5.csv.gz do consolidar.sh')
    a = ap.parse_args()
    if a.atualizar:
        atualizar(delta_consolidado(a.pasta) if a.pasta.endswith('.gz') else a.pasta, a.saida)
        return
    lst = [b for b in (barras(f) for f in sorted(glob.glob(os.path.join(a.pasta, '*')))) if b]
    d = dxy(lst)
    if d and d['bars']:
        lst.append(d)
    main_ = next(x for x in lst if norm(x['sym']) == norm(a.principal))
    mk = list(main_['bars'])
    fora, guias = [], []
    for g in lst:
        if g is main_:
            continue
        cov = sum(1 for k in mk if k in g['bars']) / len(mk)
        (guias if cov >= .6 else fora).append(g if cov >= .6 else f"{g['sym']} ({round(cov*100)}%)")
    keys = sorted(k for k in mk if all(k in g['bars'] for g in guias))
    cols = [main_] + guias
    linhas = ['time,' + ','.join(x['sym'] for x in cols)]
    linhas += [k + ',' + ','.join(repr(round(x['bars'][k]['c'], x['dg'] or 5)) for x in cols) for k in keys]
    base, mult = perfil(main_)
    r = lambda arr: [round(v, main_['dg'] or 5) for v in arr]
    out = dict(csv='\n'.join(linhas),
               ohlc=dict(O=r(main_['bars'][k]['o'] for k in keys), H=r(main_['bars'][k]['h'] for k in keys),
                         L=r(main_['bars'][k]['l'] for k in keys), C=r(main_['bars'][k]['c'] for k in keys)),
               sprH=mult, cal=None, tf=main_['tf'], cost=max(2, round((base or 0) * 2) / 2),
               syn=d['syn'] if d and any(g is d for g in guias) else '', at=int(time.time() * 1000),
               fonte='MT5 (exportação nativa)', fora=fora)
    os.makedirs(os.path.dirname(a.saida), exist_ok=True)
    json.dump(out, open(a.saida, 'w'), separators=(',', ':'))
    print(f"{len(keys)} barras, principal {main_['sym']}, guias {[g['sym'] for g in guias]}, fora {fora}, "
          f"{keys[0]} a {keys[-1]}, {os.path.getsize(a.saida)/1e6:.1f} MB")

if __name__ == '__main__':
    main()
