# Blue Dragon: histórico de versões

Versão atual: **1.0** (em teste; evolução da 0.10, não da 0.12). A melhor versão testada no MT5 até agora é a 0.10.

Regra: toda mudança no BlueDragon sobe a versão (`#property version`, `VERSAO`, cabeçalho) e ganha uma linha aqui.
Cópias de cada versão ficam na pasta do projeto em `robos/versoes/`. Os downloads levam a versão no nome.

| Versão | Data | O que mudou |
|---|---|---|
| 1.0 | 16/12/2026 | Lote A, partindo do código da 0.10 (as regras de entrada e saída são idênticas): tamanho da operação por risco %, alvo em US$ ou alvo em % (`InpModoTamanho`); perda do dia sobre o patrimônio do início do dia (`InpPerdaDiaPatrimonio`, desligada); sinal no tempo do gráfico (`InpTempo` = Atual, padrão H4 fixo) com trava `InpTempoMinimo` (H1); aviso na tela quando o lote fica abaixo do mínimo da corretora (`InpAvisoLote`). Não leva stop móvel, filtro EMA nem meta do dia. Não compilada ainda. Teste: `BlueDragon_v1.00_Teste.set` deve repetir a 0.10 |
| 0.12 | 16/12/2026 | O sinal, o ATR e a EMA seguem o tempo do gráfico (`InpTempo` = Atual), como no RedDragon. Trava `InpTempoMinimo` (padrão H1): abaixo dela o robô não abre, porque em M5 a simulação zerou a conta e em M15/M30 a queda passou de 30%. Preset novo `H4Fixo` (sinal sempre no H4). Pesquisa em `tools/pesquisa_bluedragon_012.py` |
| 0.11 | 16/12/2026 | Tamanho da operação por risco %, por alvo em US$ ou por alvo em % (`InpModoTamanho`); meta do dia em % ou US$ (fecha e pausa até o dia seguinte; desligada por padrão porque piorou os testes); perda e meta do dia medidas sobre o patrimônio do início do dia; filtro EMA200 do H4 ligado; stop móvel de 4 ATR depois do zero a zero ligado; zero a zero cobre o swap já pago; botão Retomar libera a meta/perda do dia; painel mais largo. Presets `Padrao`, `AlvoUSD`, `MetaDia`, `Conservador`, `Classico010`. Pesquisa em `tools/pesquisa_bluedragon_011.py` |
| 0.10 | 16/12/2026 | Primeira versão: rompimento do canal de 20 velas H4, stop 2 ATR, alvo 3x o stop, zero a zero em 1x o risco, stop móvel opcional, lote pelo risco (1%), travas, painel e CSV. Compilou e rodou no Testador do usuário (01/11 a 15/12/2026: 9 operações, fator de lucro 1,19, +1,0%) |

## Como usar (resumo)

1. Copie `BlueDragon_v1.00.mq5` para `MQL5\Experts` (Arquivo → Abrir pasta de dados), abra no MetaEditor e compile (F7).
2. Tire a versão anterior do gráfico antes de ligar a 1.0 (as duas usam o mesmo número mágico).
3. Para usar um preset: na aba Entradas (ou Parâmetros do Testador), clique em "Carregar" e escolha o `BlueDragon_v1.00_*.set`.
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

## Roteiro da 1.1 (lotes B e C; dono pediu em 16/12/2026)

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
