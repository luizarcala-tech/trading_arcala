# Blue Dragon: histórico de versões

Versão atual: **0.11**

Regra: toda mudança no BlueDragon sobe a versão (`#property version`, `VERSAO`, cabeçalho) e ganha uma linha aqui.
Cópias de cada versão ficam na pasta do projeto em `robos/versoes/`. Os downloads levam a versão no nome.

| Versão | Data | O que mudou |
|---|---|---|
| 0.11 | 16/12/2026 | Tamanho da operação por risco %, por alvo em US$ ou por alvo em % (`InpModoTamanho`); meta do dia em % ou US$ (fecha e pausa até o dia seguinte; desligada por padrão porque piorou os testes); perda e meta do dia medidas sobre o patrimônio do início do dia; filtro EMA200 do H4 ligado; stop móvel de 4 ATR depois do zero a zero ligado; zero a zero cobre o swap já pago; botão Retomar libera a meta/perda do dia; painel mais largo. Presets `Padrao`, `AlvoUSD`, `MetaDia`, `Conservador`, `Classico010`. Pesquisa em `tools/pesquisa_bluedragon_011.py` |
| 0.10 | 16/12/2026 | Primeira versão: rompimento do canal de 20 velas H4, stop 2 ATR, alvo 3x o stop, zero a zero em 1x o risco, stop móvel opcional, lote pelo risco (1%), travas, painel e CSV. Compilou e rodou no Testador do usuário (01/11 a 15/12/2026: 9 operações, fator de lucro 1,19, +1,0%) |

## Como usar (resumo)

1. Copie `BlueDragon_v0.11.mq5` para `MQL5\Experts` (Arquivo → Abrir pasta de dados), abra no MetaEditor e compile (F7).
2. Tire a versão 0.10 do gráfico antes de ligar a 0.11 (as duas usam o mesmo número mágico).
3. Para usar um preset: na aba Entradas (ou Parâmetros do Testador), clique em "Carregar" e escolha o `BlueDragon_v0.11_*.set`.
4. Testador: XAUUSD, "Cada tick baseado em ticks reais" (ou "OHLC em M1"), depósito 50000 USD, alavancagem 1:200, lucro em pips desmarcado, de 01/01/2019 a 15/12/2026.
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
