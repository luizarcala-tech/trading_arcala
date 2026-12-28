# Blue Dragon: histórico de versões

Versão atual: **1.14** (22/12/2026) = a 1.12 com o painel ajustado para o Mac e o registro do Testador em arquivo separado; regras e operações iguais. Na demo com o preset `Demo` (faixa F, risco base 0,75%). Os testes no MT5 abaixo, feitos com a 1.12, valem para a 1.13.

Regra: toda mudança no BlueDragon sobe a versão (`#property version`, `VERSAO`, cabeçalho) e ganha uma linha aqui.
Cópias de cada versão ficam na pasta do projeto em `robos/versoes/`. Os downloads levam a versão no nome.

| Versão | Data | O que mudou |
|---|---|---|
| 1.14 | 22/12/2026 | Só o registro: no Testador o CSV vai para `Testador_BlueDragon_<conta>.csv`, para não misturar com o da conta. A Mesa e o analista ignoram as linhas de teste que já estavam no arquivo. Regras iguais. |
| 1.13 | 21/12/2026 | Só visual: o painel mede a fonte de verdade (`TextGetSize`) para a altura das linhas, a largura do fundo e o tamanho dos botões. No Mac (MT5 com Wine) as letras saem maiores e as linhas ficavam umas sobre as outras. Regras, registro CSV e operações iguais à 1.12. |
| 1.12 | 20/12/2026 | Mão pela força da tendência (`InpModoMao`): força = (fechamento da vela do sinal − EMA200 H4) / ATR(14), a favor do sinal (×−1 nas vendas). Abaixo de `InpMaoLimite1` (2 ATR) usa `InpMaoFracaPct` (75%) do risco, até `InpMaoLimite2` (5 ATR) `InpMaoMediaPct` (100%), acima `InpMaoFortePct` (150%). A posição somada continua com 50% sobre a mão da sua faixa. O registro da entrada ganha `mao N% forca X ATR` (a Mesa e o analista conferem o lote com a mão). Com `InpModoMao` = fixa é a 1.11. Presets da 1.11 em `presets/v1.11_arquivo/`. Não compilada ainda. Pesquisa em `/mnt/project-files/robos/pesquisas/Risco_Tendencia_e_Stop_BD_2026-12-20.md` |
| 1.11 | 17/12/2026 | A 1.1 refeita com o histórico completo (2011-2026, sinais pelas velas H4 da corretora). Trava de lucro: quando uma vela fecha 1,25 vez o risco a favor, o stop sobe para a entrada + 0,5 vez o risco (`InpTravaR`, `InpTravaNivelR`). Risco da posição somada em % da primeira (`InpRiscoCamadaPct`, padrão 50). Padrões novos: `InpMaxPosicoes` 3 → 2 e `InpJuntarStops` ligado → desligado. Com 1 posição, trava 0 e juntar desligado = 1.0. Presets da 1.1 em `presets/v1.10_arquivo/`. Não compilada ainda. Pesquisa em `tools/pesquisa_bluedragon_111.py` |
| 1.1 | 17/12/2026 | Piramidar: até `InpMaxPosicoes` (3) posições no mesmo sentido; a nova só abre quando todas as abertas já estão no zero a zero, então só uma corre risco. `InpJuntarStops` (ligado): ao somar, o stop das antigas sobe até o stop da nova. Opções desligadas: zero a zero cobre o swap (`InpZeroCobreSwap`), saída por tempo (`InpDiasMax`), fechar na virada quem corre risco (`InpFecharVirada`), perda semanal (`InpPerdaSemanalPct`). Painel com várias posições, risco em dinheiro e quanto os stops perdem ou travam. CSV com `pos <número>` e resultado/swap/comissão em toda saída. Com 1 posição e as opções desligadas = 1.0. Compilou e rodou no MT5 do dono; o padrão foi reprovado (PF 1,06, queda 39%). Pesquisa em `tools/motor_bd11.py`, `tools/pesquisa_bluedragon_11.py` e `_11b.py` |
| 1.0 | 16/12/2026 | Lote A, partindo do código da 0.10 (as regras de entrada e saída são idênticas): tamanho da operação por risco %, alvo em US$ ou alvo em % (`InpModoTamanho`); perda do dia sobre o patrimônio do início do dia (`InpPerdaDiaPatrimonio`, desligada); sinal no tempo do gráfico (`InpTempo` = Atual, padrão H4 fixo) com trava `InpTempoMinimo` (H1); aviso na tela quando o lote fica abaixo do mínimo da corretora (`InpAvisoLote`). Não leva stop móvel, filtro EMA nem meta do dia. Não compilada ainda. Teste: `BlueDragon_v1.00_Teste.set` deve repetir a 0.10 |
| 0.12 | 16/12/2026 | O sinal, o ATR e a EMA seguem o tempo do gráfico (`InpTempo` = Atual), como no RedDragon. Trava `InpTempoMinimo` (padrão H1): abaixo dela o robô não abre, porque em M5 a simulação zerou a conta e em M15/M30 a queda passou de 30%. Preset novo `H4Fixo` (sinal sempre no H4). Pesquisa em `tools/pesquisa_bluedragon_012.py` |
| 0.11 | 16/12/2026 | Tamanho da operação por risco %, por alvo em US$ ou por alvo em % (`InpModoTamanho`); meta do dia em % ou US$ (fecha e pausa até o dia seguinte; desligada por padrão porque piorou os testes); perda e meta do dia medidas sobre o patrimônio do início do dia; filtro EMA200 do H4 ligado; stop móvel de 4 ATR depois do zero a zero ligado; zero a zero cobre o swap já pago; botão Retomar libera a meta/perda do dia; painel mais largo. Presets `Padrao`, `AlvoUSD`, `MetaDia`, `Conservador`, `Classico010`. Pesquisa em `tools/pesquisa_bluedragon_011.py` |
| 0.10 | 16/12/2026 | Primeira versão: rompimento do canal de 20 velas H4, stop 2 ATR, alvo 3x o stop, zero a zero em 1x o risco, stop móvel opcional, lote pelo risco (1%), travas, painel e CSV. Compilou e rodou no Testador do usuário (01/11 a 15/12/2026: 9 operações, fator de lucro 1,19, +1,0%) |

