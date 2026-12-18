"""Lê um Excel de resultados com operações de vários robôs e separa por robô.

Aceita:
  1. Relatório do histórico da conta do MT5 (Histórico → Relatório → Excel), com as tabelas
     Posições/Ordens/Transações (ou Positions/Orders/Deals). O robô sai do comentário da ordem
     de entrada (cada robô da Mesa grava o próprio nome no comentário) ou da coluna Mágico.
  2. Relatório do Testador do MT5 (Ordens + Transações).
  3. Uma planilha sua, uma operação por linha, com uma coluna que diz o robô
     (Robô, Robo, Expert, Estratégia, Comentário, Mágico ou Magic) e o resultado (Lucro/Profit/Resultado).

O nome do robô é ligado ao cadastro data/robos.json (id, nome, prefixo do CSV ou número mágico).
Nomes que não estão no cadastro aparecem como estão, para você cadastrar.

Uso:
  python3 tools/resultados.py ARQUIVO.xlsx [--saida PASTA] [--json resumo.json]

Grava em PASTA um CSV de operações por robô (operacoes_<robo>.csv) e um resumo em Markdown.
Esses arquivos têm resultados da conta: ficam em /mnt/project-files/robos/analista/, nunca no git.
"""
import argparse, json, math, os, re, statistics, unicodedata
from datetime import datetime
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)


def num(v):
    if v is None or (isinstance(v, float) and v != v):
        return float('nan')
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace('\xa0', ' ').strip()
    m = re.match(r'(-?[\d ]+(?:[.,]\d+)?)', s)
    if not m:
        return float('nan')
    t = m.group(1).replace(' ', '')
    if ',' in t and '.' not in t:
        t = t.replace(',', '.')
    return float(t)


def data(v):
    if isinstance(v, (pd.Timestamp, datetime)):
        return pd.Timestamp(v).to_pydatetime()
    s = str(v).strip().replace('.', '-').replace('/', '-')
    for f in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d', '%d-%m-%Y %H:%M:%S', '%d-%m-%Y %H:%M', '%d-%m-%Y'):
        try:
            return datetime.strptime(s[:19], f)
        except ValueError:
            pass
    return None


class Cadastro:
    def __init__(self, path=os.path.join(RAIZ, 'data', 'robos.json')):
        self.robos = json.load(open(path))['robos'] if os.path.exists(path) else []

    def achar(self, texto, magic=None):
        if magic is not None and magic == magic:
            for r in self.robos:
                if r.get('magic') and int(r['magic']) == int(magic):
                    return r['id']
        t = norm(texto)
        if not t:
            return None
        melhor, tam = None, 0   # a chave mais longa vence (RedDragonPT antes de RedDragon)
        for r in self.robos:
            for k in (r['id'], r['nome'], r.get('csv', '')):
                k = norm(k)
                if k and t.startswith(k) and len(k) > tam:
                    melhor, tam = r['id'], len(k)
        return melhor

    def nivel(self, rid, texto):
        v = (self.robo(rid) or {}).get('variante') or {}
        m = re.search(v['nivel'], str(texto)) if v.get('nivel') else None
        return int(m.group(1)) if m else None

    def variante(self, rid, texto):
        r = self.robo(rid)
        v = (r or {}).get('variante')
        if not v:
            return ''
        m = re.search(v['regex'], str(texto), re.I)
        return v['rotulo'].format(m.group(1)) if m else ''

    def nome(self, rid):
        r = next((x for x in self.robos if x['id'] == rid), None)
        return '%s %s' % (r['nome'], r['versao']) if r else rid

    def robo(self, rid):
        return next((x for x in self.robos if x['id'] == rid), None)


def tabelas_mt5(v):
    """Acha as tabelas do relatório do MT5 pelo título na primeira coluna."""
    c0 = v[0].astype(str).str.strip()
    T = {}
    titulos = {'posicoes': 'pos', 'positions': 'pos', 'ordens': 'ord', 'orders': 'ord', 'transacoes': 'deal', 'deals': 'deal'}
    marcas = [(i, titulos[norm(x)]) for i, x in c0.items() if norm(x) in titulos]
    for n, (i, k) in enumerate(marcas):
        fim = marcas[n + 1][0] if n + 1 < len(marcas) else len(v)
        hd = [str(x).strip() if x == x else '' for x in v.iloc[i + 1]]
        linhas = v.iloc[i + 2:fim]
        T[k] = (hd, linhas)
    return T


