# RedDragonPT 1.13: como instalar, administrar e testar

Versão deste manual: **1.13** (16/12/2026). O arquivo do robô é `RedDragonPT_v1.13.mq5` e os presets são `RedDragonPT_v1.13_*.set`.

Nenhum modo tem vantagem comprovada nos testes. Use só em conta demo.

## Instalar
1. Copie `RedDragonPT_v1.13.mq5` para `MQL5\Experts` (no MT5: Arquivo → Abrir pasta de dados).
2. Abra no MetaEditor e compile (F7). Se aparecer erro, mande o texto do erro.
3. Copie os arquivos `.set` desta pasta para `MQL5\Presets`.
4. Arraste o robô para um gráfico XAUUSD M1. Na aba Entradas, clique em "Carregar" e escolha um preset.
5. A conta precisa ser do tipo hedging. Ative o "Algo Trading".

## Presets
| Arquivo | O que faz | Resultado no teste |
|---|---|---|
| Original | Parâmetros do RedDragon, sem stop | Stop-out em 100% das janelas de 3 meses (2011-2018 e 2026) |
| Protegido | 5 níveis, sem martingale, risco 1% por cesta, proteção de equity 5% | Sem quebra; -16% em 2011-2018 (perdeu 7 de 8 anos); ~0 em 2026 |
| Conservador | Protegido com risco 0,5%, 4 níveis, equity 3%, perda diária 2%, pausa de notícias | Sem quebra; -9% em 2011-2018; ~0 em 2026 (perda diária e notícias não entram na simulação) |

No modo protegido, com risco de 1% e o ouro de 2026, o lote mínimo de 0,01 só cabe em contas a partir de uns US$85 mil (metade do risco pede o dobro). Abaixo disso o robô não abre e registra "sem_lote".

## Painel e botões
- Linha 1: modo e estado (OPERANDO ou PAUSADO com o motivo).
- Compras e Vendas: ordens abertas, lotes, preço médio, alvo, stop e resultado.
- Resultado do dia, queda atual, nível de margem, saldo, patrimônio, spread e próxima notícia forte do USD.
- **Pausar**: não abre novas ordens; as abertas seguem com alvo e stop. **Retomar** tira todas as pausas.
- **Fechar compras / Fechar vendas**: fecha o lado e pausa esse lado até "Retomar".
- **Fechar tudo**: fecha os dois lados e pausa.
- Os botões não funcionam no Testador de Estratégias (limitação do MT5).

## Registro
Cada ação vai para `Arquivos comuns\MesaTrading\RedDragonPT_<conta>.csv` (no MT5: Arquivo → Abrir pasta de dados comum). O registro inclui novas cestas, níveis, fechamentos por alvo ou stop, bloqueios por margem e pausas.

## Testar
1. Testador de Estratégias: XAUUSD, M1, "Cada tick baseado em ticks reais", 2019 a 2025, depósito realista.
2. Rode cada preset e salve o relatório. Mande os relatórios na conversa.
3. Para comparar com o RedDragon original, rode o RedDragon e o preset Original no mesmo período e mande os dois relatórios.
4. Antes de qualquer dinheiro real, faça 3 meses em demo. Critérios mínimos: fator de lucro acima de 1,2 fora da amostra, queda máxima abaixo de 20% e nenhuma quebra.