## 1.14: teste de robustez (28/12/2026)

Os 6 testes de `tools/robustez_bd.py`, com a régua escrita antes de rodar (simulação 2011-2026 e operações do Testador 2017-2026, preset Demo):

| Teste | Resultado | Veredito |
|---|---|---|
| Walk-forward (treino 4 anos, prova 1 ano) | 8 de 11 anos no lucro, 4,8% ao ano, 51% do treino (33% a 47% com outros treinos) | No limite |
| Monte Carlo | 2,4% de chance de prejuízo, queda do pior 5% = 30% | Passou |
| Parâmetro (todos até ±20%) | 1.000 de 1.000 lucram, mediana 6,5% ao ano contra 9,3% | Passou |
| Preço (ruído de 10% do ATR) | 100% lucram, mediana 5,8% ao ano; 1 hora de diferença na vela H4 derruba para 3,6% a 3,9% | Passou |
| Só entrada | ganha de 99,6% das entradas sorteadas com a saída do robô; 48% a 93% sem stop nem alvo | No limite |
| Só saída | ganha de 98,4% das saídas sorteadas | Passou |

Expectativa realista: 5% a 6,5% ao ano, com queda de 30% dentro do normal. Nada muda no robô.

## 1.14 com ticks reais (27/12/2026)

XAUUSD H4, 28/08 a 25/12/2026, US$50 mil, preset Demo, conta sem swap no dia do teste. Arquivos em `testes_BlueDragon/`.

| Modelo | Lucro | Fator de lucro | Queda do patrimônio | Operações |
|---|---|---|---|---|
| Ticks reais | US$1.346,15 | 1,40 | 4,79% | 25 |
| Ticks reais com atraso aleatório | US$1.166,66 | 1,33 | 4,81% | 26 |
| Ticks gerados | US$1.368,86 | 1,41 | 4,81% | 25 |
| 1 minute OHLC | US$1.371,82 | 1,41 | 4,81% | 25 |

- As 25 operações são as mesmas nos três modelos sem atraso. Nos ticks reais, stops e alvos saíram em média US$0,29 por onça pior que o pedido (máximo US$2,81).
- Conclusão: a execução não derruba o robô, como derrubou o Blue Hawk. São 25 operações em quatro meses: não prova o lucro. Quatro alvos somam US$3.963; o resto perdeu US$2.617.
- Com as taxas de swap dos testes antigos o lucro nos ticks reais iria a US$1.417, porque o período foi quase todo de vendas. No teste longo o swap pesa contra (+182% sem, +96% com).

## Como usar (resumo)

1. Copie `BlueDragon_v1.10.mq5` para `MQL5\Experts` (Arquivo → Abrir pasta de dados), abra no MetaEditor e compile (F7).
2. Tire a versão anterior do gráfico antes de ligar a 1.1 (todas usam o mesmo número mágico). A 1.1 continua cuidando de uma posição aberta pela 1.0.
3. Para usar um preset: na aba Entradas (ou Parâmetros do Testador), clique em "Carregar" e escolha o `BlueDragon_v1.10_*.set`.
4. Testador: XAUUSD, tempo **H4** (o tempo escolhido no Testador vira o tempo do sinal), "Cada tick baseado em ticks reais" (ou "OHLC em M1"), depósito 50000 USD, alavancagem 1:200, lucro em pips desmarcado, de 01/01/2019 a 15/12/2026.
5. Só depois de passar no Testador: 3 meses em demo antes de dinheiro real.

## Parâmetros novos da 0.11

| Parâmetro | Padrão | O que faz |
|---|---|---|
| `InpModoTamanho` | Risco % | Risco % = perde `InpRiscoPct` no stop. Alvo em US$ = ganha `InpAlvoUSD` no alvo. Alvo em % = ganha `InpAlvoPct` do saldo no alvo. O robô calcula lote e stop sozinho |
| `InpAlvoUSD` | 1500 | Ganho de cada operação no modo alvo em US$. O risco no stop é esse valor dividido por `InpAlvoRR` |
| `InpAlvoPct` | 3,0 | Ganho de cada operação no modo alvo em %, sobre o saldo |
| `InpMetaDiaPct` / `InpMetaDiaUSD` | 0 / 0 | Meta do dia. Ao atingir, fecha a posição e pausa até o dia seguinte. 0 = desligada |
| `InpPerdaDiariaPct` | 3,0 | Perda do dia que fecha e pausa, medida sobre o patrimônio do início do dia |
| `InpFiltroEMA` / `InpEMAPeriodo` | sim / 200 | Compra só acima da EMA200 do H4, venda só abaixo |
| `InpTrailATR` | 4,0 | Depois do zero a zero, o stop acompanha o preço a 4 ATR do fechamento |
| `InpZeroCobreSwap` | sim | O zero a zero sobe a folga para cobrir o swap já pago |

