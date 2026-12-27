"""Agente analista semanal dos robôs da Mesa (todos os do cadastro data/robos.json).

Para cada robô, lê o registro que ele grava (Common\\Files\\MesaTrading\\<Robo>_<conta>.csv, padrão
em docs/PADRAO_ROBOS.md) e/ou o Excel de resultados com a coluna do robô (tools/resultados.py),
confere cada operação com as regras do cadastro, compara com a faixa esperada pelo teste longo
(data/referencia_<robo>.json) e lista sugestões. Sugestão é só proposta: nada muda no robô
sem teste no histórico, conferência fora da amostra e aprovação do dono.

Uso:
  python3 tools/analista.py [BlueDragon_123.csv ...] [--excel Resultados.xlsx ...] [--robo ID]
         [--precos data/mercado.json] [--fim AAAA-MM-DD] [--saida relatorio.md] [--json resumo.json]
  O robô de cada CSV sai do nome do arquivo (prefixo do cadastro) ou de --robo.

O CSV tem saldo e patrimônio da conta: nunca o coloque no repositório (ele é público).
O relatório vai para a pasta do projeto, não para o git.
"""
import argparse, json, math, os, random, re, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resultados as RES
from datetime import datetime, timedelta

# Regras da 1.0 (iguais às da 0.10) e limites do roteiro de demo
REGRA = dict(canal=20, atr=14, stop_atr=2.0, alvo_rr=3.0, zero_r=1.0, folga_pts=30, risco=0.01,
             queda_max=15.0, perda_dia_max=3.0, contrato=100.0, ponto=0.01, ops_mes=None)
REGRA_PADRAO = dict(REGRA)
ROBO = dict(id='bluedragon', nome='Blue Dragon', versao='1.0', regras=dict(tipo='rompimento_canal'))
AMOSTRA_MIN = 30


def configurar(robo):
    """Usa as regras e os limites do robô do cadastro."""
    global ROBO
    ROBO = robo
    REGRA.clear()
    REGRA.update(REGRA_PADRAO)
    for k in ('canal', 'atr', 'stop_atr', 'alvo_rr', 'zero_r', 'folga_pts', 'ponto', 'contrato'):
        REGRA[k] = robo.get('regras', {}).get(k)
    REGRA['contrato'] = REGRA['contrato'] or 100.0
    REGRA['ponto'] = REGRA['ponto'] or 0.01
    REGRA['risco'] = robo.get('risco_pct', 1) / 100
    REGRA['risco_cam'] = robo.get('regras', {}).get('risco_camada_pct', 100) / 100   # posição somada (Blue Dragon 1.11: 50%)
    REGRA['queda_max'] = robo.get('limites', {}).get('queda_pct', 15)
    REGRA['perda_dia_max'] = robo.get('limites', {}).get('perda_dia_pct', 3)


def canal():
    return ROBO.get('regras', {}).get('tipo') == 'rompimento_canal'


def nome_robo():
    return '%s %s' % (ROBO['nome'], ROBO['versao'])   # abaixo disso o resultado não diz se o robô ganha; só se executa certo


def ler_texto(path):
    b = open(path, 'rb').read()
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return b.decode('utf-16')
    try:
        return b.decode('utf-8-sig')
    except UnicodeDecodeError:
        return b.decode('cp1252', errors='replace')


def num(s):
    s = (s or '').strip().replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return float('nan')