def col(hd, *nomes, n=0):
    alvo = [norm(x) for x in nomes]
    achados = [i for i, h in enumerate(hd) if norm(h) in alvo]
    return achados[n] if len(achados) > n else None


def ler_mt5(v, cad):
    T = tabelas_mt5(v)
    if 'ord' not in T or ('pos' not in T and 'deal' not in T):
        return None
    hd, L = T['ord']
    io, isl, itp, ic, im = col(hd, 'Ordem', 'Order'), col(hd, 'S / L', 'S/L'), col(hd, 'T / P', 'T/P'), \
        col(hd, 'Comentário', 'Comment'), col(hd, 'Mágico', 'Magic')
    ordens = {}
    for _, r in L.iterrows():
        o = num(r.iloc[io]) if io is not None else float('nan')
        if o == o:
            ordens[int(o)] = dict(sl=num(r.iloc[isl]) if isl is not None else float('nan'),
                                  tp=num(r.iloc[itp]) if itp is not None else float('nan'),
                                  com=str(r.iloc[ic]) if ic is not None and r.iloc[ic] == r.iloc[ic] else '',
                                  magic=num(r.iloc[im]) if im is not None else float('nan'))
    ops = []
    if 'pos' in T:   # histórico da conta: uma linha por posição
        hd, L = T['pos']
        g = lambda *n, k=0: col(hd, *n, n=k)
        it0, ip, ia, ity, iv, ip0, isl, itp, it1, ip1, icm, isw, ilu = (
            g('Horário', 'Time'), g('Posição', 'Position'), g('Ativo', 'Symbol'), g('Tipo', 'Type'), g('Volume'),
            g('Preço', 'Price'), g('S / L', 'S/L'), g('T / P', 'T/P'), g('Horário', 'Time', k=1), g('Preço', 'Price', k=1),
            g('Comissão', 'Commission'), g('Swap'), g('Lucro', 'Profit'))
        for _, r in L.iterrows():
            pid = num(r.iloc[ip]) if ip is not None else float('nan')
            tipo = str(r.iloc[ity]).lower()
            if pid != pid or tipo not in ('buy', 'sell', 'compra', 'venda'):
                continue
            o = ordens.get(int(pid), {})
            ops.append(dict(t0=data(r.iloc[it0]), t1=data(r.iloc[it1]) if it1 is not None else None,
                            ativo=str(r.iloc[ia]), lado='compra' if tipo in ('buy', 'compra') else 'venda',
                            vol=num(str(r.iloc[iv]).split('/')[0]), p0=num(r.iloc[ip0]), p1=num(r.iloc[ip1]) if ip1 is not None else float('nan'),
                            sl=o.get('sl', num(r.iloc[isl]) if isl is not None else float('nan')),
                            lucro=num(r.iloc[ilu]), swap=num(r.iloc[isw]) if isw is not None else 0.0,
                            com=num(r.iloc[icm]) if icm is not None else 0.0, coment=o.get('com', ''), magic=o.get('magic', float('nan'))))
    else:            # Testador: junta entrada e saída das transações por ativo e lado
        hd, L = T['deal']
        g = lambda *n: col(hd, *n)
        it, ia, ity, idr, iv, ipr, io, icm, isw, ilu = (g('Horário', 'Time'), g('Ativo', 'Symbol'), g('Tipo', 'Type'),
                                                       g('Direção', 'Direction'), g('Volume'), g('Preço', 'Price'),
                                                       g('Ordem', 'Order'), g('Comissão', 'Commission'), g('Swap'), g('Lucro', 'Profit'))
        abertas = []
        for _, r in L.iterrows():
            tipo, dr = str(r.iloc[ity]).lower(), str(r.iloc[idr]).lower()
            if tipo not in ('buy', 'sell'):
                continue
            if dr == 'in':
                o = ordens.get(int(num(r.iloc[io])), {})
                abertas.append(dict(t0=data(r.iloc[it]), ativo=str(r.iloc[ia]), lado='compra' if tipo == 'buy' else 'venda',
                                    vol=num(r.iloc[iv]), p0=num(r.iloc[ipr]), sl=o.get('sl', float('nan')),
                                    com=num(r.iloc[icm]), coment=o.get('com', ''), magic=o.get('magic', float('nan'))))
            elif dr == 'out':
                lado = 'venda' if tipo == 'buy' else 'compra'
                k = next((i for i, a in enumerate(abertas) if a['ativo'] == str(r.iloc[ia]) and a['lado'] == lado), None)
                if k is None:
                    continue
                a = abertas.pop(k)
                a.update(t1=data(r.iloc[it]), p1=num(r.iloc[ipr]), lucro=num(r.iloc[ilu]), swap=num(r.iloc[isw]),
                         com=a['com'] + num(r.iloc[icm]))
                ops.append(a)
    for o in ops:
        o['robo'] = cad.achar(o['coment'], o['magic']) or (o['coment'].strip() or 'Manual (sem robô)')
    return ops