## Parâmetros novos da 0.12

| Parâmetro | Padrão | O que faz |
|---|---|---|
| `InpTempo` | Atual | Tempo do sinal. Atual = o tempo do gráfico onde o robô está. Pode fixar um tempo (ex.: H4) |
| `InpTempoMinimo` | H1 | Abaixo deste tempo o robô não abre posições. Atual = sem mínimo |

Resultado das regras da 0.11 por tempo gráfico (2011-2018, fuso +2h, risco 1%, sem swap): M5 -0,05R (zerou a conta), M15 +0,05R (queda 34%), M30 +0,08R (queda 32%), H1 +0,10R (queda 16%), H2 +0,11R (queda 15%), H4 +0,15R (queda 12%), D1 0,00R.

## Testes no MT5 do usuário (Testador, Pepperstone, H4, 01/01/2017 a 15/12/2026, US$500 mil, risco 1%, 2% de ticks reais)

| Versão / preset | Resultado | Fator de lucro | Queda máx do saldo | Operações | Por operação | 2019-2025 |
|---|---|---|---|---|---|---|
| 0.10 (= preset `Classico010`) | +51,5% | 1,16 | 22,7% | 496 | +0,10R | +0,11R |
| 0.12 preset `Padrao` | +14,2% | 1,06 | 30,3% | 437 | +0,05R | +0,03R |

Cada uma foi melhor em 5 dos 10 anos: a 0.12 perdeu menos em 2018, 2019 e 2022 e ganhou mais em 2025 e 2026, mas a 0.10 ganhou muito mais nos anos bons (2020: +23,9% contra +5,5%; 2021: +7,0% contra -9,9%). Nas operações que as duas fizeram, o stop móvel de 4 ATR trocou 11 alvos de +3R por saídas de ~+0,1R; o filtro EMA200 tirou 166 entradas da 0.10 (média -0,04R) e abriu 107 outras (média -0,19R). Na simulação 2011-2018 as duas empatavam (+56% e +58%). Conclusão: usar o preset `Classico010` até um teste mostrar o contrário. Leitura dos relatórios: `ler_relatorio.py` na pasta `robos/painel/` do projeto.

## Testes da 0.10 (16/12/2026)

A 0.10 é a versão de referência (a melhor no Testador). Os presets de teste ficam em `presets/testes_v0.10/` e usam o `BlueDragon_v0.10.mq5` original, sem mudar o código. Instruções e critérios em `presets/testes_v0.10/LEIAME_Testes_BlueDragon_v0.10.md`.

## Parâmetros novos da 1.0

| Parâmetro | Padrão | O que faz |
|---|---|---|
| `InpModoTamanho` | Risco % | Risco % = perde `InpRiscoPct` no stop. Alvo em US$ = ganha `InpAlvoUSD` no alvo (risco = alvo / `InpAlvoRR`). Alvo em % = ganha `InpAlvoPct` do saldo no alvo. O robô calcula o lote. Recusa a entrada se o risco passar de 5% do saldo |
| `InpPerdaDiaPatrimonio` | não | A perda do dia (`InpPerdaDiariaPct`) é medida sobre o patrimônio do primeiro tick do dia, com a posição aberta. Desligada = como a 0.10 |
| `InpTempo` / `InpTempoMinimo` | H4 / H1 | Atual = o tempo do gráfico. Abaixo do mínimo o robô nem liga (mensagem no Diário). Atual no mínimo = sem trava |
| `InpAvisoLote` | sim | Alerta na tela (no Testador, só no Diário) quando o lote calculado fica abaixo do mínimo, dizendo quanto o lote mínimo arrisca |

## Teste da 1.0 (um preset só)

Rode `BlueDragon_v1.00_Teste.set` no mesmo período e depósito dos testes da 0.10 (XAUUSD, **H4**, 01/01/2017 a 15/12/2026, US$500 mil, Forward Não). Ele liga todas as novidades do lote A em modo equivalente (alvo 3% com alvo 3x = risco 1%; tempo Atual = H4; perda do dia sobre patrimônio). Esperado: as mesmas operações e o mesmo resultado do Teste0_Base da 0.10 (496 operações, +51,5%, PF 1,16, queda 22,7%). Pode haver pouca diferença se a perda do dia por patrimônio disparar em algum dia. Diferença grande = defeito, corrigir antes da 1.1.

## Preteste arrojado da 1.0 (antes de definir a 1.1)

Preset `BlueDragon_v1.00_Preteste.set`: otimiza canal (10 a 60), período do ATR (10 a 20), stop (1,5 a 3 ATR), alvo (2 a 5x) e zero a zero (0 = desligado, até 2x), 1440 combinações, risco fixo em 1%. Como rodar:
1. Estratégia: BlueDragon_v1.00, XAUUSD, H4, 01/01/2017 a 15/12/2026, depósito US$500 mil, Forward 1/2 (Não = sem separar as metades).
2. **Otimização: Algoritmo genético** (testa só uma parte das 1440 e usa os núcleos em paralelo). Marque "Complexo máx" ou "Fator de recuperação máx" como critério.
3. Carregue o preset (aba Parâmetros de entrada, Carregar). Os parâmetros marcados com o visto serão otimizados.
4. Quando acabar, exporte as abas de resultado e de forward (ou mande print) e me envie.
Como leio: só vale combinação que melhora as duas metades (2017-2021 e 2022-2026), com PF acima de 1,2 e queda abaixo de 20%, e cujas combinações vizinhas também sejam boas (resultado isolado é sorte). Quanto mais parâmetros otimizados, maior o risco de ajustar ao passado; por isso o preteste só indica direções para a 1.1, e cada candidato precisa de teste separado depois.

