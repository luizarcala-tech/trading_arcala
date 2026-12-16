# Blue Dragon: histórico de versões

Versão atual: **0.10**

Regra: toda mudança no BlueDragon sobe a versão (`#property version`, `VERSAO`, cabeçalho) e ganha uma linha aqui.
Cópias de cada versão ficam na pasta do projeto em `robos/versoes/`.

| Versão | Data | O que mudou |
|---|---|---|
| 0.10 | 16/12/2026 | Primeira versão: rompimento do canal de 20 velas H4 a favor da tendência, stop 2 ATR gravado na ordem, alvo 3x o stop (3 para 1), zero a zero quando o fechamento anda 1x o risco a favor (+ folga de 30 pontos), stop móvel opcional, lote pelo risco (1%), travas (perda diária, margem, spread, notícias, horário, sexta), painel com botões e CSV. Presets `Padrao`, `StopMovel`, `Conservador`. Ainda não compilado |

## Como usar (resumo)

1. Copie `BlueDragon_v0.10.mq5` para `MQL5\Experts` (Arquivo → Abrir pasta de dados), abra no MetaEditor e compile (F7).
2. Para usar um preset: na janela do robô (ou na aba Parâmetros do Testador), clique com o botão direito ou em "Carregar" e escolha o `BlueDragon_v0.10_*.set` onde você salvou. Se a pasta `MQL5\Presets` não existir, pode criá-la.
3. Testador: XAUUSD, modelo "Cada tick baseado em ticks reais", depósito 50000 USD, alavancagem 1:200, de 01/01/2019 a 15/12/2026. O tempo gráfico do teste não importa: o sinal usa `InpTempo` (H4).
4. Só depois de passar no Testador: 3 meses em demo antes de dinheiro real.

## O que cada parâmetro principal faz

| Parâmetro | Padrão | O que faz |
|---|---|---|
| `InpStopATR` | 2,0 | Distância do stop = 2 x ATR(14) do H4. Com US$50 mil e risco 1%, o lote fica perto de 0,06 a 0,08 (ATR H4 de 2026 ~US$30 a 63) |
| `InpAlvoRR` | 3,0 | Alvo = 3 x a distância do stop (3 para 1). 0 = sem alvo (sai só pelo stop) |
| `InpZeroAZeroR` | 1,0 | Quando uma vela H4 fecha 1x o risco a favor, o stop vai para a entrada + `InpFolgaPontos`. 0 = desliga |
| `InpTrailATR` | 0 | Depois do zero a zero, o stop sobe junto com o preço a X ATR do fechamento. 0 = desliga |
| `InpRiscoPct` | 1,0 | Quanto do saldo perde se o stop for atingido |
