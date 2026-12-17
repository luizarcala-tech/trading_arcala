"""Agente analista semanal do Blue Dragon 1.0 (demo).

Lê o CSV que o robô grava (Common\\Files\\MesaTrading\\BlueDragon_<conta>.csv), confere cada
operação com as regras do roteiro, compara o resultado com o esperado pelo teste longo
(data/referencia_bd.json) e lista sugestões. Sugestão é só proposta: nada muda no robô
sem teste no histórico, conferência fora da amostra e aprovação do dono.

Uso:
  python3 tools/analista_bd.py BlueDragon_123.csv [--precos data/mercado.json]
         [--ref data/referencia_bd.json] [--fim AAAA-MM-DD] [--saida relatorio.md] [--json resumo.json]

O CSV tem saldo e patrimônio da conta: nunca o coloque no repositório (ele é público).
O relatório vai para a pasta do projeto, não para o git.
"""
import argparse, json, math, os, random, re, statistics
from datetime import datetime, timedelta

# Regras da 1.0 (iguais às da 0.10) e limites do roteiro de demo
REGRA = dict(canal=20, atr=14, stop_atr=2.0, alvo_rr=3.0, zero_r=1.0, folga_pts=30, risco=0.01,
             queda_max=15.0, perda_dia_max=3.0, contrato=100.0, ponto=0.01, ops_mes=None)
AMOSTRA_MIN = 30   # abaixo disso o resultado não diz se o robô ganha; só se executa certo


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
    return out


def montar_ops(R):
    ops, cur = [], None
    for i, r in enumerate(R):
        if r['ev'] == 'entrada':
            m = re.search(r'stop\s+([\d.]+)\s+alvo\s+([\d.]+)\s+risco\s+([\d.]+)', r['det'], re.I)
            cur = dict(t=r['t'], d=-1 if r['lado'] == 'venda' else 1, lote=r['lote'], e=r['preco'], saldo=r['saldo'],
                       sl=float(m.group(1)) if m else float('nan'), tp=float(m.group(2)) if m else float('nan'),
                       risco=float(m.group(3)) if m else float('nan'), stops=[], t1=None)
            ops.append(cur)
        elif r['ev'] == 'stop' and cur and not cur['t1']:
            cur['stops'].append(r)
        elif r['ev'] == 'fechou' and cur and not cur['t1']:
            cur['t1'], cur['x'] = r['t'], r['preco']
            m = re.search(r'resultado\s+(-?[\d.]+)', r['det'], re.I)
            cur['res'] = float(m.group(1)) if m else float('nan')
            cur['motivo'] = r['det'].split(';')[0].strip()
            # saldo depois da saída: o da próxima linha com saldo (a da própria saída pode vir antes do lançamento)
            depois = next((x['saldo'] for x in R[i + 1:] if x['saldo'] > 0), r['saldo'])
            cur['saldo_depois'] = depois
            cur = None
    for o in ops:
        o['risco_usd'] = o['lote'] * o['risco'] * REGRA['contrato'] if math.isfinite(o['risco']) else float('nan')
        if o['t1']:
            o['R_preco'] = (o['x'] - o['e']) * o['d'] / o['risco'] if o['risco'] else float('nan')
            liq = o['saldo_depois'] - o['saldo']
            o['liq'] = liq
            o['R'] = liq / o['risco_usd'] if o['risco_usd'] else float('nan')
            o['custo_R'] = (liq - o['res']) / o['risco_usd'] if math.isfinite(o['res']) and o['risco_usd'] else float('nan')
            o['saida'] = 'alvo' if 'alvo' in o['motivo'] else ('zero a zero' if o['stops'] and o['R_preco'] > -0.5 else
                                                              ('stop' if 'stop' in o['motivo'].lower() else o['motivo'] or 'outro'))
    return ops