## Triagem em simulação no lugar da otimização do MT5 (17/12/2026)

O MT5 do dono travou na otimização, então a grade foi rodada na simulação (`tools/pesquisa_bluedragon_grade10.py`: 320 combinações de canal 10-60, stop 1,5-3 ATR, alvo 2-5x e zero a zero 0-2x; 2011-14 contra 2015-18, 4 fusos, com swap). Base (20/2/3/1): +0,063R e +0,080R. Padrões: canal maior e stop menor ajudam (stop 1,5 a melhor média, 2,5 e 3 pioram, o que concorda com o Teste2a_Stop25 do MT5); zero a zero em 1x é o melhor valor médio; alvo 4x ou 5x só ajuda com canal 60. Só 101 das 320 combinações foram positivas nas duas metades. Candidatos para teste no MT5 (um por vez, 2017-2026, US$500 mil, H4): `Cand1` canal 60/stop 1,5/alvo 4/zero 1 (+0,153R e +0,152R, 247 operações), `Cand2` canal 40 (+0,147R e +0,089R), `Cand3` canal 60 com stop 2 (+0,096R e +0,101R). Aviso: escolha feita em grade, então os números têm viés; o MT5 decide.

## Parâmetros novos da 1.1

| Parâmetro | Padrão | O que faz |
|---|---|---|
| `InpMaxPosicoes` | 3 | Máximo de posições ao mesmo tempo. Uma nova só abre com um sinal novo no mesmo sentido e com todas as abertas já no zero a zero. 1 = como a 1.0. Em conta netting o robô usa 1 |
| `InpJuntarStops` | sim | Quando soma uma posição, sobe (compra) ou desce (venda) o stop das antigas até o stop da nova |
| `InpZeroCobreSwap` | não | O stop do zero a zero fica acima da entrada o bastante para cobrir o swap já pago, e anda a cada vela conforme o swap cresce |
| `InpDiasMax` | 0 | Fecha a posição depois de X dias corridos (0 = desliga) |
| `InpFecharVirada` | não | Na virada do dia do servidor, fecha as posições que ainda não chegaram ao zero a zero |
| `InpPerdaSemanalPct` | 0 | Perda da semana (fechado + aberto, sobre o saldo de segunda 00:00) que fecha tudo e pausa até a segunda seguinte |

## Pesquisa da 1.1 (17/12/2026)

1. **Swap do Testador**, medido no relatório da 1.0: compra -US$74,8 por lote por noite, venda +US$26,4, triplo na virada de quarta para quinta, fim de semana cobrado uma vez. O Testador usa o swap de hoje para 2017-2026 inteiro; com o ouro a US$1.200-1.800 (2017-2021) o stop era curto e esse swap pesava muito mais em R do que pesou de verdade. Parte do resultado fraco de 2017-2021 vem disso.
2. **Motor novo** (`tools/motor_bd11.py`): hora do servidor com horário de verão (Nova York + 7 h), spread pelo preço, swap como o Testador. Calibrado: em 2026, 46 de 46 operações da 1.0 iguais às do Testador (R a 0,001); em 2017-18 (Dukascopy contra Pepperstone) 49 de 70 iguais.
3. **Ideias testadas** (`tools/pesquisa_bluedragon_11.py` e `_11b.py`; 2011-14 | 2015-18 | 2026, risco 1%, swap proporcional ao preço, que é o mais perto da vida real):

| Regra | R por operação | 2011-18 | Queda | 2026 |
|---|---|---|---|---|
| 1.0 | +0,12 / +0,10 | +42% | 18% | +13% |
| Piramidar 2 | +0,15 / +0,16 | +101% | 21% | +21% |
| Piramidar 3 | +0,15 / +0,16 | +106% | 22% | +21% |
| **Piramidar 3 + juntar stops (1.1)** | **+0,16 / +0,27** | **+196%** | **24%** | **+24%** |
| Piramidar 3 + juntar + cobre swap | +0,16 / +0,28 | +202% | 24% | +24% |
| Piramidar 3 + juntar + 10 dias | +0,20 / +0,23 | +200% | 19% | +30% |
| Piramidar 3 + juntar + virada | +0,09 / +0,05 | +72% | 9% | +13% |
| Cobre swap sozinho (contínuo) | +0,13 / +0,11 | +48% | 18% | +11% |

Robustez: com as velas H4 deslocadas 1 hora para cada lado (outro fuso de corretora), piramidar 3 + juntar ganhou da 1.0 no total nos 6 cenários (3 fusos × swap proporcional/Testador) e na relação lucro/queda; por operação, perdeu da 1.0 só em 2011-14 com o fuso +1 h. Piramidar 4 = piramidar 3. Ano a ano, a 1.1 aumenta os anos bons (2013: +41% contra +11%) e piora um pouco os ruins (2012: -15% contra -6%; 2014: -8% contra +3%). Com o mesmo risco, a queda sobe ~6 pontos; com risco 0,75% a queda fica como a da 1.0 (18%) e o lucro continua bem maior (+131% contra +42% em 2011-18). Saída por tempo de 7 a 12 dias reduz a queda em todos os fusos, mas piora 2015-18; fica como opção (Teste 3). Cobre swap teve efeito misto; fica como opção (Teste 5).
Viés: as ideias foram vistas nos três períodos ao mesmo tempo, e 2019-2025 não tem dados fora do MT5. O Testador decide.

