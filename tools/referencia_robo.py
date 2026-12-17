"""Gera data/referencia_<robo>.json a partir do relatório do Testador do MT5 (xlsx).

A referência guarda só o R de cada operação do teste longo (nada da conta) e alimenta a
faixa esperada do analista semanal e da aba Robôs da Mesa.

Uso: python3 tools/referencia_robo.py RELATORIO.xlsx --robo bluedragon [--descricao "texto"]
Depois, ponha "referencia": "data/referencia_<robo>.json" no cadastro do robô (data/robos.json).
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resultados as RES

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('relatorio')
ap.add_argument('--robo', required=True)
ap.add_argument('--descricao', default='')
a = ap.parse_args()
cad = RES.Cadastro()
ops = [o for o in RES.ler(a.relatorio, cad) if o['robo'] == a.robo and o['R'] == o['R']]
if not ops:
    raise SystemExit('Nenhuma operação do robô %s com stop na ordem neste relatório.' % a.robo)
ts = [o['t0'] for o in ops if o['t0']] + [o['t1'] for o in ops if o['t1']]
meses = round((max(ts) - min(ts)).days / 30.44, 1)


def saida(o):
    rp = (o['p1'] - o['p0']) * (1 if o['lado'] == 'compra' else -1) * o['vol'] * 100 / o['risco']
    return 'A' if rp > 2.5 else ('S' if rp < -0.5 else 'Z'), rp


out = dict(descricao=a.descricao or 'Testador do MT5: %s, %s a %s, %d operações. Só R de teste em histórico; nada da conta.' % (
    cad.nome(a.robo), min(ts).strftime('%d/%m/%Y'), max(ts).strftime('%d/%m/%Y'), len(ops)),
    meses=meses, campos=['R_liquido', 'R_preco', 'swap_R', 'saida', 'lado', 'horas'], ops=[])
for o in ops:
    s, rp = saida(o)
    out['ops'].append([round(o['R'], 3), round(rp, 3), round(o['swap'] / o['risco'], 3), s, 'C' if o['lado'] == 'compra' else 'V',
                       round((o['t1'] - o['t0']).total_seconds() / 3600, 1) if o['t0'] and o['t1'] else None])
dest = os.path.join(RAIZ, 'data', 'referencia_%s.json' % a.robo)
json.dump(out, open(dest, 'w'), ensure_ascii=False, separators=(',', ':'))
print('%s: %d operações, %.1f meses, R médio %.3f' % (dest, len(ops), meses, sum(x[0] for x in out['ops']) / len(ops)))
