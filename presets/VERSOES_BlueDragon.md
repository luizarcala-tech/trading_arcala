# Blue Dragon: histórico de versões

Versão atual: **0.13**

Regra: toda mudança no BlueDragon sobe a versão (`#property version`, `VERSAO`, cabeçalho) e ganha uma linha aqui.
Cópias de cada versão ficam na pasta do projeto em `robos/versoes/`. Os downloads levam a versão no nome.

| Versão | Data | O que mudou |
|---|---|---|
| 0.13 | 16/12/2026 | Volta ao código da 0.10, a melhor no Testador do usuário (2017-2026: +51,5%, PF 1,16, contra +14,2% da 0.12). Só ganhou duas chaves de teste, desligadas: `InpFiltroEMA` e `InpZeroCobreSwap`. Com o padrão opera igual à 0.10. Saíram os recursos da 0.11/0.12 (alvo em US$/%, meta do dia, tempo do gráfico, trava de tempo mínimo). Presets: `Padrao`, `Conservador`, `Teste0_Base` a `Teste5b_Canal55` e `Otimizacao` |
| 0.12 | 16/12/2026 | O sinal, o ATR e a EMA seguem o tempo do gráfico (`InpTempo` = Atual), como no RedDragon. Trava `InpTempoMinimo` (padrão H1): abaixo dela o robô não abre, porque em M5 a simulação zerou a conta e em M15/M30 a queda passou de 30%. Preset novo `H4Fixo` (sinal sempre no H4). Pesquisa em `tools/pesquisa_bluedragon_012.py` |
| 0.11 | 16/12/2026 | Tamanho da operação por risco %, por alvo em US$ ou por alvo em % (`InpModoTamanho`); meta do dia em % ou US$ (fecha e pausa até o dia seguinte; desligada por padrão porque piorou os testes); perda e meta do dia medidas sobre o patrimônio do início do dia; filtro EMA200 do H4 ligado; stop móvel de 4 ATR depois do zero a zero ligado; zero a zero cobre o swap já pago; botão Retomar libera a meta/perda do dia; painel mais largo. Presets `Padrao`, `AlvoUSD`, `MetaDia`, `Conservador`, `Classico010`. Pesquisa em `tools/pesquisa_bluedragon_011.py` |
| 0.10 | 16/12/2026 | Primeira versão: rompimento do canal de 20 velas H4, stop 2 ATR, alvo 3x o stop, zero a zero em 1x o risco, stop móvel opcional, lote pelo risco (1%), travas, painel e CSV. Compilou e rodou no Testador do usuário (01/11 a 15/12/2026: 9 operações, fator de lucro 1,19, +1,0%) |

## Como usar (resumo)

1. Copie `BlueDragon_v0.13.mq5` para `MQL5\Experts` (Arquivo → Abrir pasta de dados), abra no MetaEditor e compile (F7).
2. Tire a versão anterior do gráfico antes de ligar a 0.13 (todas usam o mesmo número mágico).
3. Para usar um preset: na aba Entradas (ou Parâmetros do Testador), clique em "Carregar" e escolha o `BlueDragon_v0.13_*.set`.
4. O sinal é sempre do H4 (`InpTempo`), qualquer que seja o gráfico. Testador: XAUUSD, "Cada tick baseado em ticks reais", depósito 50000 USD, alavancagem 1:200, lucro em pips desmarcado.
5. Só depois de passar no Testador: 3 meses em demo antes de dinheiro real.

## Parâmetros novos da 0.11 (na 0.13 só ficaram `InpFiltroEMA`, `InpEMAPeriodo` e `InpZeroCobreSwap`, desligados)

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

## Parâmetros novos da 0.12 (não existem na 0.13)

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

Cada uma foi melhor em 5 dos 10 anos: a 0.12 perdeu menos em 2018, 2019 e 2022 e ganhou mais em 2025 e 2026, mas a 0.10 ganhou muito mais nos anos bons (2020: +23,9% contra +5,5%; 2021: +7,0% contra -9,9%). Nas operações que as duas fizeram, o stop móvel de 4 ATR trocou 11 alvos de +3R por saídas de ~+0,1R; o filtro EMA200 tirou 166 entradas da 0.10 (média -0,04R) e abriu 107 outras (média -0,19R). Na simulação 2011-2018 as duas empatavam (+56% e +58%). Conclusão: voltar às regras da 0.10, o que virou a 0.13. Leitura dos relatórios: `ler_relatorio.py` na pasta `robos/painel/` do projeto.

## Presets de teste para melhorar as regras da 0.10 (16/12/2026)

Todos usam a 0.13 (código da 0.10) com o sinal no H4 e mudam uma coisa só em relação ao `Teste0_Base`.

| Preset | O que muda | Por quê |
|---|---|---|
| `Teste0_Base` | nada (regras da 0.10) | referência; deve repetir o teste da 0.10 |
| `Teste1_ZeroSwap` | `InpZeroCobreSwap` = sim | o swap levou ~41R de ~90R; zero a zero da 0.10 deu -0,08R em média |
| `Teste2a_SoStopMovel` | `InpTrailATR` = 4 | separar o efeito do stop móvel |
| `Teste2b_SoEMA` | `InpFiltroEMA` = sim | separar o efeito do filtro EMA200 |
| `Teste3a_Stop25` / `Teste3b_Stop3` | `InpStopATR` 2,5 / 3 | stop mais largo dilui o swap |
| `Teste4a_Zero15` / `Teste4b_Zero2` | `InpZeroAZeroR` 1,5 / 2 | menos operações devolvidas no zero a zero |
| `Teste5a_Canal30` / `Teste5b_Canal55` | `InpCanal` 30 / 55 | tendências maiores |
| `Otimizacao` | stop 2-3, zero a zero 1-2, canal 20-50 (36 combinações) | só depois dos testes simples |

Como rodar cada um: XAUUSD, de 01/01/2017 a 15/12/2026, "Cada tick baseado em ticks reais", depósito 50000 USD, alavancagem 1:200. Em Configurações, "Forward" = 1/2 (o Testador mostra 2017-2021 e 2022-2026 separados). Aceitar uma mudança só se melhorar as duas metades contra o `Teste0_Base` e o fator de lucro ficar em 1,2 ou mais. Na otimização, use o algoritmo "Completo lento" e o modelo "OHLC em M1" para ir mais rápido; confirme as melhores com ticks reais.