## Testes da 1.1 no MT5 (um preset por vez)

XAUUSD, **H4**, 01/01/2017 a 15/12/2026, depósito US$500 mil, mesmo modelo de ticks do teste da 1.0, Forward Não. Ordem:
1. `BlueDragon_v1.10_Teste1_Recomendado.set` (principal). Aprovar se PF >= 1,2 e melhor que a 1.0 nas duas metades (2017-21: 1.0 +0,087R, PF 1,11; 2022-26: 1.0 +0,115R, PF 1,21).
2. `BlueDragon_v1.10_Teste0_Igual10.set`: tem que repetir a 1.0 (496 operações, +266 mil, PF 1,17). Confere o código novo.
3. Opcionais: `Teste2_SemJuntar`, `Teste3_Tempo10`, `Teste4_Virada`, `Teste5_CobreSwap`.
Conta demo: `BlueDragon_v1.10_Demo.set` (regras do Teste 1, CSV ligado). Precisa de conta hedge.

## Resultado no MT5: Teste1_Recomendado REPROVADO (17/12/2026)

A 1.1 compilou e rodou (H4, 2017 a 15/12/2026, US$500 mil, 2% de ticks reais, alavancagem 1:500). Resultado: +US$143,6 mil (+29%), PF 1,06, queda 39,4% (do pico de fev/2021 ao fundo de set/2023), 766 operações. A 1.0 no mesmo teste: +US$266 mil, PF 1,17, queda 22,3%. Pior nas duas metades: 2017-21 +0,068R e PF 1,04 (1.0: +0,078R, PF 1,10); 2022-26 +0,057R e PF 1,09 (1.0: +0,126R, PF 1,23).
- Posição 1: +0,094R por operação (433). Posições somadas: 2ª +0,029R (246), 3ª 0,00R (87). Somar posição não acrescentou nada.
- Saídas em grupo (2 ou mais posições no mesmo stop juntado): 147 vezes, -76R no total. Juntar stops faz todas saírem juntas no recuo.
- A simulação acertou os anos que ela tinha: 2017 (+27,5R simulado contra +23,6R no MT5), 1º semestre de 2018 e 2026 (+23,7R contra +25,8R). O erro veio de 2019-2025, anos sem dados fora do MT5: ali as posições somadas perderam 16,7R (2021: -16,5R; 2025: -10,5R).
- Lição: sem 2019-2025 na simulação, uma ideia pode passar por sorte do período. Próximas versões só depois de ter esses anos no motor (exportar M5 do XAUUSD 2019-2025 do MT5).
Próximo: `Teste2_SemJuntar` (até 3 posições sem juntar stops) mostra se o problema é só juntar os stops. Enquanto isso, a demo segue com a 1.0 (ou a 1.1 com o preset `Teste0_Igual10`, depois de conferir que ele repete a 1.0). Pareamento das posições do relatório: `/mnt/project-files/robos/painel/parear_posicoes.py`.

## Roteiro da 1.1 (lotes B e C; dono pediu em 16/12/2026) — entregue na 1.1 em 17/12/2026: itens 1, 4 e 5 viraram opções; o item 2 ficou coberto pelo item 1; o item 3 foi reprovado (Cand1 no MT5) e saiu

Cada item entra desligado, é ligado um por vez, e só fica o que melhorar 2017-2021 e 2022-2026 (PF >= 1,2, queda < 20%).
1. Zero a zero cobrindo o swap já pago (na 0.12 levou a saída de -0,08R para +0,01R).
2. Evitar segurar posição na noite do swap triplo, ou limitar o swap pago (hipótese; checar o dia do swap triplo do ouro na Pepperstone).
3. Valores de zero a zero (1,5/2), canal (30/55) e alvo (2,5/4), conforme os testes da 0.10 que faltam (stop móvel e stop 2,5 ATR já reprovados).
4. Painel com risco em US$ da operação aberta; perda semanal máxima.
5. **Fechar na virada do dia** (`InpFecharViradaDia`: não / tudo / só quem ainda corre risco), desligado por padrão. Backlog pedido pelo dono em 16/12/2026; simulação mostra menos queda e, com swap alto, mais retorno. Detalhes abaixo.
Fora: stop móvel 4 ATR, filtro EMA200, meta do dia.
Gatilho em 75% do alvo (ideia do dono, simulada em `tools/pesquisa_bluedragon_gatilho.py`): levar o stop para a entrada não muda nada (o zero a zero em 1R já protege; só 12 de 94 operações que chegaram a 75% não bateram o alvo, nenhuma com perda de -1R). Esticar o alvo 25% (3,75R) deu +0,145R contra +0,133R por operação, mas com menos operações (314 contra 359) e retorno médio menor (+51% contra +56%), e melhor em só 2 de 4 fusos. Não entra na 1.1, a menos que o dono peça como opção.
Fechar na virada do dia (ideia do dono, `tools/pesquisa_bluedragon_virada.py`, simulação 2011-18 + 2026): sem swap piora o retorno (+56% base; +30% fechando tudo; +46% fechando só quem ainda corre risco) mas reduz a queda (19% para 13%). Com o swap do MT5 do dono (compras -0,0435R/noite, vendas +0,0132R/noite, média 2017-26, provavelmente alto demais para 2011-16) a base cai para +25% (queda 27%) e fechar só quem corre risco dá +42% (queda 13%). Reentrada na vela de 00:00 dobra as operações (710 contra 359). Candidato à 1.1 como opção desligada (`InpFecharViradaDia`), a confirmar no MT5.
Sinal no M15 (muitas operações por dia; `tools/pesquisa_bluedragon_m15.py`, simulação 2011-18 + 2026, regras da 0.10, risco 1%): canal 20 dá ~3,3 operações/dia e +0,023R por operação, queda 51%, e passa a negativo com custo dobrado (-0,001R, -45%); fechar na virada piora (-69%). Canal 60: +0,054R, ~2/dia, +238% com queda 32% (canal escolhido depois de olhar vários, então com viés; custo dobrado não testado no canal 60). H4: +0,071R com swap, queda 27%. Conclusão: o custo por operação decide; M15 só vale para teste em demo com risco pequeno (0,25-0,5%), e a opção de H1/H2 (+0,10R a +0,11R na simulação anterior) é mais promissora.