def ler_planilha(v, cad):
    """Planilha própria: acha a linha de cabeçalho com uma coluna de robô e uma de resultado."""
    robo_cols = ('robo', 'robos', 'expert', 'ea', 'estrategia', 'comentario', 'comment', 'magico', 'magic', 'setup')
    res_cols = ('lucro', 'profit', 'resultado', 'resultadousd', 'pl', 'lucroprejuizo', 'ganho')
    for i in range(min(30, len(v))):
        hd = [str(x).strip() if x == x else '' for x in v.iloc[i]]
        n = [norm(h) for h in hd]
        ir = next((j for j, h in enumerate(n) if h in robo_cols), None)
        il = next((j for j, h in enumerate(n) if h in res_cols), None)
        if ir is None or il is None:
            continue
        g = lambda *ks, k=0: [j for j, h in enumerate(n) if h in ks][k] if len([j for j, h in enumerate(n) if h in ks]) > k else None
        it0 = g('abertura', 'horarioabertura', 'entrada', 'data', 'horario', 'time', 'opentime')
        it1 = g('fechamento', 'horariofechamento', 'saida', 'closetime') or g('horario', 'time', k=1)
        isw, icm = g('swap'), g('comissao', 'commission')
        img = g('magico', 'magic') if n[ir] not in ('magico', 'magic') else None   # coluna de mágico separada
        ilado, ivol, ip0, isl, iat = g('tipo', 'lado', 'type', 'direcao'), g('volume', 'lote', 'lots'), \
            g('preco', 'price', 'precoentrada', 'entradapreco'), g('sl', 'stop', 'stoploss'), g('ativo', 'symbol', 'simbolo')
        ops = []
        for _, r in v.iloc[i + 1:].iterrows():
            lu = num(r.iloc[il])
            if lu != lu:
                continue
            nome = str(r.iloc[ir]).strip() if r.iloc[ir] == r.iloc[ir] else ''
            mg = num(nome) if n[ir] in ('magico', 'magic') else num(r.iloc[img]) if img is not None else float('nan')
            lado = str(r.iloc[ilado]).lower() if ilado is not None else ''
            ops.append(dict(t0=data(r.iloc[it0]) if it0 is not None else None, t1=data(r.iloc[it1]) if it1 is not None else None,
                            ativo=str(r.iloc[iat]) if iat is not None else '', lado='venda' if lado.startswith(('sell', 'ven')) else 'compra',
                            vol=num(r.iloc[ivol]) if ivol is not None else float('nan'), p0=num(r.iloc[ip0]) if ip0 is not None else float('nan'),
                            p1=float('nan'), sl=num(r.iloc[isl]) if isl is not None else float('nan'), lucro=lu,
                            swap=num(r.iloc[isw]) if isw is not None else 0.0, com=num(r.iloc[icm]) if icm is not None else 0.0,
                            coment=nome, magic=mg))
        for o in ops:
            o['robo'] = cad.achar(o['coment'], o['magic']) or (o['coment'] or 'sem nome')
        return ops
    return None


def ler(path, cad):
    if path.lower().endswith(('.csv', '.txt')):   # ex.: posicoes_<conta>.csv do exportador diário
        abas = {'csv': pd.read_csv(path, header=None, sep=None, engine='python', dtype=str, encoding='utf-8-sig')}
    else:
        abas = pd.read_excel(path, header=None, sheet_name=None)
    ops = []
    for nome, v in abas.items():
        x = ler_mt5(v, cad)
        if x is None:
            x = ler_planilha(v, cad)
        ops += x or []
    if not ops:
        raise SystemExit('Não achei operações. Preciso de uma coluna com o robô (Robô, Expert, Comentário ou Mágico) '
                         'e uma com o resultado (Lucro ou Profit).')
    for o in ops:
        for k in ('swap', 'com'):
            if o[k] != o[k]:
                o[k] = 0.0
        o['liq'] = o['lucro'] + o['swap'] + o['com']
        o['risco'] = abs(o['p0'] - o['sl']) * o['vol'] * 100 if all(map(math.isfinite, (o['p0'], o['sl'], o['vol']))) and o['sl'] else float('nan')
        o['R'] = o['liq'] / o['risco'] if o['risco'] == o['risco'] and o['risco'] > 0 else float('nan')
        o['variante'] = cad.variante(o['robo'], o['coment'])
        o['nivel'] = cad.nivel(o['robo'], o['coment'])
    ops.sort(key=lambda o: o['t1'] or o['t0'] or datetime.min)
    return ops


