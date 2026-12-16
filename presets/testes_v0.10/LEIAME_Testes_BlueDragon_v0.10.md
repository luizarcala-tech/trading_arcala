# Testes do Blue Dragon 0.10 (versão de referência)

A 0.10 é a melhor versão até agora no Testador do usuário (H4, 01/01/2017 a 15/12/2026, US$500 mil, risco 1%): +51,5%, fator de lucro 1,16, queda máxima 22,7%, +0,10R por operação. Estes testes não mudam o robô: usam o `BlueDragon_v0.10.mq5` original e só trocam parâmetros que ele já tem. O objetivo é descobrir o que vale melhorar depois.

| Preset | O que muda | O que queremos saber |
|---|---|---|
| `Teste0_Base` | nada | Referência para todos os outros |
| `Teste1_StopMovel` | stop móvel de 4 ATR depois do zero a zero | Se o stop móvel sozinho ajuda ou atrapalha (na 0.12 ele veio junto com o filtro EMA) |
| `Teste2a_Stop25` / `Teste2b_Stop3` | stop de 2,5 / 3 ATR | Stop mais largo dilui o swap (o swap levou ~41R de ~90R) |
| `Teste3a_Zero15` / `Teste3b_Zero2` | zero a zero em 1,5x / 2x o risco | Se o zero a zero em 1x devolve operações que iriam ao alvo |
| `Teste4a_Canal30` / `Teste4b_Canal55` | canal de 30 / 55 velas | Se tendências maiores rendem mais por operação |
| `Teste5a_Alvo25` / `Teste5b_Alvo4` | alvo 2,5x / 4x o stop | Se o alvo de 3x está no ponto certo |
| `Teste6a_SoCompras` / `Teste6b_SoVendas` | só um lado | Qual lado traz o ganho; as compras pagam quase todo o swap |
| `Otimizacao` | stop 2-3 ATR, zero a zero 1-2x, canal 20-50 | 36 combinações, só depois dos testes simples |

## Como rodar

1. Testador (Ctrl+R): Expert `BlueDragon_v0.10`, XAUUSD, tempo H4, de 01/01/2017 a 15/12/2026.
2. Modelagem "Cada tick baseado em ticks reais". Depósito 50000 USD, alavancagem 1:200, "lucro em pips" desmarcado.
3. Em "Forward", escolha 1/2: o Testador mostra 2017-2021 e 2022-2026 separados.
4. Na aba Parâmetros de entrada, clique em Carregar e escolha o preset.
5. Rode e salve os relatórios das abas Backtest e Forward (botão direito → Relatório → Open XML). Mande na conversa.

Na otimização: algoritmo "Completo lento", modelo "OHLC em M1"; confirme as melhores com ticks reais. Se o MT5 não marcar sozinho os três parâmetros, marque `InpStopATR`, `InpZeroAZeroR` e `InpCanal` na aba Parâmetros.

## Quando uma mudança vale

- Melhora as duas metades (2017-2021 e 2022-2026) contra o `Teste0_Base`.
- Fator de lucro 1,2 ou mais e queda máxima abaixo de 20%.
- Só depois disso ela entra numa versão nova do robô.