## Versão 1.11: a 1.1 refeita com o histórico completo (17/12/2026)

**Por que refazer.** A 1.1 foi escolhida sem os anos 2019-2025 e perdeu no Testador exatamente nesses anos. Agora o motor (`tools/motor_bd11.py`, `dados_completo`) tem o ouro de mai/2011 a 17/12/2026 sem buracos:
- 2011-2016: ticks Dukascopy (os mesmos de antes);
- 2017 a 22/07/2025: velas M1 públicas no formato HistData (repositório github.com/tiumbj/M1_XAUUSD), em hora de Nova York com horário de verão; servidor = NY + 7 h. Conferido: diferença mediana de US$0,04-0,06 contra a Dukascopy em 2017 e de US$0,23 contra o M5 do MT5 em 2025;
- 22/07/2025 a 17/12/2026: export M5 do MT5 do dono (o export parou em ~100 mil barras, o limite de barras do gráfico);
- velas H4 exportadas do MT5 do dono (desde fev/2016): sinal, ATR e fechamento iguais aos do Testador.
O M5 completo fica em `/mnt/project-files/robos/dados/XAUUSD_M5_servidor_2011-2026.csv.gz` (só preços).

**Conferência com o Testador (2017 a 15/12/2026).** 1.0: 450 das 496 entradas iguais, diferença mediana de R 0,004, 42R no motor contra 50,9R no MT5 (o motor é um pouco pessimista). 1.1 antiga: 705 posições casadas com as do Testador, diferença total -1,7R; o motor também reprova a 1.1 em 2019-2026 (+30%, queda 37%).

**Escolha (2.000 combinações; 2011-2018 escolhe, 2019-2026 confere; também as metades 2017-21 e 2022-26).**
- Escolher só por 2011-2018 levaria de novo a 3 posições + juntar stops: é o melhor ali e um dos piores depois. Foi o erro da 1.1.
- Juntar stops ganha em 2011-18 e perde em 2019-26 em todos os canais. 3 posições não melhoram 2019-26. Canal 30, 40 e 55 perdem em 2017-21.
- 2 posições sem juntar ganham da 1.0 nas quatro janelas. Com a somada a 50% do risco, a queda fica igual ou menor.
- A trava de lucro melhora a 1.0 e as 2 posições em quase todos os níveis testados (1,25 a 2R; +0,25 a +0,75R). 1,25 → +0,5R foi o melhor no período todo (escolha com viés); o melhor só em 2011-18 (1,25 → +0,75R) também ganha da 1.0 em 2019-26.
- Saída por tempo (10 dias) e zero a zero cobrindo swap: misto, ficaram desligados.

**Resultado no motor (swap do Testador, risco 1%):**

| Janela | 1.0 | 1.11 (Teste1) | Só a trava (Teste2) | 2 posições sem trava (Teste3) | Agressivo (Teste4) |
|---|---|---|---|---|---|
| 2011-2018 | +19%, queda 20% | +55%, queda 22% | +32%, queda 20% | +36%, queda 21% | +65%, queda 24% |
| 2019-2026 | +46%, queda 21% | +67%, queda 16% | +58%, queda 16% | +49%, queda 21% | +90%, queda 23% |
| 2017-2021 | +8%, queda 24% | +24%, queda 16% | +10%, queda 22% | +17%, queda 15% | +20%, queda 20% |
| 2022-2026 | +32%, queda 18% | +49%, queda 13% | +46%, queda 14% | +35%, queda 14% | +70%, queda 16% |
| 2017-2026 (janela do MT5) | +43%, queda 24%, PF 1,14 | +85%, queda 16%, PF 1,22 | +61%, queda 22%, PF 1,18 | +57%, queda 21%, PF 1,16 | +105%, queda 23%, PF 1,21 |

Com swap proporcional ao preço e com custo dobrado (spread US$0,50), a 1.11 também ganha da 1.0 nas quatro janelas. Ano a ano (2012-2026) a 1.11 ganha em 9 de 15 anos; perde em 2012, 2014, 2015, 2020, 2021 e 2024 (a maior diferença: 2020, +15% contra +22%).

