# Padrão dos robôs da Mesa (v1.0, 17/12/2026)

A Mesa é a plataforma onde todos os robôs são pesquisados, testados, acompanhados e melhorados.
Para um robô novo entrar nela sem trabalho extra, ele segue este padrão.

## 1. O funil: fases de um robô

Cada robô está numa fase, gravada em `data/robos.json`. Só sobe de fase quando passa no critério.

| Fase | O que acontece | Para passar à próxima |
|---|---|---|
| ideia | Regra escrita em português, uma frase por regra. | Regra clara o bastante para simular. |
| simulação | Motor em Python (`tools/pesquisa_<robo>.py`) com dados Dukascopy e da Mesa. | Escolher parâmetros numa metade do histórico e conferir na outra. Ganhar nas duas, com custo, PF >= 1,2 e 100 operações ou mais. |
| testador | Robô em MQL5 no Testador do MT5, ticks reais, 5 anos ou mais. | Repetir a simulação, queda abaixo de 25%, maioria dos anos positiva. |
| demo | 3 meses na conta demo, sem mexer, com o analista semanal. | Nenhum erro de execução e resultado dentro da faixa esperada. |
| real | Conta real com risco menor (0,25% a 0,5%), seguindo o analista. | Revisão a cada 3 meses. |
| reprovado | Fica só como estudo. | Volta só com uma ideia nova, que recomeça na simulação. |

Toda melhoria proposta (pelo analista ou por você) recomeça na simulação e passa pelos mesmos critérios. Nada muda num robô em demo ou real sem a sua aprovação.

## 2. O registro (CSV) que todo robô grava

Arquivo `Common\Files\MesaTrading\<Robo>_<conta>.csv`, separado por `;`, com este cabeçalho:

```
horario_servidor;evento;lado;lote;preco;saldo;patrimonio;detalhe
```

Eventos que a Mesa e o analista entendem:

| evento | quando | detalhe |
|---|---|---|
| `inicio` | robô ligado | `versao X.YY` |
| `entrada` | ordem aberta | `stop <preço> alvo <preço> risco <distância>` (exatamente nessa ordem) |
| `stop` | stop mudou | o motivo; com a palavra `zero` quando for zero a zero |
| `fechou` | posição fechada | `alvo`, `stop` ou o motivo; `; resultado <US$>` quando a corretora fechou |
| `falha_*`, `recusada`, `sem_lote` | erro de execução | o erro da corretora |
| `bloqueada`, `sem_entrada`, `pausou`, `retomou` | travas e botões | o motivo |

`lado` = `compra`, `venda` ou `-`. Saldo e patrimônio vêm da conta: por isso esse arquivo nunca vai para o GitHub.
O Blue Dragon e o RedDragonPT já gravam nesse formato (função `Registrar`).

## 3. Regras do código

- Stop e alvo gravados na própria ordem (nada de stop só "na cabeça" do robô).
- Número mágico próprio (`InpMagic`) e comentário da ordem com o nome do robô.
- Versão em `#property version`, no `VERSAO`, no painel e no evento `inicio`. Toda mudança sobe a versão e ganha linha em `presets/VERSOES_<Robo>.md`.
- Downloads com a versão no nome (`tools/publicar_robos.py`).

## 4. Como cadastrar um robô novo

1. Adicione a entrada em `data/robos.json` (id, nome, versão, arquivo, mágico, prefixo do CSV, fase, próximo passo, regras, risco, limites).
2. Quando houver teste longo no Testador, gere a referência: `python3 tools/referencia_robo.py RELATORIO.xlsx --robo <id>`. Ela vira `data/referencia_<id>.json` (só R por operação, nada da conta) e alimenta a faixa esperada.
3. Na demo, o analista semanal (`tools/analista.py`) roda sozinho para todo robô na fase demo ou real.
4. A aba Robôs da Mesa lê o cadastro e mostra o robô no funil e no diário.

Isto não é recomendação de investimento. O passado não garante o futuro.