def ler_csv(path):
    linhas = [l for l in ler_texto(path).splitlines() if l.strip()]
    if not linhas:
        return []
    sep = ';' if ';' in linhas[0] else ('\t' if '\t' in linhas[0] else ',')
    hd = [h.strip().lower() for h in linhas[0].split(sep)]
    if 'evento' not in hd or 'saldo' not in hd:
        raise SystemExit('Não parece o CSV do Blue Dragon (faltam as colunas evento e saldo).')
    ix = {k: hd.index(k) for k in hd}
    out = []
    for l in linhas[1:]:
        c = l.split(sep)
        g = lambda k: c[ix[k]].strip() if k in ix and ix[k] < len(c) else ''
        t = g('horario_servidor').replace('.', '-')
        try:
            dt = datetime.strptime(t[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            continue
        out.append(dict(t=dt, ev=g('evento'), lado=g('lado'), lote=num(g('lote')), preco=num(g('preco')),
                        saldo=num(g('saldo')), pat=num(g('patrimonio')),
                        det=sep.join(c[ix['detalhe']:]).strip() if 'detalhe' in ix else ''))
    return so_conta(out)


def so_conta(linhas):
    """Tira os trechos do Testador que o robô (até a 1.13) gravava no mesmo CSV da conta: o horário
    volta no tempo; o diário só recomeça quando o horário avança e o saldo é parecido."""
    ut = us = None
    fora = False
    out = []
    for r in linhas:
        if ut and r['t'] < ut - timedelta(hours=2):
            fora = True
            continue
        if fora:
            if us and r['saldo'] > 0 and abs(r['saldo'] - us) > us * .2:
                continue
            fora = False
        ut = r['t']
        if r['saldo'] > 0:
            us = r['saldo']
        out.append(r)
    if len(out) < len(linhas):
        print(f'{len(linhas) - len(out)} linhas do Testador deixadas de fora do registro.')
    return out


def _pos(det):
    m = re.search(r'\bpos\s+(\d+)', det, re.I)
    return m.group(1) if m else None


def _val(det, nome):
    m = re.search(nome + r'\s+(-?[\d.]+)', det, re.I)
    return float(m.group(1)) if m else float('nan')


def montar_ops(R):
    """Junta entrada, stops e saída de cada operação. Da 1.1 em diante o robô pode ter várias posições abertas:
    cada linha traz 'pos <número>' e a saída traz resultado, swap e comissão. Registros antigos (1.0): uma por vez."""
    ops, abertas, por_pos = [], [], {}
    for i, r in enumerate(R):
        pid = _pos(r['det'])
        if r['ev'] == 'entrada':
            m = re.search(r'stop\s+([\d.]+)\s+alvo\s+([\d.]+)\s+risco\s+([\d.]+)', r['det'], re.I)
            cm = re.search(r'camada\s+(\d+)', r['det'], re.I)
            mo = re.search(r'mao\s+([\d.]+)%', r['det'], re.I)   # Blue Dragon 1.12: risco da faixa em % do normal
            cur = dict(t=r['t'], d=-1 if r['lado'] == 'venda' else 1, lote=r['lote'], e=r['preco'], saldo=r['saldo'],
                       sl=float(m.group(1)) if m else float('nan'), tp=float(m.group(2)) if m else float('nan'),
                       risco=float(m.group(3)) if m else float('nan'), stops=[], t1=None, pos=pid,
                       camada=int(cm.group(1)) if cm else 1, mao=float(mo.group(1)) if mo else 100.0,
                       com_in=_val(r['det'], 'comissao'))
            ops.append(cur); abertas.append(cur)
            if pid: por_pos[pid] = cur
        elif r['ev'] in ('stop', 'fechou'):
            if pid:
                cur = por_pos.get(pid)
                cur = cur if cur and not cur['t1'] else None
            else:
                cur = abertas[-1] if abertas else None
            if not cur:
                continue
            if r['ev'] == 'stop':
                cur['stops'].append(r)
                continue
            cur['t1'], cur['x'] = r['t'], r['preco']
            cur['res'] = _val(r['det'], 'resultado')
            cur['swap'] = _val(r['det'], 'swap')
            cur['com_out'] = _val(r['det'], 'comissao')
            cur['motivo'] = r['det'].split(';')[0].strip()
            # saldo depois da saída: o da próxima linha com saldo (a da própria saída pode vir antes do lançamento)
            depois = next((x['saldo'] for x in R[i + 1:] if x['saldo'] > 0), r['saldo'])
            cur['saldo_depois'] = depois
            abertas.remove(cur)
    for o in ops:
        o['risco_usd'] = o['lote'] * o['risco'] * REGRA['contrato'] if math.isfinite(o['risco']) else float('nan')
        if o['t1']:
            o['R_preco'] = (o['x'] - o['e']) * o['d'] / o['risco'] if o['risco'] else float('nan')
            if math.isfinite(o['res']) and math.isfinite(o.get('swap', float('nan'))):
                # 1.1: líquido da própria posição (com várias abertas, o saldo muda por causa das outras)
                liq = o['res'] + o['swap'] + (o['com_out'] if math.isfinite(o['com_out']) else 0) + \
                    (o['com_in'] if math.isfinite(o['com_in']) else 0)
            else:
                liq = o['saldo_depois'] - o['saldo']
            o['liq'] = liq
            o['R'] = liq / o['risco_usd'] if o['risco_usd'] else float('nan')
            o['custo_R'] = (liq - o['res']) / o['risco_usd'] if math.isfinite(o['res']) and o['risco_usd'] else float('nan')
            o['saida'] = 'alvo' if 'alvo' in o['motivo'] else ('zero a zero' if o['stops'] and o['R_preco'] > -0.5 else
                                                              ('stop' if 'stop' in o['motivo'].lower() else o['motivo'] or 'outro'))
    return ops


def velas_h4(precos_path):
    """Velas H4 do XAUUSD no horário da corretora, a partir do M5 de data/mercado.json (como a aba Robô)."""
    if not canal() or not precos_path or not os.path.exists(precos_path):
        return []
    d = json.load(open(precos_path))
    L = d['csv'].strip().splitlines()
    hd = L[0].split(',')
    if 'XAUUSD' not in hd:
        return []
    j = hd.index('XAUUSD')
    O, H, Lo, C = (d['ohlc'][k] for k in 'OHLC')
    out, cur = [], None
    for i, l in enumerate(L[1:]):
        t = l.split(',', 1)[0][:19]
        h = int(t[11:13])
        k = t[:10] + 'T%02d' % (h - h % 4)
        o, hi, lo, c = O[i], H[i], Lo[i], C[i]
        if None in (o, hi, lo, c):
            continue
        if not cur or cur['k'] != k:
            cur = dict(k=k, t=datetime.strptime(k, '%Y-%m-%dT%H'), o=o, h=hi, l=lo, c=c, n=0)
            out.append(cur)
        cur['h'] = max(cur['h'], hi); cur['l'] = min(cur['l'], lo); cur['c'] = c; cur['n'] += 1
    if out and out[-1]['n'] * 5 < 240 - 5:
        out.pop()  # vela em formação
    # velas H4 da própria corretora (tools/montar_laboratorio.py), quando vão além do M5; 'ab' é a vela ainda em formação
    h4 = os.path.join(os.path.dirname(precos_path), 'ouro_h4.json')
    if os.path.exists(h4):
        d = json.load(open(h4)); t0 = datetime.fromisoformat(d['t0'])
        L = list(zip(d['t'], d['o'], d['h'], d['l'], d['c']))[-3000:] + ([d['ab']] if 'ab' in d else [])
        N = []
        for x in L:
            t = t0 + timedelta(hours=x[0])
            N.append(dict(k=t.strftime('%Y-%m-%dT%H'), t=t, o=x[1] / 100, h=x[2] / 100, l=x[3] / 100, c=x[4] / 100, n=48))
        if not out or N[-1]['t'] > out[-1]['t']:
            out = N
    tr = [b['h'] - b['l'] if i == 0 else max(b['h'], out[i - 1]['c']) - min(b['l'], out[i - 1]['c']) for i, b in enumerate(out)]
    for i, b in enumerate(out):
        if i >= REGRA['atr'] - 1:
            b['atr'] = sum(tr[i - REGRA['atr'] + 1:i + 1]) / REGRA['atr']
        if i >= REGRA['canal']:
            b['mx'] = max(x['h'] for x in out[i - REGRA['canal']:i])
            b['mn'] = min(x['l'] for x in out[i - REGRA['canal']:i])
    return out


def conferir(o, B):
    """Itens 1-6 do roteiro para uma operação: ('ok'|'erro'|'?', texto)."""
    c = {}
    idx = {b['k']: i for i, b in enumerate(B)}
    k = o['t'].strftime('%Y-%m-%dT') + '%02d' % (o['t'].hour - o['t'].hour % 4)
    j = idx.get(k, -1)
    p = B[j - 1] if j > 0 else None
    if not canal():
        c['regra'] = ('?', 'regra de entrada sem conferência automática para este robô')
    elif p and 'mx' in p:
        fora = p['c'] > p['mx'] if o['d'] > 0 else p['c'] < p['mn']
        c['regra'] = ('ok', 'a vela anterior fechou fora do canal') if fora else \
            ('erro', 'a vela anterior fechou em %.2f, dentro do canal (%.2f a %.2f)' % (p['c'], p['mn'], p['mx']))
    else:
        c['regra'] = ('?', 'sem preços desse período em data/mercado.json')
    if math.isfinite(o['risco']) and o['risco'] > 0:
        rs, ra = abs(o['sl'] - o['e']), abs(o['tp'] - o['e'])
        q = ra / o['risco']
        ok = (not REGRA['alvo_rr'] or abs(q - REGRA['alvo_rr']) < 0.15) and abs(rs - o['risco']) / o['risco'] < 0.1
        txt = 'alvo %.2fx o stop' % q
        if p and p.get('atr') and REGRA['stop_atr']:
            a = o['risco'] / p['atr']
            txt += ', stop %.2f ATR' % a
            ok = ok and abs(a - REGRA['stop_atr']) <= 0.3
        c['stop'] = ('ok' if ok else 'erro', txt)
    else:
        c['stop'] = ('erro', 'entrada sem stop e alvo no registro')
    z = next((s for s in o['stops'] if 'zero' in s['det'].lower()), None)
    if not REGRA['zero_r']:
        c['zero'] = ('?', 'este robô não usa zero a zero')
    elif z:
        fo = (z['preco'] - o['e']) * o['d'] / REGRA['ponto']
        c['zero'] = ('ok' if abs(fo - REGRA['folga_pts']) <= 5 else 'erro', 'stop foi para a entrada %+.0f pontos' % fo)
    elif j >= 0 and math.isfinite(o['risco']):
        need = next((b for b in B[j:] if (not o['t1'] or b['t'] + timedelta(hours=4) <= o['t1'])
                     and (b['c'] - o['e']) * o['d'] >= REGRA['zero_r'] * o['risco']), None)
        c['zero'] = ('erro', 'a vela de %s fechou 1R a favor e o stop não foi para a entrada' % need['t'].strftime('%d/%m %H:%M')) \
            if need else ('ok', 'não chegou a 1R a favor')
    else:
        c['zero'] = ('?', 'sem preços para conferir')
    if o['risco_usd'] == o['risco_usd'] and o['saldo'] > 0:
        rp = o['risco_usd'] / o['saldo'] * 100
        alvo = REGRA['risco'] * 100 * (REGRA.get('risco_cam', 1.0) if o.get('camada', 1) > 1 else 1.0) * o.get('mao', 100.0) / 100
        c['lote'] = ('ok' if abs(rp - alvo) <= 0.3 * alvo else 'erro', '%.2f%% do saldo no stop' % rp +
                     (' (esperado %.2f%%%s)' % (alvo, ', mão %.0f%%' % o['mao'] if o.get('mao', 100.0) != 100.0 else '')
                      if o.get('camada', 1) > 1 or o.get('mao', 100.0) != 100.0 else ''))
    else:
        c['lote'] = ('?', 'sem dados')
    if j >= 0:
        b = B[j]
        esc = (o['e'] - b['o']) * o['d']
        atraso = (o['t'] - b['t']).total_seconds() / 60
        o['slip_R'] = esc / o['risco'] if o['risco'] else float('nan')
        c['slip'] = ('ok' if o['slip_R'] < 0.05 and atraso < 15 else 'atencao',
                     'entrou %.0f min após a abertura da vela, %+.2f do preço de abertura (%+.3f R)' % (atraso, esc, o['slip_R']))
    else:
        c['slip'] = ('?', 'sem preços para conferir')
    if o['t1'] and math.isfinite(o.get('custo_R', float('nan'))):
        c['swap'] = ('ok' if o['custo_R'] > -0.15 else 'atencao', 'swap + comissão %+.3f R' % o['custo_R'])
    else:
        c['swap'] = ('?', 'operação aberta ou sem resultado no registro')
    return c


OB = dict(dist=6.0, validade=100, perna=2.0, fractal=3)   # filtro de order block em observação (26/12/2026)


def ob_a_frente(V, d, atr):
    """Distância (em ATR) até o order block contrário mais perto à frente, visto no fechamento da última vela de V; None se
    não houver. Mesma regra "bos" de tools/pesquisa_orderblock.py e do BlueDragon 1.15 de teste."""
    s = -1 if d > 0 else 1                       # compra: vira os preços, para o contrário ser sempre "de alta"
    o = [b['o'] * s for b in V]; c = [b['c'] * s for b in V]
    h = [max(b['h'] * s, b['l'] * s) for b in V]; l = [min(b['h'] * s, b['l'] * s) for b in V]
    n, k, p = len(V), OB['fractal'], 14
    topo, usado, melhor = None, set(), None
    for t in range(p + 2 * k + 2, n):
        j = t - k - 1
        if h[j] == max(h[j - k:j + k + 1]):
            topo = j
        if topo is None or c[t] <= h[topo]:
            continue
        g = min(range(topo, t + 1), key=lambda q: l[q])
        topo = None
        tr = sum(max(h[q] - l[q], abs(h[q] - c[q - 1]), abs(l[q] - c[q - 1])) for q in range(t - p + 1, t + 1)) / p
        if tr <= 0 or c[t] - l[g] < OB['perna'] * tr:
            continue
        ob = next((q for q in range(g, max(g - 10, 0), -1) if c[q] < o[q]), None)
        if ob is None or ob == t or ob in usado:
            continue
        usado.add(ob)
        if c[t] <= h[ob] or n - 1 - t >= OB['validade'] or min(l[t + 1:], default=h[ob] + 1) <= h[ob] or c[-1] < h[ob]:
            continue
        x = (c[-1] - h[ob]) / atr
        melhor = x if melhor is None else min(melhor, x)
    return melhor


def observar_ob(ops, B):
    """Anota em cada operação se o filtro teria evitado a entrada: o['ob'] = True, False ou None (sem velas para conferir)."""
    idx = {b['k']: i for i, b in enumerate(B)}
    for o in ops:
        j = idx.get(o['t'].strftime('%Y-%m-%dT') + '%02d' % (o['t'].hour - o['t'].hour % 4), -1)
        o['ob'] = o['ob_dist'] = None
        if j >= 600 and B[j - 1].get('atr'):
            o['ob_dist'] = ob_a_frente(B[j - 600:j], o['d'], B[j - 1]['atr'])
            o['ob'] = o['ob_dist'] is not None and o['ob_dist'] <= OB['dist']


def secao_ob(ops, semana_ini):
    L = ['', '## Filtro de order block em observação (não muda o robô)', '',
         'O que teria acontecido se o robô não entrasse com um order block contrário do H4 a até %.0f ATR à frente.' % OB['dist'], '']
    sem = [o for o in ops if o['t'] >= semana_ini]
    if sem:
        L += ['| Entrada da semana | Lado | O filtro | Resultado |', '|---|---|---|---|']
        for o in sem:
            dec = 'sem velas para conferir' if o['ob'] is None else \
                'EVITARIA (zona a %.1f ATR)' % o['ob_dist'] if o['ob'] else \
                'deixaria entrar' + (' (zona a %.1f ATR)' % o['ob_dist'] if o['ob_dist'] is not None else ' (sem zona à frente)')
            L.append('| %s | %s | %s | %s |' % (o['t'].strftime('%d/%m %H:%M'), 'compra' if o['d'] > 0 else 'venda', dec,
                                               'US$ %s (%s R)' % (f2(o['liq'], 0), f2(o['R'])) if o['t1'] else 'aberta'))
    else:
        L.append('Nenhuma entrada nesta semana.')
    soma = {}
    for k in (True, False):
        x = [o for o in ops if o['t1'] and o['ob'] is k and o['R'] == o['R']]
        soma[k] = (len(x), sum(o['R'] for o in x), sum(o['liq'] for o in x))
    fora = sum(1 for o in ops if o['ob'] is None)
    L += ['', '| Desde o começo do registro | Operações fechadas | Soma em R | US$ |', '|---|---|---|---|',
          '| O filtro teria evitado | %d | %+.2f | %+.0f |' % soma[True], '| O filtro teria deixado | %d | %+.2f | %+.0f |' % soma[False], '',
          'Soma negativa na primeira linha = o filtro teria ajudado.%s Conta simples: sem uma entrada, o robô às vezes abriria outra '
          'depois, e isso não está aqui. Só vale avaliar com %d ou mais operações.' % (
              ' %d operação(ões) sem velas para conferir ficaram fora.' % fora if fora else '', AMOSTRA_MIN)]
    return L, dict(evitadas=soma[True][0], evitadas_R=soma[True][1], deixadas=soma[False][0], deixadas_R=soma[False][1], sem_velas=fora)


def maior_sequencia_perdas(rs):
    m = s = 0
    for r in rs:
        s = s + 1 if r < 0 else 0
        m = max(m, s)
    return m


def comparar(fechadas, ref, meses, sims=20000, seed=7):
    rng = random.Random(seed)
    n = len(fechadas)
    if not ref:
        return dict(n=n, sem_ref=True, ops_mes=n / meses if meses > 0 else float('nan'), esperado_ops=0, ref_R=float('nan'),
                    ref_ops_mes=float('nan'), ref_swap=float('nan'))
    base = [x[0] for x in ref['ops']]
    out = dict(n=n, ref_R=statistics.mean(base), ref_ops_mes=len(base) / ref['meses'],
               ref_saidas={s: sum(1 for x in ref['ops'] if x[3] == c) / len(base)
                           for s, c in (('alvo', 'A'), ('stop', 'S'), ('zero a zero', 'Z'))},
               ref_swap=statistics.mean(x[2] for x in ref['ops']))
    out['ops_mes'] = n / meses if meses > 0 else float('nan')
    out['esperado_ops'] = out['ref_ops_mes'] * meses
    if not n:
        return out
    rs = [o['R'] for o in fechadas if o['R'] == o['R']]
    n = len(rs)
    if not n:
        return out
    soma = sum(rs)
    seq = maior_sequencia_perdas(rs)
    somas, seqs = [], 0
    for _ in range(sims):
        a = [rng.choice(base) for _ in range(n)]
        somas.append(sum(a))
        seqs += maior_sequencia_perdas(a) >= seq
    somas.sort()
    q = lambda p: somas[min(len(somas) - 1, int(p * len(somas)))]
    out.update(R=statistics.mean(rs), soma=soma, p5=q(0.05), p50=q(0.5), p95=q(0.95),
               pct=sum(1 for s in somas if s <= soma) / len(somas) * 100, seq=seq, p_seq=seqs / sims * 100,
               saidas={s: sum(1 for o in fechadas if o.get('saida') == s) / len(fechadas) for s in ('alvo', 'stop', 'zero a zero')})
    return out


def sugerir(ops, fechadas, conf, cmp_, alertas):
    S = []
    teste = ('Antes de virar versão: simular com o motor (tools/pesquisa_bluedragon_*.py) sobre as regras da 1.0, '
             'escolher em 2017-21 e conferir em 2022-26 (ou 2011-14 e 2015-18 na Dukascopy), aceitar só se melhorar '
             'as duas metades com PF >= 1,2. Você aprova antes de ir para a demo.')
    if alertas:
        S.append(('Corrigir a execução primeiro', 'Há erro de execução ou limite do roteiro estourado. Nenhum ajuste de '
                  'estratégia faz sentido antes de entender o defeito. Mande o relatório da corretora e o log do MT5.', None))
    if cmp_['n'] < AMOSTRA_MIN:
        S.append(('Não mudar parâmetros ainda', '%d operações fechadas. Com menos de %d, o resultado é quase todo sorte; '
                  'a demo serve para provar a execução. Seguir o roteiro sem mexer.' % (cmp_['n'], AMOSTRA_MIN), None))
    custos = [o['custo_R'] for o in fechadas if math.isfinite(o.get('custo_R', float('nan')))]
    if len(custos) >= 3 and statistics.mean(custos) < -0.10:
        S.append(('Swap alto: estudar zero a zero que cobre o swap ou fechar na virada do dia',
                  'Swap + comissão médio de %+.2f R por operação (no teste longo o swap foi %s R).%s' % (
                      statistics.mean(custos), f2(cmp_['ref_swap']),
                      ' Já está no roteiro da 1.1 (tools/pesquisa_bluedragon_virada.py).' if ROBO['id'] == 'bluedragon' else ''), teste))
    slips = [o['slip_R'] for o in ops if math.isfinite(o.get('slip_R', float('nan')))]
    if len(slips) >= 3 and statistics.mean(slips) > 0.03:
        S.append(('Entrada pior que a abertura da vela', 'Escorregou em média %+.3f R por entrada. Rodar a simulação com '
                  'esse custo a mais para ver se a vantagem continua.' % statistics.mean(slips), teste))
    if cmp_['n'] >= 20 and cmp_.get('pct', 50) < 5:
        S.append(('Resultado abaixo da faixa esperada', 'A soma de %.1f R está entre os 5%% piores resultados possíveis para %d '
                  'operações do teste longo. Refazer a pesquisa só com 2025-2026 para ver se o mercado mudou.'
                  % (cmp_['soma'], cmp_['n']), teste))
    if not cmp_.get('sem_ref') and cmp_['esperado_ops'] >= 4 and cmp_['n'] + (1 if any(not o['t1'] for o in ops) else 0) < cmp_['esperado_ops'] * 0.4:
        S.append(('Poucas operações', 'Esperado ~%.0f no período, houve %d. Confirme se o MT5 ficou ligado e o Algo Trading '
                  'ativo, e se o gráfico está em H4.' % (cmp_['esperado_ops'], cmp_['n']), None))
    return S


def f2(v, n=2):
    return ('%.' + str(n) + 'f') % v if isinstance(v, (int, float)) and math.isfinite(v) else '—'


def relatorio(R, ops, B, ref, fim):
    fechadas = [o for o in ops if o['t1']]
    conf = [(o, conferir(o, B)) for o in ops]
    ini = next((r['saldo'] for r in R if r['saldo'] > 0), 0)
    fim_s = next((r['saldo'] for r in reversed(R) if r['saldo'] > 0), ini)
    pk = dd = 0
    for r in R:
        if r['pat'] > 0:
            pk = max(pk, r['pat'])
            dd = max(dd, (pk - r['pat']) / pk * 100)
    dias = {}
    for r in R:
        if r['saldo'] > 0 and r['pat'] > 0:
            d = dias.setdefault(r['t'].date(), dict(ini=r['saldo'], mn=r['pat']))
            d['mn'] = min(d['mn'], r['pat'])
    pior_dia = max([(d['ini'] - d['mn']) / d['ini'] * 100 for d in dias.values()] + [0])
    erros = [r for r in R if re.search(r'falha|recusada|sem_lote|STOP-OUT', r['ev'] + ' ' + r['det'], re.I)]
    meses = max((R[-1]['t'] - R[0]['t']).days / 30.44, 0.01)
    cmp_ = comparar(fechadas, ref, meses)
    alertas = []
    if dd > REGRA['queda_max']:
        alertas.append('Queda de %.1f%% passou do limite de %.0f%%: pare a demo e revise.' % (dd, REGRA['queda_max']))
    if pior_dia > REGRA['perda_dia_max']:
        alertas.append('Um dia perdeu %.1f%%, acima da trava de %.0f%%: provável defeito.' % (pior_dia, REGRA['perda_dia_max']))
    if erros:
        alertas.append('%d erro(s) de execução no registro (%s).' % (len(erros), ', '.join(sorted({e['ev'] for e in erros}))))
    for o, c in conf:
        ruins = [k for k in ('regra', 'stop', 'zero', 'lote') if c[k][0] == 'erro']
        if ruins:
            alertas.append('Operação de %s: %s.' % (o['t'].strftime('%d/%m %H:%M'), '; '.join(c[k][1] for k in ruins)))
    sug = sugerir(ops, fechadas, conf, cmp_, alertas)
    semana_ini = fim - timedelta(days=7)
    da_semana = [(o, c) for o, c in conf if o['t'] >= semana_ini or (o['t1'] and o['t1'] >= semana_ini)]

    L = ['# %s (%s), registro do robô até %s' % (nome_robo(), ROBO.get('fase', ''), fim.strftime('%d/%m/%Y')), '']
    L.append('Registro de %s a %s (horário da corretora), %d linhas. Preços para conferir: %s.' % (
        R[0]['t'].strftime('%d/%m/%Y'), R[-1]['t'].strftime('%d/%m/%Y %H:%M'), len(R),
        'velas H4 até %s' % B[-1]['t'].strftime('%d/%m/%Y %H:%M') if B else 'nenhum (itens 1, 3 e 5 ficam sem conferência)'))
    L += ['', '## Situação', '']
    L.append('**%s**' % ('PARAR E REVISAR' if alertas else 'Dentro do roteiro: sem erro de execução, queda e perda do dia abaixo dos limites.'))
    L += ['- ' + a for a in alertas]
    L += ['', '| Item | Demo | Esperado (teste longo) |', '|---|---|---|',
          '| Resultado | US$ %s (%s%%) | — |' % (f2(fim_s - ini, 0), f2((fim_s / ini - 1) * 100 if ini else float('nan'))),
          '| Operações fechadas | %d (+%d aberta) em %.1f meses | %s |' % (
              len(fechadas), len(ops) - len(fechadas), meses,
              '—' if cmp_.get('sem_ref') else '~%.0f (%.1f por mês)' % (cmp_['esperado_ops'], cmp_['ref_ops_mes'])),
          '| Média por operação | %s R | %s R |' % (f2(cmp_.get('R', float('nan'))), f2(cmp_['ref_R'])),
          '| Queda máxima | %.1f%% | limite do roteiro %.0f%% |' % (dd, REGRA['queda_max']),
          '| Pior dia | %.1f%% | trava %.0f%% |' % (pior_dia, REGRA['perda_dia_max'])]
    if fechadas and not cmp_.get('sem_ref'):
        L.append('| Saídas alvo / stop / zero a zero | %s | %s |' % (
            ' / '.join('%.0f%%' % (cmp_['saidas'][s] * 100) for s in ('alvo', 'stop', 'zero a zero')),
            ' / '.join('%.0f%%' % (cmp_['ref_saidas'][s] * 100) for s in ('alvo', 'stop', 'zero a zero'))))
    if cmp_.get('pct') is not None:
        L += ['', 'Soma de %+.1f R em %d operações. Sorteando %d operações do teste longo 20 mil vezes, 90%% das somas ficam entre '
              '%+.1f R e %+.1f R (mediana %+.1f R); a demo está no percentil %.0f. Maior sequência de stops: %d (acontece em %.0f%% '
              'dos sorteios).' % (cmp_['soma'], cmp_['n'], cmp_['n'], cmp_['p5'], cmp_['p95'], cmp_['p50'], cmp_['pct'],
                                   cmp_['seq'], cmp_['p_seq'])]
    L += ['', '## Conferência da semana (desde %s)' % semana_ini.strftime('%d/%m'), '']
    if da_semana:
        L += ['| Entrada | Lado | Lote | Saída | Resultado | 1. Regra | 2. Stop/alvo | 3. Zero a zero | 4. Lote | 5. Entrada | 6. Swap |',
              '|---|---|---|---|---|---|---|---|---|---|---|']
        ic = {'ok': '✓', 'erro': '✗', 'atencao': '!', '?': '?'}
        for o, c in da_semana:
            L.append('| %s | %s | %.2f | %s | %s | %s |' % (
                o['t'].strftime('%d/%m %H:%M'), 'compra' if o['d'] > 0 else 'venda', o['lote'],
                (o['t1'].strftime('%d/%m %H:%M') + ' ' + o['saida']) if o['t1'] else 'aberta',
                ('US$ %s (%s R)' % (f2(o['liq'], 0), f2(o['R']))) if o['t1'] else '—',
                ' | '.join('%s %s' % (ic[c[k][0]], c[k][1]) for k in ('regra', 'stop', 'zero', 'lote', 'slip', 'swap'))))
    else:
        L.append('Nenhuma operação nesta semana. Normal: o robô faz ~4 por mês e pode ficar semanas sem sinal.')
    obs = None
    if ROBO['id'] == 'bluedragon':
        observar_ob(ops, B)
        LO, obs = secao_ob(ops, semana_ini)
        L += LO
    L += ['', '## Sugestões (só propostas; nada muda no robô sem teste e sem sua aprovação)', '']
    for i, (t, txt, tst) in enumerate(sug, 1):
        L.append('%d. **%s.** %s%s' % (i, t, txt, (' ' + tst) if tst else ''))
    if not sug:
        L.append('Nenhuma. Seguir o roteiro.')
    L += ['', 'Isto não é recomendação de investimento. O passado não garante o futuro.']
    resumo = dict(data=fim.strftime('%Y-%m-%d'), ops=len(fechadas), abertas=len(ops) - len(fechadas), resultado=fim_s - ini,
                  queda=dd, pior_dia=pior_dia, alertas=alertas, sugestoes=[s[0] for s in sug],
                  R_medio=cmp_.get('R'), percentil=cmp_.get('pct'), order_block=obs)
    txt = re.sub(r'(?<=\d)\.(?=\d)', ',', '\n'.join(L) + '\n')  # números no formato brasileiro
    txt = txt.replace(nome_robo().replace('.', ','), nome_robo())
    return txt, resumo


def secao_excel(rid, xs, cad, raiz):
    """Resultado de um robô a partir do Excel de resultados (uma linha por operação)."""
    r = cad.robo(rid)
    if r:
        configurar(r)
    sm = RES.resumo_robo(xs)
    ref = carregar_ref(r, raiz)
    fech = [dict(R=o['R'], saida=None) for o in xs]
    meses = sm['ops'] / sm['ops_mes'] if sm['ops_mes'] == sm['ops_mes'] and sm['ops_mes'] else 1
    cmp_ = comparar(fech, ref, meses)
    titulo = nome_robo() if r else rid
    L = ['# %s (%s), Excel de resultados' % (titulo, r['fase'] if r else 'sem cadastro'), '',
         'Operações de %s a %s.' % (sm['ini'].strftime('%d/%m/%Y') if sm['ini'] else '?', sm['fim'].strftime('%d/%m/%Y') if sm['fim'] else '?'), '',
         '| Item | Resultado | Esperado |', '|---|---|---|',
         '| Operações | %d (%s por mês) | %s |' % (sm['ops'], f2(sm['ops_mes'], 1), '—' if cmp_.get('sem_ref') else '%s por mês' % f2(cmp_['ref_ops_mes'], 1)),
         '| Resultado líquido (com swap e comissão) | US$ %s | — |' % f2(sm['liq'], 0),
         '| Acerto / PF | %s%% / %s | — |' % (f2(sm['acerto'], 0), f2(sm['pf'])),
         '| Média por operação | %s R (%d com stop na ordem) | %s R |' % (f2(sm['R']), sm['nR'], f2(cmp_['ref_R'])),
         '| Maior queda | US$ %s | — |' % f2(sm['queda_usd'], 0),
         '| Swap | US$ %s | — |' % f2(sm['swap'], 0)]
    if cmp_.get('pct') is not None:
        L += ['', 'Soma de %+.1f R em %d operações; 90%% dos sorteios do teste longo ficam entre %+.1f R e %+.1f R. Percentil %.0f.'
              % (cmp_['soma'], cmp_['n'], cmp_['p5'], cmp_['p95'], cmp_['pct'])]
    sug = []
    if not r:
        sug.append('Cadastrar em data/robos.json (nome, versão, fase, regras, risco) para entrar no funil.')
    if sm['ops'] < AMOSTRA_MIN:
        sug.append('%d operações: amostra pequena, não mudar parâmetros ainda.' % sm['ops'])
    if cmp_.get('pct') is not None and cmp_['n'] >= 20 and cmp_['pct'] < 5:
        sug.append('Resultado entre os 5%% piores esperados: refazer a pesquisa com dados recentes antes de decidir.')
    if not (r and r.get('familia') == 'grade'):
        vistos, dup = {}, []
        for o in xs:
            k = (o['t0'], o['lado'], o.get('ativo'))
            if o['t0'] and k in vistos:
                dup.append(o)
            vistos[k] = o
        if dup:
            sug.insert(0, 'ALERTA: %d entrada(s) duplicada(s) no mesmo segundo (%s). Provável robô ligado em dois gráficos: '
                       'o risco da operação dobra. Deixe o robô em um gráfico só.' % (
                           len(dup), ', '.join(o['t0'].strftime('%d/%m %H:%M') for o in dup)))
    if sm['nR'] < sm['ops']:
        sug.append('%d operações sem stop na ordem: confira se o robô grava o stop (padrão da Mesa).' % (sm['ops'] - sm['nR']))
    L += ['', '## Sugestões (só propostas)', ''] + ['%d. %s' % (k, x) for k, x in enumerate(sug, 1)] + (['Nenhuma.'] if not sug else [])
    txt = re.sub(r'(?<=\d)\.(?=\d)', ',', '\n'.join(L) + '\n')
    if r:
        txt = txt.replace(nome_robo().replace('.', ','), nome_robo())
    return txt, dict(robo=rid, fonte='excel', ops=sm['ops'], resultado=sm['liq'], R_medio=sm['R'], percentil=cmp_.get('pct'), sugestoes=sug)


def carregar_ref(r, raiz):
    p = r.get('referencia') if r else None
    return json.load(open(os.path.join(raiz, p))) if p and os.path.exists(os.path.join(raiz, p)) else None


def main():
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv', nargs='*', help='registros dos robôs (<Robo>_<conta>.csv)')
    ap.add_argument('--excel', nargs='*', default=[], help='Excel de resultados com a coluna do robô, ou posicoes_<conta>.csv do exportador diário')
    ap.add_argument('--robo', help='id do cadastro, quando o nome do CSV não diz')
    ap.add_argument('--precos', default=os.path.join(raiz, 'data', 'mercado.json'))
    ap.add_argument('--fim', help='data do relatório (padrão: último registro)')
    ap.add_argument('--saida')
    ap.add_argument('--json')
    a = ap.parse_args()
    if not a.csv and not a.excel:
        ap.error('mande ao menos um CSV de robô ou um Excel de resultados')
    cad = RES.Cadastro(os.path.join(raiz, 'data', 'robos.json'))
    partes, resumos = [], []
    for path in a.csv:
        rid = a.robo or cad.achar(os.path.basename(path))
        r = cad.robo(rid)
        if not r:
            raise SystemExit('Não sei de qual robô é %s. Use --robo ou cadastre o prefixo em data/robos.json.' % path)
        configurar(r)
        R = ler_csv(path)
        if not R:
            continue
        ops = montar_ops(R)
        B = velas_h4(a.precos)
        fim = datetime.strptime(a.fim, '%Y-%m-%d') + timedelta(days=1) if a.fim else R[-1]['t']
        txt, resumo = relatorio(R, ops, B, carregar_ref(r, raiz), fim)
        resumo.update(robo=rid, fonte='registro')
        partes.append(txt)
        resumos.append(resumo)
    for path in a.excel:
        por = {}
        for o in RES.ler(path, cad):
            por.setdefault(o['robo'], []).append(o)
        for rid, xs in sorted(por.items(), key=lambda kv: -len(kv[1])):
            txt, resumo = secao_excel(rid, xs, cad, raiz)
            partes.append(txt)
            resumos.append(resumo)
    hoje = datetime.strptime(a.fim, '%Y-%m-%d') if a.fim else datetime.now()
    topo = ('# Analista dos robôs da Mesa, %s\n\n%d seção(ões): %s.\n\n'
            'Sugestão é só proposta: antes de virar versão, ela é testada no histórico e fora da amostra, e você aprova.\n\n'
            % (hoje.strftime('%d/%m/%Y'), len(partes), ', '.join(sorted({x['robo'] for x in resumos}))))
    txt = topo + '\n---\n\n'.join(p.replace('\n# ', '\n## ').replace('\n## ', '\n### ') if False else p for p in partes)
    if a.saida:
        open(a.saida, 'w', encoding='utf-8').write(txt)
    else:
        print(txt)
    if a.json:
        json.dump(resumos, open(a.json, 'w'), ensure_ascii=False, indent=1, default=str)


if __name__ == '__main__':
    main()
