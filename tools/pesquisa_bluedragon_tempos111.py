"""Blue Dragon 1.11 em tempos gráficos menores (19/12/2026, dono quer robô mais rápido, "teríamos que atuar em M30?").
Mesmas regras da 1.11 (canal 20, stop 2 ATR, alvo 3x, zero a zero 1R, trava 1,25R->0,5R, 2 posições), velas montadas do M5
2011-2026 em hora do servidor (H4 também montado do M5 aqui, para comparar igual). Swap do Testador, spread do motor, risco 1%.
Atenção: o motor conta o spread mas não a comissão da conta (US$7/lote ida e volta na demo), que pesa mais em stops curtos (variante +comissao soma US$0,07 ao custo por onça).
Resultado 2017-26 (só spread): M30 531 ops/ano -0,018R -81% queda 88%; H1 278/ano +0,007R -16% queda 49%;
H2 148/ano +0,008R -15% queda 58%; H4 75/ano +0,096R +64% queda 20%. Abaixo do H4 a vantagem some mesmo antes da comissão.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, pickle
from motor_bd11 import rodar, periodo, preparar, M5_COMPLETO
V111 = dict(maxpos=2, risco_cam=0.5, trava_r=1.25, trava_nv=0.5)
PER = {'2011-18': ('2011-05-01', '2019-01-01'), '2019-26': ('2019-01-01', '2027-01-01'), '2017-26': ('2017-01-01', '2027-01-01')}
def main():
    m = pd.read_csv(M5_COMPLETO, index_col=0, parse_dates=True); rows = []
    for tf in ('30min', '1h', '2h', '4h'):
        D = preparar(m, 20, 14, tf)
        for nome, spr in (('spread', 0.25), ('+comissao', 0.32), ('custo x2', 0.50)):
            df = rodar(D, **V111, spr=spr)
            r = {'tempo': tf, 'custo': nome, 'ops/ano': round(len(df) / 15.6)}
            for p, (a, b) in PER.items():
                x = periodo(df, a, b)
                r[p + ' R/op'] = round(x['er'], 3); r[p + ' ret%'] = round(x['ret'] * 100); r[p + ' dd%'] = round(x['dd'] * 100); r[p + ' pf'] = round(x['pf'], 2)
            rows.append(r); print(r, flush=True)
    pd.set_option('display.width', 300); print(pd.DataFrame(rows).to_string())
if __name__ == '__main__':
    main()