**Testes no MT5** (XAUUSD, H4, 01/01/2017 a 15/12/2026, US$500 mil, mesmo modelo de ticks, Forward = Não), um por vez:
1. `Teste0_Igual10`: tudo de novo desligado; tem que repetir a 1.0 (496 operações, +53%).
2. `Teste1_Recomendado`: a 1.11. Aprovar se PF >= 1,2 e melhor que a 1.0 nas duas metades.
3. Opcionais, para separar o efeito de cada peça: `Teste2_SoTrava`, `Teste3_DuasSemTrava`, `Teste4_Agressivo` (somada com risco cheio).

## Resultado no MT5: 1.11 Teste1_Recomendado (17/12/2026)

H4, 01/01/2017 a 15/12/2026, US$500 mil, 2% de ticks reais: **+US$304 mil (+61%), PF 1,166, queda do saldo 21,4% (patrimônio 23,1%), 721 posições.** A 1.0 no mesmo teste: +US$266 mil (+53%), PF 1,169, queda 22,3% (23,0%).
- Mais lucro com o mesmo risco, nas duas metades: 2017-21 +US$83 mil contra +73 mil; 2022-26 +221 mil contra +193 mil; PF igual nas duas. Não passa no PF >= 1,2 (a 1.0 também não). Ano a ano: 5 x 5.
- A simulação previa +85% e PF 1,22: errou para cima (motor 68,7R contra 55,8R no MT5; a 1.0 no motor fica 9R abaixo do MT5).
- De onde veio a diferença para a 1.0 (+4,9R): trava de lucro +2,8R (71 zero a zero viraram +0,5R; 14 alvos viraram +0,5R); posição somada +12,8R (297 posições, +0,086R cada sobre o próprio risco); 54 entradas que a 1.0 fazia com risco cheio a 1.11 fez com meio risco porque havia uma posição sobrando (-7,6R); 54 bloqueadas (+5R, a 1.0 perdeu nelas).
- Fase: demo (o dono pôs a 1.11 na demo em 17/12). Referência do analista trocada para as 721 posições deste teste. Opcional: `Teste4_Agressivo` (somada com risco cheio).

## Versão 1.12: mão pela força da tendência (20/12/2026)

Ideia da pesquisa de vencedoras e perdedoras (20/12): as operações a favor de uma tendência forte (preço longe da EMA200 H4, medido em ATR) rendem mais por R. Em vez de filtrar (o que já falhou várias vezes), a 1.12 muda só o tamanho da mão.

**Resultado no motor (2011-2026, swap do Testador), CAGR / queda máxima:**

| Variante | 2011-2026 | 2017-2026 |
|---|---|---|
| 1.11 (fixa 1%) | 6,3% / 22% | 6,4% / 16% |
| Fixa 1,25% (controle) | 7,7% / 27% | não medido |
| Faixas B 0,75/1/1,5% | 9,4% / 24% | 8,5% / 24% |
| Faixas D 0,5/1/1,5% | 9,7% / 25% | não medido |
| Faixas F 0,5/1/2% | 12,4% / 31% | 10,6% / 31% |

Nas 721 posições reais do Testador da 1.11 (pesando cada uma pela faixa, 2017-21 / 2022-26): 1.11 19,8R / 36,0R; B 25,6R / 50,4R; D 21,6R / 53,2R. O controle "fixa 1,25%" serve para separar o efeito das faixas do simples aumento de risco médio. Cuidado: a ideia saiu do garimpo das mesmas operações; só o Testador confirma.

**Testes no MT5** (XAUUSD, H4, 01/01/2017 a 15/12/2026, US$500 mil, mesmo modelo de ticks, lucro em pips DESMARCADO, Forward = Não), um por vez:
1. `Teste0_Igual111`: mão fixa 1%; tem que repetir a 1.11 (721 posições, +61%).
2. `Teste1_FaixasB`: o principal.
3. `Teste2_Fixo125`: controle (risco fixo 1,25%).
4. `Teste3_FaixasF` (agressivo) e, opcional, `Teste4_FaixasD`.

Aprovar só se for melhor que a 1.11 nas duas metades (2017-21 e 2022-26), PF >= 1,2, queda aceitável e melhor que o controle fixo 1,25% com queda parecida. Comparar também o CAGR.

### Resultado no MT5: 1.12 Teste0_Igual111 (20/12/2026)
H4, 01/01/2017 a 15/12/2026, US$50 mil, 2% de ticks reais, mão fixa: +US$30,8 mil (+61,6%, CAGR ~4,9%/ano), PF 1,166, queda do saldo 21,2% (patrimônio 22,9%), 721 posições. As 721 entradas são as mesmas da 1.11 (diferença total -0,4R, arredondamento do lote): o código da 1.12 com a mão fixa repete a 1.11. Os próximos testes usam o mesmo depósito de US$50 mil para comparar com este.

### Resultado no MT5: 1.12 Teste1_FaixasB (20/12/2026)
H4, 2017 a 15/12/2026, US$50 mil, 2% de ticks reais, as mesmas 721 posições: **+US$46,1 mil (+92,3%, CAGR 6,8%/ano), PF 1,231, queda do saldo 29,5% (patrimônio 31,1%).** Teste0 (= 1.11): +61,6% (4,9%/ano), PF 1,166, queda 21,2%.

| Metade | 1.11 (Teste0) | Faixas B |
|---|---|---|
| 2017-2021 | +US$9,5 mil (+19,1%), PF 1,11 | +US$12,6 mil (+25,1%), PF 1,14 |
| 2022-2026 | +US$21,3 mil (+35,7%), PF 1,22 | +US$33,6 mil (+53,7%), PF 1,31 |

