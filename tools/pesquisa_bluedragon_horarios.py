"""Horários e semanas do mês no Blue Dragon (regras da 1.11 + compra parada 8 dias, variante descartada) (19/12/2026, pedido do dono, horário de Brasília).
O robô só entra na abertura de uma vela H4 do servidor (0, 4, 8, 12, 16, 20 h do servidor = Nova York + 7 h).
Em Brasília isso vira 6 horários fixos que mudam 1 h com o horário de verão dos EUA (e do Brasil até 2019).
Parte 1: resultado por operação (R ponderado pelo risco) por horário de entrada, semana do mês (dias 1-7, 8-14, 15-21,
22-28, 29-31) e dia da semana, separado em 2011-18 e 2019-26 (a vantagem tem que aparecer nas duas metades).
Parte 2: simulação tirando cada horário / semana / dia (o motor refaz tudo, porque uma entrada pulada libera outra).
Motor tools/motor_bd11.py, regras da 1.11 + compra parada 8 dias (variante que foi reprovada no MT5 e apagada; o efeito do calendário não depende dela), swap do Testador, risco 1%.
Resultado (19/12/2026): horários e dias da semana sem padrão que se repita nas duas metades; tirar qualquer horário piora
ou empata (10-11h e 06-07h de Brasília são os que mais rendem). Semana do mês: dias 29-31 negativos nas duas metades
(-0,18R n=43 e -0,36R n=55), em 12 de 16 anos, compras e vendas; último dia útil -0,36R. Simulação sem abrir no fim do mês
(2011-18 | 2019-26 | 2017-21 | 2022-26 | 2017-26): 1.12 +89|+76|+30|+54|+101; dia>=29 +109|+86|+33|+61|+114;
últimos 4 dias úteis +96|+89|+35|+58|+114 (PF 1,30); mas último 1 dia útil +93 e dia>=30 piora 2019-26. PISTA, não regra:
achada garimpando ~25 grupos (risco de acaso). Não entra na 1.12; testar depois do Teste1 da 1.12 no MT5.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from motor_bd11 import rodar, periodo, dados_completo
V112 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5, lado_regra=1, dias_max=8, tempo_so_risco=1)
METADES = {'2011-18': ('2011-05-01', '2019-01-01'), '2019-26': ('2019-01-01', '2027-01-01')}
DIAS = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom']

def brasilia(t):
    t = pd.DatetimeIndex(t) - pd.Timedelta(hours=7)
    return t.tz_localize('America/New_York', ambiguous='NaT', nonexistent='shift_forward').tz_convert('America/Sao_Paulo').tz_localize(None)

def faixa_h(h):   # agrupa os horários que só mudam 1 h com o horário de verão
    return {18: '18-19h', 19: '18-19h', 22: '22-23h', 23: '22-23h', 2: '02-03h', 3: '02-03h', 6: '06-07h', 7: '06-07h',
            10: '10-11h', 11: '10-11h', 14: '14-15h', 15: '14-15h'}.get(h, f'{h:02d}h')

def semana(d): return min((d - 1) // 7 + 1, 5)

def tabela(df, col):
    rows = []
    for k, g in df.groupby(col):
        r = {col: k}
        for m, (a, b) in METADES.items():
            x = g[(g.t_in >= a) & (g.t_in < b)]
            r[m + ' n'] = len(x); r[m + ' R/op'] = round(x.Rw.mean(), 3) if len(x) else np.nan
            r[m + ' ±'] = round(1.96 * x.Rw.std() / np.sqrt(len(x)), 2) if len(x) > 1 else np.nan
        rows.append(r)
    return pd.DataFrame(rows)

def main():
    D = dados_completo(20); df = rodar(D, **V112)
    df['Rw'] = df.R * df.f / df.f.max()
    tb = brasilia(df.t_in); df['hora'] = [faixa_h(h) for h in tb.hour]; df['semana'] = [semana(d) for d in tb.day]
    df['dia'] = [DIAS[w] for w in tb.dayofweek]
    pd.set_option('display.width', 250)
    for col in ('hora', 'semana', 'dia'): print(tabela(df, col).to_string(), '\n')
    # parte 2: tirar cada grupo e simular de novo
    tb5 = brasilia(D['idx']); hb = np.array([faixa_h(h) for h in tb5.hour]); sb = np.array([semana(d) for d in tb5.day])
    db = np.array([DIAS[w] if w == w else '' for w in tb5.dayofweek])
    rows = []
    def roda(nome, mask):
        d = dict(D); s = D['sig'].copy(); s[mask] = 0; d['sig'] = s; x = rodar(d, **V112)
        r = {'tirando': nome}
        for m, (a, b) in {**METADES, '2017-26': ('2017-01-01', '2027-01-01')}.items():
            p = periodo(x, a, b); r[m] = f"{p['ret']*100:+.0f}% dd{p['dd']*100:.0f} pf{p['pf']:.2f}"
        rows.append(r); print(r, flush=True)
    roda('nada (1.12)', np.zeros(len(hb), bool))
    for h in sorted(set(df.hora)): roda('horário ' + h, hb == h)
    for w in range(1, 6): roda(f'semana {w}', sb == w)
    for d_ in ('seg', 'ter', 'qua', 'qui', 'sex'): roda('dia ' + d_, db == d_)
    print(pd.DataFrame(rows).to_string())

if __name__ == '__main__':
    main()
