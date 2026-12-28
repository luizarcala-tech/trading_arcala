"""Quadro com os 6 testes de robustez (lê a pasta de saída do robustez_bd.py). Uso: python3 tools/robustez_bd_grafico.py PASTA SAIDA.png"""
import sys, json; import numpy as np, pandas as pd, matplotlib, matplotlib.ticker; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S, OUT = sys.argv[1:3]; J = {k: json.load(open(f'{S}/{k}.json')) for k in ('base', 'wf', 'mc', 'par', 'preco', 'entrada', 'saida')}
AZ, CZ, TX, T2 = '#257de0', '#c3c2b7', '#191919', '#666666'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.edgecolor': '#c3c2b7', 'axes.labelcolor': T2, 'xtick.color': T2, 'ytick.color': T2, 'text.color': TX, 'axes.spines.top': False, 'axes.spines.right': False, 'figure.facecolor': '#ffffff', 'axes.facecolor': '#ffffff'})
F, ax = plt.subplots(2, 3, figsize=(16, 9.6)); F.subplots_adjust(left=.05, right=.985, top=.85, bottom=.075, hspace=.55, wspace=.2)
F.text(.05, .955, 'Blue Dragon 1.14: os 6 testes de robustez', size=18, weight='bold'); F.text(.05, .925, 'XAUUSD H4, preset Demo. Histórico de 2011 a 2026, com spread e swap. Azul = o robô de hoje. Cinza = os cenários de teste.', size=11, color=T2)
def tit(a, t, s): a.text(0, 1.13, t, transform=a.transAxes, size=12.5, weight='bold'); a.text(0, 1.045, s, transform=a.transAxes, size=9.5, color=T2); a.grid(axis='y', color='#e1e0d9', lw=.7); a.set_axisbelow(True); a.tick_params(length=0)
pc = matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:.0f}%')
w = pd.DataFrame(J['wf']['4a cagr/queda']['tabela']); a = ax[0, 0]; x = np.arange(len(w)); a.bar(x - .2, w.prova, .36, color=CZ, label='parâmetros escolhidos nos 4 anos anteriores'); a.bar(x + .2, w.atual, .36, color=AZ, label='1.14 fixa (escolhida vendo tudo)')
a.set_xticks(x, w.ano); a.axhline(0, color=T2, lw=.8); a.yaxis.set_major_formatter(pc); a.legend(frameon=False, fontsize=8.5, loc='upper center', bbox_to_anchor=(.45, 1.02)); a.set_ylim(-19, 40); tit(a, '1. Walk-forward: no limite', '8 de 11 anos no lucro; sobra metade do ganho do treino')
C = np.load(f'{S}/mc_curvas.npy'); R = np.load(f'{S}/mc_real.npy'); a = ax[0, 1]; n = np.arange(1, len(R) + 1); a.plot(n, 50 * C[:120].T, color=CZ, lw=.5, alpha=.6); a.plot(n, 50 * R, color=AZ, lw=2); a.set_ylim(20, 260); a.set_xlabel('operação (Testador, 2017 a 2026)')
a.yaxis.set_major_formatter(lambda v, _: f'US${v:.0f} mil'); tit(a, '2. Monte Carlo: passou', '2,4% de chance de terminar no prejuízo; queda ruim de 30%')
a = ax[0, 2]; P = [t['2011-26']['cagr'] for q, t in pd.read_pickle(f'{S}/par.pkl')[88:1088]]; b = J['base']['1.14 (swap do Testador)']['2011-26']['cagr']; a.hist(P, bins=30, color=CZ, edgecolor='#ffffff'); a.axvline(b, color=AZ, lw=2); a.text(b + .1, a.get_ylim()[1] * .93, f'hoje {b:.1f}%'.replace('.', ','), size=9.5)
m = np.median(P); a.axvline(m, color=T2, lw=1.2, ls='--'); a.text(m - .1, a.get_ylim()[1] * .97, f'mediana {m:.1f}%'.replace('.', ','), size=9.5, ha='right'); a.xaxis.set_major_formatter(pc); a.set_xlim(0, 14); a.set_xlabel('ganho por ano'); a.set_ylabel('sorteios'); tit(a, '3. Parâmetro: passou', 'todos os números mexidos até 20%: 1.000 de 1.000 lucram')
a = ax[1, 0]; p = J['preco']; nm = ['sem ruído', 'ruído\n5%', 'ruído\n10%', 'ruído\n20%', 'dias em\noutra ordem']; ks = ['ruido 0.05', 'ruido 0.1', 'ruido 0.2', 'embaralhado']; v = [p['sem']['2011-26']['cagr']] + [p[k]['2011-26']['cagr'][1] for k in ks]
a.bar(range(5), v, .5, color=[AZ] + [CZ] * 4)
for i, k in enumerate(ks): lo, md, hi = p[k]['2011-26']['cagr']; a.plot([i + 1] * 2, [lo, hi], color=T2, lw=1.5)
for i, q in enumerate(v): a.text(i + .07 if i else i, (q if i == 0 else p[ks[i - 1]]['2011-26']['cagr'][2]) + .25, f'{q:.1f}%'.replace('.', ','), size=9.5, ha='center')
a.set_xticks(range(5), nm); a.axhline(0, color=T2, lw=.8); a.yaxis.set_major_formatter(pc); a.set_ylabel('ganho por ano'); a.set_ylim(-6, 11); tit(a, '4. Preço: passou', 'lucra em todos os históricos com ruído; sem tendência, perde')
def hist(a, v, r, xl, d): 
    a.hist(v, bins=32, color=CZ, edgecolor='#ffffff'); a.axvline(r, color=AZ, lw=2); a.set_ylabel('sorteios'); a.set_xlabel(xl); a.xaxis.set_major_formatter(lambda v, _: f'{v:.2f}'.replace('.', ',')); y = a.get_ylim()[1]; a.text(r - .003 * d, y * .97, f'robô {r:+.2f} '.replace('.', ','), size=9.5, ha='right' if d > 0 else 'left')
r, L = pd.read_pickle(f'{S}/entrada.pkl'); a = ax[1, 1]; hist(a, [l['R'] for l in L], r['R'], 'ganho médio por operação (1 = o risco da operação)', -1); a.set_xlim(-.18, .2); tit(a, '5. Só entrada: no limite', 'ganha de 99,6% dos sorteios com a saída do robô; sem ela, de 93% ou menos')
o, L = pd.read_pickle(f'{S}/saida.pkl'); a = ax[1, 2]; hist(a, [l['real_stoptempo'][0] for l in L], o['real']['robo'][0], 'ganho médio por operação (1 = o risco da operação)', -1); a.set_xlim(-.02, .15); tit(a, '6. Só saída: passou', 'mesmas entradas: ganha de 98,4% das saídas sorteadas')
F.savefig(OUT, dpi=150)