Melhor nas duas metades e PF >= 1,2 no total, mas a queda sobe 8 pontos; lucro/queda 3,1 contra 2,9 (quase o mesmo). Anos: 2021 -4,6 mil (x -2,1) e 2022 -7,7 mil (x -4,4) pioram; 2017 e 2018 menores. Antes de aprovar falta o controle `Teste2_Fixo125` (mesmo risco médio maior, sem faixas).

### Resultado no MT5: 1.12 Teste2_Fixo125, controle (20/12/2026)
Mesmas condições, risco fixo 1,25%: +US$38,9 mil (+77,8%, CAGR 6,0%/ano), PF 1,161, queda 26,2% (patrimônio 28,1%). 2017-21 +US$11,7 mil (+23,3%), PF 1,10; 2022-26 +US$27,2 mil (+44,2%), PF 1,21.

| | 1.11 (1%) | Fixo 1,25% | Faixas B |
|---|---|---|---|
| Total / CAGR | +61,6% / 4,9% | +77,8% / 6,0% | +92,3% / 6,8% |
| Queda do saldo | 21,2% | 26,2% | 29,5% |
| Lucro / queda | 2,9 | 3,0 | 3,1 |
| PF total | 1,166 | 1,161 | 1,231 |
| PF 2017-21 / 2022-26 | 1,11 / 1,22 | 1,10 / 1,21 | 1,14 / 1,31 |

As faixas B ganham do controle nas duas metades e no PF (com risco fixo o PF não muda; com as faixas sobe nas duas metades): o tamanho maior cai mais nas operações boas. A vantagem por unidade de queda é pequena (3,1 x 3,0). Cuidado: a ideia das faixas saiu da análise de operações que incluem este período.

### Resultado no MT5: 1.12 Teste3_FaixasF (20/12/2026)
Mão 50% / 100% / 200%, US$50 mil: **+US$64,4 mil (+128,7%, CAGR 8,7%/ano), PF 1,298, queda do saldo 37,0% (patrimônio 39,0%).** 2017-21 +US$15,8 mil (+31,5%), PF 1,17; 2022-26 +US$48,6 mil (+73,9%), PF 1,39. Anos: 2017 -1,3 mil, 2021 -7,2 mil, 2022 -11,3 mil.

| | 1.11 | Fixo 1,25% | Faixas B | Faixas F |
|---|---|---|---|---|
| CAGR | 4,9% | 6,0% | 6,8% | 8,7% |
| Queda | 21,2% | 26,2% | 29,5% | 37,0% |
| Lucro / queda | 2,9 | 3,0 | 3,1 | 3,5 |
| PF 2017-21 / 2022-26 | 1,11 / 1,22 | 1,10 / 1,21 | 1,14 / 1,31 | 1,17 / 1,39 |

Quanto mais forte a faixa, maior o PF nas duas metades. A queda de 37% é alta demais com risco 1%. Preset novo `Teste5_FaixasF075`: a F com risco base 0,75% (0,375% / 0,75% / 1,5%), para ver a eficiência da F com queda perto da B.

### Resultado no MT5: 1.12 Teste4_FaixasD (21/12/2026)
Mão 50% / 100% / 150%, US$50 mil: +US$45,2 mil (+90,4%, CAGR 6,7%/ano), PF 1,263, queda 30,4% (patrimônio 31,6%). 2017-21 +US$10,4 mil (+20,9%), PF 1,14; 2022-26 +US$34,8 mil (+57,5%), PF 1,37. Lucro/queda 3,0: igual à faixa B na prática (B: +92,3%, queda 29,5%, 3,1), com 2017-21 pior. Não acrescenta. Falta o `Teste5_FaixasF075`.

### Resultado no MT5: 1.12 Teste5_FaixasF075 (21/12/2026)
Risco base 0,75% com mão 50/100/200% (0,375% / 0,75% / 1,5%), US$50 mil: **+US$47,6 mil (+95,3%, CAGR 7,0%/ano), PF 1,318, queda do saldo 29,0% (patrimônio 30,7%).** 2017-21 +US$12,0 mil (+24,0%), PF 1,18; 2022-26 +US$35,6 mil (+57,5%), PF 1,43.

| Teste (US$50 mil, 2017-2026) | CAGR | Queda | Lucro / queda | PF | PF 2017-21 / 2022-26 |
|---|---|---|---|---|---|
| 1.11 (Teste0) | 4,9% | 21,2% | 2,9 | 1,166 | 1,11 / 1,22 |
| Fixo 1,25% | 6,0% | 26,2% | 3,0 | 1,161 | 1,10 / 1,21 |
| Faixa B | 6,8% | 29,5% | 3,1 | 1,231 | 1,14 / 1,31 |
| Faixa D | 6,7% | 30,4% | 3,0 | 1,263 | 1,14 / 1,37 |
| Faixa F | 8,7% | 37,0% | 3,5 | 1,298 | 1,17 / 1,39 |
| Faixa F, risco 0,75% | 7,0% | 29,0% | 3,3 | 1,318 | 1,18 / 1,43 |

A F com risco 0,75% tem a mesma queda da B, um pouco mais de lucro e o maior PF nas duas metades. Candidata para a demo (decisão do dono).

**Decisão do dono (21/12/2026):** a 1.12 com faixa F e risco base 0,75% substitui a 1.11 na conta demo (preset `BlueDragon_Demo.set`). O código não mudou: só o preset.