def velas_h4(precos_path):
    """Velas H4 do XAUUSD no horário da corretora, a partir do M5 de data/mercado.json (como a aba Robô)."""
    if not precos_path or not os.path.exists(precos_path):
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
    if p and 'mx' in p:
        fora = p['c'] > p['mx'] if o['d'] > 0 else p['c'] < p['mn']
        c['regra'] = ('ok', 'a vela anterior fechou fora do canal') if fora else \
            ('erro', 'a vela anterior fechou em %.2f, dentro do canal (%.2f a %.2f)' % (p['c'], p['mn'], p['mx']))
    else:
        c['regra'] = ('?', 'sem preços desse período em data/mercado.json')
    if math.isfinite(o['risco']) and o['risco'] > 0:
        rs, ra = abs(o['sl'] - o['e']), abs(o['tp'] - o['e'])
        q = ra / o['risco']
        ok = abs(q - REGRA['alvo_rr']) < 0.15 and abs(rs - o['risco']) / o['risco'] < 0.1
        txt = 'alvo %.2fx o stop' % q
        if p and p.get('atr'):
            a = o['risco'] / p['atr']
            txt += ', stop %.2f ATR' % a
            ok = ok and abs(a - REGRA['stop_atr']) <= 0.3
        c['stop'] = ('ok' if ok else 'erro', txt)
    else:
        c['stop'] = ('erro', 'entrada sem stop e alvo no registro')
    z = next((s for s in o['stops'] if 'zero' in s['det'].lower()), None)
    if z:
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
        c['lote'] = ('ok' if abs(rp - REGRA['risco'] * 100) <= 0.3 else 'erro', '%.2f%% do saldo no stop' % rp)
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


def maior_sequencia_perdas(rs):
    m = s = 0
    for r in rs:
        s = s + 1 if r < 0 else 0
        m = max(m, s)
    return m