def cestas(xs):
    """Robôs de grade: junta as ordens abertas juntas (mesma variante e lado) numa cesta."""
    C, abertas = [], {}
    for o in sorted(xs, key=lambda o: o['t0'] or datetime.min):
        k = (o.get('variante', ''), o['lado'])
        c = abertas.get(k)
        nv = o.get('nivel')
        if c and o['t0'] and c['fim'] and o['t0'] < c['fim'] and nv != 0:
            c['ops'].append(o)
            c['fim'] = max(c['fim'], o['t1'] or c['fim'])
        else:
            c = dict(ops=[o], ini=o['t0'], fim=o['t1'], k=k)
            abertas[k] = c
            C.append(c)
    for c in C:
        c['liq'] = sum(o['liq'] for o in c['ops'])
        c['niveis'] = len(c['ops'])
        c['lote'] = sum(o['vol'] for o in c['ops'] if o['vol'] == o['vol'])
    return C


def resumo_robo(ops):
    liq = [o['liq'] for o in ops]
    ganhos, perdas = sum(x for x in liq if x > 0), -sum(x for x in liq if x < 0)
    acc = pk = dd = 0.0
    for x in liq:
        acc += x
        pk = max(pk, acc)
        dd = max(dd, pk - acc)
    Rs = [o['R'] for o in ops if o['R'] == o['R']]
    ts = [o['t0'] for o in ops if o['t0']] + [o['t1'] for o in ops if o['t1']]
    dias = (max(ts) - min(ts)).total_seconds() / 86400 if ts else float('nan')
    meses = max(dias / 30.44, 1) if ts else float('nan')
    return dict(ops=len(ops), liq=sum(liq), pf=ganhos / perdas if perdas else float('inf'), acerto=sum(x > 0 for x in liq) / len(liq) * 100,
                queda_usd=dd, swap=sum(o['swap'] for o in ops), com=sum(o['com'] for o in ops),
                R=statistics.mean(Rs) if Rs else float('nan'), nR=len(Rs), ops_mes=len(ops) / meses if meses == meses else float('nan'),
                ini=min(ts) if ts else None, fim=max(ts) if ts else None, dias=dias)


def fx(v, d=2):
    if not isinstance(v, (int, float)) or not math.isfinite(v):
        return '—'
    return ('{:,.%df}' % d).format(v).replace(',', 'X').replace('.', ',').replace('X', '.')


