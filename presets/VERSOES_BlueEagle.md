# Blue Eagle: histórico de versões (v0.10)

Robô 2 da Mesa (nome escolhido pelo dono em 17/12/2026). Um robô só, num gráfico qualquer, que opera
vários pares de forex com as regras do Blue Dragon 1.0 (= 0.10). Número mágico 20261220, comentário
`BlueEagle`, registro `Common\Files\MesaTrading\BlueEagle_<conta>.csv` (padrão da Mesa; o detalhe
leva `ativo <par>` e `pos <número>`).

## 0.10 (17/12/2026), não compilada, REPROVADA na simulação

Regras, iguais para todos os pares (nada otimizado por par):
- Vela H4 fechada passou a máxima das 20 anteriores = compra; a mínima = venda. Entra na abertura da vela seguinte.
- Stop 2 ATR(14) H4, alvo 3x o stop, gravados na ordem. Zero a zero quando uma vela H4 fecha 1x o risco a favor (+30 pontos).
- Uma posição por par. Risco 0,5% por operação.
- Travas da carteira: até 5 posições abertas e até 2 apostando na mesma moeda no mesmo sentido;
  perda do dia de 3% somando todos os pares; spread acima de 10% do stop não entra.

Pesquisa (`tools/pesquisa_blueeagle.py`, ticks Dukascopy 2011-2018 de 30 pares, M5, hora do servidor = Nova York + 7 h,
spread real de cada vela, comissão Razor US$7/lote, swap -1% ao ano do valor nos dois sentidos):

| | 2011-2014 (escolha) | 2015-2018 (conferência) |
|---|---|---|
| Média dos 30 pares, R por operação | -0,03R | -0,06R |
| Pares positivos | 11 de 30 | 6 de 30 |
| Os 11 positivos em 2011-14, depois | - | 2 seguiram positivos, média -0,05R |
| Carteira, todos os pares, sem travas, 0,5% | -75%, queda 80% | -85% |
| Carteira, 5 posições / 2 por moeda | +6%, queda 26% | -32%, queda 40% |
| Ouro (Blue Dragon, swap do Testador) | +0,06R | +0,04R |

- Antes de qualquer custo (sem spread, comissão e swap) a média dos pares fica em +0,01R: a regra não tem vantagem nesses pares nesse período. O ouro, na mesma conta, dá ~+0,13R antes do swap.
- Sem swap: 2015-18 -0,05R. Swap de -3% ao ano: -0,10R.
- Variantes iguais para todos os pares (D1 e canal 55) também não passaram: D1 canal 20 +0,01R em 2011-14 e -0,14R em 2015-18.
- Correlação mensal da carteira de forex com o Blue Dragon no ouro: 0,15. Diversificaria, se ganhasse.
- Viés de seleção: com 30 pares, uns 10 ficam positivos por sorte em qualquer metade. A correlação entre o resultado de cada par em 2011-14 e em 2015-18 foi 0,07 a 0,17: escolher pares pelo passado não funcionou.
- Limites: dados só até 2018; 2019-2026 não testado. O swap real muda com os juros de cada moeda; o Testador usa o swap de hoje.

Situação: reprovado. O código fica no repositório para um teste único no MT5 em 2019-2026, se o dono quiser
(preset `BlueEagle_Forex.set`, modo "OHLC em M1"). Só volta à fila se der PF >= 1,2 nas duas metades.