def comparar(fechadas, ref, meses, sims=20000, seed=7):
    rng = random.Random(seed)
    base = [x[0] for x in ref['ops']]
    n = len(fechadas)
    out = dict(n=n, ref_R=statistics.mean(base), ref_ops_mes=len(base) / ref['meses'],
               ref_saidas={s: sum(1 for x in ref['ops'] if x[3] == c) / len(base)
                           for s, c in (('alvo', 'A'), ('stop', 'S'), ('zero a zero', 'Z'))},
               ref_swap=statistics.mean(x[2] for x in ref['ops']))
    out['ops_mes'] = n / meses if meses > 0 else float('nan')
    out['esperado_ops'] = out['ref_ops_mes'] * meses
    if not n:
        return out
    rs = [o['R'] for o in fechadas]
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
               saidas={s: sum(1 for o in fechadas if o['saida'] == s) / n for s in ('alvo', 'stop', 'zero a zero')})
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
                  'Swap + comissão médio de %+.2f R por operação (no teste longo o swap foi %+.2f R). Já está no roteiro da 1.1 '
                  '(tools/pesquisa_bluedragon_virada.py).' % (statistics.mean(custos), cmp_['ref_swap']), teste))
    slips = [o['slip_R'] for o in ops if math.isfinite(o.get('slip_R', float('nan')))]
    if len(slips) >= 3 and statistics.mean(slips) > 0.03:
        S.append(('Entrada pior que a abertura da vela', 'Escorregou em média %+.3f R por entrada. Rodar a simulação com '
                  'esse custo a mais para ver se a vantagem continua.' % statistics.mean(slips), teste))
    if cmp_['n'] >= 20 and cmp_.get('pct', 50) < 5:
        S.append(('Resultado abaixo da faixa esperada', 'A soma de %.1f R está entre os 5%% piores resultados possíveis para %d '
                  'operações do teste longo. Refazer a pesquisa só com 2025-2026 para ver se o mercado mudou.'
                  % (cmp_['soma'], cmp_['n']), teste))
    if cmp_['esperado_ops'] >= 4 and cmp_['n'] + (1 if any(not o['t1'] for o in ops) else 0) < cmp_['esperado_ops'] * 0.4:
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

    L = ['# Analista semanal do Blue Dragon 1.0 (demo), %s' % fim.strftime('%d/%m/%Y'), '']
    L.append('Registro de %s a %s (horário da corretora), %d linhas. Preços para conferir: %s.' % (
        R[0]['t'].strftime('%d/%m/%Y'), R[-1]['t'].strftime('%d/%m/%Y %H:%M'), len(R),
        'velas H4 até %s' % B[-1]['t'].strftime('%d/%m/%Y %H:%M') if B else 'nenhum (itens 1, 3 e 5 ficam sem conferência)'))
    L += ['', '## Situação', '']
    L.append('**%s**' % ('PARAR E REVISAR' if alertas else 'Dentro do roteiro: sem erro de execução, queda e perda do dia abaixo dos limites.'))
    L += ['- ' + a for a in alertas]
    L += ['', '| Item | Demo | Esperado (teste longo 2017-2026) |', '|---|---|---|',
          '| Resultado | US$ %s (%s%%) | — |' % (f2(fim_s - ini, 0), f2((fim_s / ini - 1) * 100 if ini else float('nan'))),
          '| Operações fechadas | %d (+%d aberta) em %.1f meses | ~%.0f (%.1f por mês) |' % (
              len(fechadas), len(ops) - len(fechadas), meses, cmp_['esperado_ops'], cmp_['ref_ops_mes']),
          '| Média por operação | %s R | %+.2f R |' % (f2(cmp_.get('R', float('nan'))), cmp_['ref_R']),
          '| Queda máxima | %.1f%% | limite do roteiro %.0f%% |' % (dd, REGRA['queda_max']),
          '| Pior dia | %.1f%% | trava %.0f%% |' % (pior_dia, REGRA['perda_dia_max'])]
    if fechadas:
        L.append('| Saídas alvo / stop / zero a zero | %s | %s |' % (
            ' / '.join('%.0f%%' % (cmp_['saidas'][s] * 100) for s in ('alvo', 'stop', 'zero a zero')),
            ' / '.join('%.0f%%' % (cmp_['ref_saidas'][s] * 100) for s in ('alvo', 'stop', 'zero a zero'))))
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
    L += ['', '## Sugestões (só propostas; nada muda no robô sem teste e sem sua aprovação)', '']
    for i, (t, txt, tst) in enumerate(sug, 1):
        L.append('%d. **%s.** %s%s' % (i, t, txt, (' ' + tst) if tst else ''))
    if not sug:
        L.append('Nenhuma. Seguir o roteiro.')
    L += ['', 'Isto não é recomendação de investimento. O passado não garante o futuro.']
    resumo = dict(data=fim.strftime('%Y-%m-%d'), ops=len(fechadas), abertas=len(ops) - len(fechadas), resultado=fim_s - ini,
                  queda=dd, pior_dia=pior_dia, alertas=alertas, sugestoes=[s[0] for s in sug],
                  R_medio=cmp_.get('R'), percentil=cmp_.get('pct'))
    txt = re.sub(r'(?<=\d)\.(?=\d)', ',', '\n'.join(L) + '\n')  # números no formato brasileiro
    txt = txt.replace('Blue Dragon 1,0', 'Blue Dragon 1.0')
    return txt, resumo


def main():
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv')
    ap.add_argument('--precos', default=os.path.join(raiz, 'data', 'mercado.json'))
    ap.add_argument('--ref', default=os.path.join(raiz, 'data', 'referencia_bd.json'))
    ap.add_argument('--fim', help='data do relatório (padrão: último registro)')
    ap.add_argument('--saida')
    ap.add_argument('--json')
    a = ap.parse_args()
    R = ler_csv(a.csv)
    if not R:
        raise SystemExit('CSV vazio.')
    ops = montar_ops(R)
    B = velas_h4(a.precos)
    fim = datetime.strptime(a.fim, '%Y-%m-%d') + timedelta(days=1) if a.fim else R[-1]['t']
    txt, resumo = relatorio(R, ops, B, json.load(open(a.ref)), fim)
    if a.saida:
        open(a.saida, 'w', encoding='utf-8').write(txt)
    else:
        print(txt)
    if a.json:
        json.dump(resumo, open(a.json, 'w'), ensure_ascii=False, indent=1, default=str)


if __name__ == '__main__':
    main()