def relatorio(ops, cad, arquivo):
    por = {}
    for o in ops:
        por.setdefault(o['robo'], []).append(o)
    L = ['# Resultados por robô', '', 'Arquivo: `%s`. %d operações de %d robô(s).' % (os.path.basename(arquivo), len(ops), len(por)), '',
         '| Robô | Fase | Operações | Por mês | Resultado (US$) | Acerto | PF | R médio | Esperado | Queda (US$) | Swap (US$) |',
         '|---|---|---|---|---|---|---|---|---|---|---|']
    res = {}
    grades = []
    for rid, xs in sorted(por.items(), key=lambda kv: -len(kv[1])):
        s = resumo_robo(xs)
        r = cad.robo(rid)
        esp = r.get('esperado', {}) if r else {}
        res[rid] = s
        if r and r.get('familia') == 'grade':
            grades.append((rid, xs))
        linhas = [(cad.nome(rid) if r else rid + ' (não cadastrado)', s)]
        vs = sorted({o.get('variante', '') for o in xs} - {''})
        if len(vs) > 1:
            linhas += [('↳ ' + v, resumo_robo([o for o in xs if o.get('variante') == v])) for v in vs]
        for i, (nm, s) in enumerate(linhas):
            L.append('| %s | %s | %d | %s | %s | %s%% | %s | %s | %s | %s | %s |' % (
                nm, (r['fase'] if r else '—') if i == 0 else '', s['ops'], fx(s['ops_mes'], 1) if s['dias'] >= 28 else 'em %s dias' % fx(max(s['dias'], 1), 0), fx(s['liq'], 0),
                fx(s['acerto'], 0), fx(s['pf']), fx(s['R']) + ('' if s['nR'] == s['ops'] else ' (%d com stop)' % s['nR']),
                (('%s R, %s/mês' % (fx(esp['R_op']), fx(esp['ops_mes'], 1))) if esp else '—') if i == 0 else '', fx(s['queda_usd'], 0), fx(s['swap'], 0)))
        continue
        L.append('| %s | %s | %d | %s | %s | %s%% | %s | %s | %s | %s | %s |' % (
            cad.nome(rid) if r else rid + ' (não cadastrado)', r['fase'] if r else '—', s['ops'], fx(s['ops_mes'], 1), fx(s['liq'], 0),
            fx(s['acerto'], 0), fx(s['pf']), fx(s['R']) + ('' if s['nR'] == s['ops'] else ' (%d com stop)' % s['nR']),
            ('%s R, %s/mês' % (fx(esp['R_op']), fx(esp['ops_mes'], 1))) if esp else '—', fx(s['queda_usd'], 0), fx(s['swap'], 0)))
    for rid, xs in grades:
        C = cestas(xs)
        ruins = sorted(C, key=lambda c: c['liq'])[:3]
        L += ['', '## %s por cesta (grade)' % cad.nome(rid), '',
              'Em robô de grade, cada ordem sozinha quase sempre "ganha"; o que conta é a cesta (todas as ordens abertas juntas).', '',
              '| Variante | Cestas | Cestas com ganho | Resultado (US$) | Pior cesta (US$) | Máx. ordens numa cesta | Maior lote somado |', '|---|---|---|---|---|---|---|']
        for v in sorted({c['k'][0] for c in C}) or ['']:
            cv = [c for c in C if c['k'][0] == v]
            L.append('| %s | %d | %s%% | %s | %s | %d | %s |' % (v or '—', len(cv), fx(sum(c['liq'] > 0 for c in cv) / len(cv) * 100, 0),
                     fx(sum(c['liq'] for c in cv), 0), fx(min(c['liq'] for c in cv), 0), max(c['niveis'] for c in cv), fx(max(c['lote'] for c in cv))))
        ev = sorted([(o['t0'], o['vol']) for o in xs if o['t0'] and o['vol'] == o['vol']] + [(o['t1'], -o['vol']) for o in xs if o['t1'] and o['vol'] == o['vol']],
                    key=lambda e: (e[0], e[1]))
        acc = pico = 0.0
        for _, dv in ev:
            acc += dv
            pico = max(pico, acc)
        L.append('')
        L.append('Maior exposição ao mesmo tempo: %s lotes abertos (US$ %s por US$ 1 de movimento do preço).' % (fx(pico), fx(pico * 100, 0)))
        L.append('Piores cestas: ' + '; '.join('%s %s %s, %d ordens, US$ %s' % (c['ini'].strftime('%d/%m %H:%M') if c['ini'] else '?', c['k'][0], c['k'][1],
                                                                              c['niveis'], fx(c['liq'], 0)) for c in ruins) + '.')
    novos = [k for k in por if not cad.robo(k) and k != 'Manual (sem robô)']
    if novos:
        L += ['', 'Não cadastrados em `data/robos.json`: %s. Cadastre para entrarem no funil e no analista.' % ', '.join('`%s`' % k for k in novos)]
    L += ['', 'R = resultado líquido (lucro + swap + comissão) ÷ risco no stop inicial da ordem. Sem stop na ordem, não dá para calcular R.',
          'Isto não é recomendação de investimento. O passado não garante o futuro.']
    return '\n'.join(L) + '\n', por, res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('arquivo')
    ap.add_argument('--saida', help='pasta para operacoes_<robo>.csv e resultados.md')
    ap.add_argument('--json')
    a = ap.parse_args()
    cad = Cadastro()
    ops = ler(a.arquivo, cad)
    txt, por, res = relatorio(ops, cad, a.arquivo)
    if a.saida:
        os.makedirs(a.saida, exist_ok=True)
        open(os.path.join(a.saida, 'resultados.md'), 'w', encoding='utf-8').write(txt)
        for rid, xs in por.items():
            pd.DataFrame(xs).to_csv(os.path.join(a.saida, 'operacoes_%s.csv' % norm(rid)), index=False)
    print(txt)
    if a.json:
        json.dump(res, open(a.json, 'w'), ensure_ascii=False, indent=1, default=str)


if __name__ == '__main__':
    main()
