# Blue Hawk: histórico de versões (v0.10)

Nome provisório. Rompimento de topo e fundo de swing do H1 no ouro, com ordens stop. Regras e código da Mesa,
a partir da ideia geral de robôs do mercado. Número mágico 20261227, registro `BlueHawk_<conta>.csv`.

## 0.10 (27/12/2026), compilou com 0 erros, REPROVADA no Testador

Regras: ordem no topo/fundo de swing mais próximo ainda não rompido (200 velas H1), stop 1 ATR(14), alvo 3 ATR,
stop móvel em ATR, uma posição por vez, risco 0,5%, fecha na sexta às 22h. Quatro variantes fixadas antes dos testes.
Régua: fator de lucro (FL) de 1,2 ou mais com cada operação US$0,50 por onça pior, nos ticks reais e nas duas metades do longo.

| Variante (pivô / stop móvel) | FL ticks reais, 28/08-25/12/2026 | FL mesmo período, ticks gerados | FL 2018-27/08/2026, ticks gerados | CAGR / queda do longo | FL com US$0,50 pior: reais, 1ª e 2ª metade do longo |
|---|---|---|---|---|---|
| A: 10 / 0,25 ATR | 0,74 | 1,17 | 1,60 | 13,9% / 5,2% | 0,65 / 0,77 / 1,43 |
| B: 5 / 0,25 ATR | 0,91 | 1,18 | 1,50 | 21,9% / 6,5% | 0,80 / 0,72 / 1,28 |
| C: 10 / 0,5 ATR | 0,62 | 0,74 | 1,29 | 10,5% / 8,8% | 0,57 / 0,76 / 1,32 |
| D: 5 / 0,5 ATR | 0,85 | 0,96 | 1,23 | 14,7% / 11,8% | 0,77 / 0,72 / 1,18 |

- O longo (0% de ticks reais) está inflado: entrada US$0,02 pior que o pedido, contra US$0,63 a 0,75 nos ticks reais.
- Trocar só o modelo de ticks no mesmo período tirou de US$1.006 a 2.440 de cada teste (depósito US$50 mil).
- Lição para os próximos robôs: ordem stop com saída de minutos só se avalia com ticks reais. A Pepperstone só os tem desde 28/08/2026 no Testador.
- Defeito conhecido: às 01:00 a ordem é recusada com mercado fechado em muitos dias de 2018-2024 e só é tentada na vela seguinte.

Situação: reprovado, não vai para a demo. Só volta com outra forma de entrar (ideia nova, começando pela simulação).
Arquivos dos testes: `testes_BlueHawk/*.ini`. Simulação: `tools/pesquisa_swing.py`.
